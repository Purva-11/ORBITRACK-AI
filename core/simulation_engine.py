"""Headless ORBITRACK AI simulation engine connecting environment, vision, tracking, control, and analytics."""

from __future__ import annotations

import copy
import math
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from analytics.data_logger import DataLogger, generate_mission_id
from analytics.performance_metrics import PerformanceMetrics
from config.config_manager import deep_update, load_default_config
from control.tracking_manager import TrackingManager, TrackingStepResult
from disturbances.disturbance_manager import DisturbanceManager
from vision.kalman_tracker import (
    STATE_ACQUIRING,
    STATE_LOST,
    STATE_PREDICTING,
    STATE_REACQUIRING,
    STATE_SEARCHING,
    STATE_TRACKING,
)

from .coordinate_system import angular_separation_deg
from .scene_renderer import SceneRenderer
from .target_generator import TargetGenerator
from .virtual_camera import VirtualCamera


STATE_COLORS_BGR: Dict[str, Tuple[int, int, int]] = {
    STATE_SEARCHING: (220, 180, 60),
    STATE_ACQUIRING: (40, 200, 255),
    STATE_TRACKING: (80, 235, 100),
    STATE_PREDICTING: (40, 180, 255),
    STATE_LOST: (60, 60, 255),
    STATE_REACQUIRING: (255, 200, 40),
}


@dataclass
class FrameOutput:
    """Complete snapshot produced by one simulation step."""

    mission_id: str
    frame_index: int
    sim_time_s: float
    raw_frame: np.ndarray
    processed_frame: np.ndarray
    mask_frame: Optional[np.ndarray]
    tracking: TrackingStepResult
    camera_state: Dict[str, Any]
    primary_target_info: Dict[str, Any]
    all_targets_info: List[Dict[str, Any]]
    true_angular_error_deg: float
    metrics_summary: Dict[str, Any]
    proc_time_ms: float
    mission_complete: bool
    occluded_primary: bool
    cam_disturbance_deg: Tuple[float, float] = (0.0, 0.0)


