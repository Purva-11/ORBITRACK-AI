"""High-level PAT tracking manager integrating detection, Kalman tracking, and PID control."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from core.coordinate_system import focal_lengths_px
from core.virtual_camera import VirtualCamera
from vision.beacon_detector import BeaconDetector, DetectionCandidate, DetectionResult
from vision.kalman_tracker import (
    STATE_ACQUIRING,
    STATE_LOST,
    STATE_PREDICTING,
    STATE_REACQUIRING,
    STATE_SEARCHING,
    STATE_TRACKING,
    KalmanTracker,
    TrackerSnapshot,
)
from vision.target_localizer import TargetLocalizer

from .pan_tilt_controller import PanTiltController


@dataclass
class TrackingStepResult:
    """Consolidated output from one vision + tracking + control cycle."""

    detection: DetectionResult
    selected_candidate: Optional[DetectionCandidate]
    tracker: TrackerSnapshot
    pan_error_deg: float
    tilt_error_deg: float
    total_error_deg: float
    pan_rate_cmd_deg_s: float
    tilt_rate_cmd_deg_s: float
    estimated_xy: Optional[Tuple[float, float]]
    predicted_xy: Optional[Tuple[float, float]]
    search_sweep_active: bool
    pid_telemetry: Dict[str, float]


class TrackingManager:
    """Executes closed-loop vision -> Kalman -> PID pointing, acquisition, and tracking."""

    def __init__(
        self,
        vision_cfg: Dict[str, Any],
        kalman_cfg: Dict[str, Any],
        pid_cfg: Dict[str, Any],
        camera_cfg: Dict[str, Any],
    ):
        self.detector = BeaconDetector(vision_cfg)
        self.localizer = TargetLocalizer(float(kalman_cfg.get("association_gate_px", 180.0)))
        self.kalman = KalmanTracker(kalman_cfg)
        self.controller = PanTiltController(pid_cfg, camera_cfg)
        self.acquisition_timeout_s = float(kalman_cfg.get("acquisition_timeout_s", 10.0))

        self._prev_pan_deg: Optional[float] = None
        self._prev_tilt_deg: Optional[float] = None
        self._prev_pan_rate: float = 0.0
        self._prev_tilt_rate: float = 0.0
        self._ff_pan_deg_s: float = 0.0
        self._ff_tilt_deg_s: float = 0.0
        self._search_phase = 0.0

    def reset(self, camera: VirtualCamera) -> None:
        self.kalman.reset()
        self.controller.reset()
        self._prev_pan_deg = camera.pan_deg
        self._prev_tilt_deg = camera.tilt_deg
        self._prev_pan_rate = 0.0
        self._prev_tilt_rate = 0.0
        self._ff_pan_deg_s = 0.0
        self._ff_tilt_deg_s = 0.0
        self._search_phase = 0.0

    def step(
        self,
        bgr_frame: np.ndarray,
        camera: VirtualCamera,
        dt: float,
        autonomous: bool = True,
    ) -> TrackingStepResult:
        """Process one rendered camera frame and optionally steer the gimbal."""
        dt = float(max(1e-4, dt))

        # 1. Compensate Kalman pixel state for previous commanded camera rotation
        if self._prev_pan_deg is not None and self._prev_tilt_deg is not None:
            d_pan = camera.pan_deg - self._prev_pan_deg
            d_tilt = camera.tilt_deg - self._prev_tilt_deg
            fx, fy = focal_lengths_px(camera.width, camera.height, camera.hfov_deg, camera.vfov_deg)
            dx_px = fx * math.tan(math.radians(d_pan))
            dy_px = -fy * math.tan(math.radians(d_tilt))
            self.kalman.shift_position(dx_px, dy_px)

        self._prev_pan_deg = camera.pan_deg
        self._prev_tilt_deg = camera.tilt_deg

        # 2. Kalman prediction step
        predicted_xy = self.kalman.predict(dt)

        # 3. Real OpenCV beacon detection on the actual rendered camera frame
        detection = self.detector.detect(bgr_frame)

        # 4. Data association (use innovation gate when actively tracking/predicting)
        use_gate = self.kalman.initialized and self.kalman.state in (
            STATE_TRACKING,
            STATE_PREDICTING,
            STATE_REACQUIRING,
        )
        frame_center = ((camera.width - 1) * 0.5, (camera.height - 1) * 0.5)
        selected = self.localizer.select_measurement(
            detection.candidates,
            predicted_xy=predicted_xy,
            use_gate=use_gate,
            frame_center=frame_center,
        )

        # Compute angular error using actual detection if available, else Kalman prediction
        if selected is not None:
            meas_xy: Optional[Tuple[float, float]] = (selected.x_px, selected.y_px)
            det_conf = selected.confidence
            est_pan_err, est_tilt_err = camera.pixel_to_angular_error(selected.x_px, selected.y_px)
            est_total_err = math.hypot(est_pan_err, est_tilt_err)
        elif self.kalman.initialized and predicted_xy is not None:
            meas_xy = None
            det_conf = 0.0
            est_pan_err, est_tilt_err = camera.pixel_to_angular_error(predicted_xy[0], predicted_xy[1])
            est_total_err = math.hypot(est_pan_err, est_tilt_err)
        else:
            meas_xy = None
            det_conf = 0.0
            est_pan_err, est_tilt_err, est_total_err = 0.0, 0.0, 0.0

        # 5. Kalman measurement update & tracking state machine
        snap = self.kalman.update(
            measurement_xy=meas_xy,
            detection_confidence=det_conf,
            angular_error_deg=est_total_err if self.kalman.initialized else None,
            dt=dt,
        )

        estimated_xy: Optional[Tuple[float, float]] = None
        if snap.initialized:
            estimated_xy = (snap.x_px, snap.y_px)
            ctrl_pan_err, ctrl_tilt_err = camera.pixel_to_angular_error(snap.x_px, snap.y_px)
            ctrl_total_err = math.hypot(ctrl_pan_err, ctrl_tilt_err)
        else:
            ctrl_pan_err, ctrl_tilt_err, ctrl_total_err = 0.0, 0.0, 0.0

        # 6. Autonomous PID camera control (or gentle scan sweep when searching/lost)
        pan_cmd = 0.0
        tilt_cmd = 0.0
        sweep_active = False

        if autonomous:
            fx, fy = focal_lengths_px(camera.width, camera.height, camera.hfov_deg, camera.vfov_deg)
            if snap.state in (STATE_ACQUIRING, STATE_REACQUIRING, STATE_TRACKING):
                pid_pan, pid_tilt = self.controller.compute(ctrl_pan_err, ctrl_tilt_err, dt)
                # Reconstruct world-frame target angular rate from camera rate + Kalman image velocity
                if snap.state == STATE_TRACKING and snap.initialized:
                    res_pan_rate = math.degrees(math.atan2(snap.vx_px_s, fx))
                    res_tilt_rate = math.degrees(math.atan2(-snap.vy_px_s, fy))
                    raw_ff_pan = self._prev_pan_rate + res_pan_rate
                    raw_ff_tilt = self._prev_tilt_rate + res_tilt_rate
                    self._ff_pan_deg_s = 0.30 * raw_ff_pan + 0.70 * self._ff_pan_deg_s
                    self._ff_tilt_deg_s = 0.30 * raw_ff_tilt + 0.70 * self._ff_tilt_deg_s
                else:
                    self._ff_pan_deg_s *= 0.8
                    self._ff_tilt_deg_s *= 0.8
                pan_cmd = pid_pan + 0.75 * self._ff_pan_deg_s
                tilt_cmd = pid_tilt + 0.75 * self._ff_tilt_deg_s
                pan_cmd = float(np.clip(pan_cmd, -camera.max_pan_speed_deg_s, camera.max_pan_speed_deg_s))
                tilt_cmd = float(np.clip(tilt_cmd, -camera.max_tilt_speed_deg_s, camera.max_tilt_speed_deg_s))
                camera.apply_velocity_command(pan_cmd, tilt_cmd, dt)
            elif snap.state == STATE_PREDICTING:
                # Coast cautiously on Kalman prediction + damped target velocity feedforward
                pid_pan, pid_tilt = self.controller.compute(ctrl_pan_err * 0.75, ctrl_tilt_err * 0.75, dt)
                pan_cmd = float(np.clip(pid_pan + 0.70 * self._ff_pan_deg_s, -camera.max_pan_speed_deg_s, camera.max_pan_speed_deg_s))
                tilt_cmd = float(np.clip(pid_tilt + 0.70 * self._ff_tilt_deg_s, -camera.max_tilt_speed_deg_s, camera.max_tilt_speed_deg_s))
                camera.apply_velocity_command(pan_cmd, tilt_cmd, dt)
            else:
                # Gentle Lissajous search pattern when target is lost/not yet in FOV
                self.controller.reset()
                self._ff_pan_deg_s = 0.0
                self._ff_tilt_deg_s = 0.0
                sweep_active = True
                self._search_phase += dt
                # Target search angles smoothly sweep across [-35, 35] az and [-15, 15] el
                desired_pan = 32.0 * math.sin(0.55 * self._search_phase)
                desired_tilt = 12.0 * math.sin(0.95 * self._search_phase)
                pan_cmd = float(np.clip((desired_pan - camera.pan_deg) * 1.4, -28.0, 28.0))
                tilt_cmd = float(np.clip((desired_tilt - camera.tilt_deg) * 1.4, -18.0, 18.0))
                camera.apply_velocity_command(pan_cmd, tilt_cmd, dt)
        else:
            self.controller.reset()
            self._ff_pan_deg_s = 0.0
            self._ff_tilt_deg_s = 0.0

        self._prev_pan_rate = pan_cmd
        self._prev_tilt_rate = tilt_cmd

        return TrackingStepResult(
            detection=detection,
            selected_candidate=selected,
            tracker=snap,
            pan_error_deg=ctrl_pan_err,
            tilt_error_deg=ctrl_tilt_err,
            total_error_deg=ctrl_total_err,
            pan_rate_cmd_deg_s=pan_cmd,
            tilt_rate_cmd_deg_s=tilt_cmd,
            estimated_xy=estimated_xy,
            predicted_xy=predicted_xy,
            search_sweep_active=sweep_active,
            pid_telemetry=self.controller.get_telemetry(),
        )