class SimulationEngine:
    """Self-contained simulation engine with zero Qt/GUI dependencies."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config: Dict[str, Any] = copy.deepcopy(config) if config else load_default_config()
        self.mission_id: str = generate_mission_id()
        self.sim_time_s: float = 0.0
        self.frame_index: int = 0
        self.duration_s: float = float(self.config["simulation"].get("duration_seconds", 60.0))
        self.target_fps: float = float(self.config["simulation"].get("target_fps", 30.0))
        self.speed_multiplier: float = float(self.config["simulation"].get("speed_multiplier", 1.0))
        self.seed: int = int(self.config["simulation"].get("random_seed", 42))

        self.camera: VirtualCamera
        self.target_gen: TargetGenerator
        self.renderer: SceneRenderer
        self.disturbances: DisturbanceManager
        self.tracker_mgr: TrackingManager
        self.metrics: PerformanceMetrics = PerformanceMetrics(history_size=450)
        self.logger: DataLogger = DataLogger()
        self._predicted_trail: List[Tuple[int, int]] = []
        self._detected_trail: List[Tuple[int, int]] = []
        self._last_output: Optional[FrameOutput] = None
        self._mission_finalized: bool = False

        self.initialize(self.config)

    def initialize(self, config: Optional[Dict[str, Any]] = None) -> str:
        """Build or rebuild all simulation subsystems from configuration."""
        if config is not None:
            self.config = copy.deepcopy(config)

        sim_cfg = self.config["simulation"]
        cam_cfg = self.config["camera"]
        tgt_cfg = self.config["targets"]
        vis_cfg = self.config["vision"]
        kf_cfg = self.config["kalman"]
        pid_cfg = self.config["pid"]
        dist_cfg = self.config["disturbances"]

        self.duration_s = float(sim_cfg.get("duration_seconds", 60.0))
        self.target_fps = float(sim_cfg.get("target_fps", 30.0))
        self.speed_multiplier = float(sim_cfg.get("speed_multiplier", 1.0))
        self.seed = int(sim_cfg.get("random_seed", 42))

        self.camera = VirtualCamera(cam_cfg, sim_cfg)
        self.target_gen = TargetGenerator(
            tgt_cfg,
            seed=self.seed,
            pan_limits=(self.camera.pan_min_deg, self.camera.pan_max_deg),
            tilt_limits=(self.camera.tilt_min_deg, self.camera.tilt_max_deg),
        )
        self.renderer = SceneRenderer(sim_cfg, seed=self.seed)
        self.disturbances = DisturbanceManager(dist_cfg, seed=self.seed)
        self.tracker_mgr = TrackingManager(vis_cfg, kf_cfg, pid_cfg, cam_cfg)

        self.mission_id = self.logger.start_mission()
        self.metrics.reset()
        self.sim_time_s = 0.0
        self.frame_index = 0
        self._predicted_trail.clear()
        self._detected_trail.clear()
        self._last_output = None
        self._mission_finalized = False

        # Ensure CV color profile aligns with the designated primary beacon color by default
        primary = self.target_gen.get_primary_target()
        if primary is not None:
            self.tracker_mgr.detector.configure({"color_profile": vis_cfg.get("color_profile", primary.color)})
        self.tracker_mgr.reset(self.camera)
        return self.mission_id

    def reset_mission(self) -> str:
        """Reset simulation time, camera, targets, disturbances, tracker, and metrics."""
        return self.initialize(self.config)

    def apply_partial_config(self, updates: Dict[str, Any]) -> None:
        """Hot-update live subsystems without tearing down an active simulation."""
        self.config = deep_update(self.config, updates)

        if "simulation" in updates:
            sim_u = updates["simulation"]
            if "duration_seconds" in sim_u:
                self.duration_s = float(sim_u["duration_seconds"])
            if "target_fps" in sim_u:
                self.target_fps = float(sim_u["target_fps"])
            if "speed_multiplier" in sim_u:
                self.speed_multiplier = float(sim_u["speed_multiplier"])
            if "show_grid" in sim_u:
                self.renderer.show_grid = bool(sim_u["show_grid"])
            if "show_horizon" in sim_u:
                self.renderer.show_horizon = bool(sim_u["show_horizon"])

        if "camera" in updates:
            cam_u = updates["camera"]
            if "mode" in cam_u:
                self.camera.mode = str(cam_u["mode"]).upper()
            if "hfov_deg" in cam_u:
                self.camera.hfov_deg = float(cam_u["hfov_deg"])
            if "vfov_deg" in cam_u:
                self.camera.vfov_deg = float(cam_u["vfov_deg"])
            if "max_pan_speed_deg_s" in cam_u:
                self.camera.max_pan_speed_deg_s = float(cam_u["max_pan_speed_deg_s"])
            if "max_tilt_speed_deg_s" in cam_u:
                self.camera.max_tilt_speed_deg_s = float(cam_u["max_tilt_speed_deg_s"])
            if "pan_min_deg" in cam_u:
                self.camera.pan_min_deg = float(cam_u["pan_min_deg"])
            if "pan_max_deg" in cam_u:
                self.camera.pan_max_deg = float(cam_u["pan_max_deg"])
            if "tilt_min_deg" in cam_u:
                self.camera.tilt_min_deg = float(cam_u["tilt_min_deg"])
            if "tilt_max_deg" in cam_u:
                self.camera.tilt_max_deg = float(cam_u["tilt_max_deg"])
            self.tracker_mgr.controller.configure(self.config["pid"], self.config["camera"])

        if "vision" in updates:
            self.tracker_mgr.detector.configure(updates["vision"])

        if "kalman" in updates:
            self.tracker_mgr.kalman.configure(updates["kalman"])
            if "association_gate_px" in updates["kalman"]:
                self.tracker_mgr.localizer.configure(float(updates["kalman"]["association_gate_px"]))

        if "pid" in updates:
            self.tracker_mgr.controller.configure(updates["pid"], self.config["camera"])

        if "disturbances" in updates:
            self.disturbances.apply_config(self.config["disturbances"])

        if "targets" in updates and "primary_target_id" in updates["targets"]:
            self.target_gen.set_primary_target(str(updates["targets"]["primary_target_id"]))
            primary = self.target_gen.get_primary_target()
            if primary is not None:
                self.tracker_mgr.detector.configure({"color_profile": primary.color})

    def step(self, dt: Optional[float] = None, wall_dt_s: Optional[float] = None) -> FrameOutput:
        """Advance the entire closed-loop simulation by one discrete time step."""
        t_start = time.perf_counter()
        if dt is None:
            dt = (1.0 / max(1.0, self.target_fps)) * self.speed_multiplier
        dt = float(np.clip(dt, 1e-4, 0.25))

        self.sim_time_s += dt
        self.frame_index += 1

        # 1. Update 3D target trajectories
        targets = self.target_gen.update(self.sim_time_s, dt=dt)
        primary = self.target_gen.get_primary_target()
        target_ids = [t.id for t in targets]

        # 2. Compute disturbances active prior to/during frame capture
        cam_dist_deg, beacon_jitter_px, scint_map, occluded_ids = self.disturbances.step_pre_render(
            target_ids, self.sim_time_s, dt
        )
        self.camera.set_disturbance_offset(cam_dist_deg[0], cam_dist_deg[1])

        # 3. Render raw virtual camera frame
        raw_frame = self.renderer.render(
            self.camera,
            targets,
            scintillation_factors=scint_map,
            beacon_jitter_px=beacon_jitter_px,
            occluded_ids=occluded_ids,
        )

        # 4. Apply post-render atmospheric warp/blur & sensor noise
        raw_frame = self.disturbances.apply_post_render(raw_frame, self.sim_time_s)

        # 5. Execute REAL computer vision detection + Kalman tracking + PID control
        autonomous = self.camera.mode.upper() == "AUTONOMOUS"
        tracking = self.tracker_mgr.step(raw_frame, self.camera, dt=dt, autonomous=autonomous)

        # 6. Compute TRUE geometric angular separation (for ground-truth analytics only, never fed to CV/PID)
        if primary is not None:
            true_err_deg = angular_separation_deg(
                self.camera.effective_pan_deg,
                self.camera.effective_tilt_deg,
                primary.az_deg,
                primary.el_deg,
            )
            primary_in_fov = self.camera.is_in_fov(primary.position_xyz)
            occluded_primary = primary.id in occluded_ids
            primary_info = {
                "id": primary.id,
                "name": primary.name,
                "color": primary.color,
                "az_deg": round(primary.az_deg, 2),
                "el_deg": round(primary.el_deg, 2),
                "distance_m": round(primary.distance_m, 1),
                "in_fov": primary_in_fov,
                "xyz": [round(float(v), 2) for v in primary.position_xyz],
            }
        else:
            true_err_deg = 0.0
            primary_in_fov = False
            occluded_primary = False
            primary_info = {}

        all_targets_info = [
            {
                "id": t.id,
                "name": t.name,
                "color": t.color,
                "az_deg": round(t.az_deg, 2),
                "el_deg": round(t.el_deg, 2),
                "trajectory": t.trajectory,
                "is_primary": t.is_primary,
                "in_fov": self.camera.is_in_fov(t.position_xyz),
                "occluded": t.id in occluded_ids,
                "history": list(t.history_az_el[-90:]),
            }
            for t in targets
        ]

        # 7. Annotate processed CV frame with genuine detector/tracker overlays
        processed_frame = self._annotate_processed_frame(raw_frame, tracking, primary_info, occluded_primary)

        # 8. Measure actual processing duration and record metrics
        proc_ms = (time.perf_counter() - t_start) * 1000.0
        eff_wall_dt = wall_dt_s if wall_dt_s is not None else max(proc_ms / 1000.0, dt / max(0.1, self.speed_multiplier))

        has_det = tracking.selected_candidate is not None
        det_conf = tracking.selected_candidate.confidence if has_det else 0.0
        self.metrics.record_frame(
            sim_time_s=self.sim_time_s,
            wall_dt_s=eff_wall_dt,
            proc_time_ms=proc_ms,
            tracking_state=tracking.tracker.state,
            has_detection=has_det,
            is_locked=tracking.tracker.is_locked,
            detection_confidence=det_conf,
            true_angular_error_deg=true_err_deg,
            cv_angular_error_deg=tracking.total_error_deg,
            pan_deg=self.camera.pan_deg,
            tilt_deg=self.camera.tilt_deg,
            target_az_deg=primary.az_deg if primary else 0.0,
            target_el_deg=primary.el_deg if primary else 0.0,
        )

        # 9. Log per-frame telemetry row
        self.logger.log_frame(
            {
                "sim_time_s": round(self.sim_time_s, 4),
                "pan_deg": round(self.camera.pan_deg, 3),
                "tilt_deg": round(self.camera.tilt_deg, 3),
                "target_az_deg": round(primary.az_deg if primary else 0.0, 3),
                "target_el_deg": round(primary.el_deg if primary else 0.0, 3),
                "tracking_state": tracking.tracker.state,
                "detected": int(has_det),
                "is_locked": int(tracking.tracker.is_locked),
                "det_confidence": round(det_conf, 4),
                "true_error_deg": round(true_err_deg, 3),
                "cv_error_deg": round(tracking.total_error_deg, 3),
                "pan_cmd_deg_s": round(tracking.pan_rate_cmd_deg_s, 3),
                "tilt_cmd_deg_s": round(tracking.tilt_rate_cmd_deg_s, 3),
                "fps": round(self.metrics.current_fps, 2),
                "proc_time_ms": round(proc_ms, 2),
            }
        )

        mission_complete = self.sim_time_s >= self.duration_s
        out = FrameOutput(
            mission_id=self.mission_id,
            frame_index=self.frame_index,
            sim_time_s=self.sim_time_s,
            raw_frame=raw_frame,
            processed_frame=processed_frame,
            mask_frame=tracking.detection.mask,
            tracking=tracking,
            camera_state=self.camera.get_state_dict(),
            primary_target_info=primary_info,
            all_targets_info=all_targets_info,
            true_angular_error_deg=true_err_deg,
            metrics_summary=self.metrics.summary_dict(),
            proc_time_ms=proc_ms,
            mission_complete=mission_complete,
            occluded_primary=occluded_primary,
            cam_disturbance_deg=cam_dist_deg,
        )
        self._last_output = out
        return out

    def _annotate_processed_frame(
        self,
        raw_frame: np.ndarray,
        tracking: TrackingStepResult,
        primary_info: Dict[str, Any],
        occluded_primary: bool,
    ) -> np.ndarray:
        """Draw crisp aerospace HUD, boresight reticle, CV detections, and Kalman overlays."""
        frame = raw_frame.copy()
        h, w = frame.shape[:2]
        cx, cy = w // 2, h // 2
        snap = tracking.tracker
        state_bgr = STATE_COLORS_BGR.get(snap.state, (200, 200, 200))

        # Subtle FOV border corners
        m = 16
        bl = 26
        hud_col = (180, 150, 40)
        for (x, y, sx, sy) in [(m, m, 1, 1), (w - m, m, -1, 1), (m, h - m, 1, -1), (w - m, h - m, -1, -1)]:
            cv2.line(frame, (x, y), (x + sx * bl, y), hud_col, 2)
            cv2.line(frame, (x, y), (x, y + sy * bl), hud_col, 2)

        # Center boresight reticle + lock-zone ring
        lock_r_px = int(
            round((self.tracker_mgr.kalman.lock_error_deg / max(1.0, self.camera.hfov_deg)) * w)
        )
        lock_r_px = max(12, min(140, lock_r_px))
        ring_col = (80, 235, 100) if snap.is_locked else (120, 110, 60)
        cv2.circle(frame, (cx, cy), lock_r_px, ring_col, 1, cv2.LINE_AA)
        cv2.line(frame, (cx - 18, cy), (cx - 6, cy), (210, 220, 120), 1, cv2.LINE_AA)
        cv2.line(frame, (cx + 6, cy), (cx + 18, cy), (210, 220, 120), 1, cv2.LINE_AA)
        cv2.line(frame, (cx, cy - 18), (cx, cy - 6), (210, 220, 120), 1, cv2.LINE_AA)
        cv2.line(frame, (cx, cy + 6), (cx, cy + 18), (210, 220, 120), 1, cv2.LINE_AA)

        # Draw all non-selected CV candidates in subdued amber
        for cand in tracking.detection.candidates:
            if tracking.selected_candidate is not None and cand is tracking.selected_candidate:
                continue
            bx, by, bw, bh = cand.bbox
            cv2.rectangle(frame, (bx, by), (bx + bw, by + bh), (70, 165, 220), 1)
            cv2.putText(
                frame,
                f"{cand.label} {cand.confidence:.2f}",
                (bx, max(18, by - 5)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.42,
                (70, 165, 220),
                1,
                cv2.LINE_AA,
            )

        # Draw selected primary detection
        if tracking.selected_candidate is not None:
            sc = tracking.selected_candidate
            ix, iy = int(round(sc.x_px)), int(round(sc.y_px))
            r = max(14, int(round(sc.radius_px + 6)))
            cv2.circle(frame, (ix, iy), r, state_bgr, 2, cv2.LINE_AA)
            cv2.drawMarker(frame, (ix, iy), state_bgr, cv2.MARKER_CROSS, 14, 1)
            bx, by, bw, bh = sc.bbox
            cv2.rectangle(frame, (bx - 4, by - 4), (bx + bw + 4, by + bh + 4), state_bgr, 1)

            tid = primary_info.get("id", "BCN-01")
            cv2.putText(
                frame,
                f"{tid} | CONF {sc.confidence * 100:.0f}%",
                (ix + r + 8, max(24, iy - 6)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.48,
                state_bgr,
                1,
                cv2.LINE_AA,
            )
            cv2.putText(
                frame,
                f"PX ({sc.x_px:.1f}, {sc.y_px:.1f})",
                (ix + r + 8, min(h - 14, iy + 13)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.42,
                (215, 235, 245),
                1,
                cv2.LINE_AA,
            )
            self._detected_trail.append((ix, iy))
            if len(self._detected_trail) > 40:
                self._detected_trail.pop(0)

            # Error vector from boresight to detection
            cv2.line(frame, (cx, cy), (ix, iy), (255, 210, 80), 1, cv2.LINE_AA)

        # Draw Kalman predicted/estimated marker + trail
        if tracking.estimated_xy is not None:
            kx, ky = int(round(tracking.estimated_xy[0])), int(round(tracking.estimated_xy[1]))
            if -50 <= kx <= w + 50 and -50 <= ky <= h + 50:
                self._predicted_trail.append((max(0, min(w - 1, kx)), max(0, min(h - 1, ky))))
                if len(self._predicted_trail) > 45:
                    self._predicted_trail.pop(0)
                kcol = (255, 220, 60) if snap.state == STATE_PREDICTING else (255, 190, 40)
                cv2.drawMarker(frame, (kx, ky), kcol, cv2.MARKER_DIAMOND, 18, 2)
                if snap.state == STATE_PREDICTING:
                    cv2.putText(
                        frame,
                        f"KALMAN PRED ({snap.frames_since_detection}f)",
                        (kx + 12, max(26, ky - 10)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.45,
                        kcol,
                        1,
                        cv2.LINE_AA,
                    )
                # Velocity vector arrow
                vx_end = int(round(kx + snap.vx_px_s * 0.16))
                vy_end = int(round(ky + snap.vy_px_s * 0.16))
                cv2.arrowedLine(frame, (kx, ky), (vx_end, vy_end), (255, 220, 60), 1, cv2.LINE_AA, tipLength=0.28)

        # Draw fading trails
        if len(self._predicted_trail) >= 2:
            arr = np.array(self._predicted_trail, dtype=np.int32).reshape((-1, 1, 2))
            cv2.polylines(frame, [arr], False, (190, 150, 35), 1, cv2.LINE_AA)
        if len(self._detected_trail) >= 2:
            arr = np.array(self._detected_trail, dtype=np.int32).reshape((-1, 1, 2))
            cv2.polylines(frame, [arr], False, (70, 210, 90), 1, cv2.LINE_AA)

        # Top HUD status bar inside processed feed
        cv2.rectangle(frame, (0, 0), (w, 34), (10, 14, 22), -1)
        status_label = f"STATE: {snap.state}"
        if snap.is_locked:
            status_label += " [LOCKED]"
        elif tracking.search_sweep_active:
            status_label += " [SCAN SWEEP]"
        cv2.putText(frame, status_label, (14, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.54, state_bgr, 1, cv2.LINE_AA)

        right_hud = (
            f"PAN {self.camera.pan_deg:+06.2f} deg | TILT {self.camera.tilt_deg:+06.2f} deg | "
            f"ERR {tracking.total_error_deg:04.2f} deg | DET {len(tracking.detection.candidates)}"
        )
        text_size = cv2.getTextSize(right_hud, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)[0]
        cv2.putText(
            frame,
            right_hud,
            (max(260, w - text_size[0] - 14), 22),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (210, 225, 240),
            1,
            cv2.LINE_AA,
        )

        # Bottom-left warning banner if occluded or lost
        if occluded_primary:
            cv2.rectangle(frame, (14, h - 42), (245, h - 14), (16, 40, 120), -1)
            cv2.putText(frame, "OCCLUSION ACTIVE", (24, h - 22), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (90, 200, 255), 1, cv2.LINE_AA)

        # Subtle bottom-right mode & HSV profile stamp
        stamp = f"{self.camera.mode} | PROFILE: {self.tracker_mgr.detector.color_profile} | T+{self.sim_time_s:05.1f}s"
        sz = cv2.getTextSize(stamp, cv2.FONT_HERSHEY_SIMPLEX, 0.42, 1)[0]
        cv2.putText(frame, stamp, (w - sz[0] - 14, h - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (165, 185, 205), 1, cv2.LINE_AA)

        return frame

    def finalize_mission(self, outcome: str = "COMPLETED") -> Dict[str, Any]:
        """Save mission logs (CSV + JSON) to history and return the finalized record."""
        if self._mission_finalized:
            # Return latest record metadata without duplicating history entry
            history = self.logger.load_history()
            for item in reversed(history):
                if item.get("mission_id") == self.mission_id:
                    return item
        self._mission_finalized = True
        events_list = [
            {"sim_time_s": round(e.sim_time_s, 3), "type": e.event_type, "description": e.description}
            for e in self.metrics.events
        ]
        record = self.logger.finalize_mission(
            config=self.config,
            metrics_summary=self.metrics.summary_dict(),
            disturbance_summary=self.disturbances.get_summary_dict(),
            events=events_list,
            validation_scores=self.metrics.compute_validation_scores(),
            outcome=outcome,
        )
        return record

    def get_last_output(self) -> Optional[FrameOutput]:
        return self._last_output

    def run_headless(self, duration_s: Optional[float] = None, dt: Optional[float] = None, save_log: bool = False) -> Dict[str, Any]:
        """Run the simulation headlessly to completion (used by tests & benchmark comparisons)."""
        target_dur = duration_s if duration_s is not None else self.duration_s
        step_dt = dt if dt is not None else (1.0 / max(1.0, self.target_fps))
        while self.sim_time_s < target_dur:
            self.step(dt=step_dt)
        summary = self.metrics.summary_dict()
        if save_log:
            self.finalize_mission(outcome="BENCHMARK_COMPLETED")
        return summary
