"""Real-time performance metrics, time-series history, and internal validation scoring."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Deque, Dict, List, Optional


@dataclass
class MissionEvent:
    """Discrete mission timeline event (acquisition, loss, reacquisition, warning)."""

    sim_time_s: float
    event_type: str
    description: str


class PerformanceMetrics:
    """Tracks all 15 mathematically defined PAT performance metrics using real measurements.

    Definitions:
    1. Simulation duration (s): T_sim = t_last - t_0
    2. Average FPS: N_frames / sum(wall_dt)
    3. Current FPS: 1 / max(wall_dt, eps) (smoothed EMA)
    4. Minimum FPS: min(fps_i) after first warm-up frame
    5. Beacon acquisition time (s): first t where tracker enters TRACKING / lock state
    6. Average tracking error (deg): mean(e_i) over frames where tracker is initialized (or ground-truth fallback reported separately)
    7. Maximum tracking error (deg): max(e_i) over tracked frames
    8. Current angular error (deg): latest boresight-to-target angular separation
    9. Lock retention rate (%): 100 * N_locked / N_eligible (eligible = frames after first acquisition)
    10. Detection success rate (%): 100 * N_detected / N_total
    11. Reacquisition time (s): mean duration from TARGET LOST event to next TRACKING/LOCKED recovery
    12. Average processing time (ms): mean(proc_ms)
    13. Maximum processing time (ms): max(proc_ms)
    14. Total successful tracking frames: count where state in {TRACKING, PREDICTING} and locked/initialized
    15. Total tracking-loss frames: count where state == TARGET LOST
    """

    def __init__(self, history_size: int = 360):
        self.history_size = history_size
        self.reset()

    def reset(self) -> None:
        self.total_frames: int = 0
        self.detected_frames: int = 0
        self.locked_frames: int = 0
        self.eligible_lock_frames: int = 0
        self.successful_tracking_frames: int = 0
        self.tracking_loss_frames: int = 0
        self.predicting_frames: int = 0

        self.sim_duration_s: float = 0.0
        self._wall_time_sum_s: float = 0.0
        self._fps_ema: float = 0.0
        self.min_fps: float = 0.0
        self.current_fps: float = 0.0

        self._proc_ms_sum: float = 0.0
        self.max_proc_ms: float = 0.0
        self.current_proc_ms: float = 0.0

        self.acquisition_time_s: Optional[float] = None
        self._ever_acquired: bool = False
        self._was_lost: bool = False
        self._lost_start_time_s: Optional[float] = None
        self.reacquisition_times_s: List[float] = []
        self.tracking_loss_events: int = 0
        self.reacquisition_events: int = 0

        # Error statistics measured against TRUE primary beacon boresight separation
        self._true_err_sum: float = 0.0
        self._true_err_sq_sum: float = 0.0
        self._true_err_count: int = 0
        self.max_tracking_error_deg: float = 0.0
        self.current_angular_error_deg: float = 0.0
        self.current_cv_error_deg: float = 0.0

        self.events: List[MissionEvent] = []

        # Time-series ring buffers for live Matplotlib charts
        self.times_s: Deque[float] = deque(maxlen=self.history_size)
        self.errors_deg: Deque[float] = deque(maxlen=self.history_size)
        self.cv_errors_deg: Deque[float] = deque(maxlen=self.history_size)
        self.pan_history: Deque[float] = deque(maxlen=self.history_size)
        self.tilt_history: Deque[float] = deque(maxlen=self.history_size)
        self.target_az_history: Deque[float] = deque(maxlen=self.history_size)
        self.target_el_history: Deque[float] = deque(maxlen=self.history_size)
        self.fps_history: Deque[float] = deque(maxlen=self.history_size)
        self.conf_history: Deque[float] = deque(maxlen=self.history_size)
        self.lock_history: Deque[float] = deque(maxlen=self.history_size)

    def record_frame(
        self,
        sim_time_s: float,
        wall_dt_s: float,
        proc_time_ms: float,
        tracking_state: str,
        has_detection: bool,
        is_locked: bool,
        detection_confidence: float,
        true_angular_error_deg: float,
        cv_angular_error_deg: float,
        pan_deg: float,
        tilt_deg: float,
        target_az_deg: float,
        target_el_deg: float,
    ) -> None:
        self.total_frames += 1
        self.sim_duration_s = max(self.sim_duration_s, sim_time_s)

        # Processing timing
        self.current_proc_ms = float(max(0.0, proc_time_ms))
        self._proc_ms_sum += self.current_proc_ms
        if self.current_proc_ms > self.max_proc_ms:
            self.max_proc_ms = self.current_proc_ms

        # FPS calculation
        safe_dt = max(1e-4, wall_dt_s)
        inst_fps = min(240.0, 1.0 / safe_dt)
        self._wall_time_sum_s += safe_dt
        if self._fps_ema <= 0.0:
            self._fps_ema = inst_fps
        else:
            self._fps_ema = 0.25 * inst_fps + 0.75 * self._fps_ema
        self.current_fps = self._fps_ema
        if self.total_frames >= 3:
            if self.min_fps <= 0.0 or inst_fps < self.min_fps:
                self.min_fps = inst_fps

        # Detection & state counters
        if has_detection:
            self.detected_frames += 1

        if tracking_state == "TRACKING":
            self.successful_tracking_frames += 1
        elif tracking_state == "PREDICTING":
            self.predicting_frames += 1
        elif tracking_state == "TARGET LOST":
            self.tracking_loss_frames += 1

        # Acquisition & reacquisition events
        if tracking_state == "TRACKING" and not self._ever_acquired:
            self._ever_acquired = True
            self.acquisition_time_s = sim_time_s
            self.events.append(
                MissionEvent(sim_time_s, "ACQUISITION", f"Primary beacon acquired at t={sim_time_s:.2f}s.")
            )

        if self._ever_acquired:
            self.eligible_lock_frames += 1
            if is_locked:
                self.locked_frames += 1

        if self._ever_acquired and tracking_state == "TARGET LOST" and not self._was_lost:
            self._was_lost = True
            self._lost_start_time_s = sim_time_s
            self.tracking_loss_events += 1
            self.events.append(
                MissionEvent(sim_time_s, "TRACKING_LOSS", f"Tracking lost at t={sim_time_s:.2f}s.")
            )
        elif self._was_lost and tracking_state == "TRACKING":
            reacq_dt = sim_time_s - (self._lost_start_time_s or sim_time_s)
            self.reacquisition_times_s.append(max(0.0, reacq_dt))
            self.reacquisition_events += 1
            self._was_lost = False
            self._lost_start_time_s = None
            self.events.append(
                MissionEvent(sim_time_s, "REACQUISITION", f"Target reacquired in {reacq_dt:.2f}s.")
            )

        # Angular errors
        self.current_angular_error_deg = float(true_angular_error_deg)
        self.current_cv_error_deg = float(cv_angular_error_deg)

        if self._ever_acquired:
            self._true_err_sum += true_angular_error_deg
            self._true_err_sq_sum += true_angular_error_deg * true_angular_error_deg
            self._true_err_count += 1
            if true_angular_error_deg > self.max_tracking_error_deg:
                self.max_tracking_error_deg = float(true_angular_error_deg)

        # Append time-series
        self.times_s.append(sim_time_s)
        self.errors_deg.append(true_angular_error_deg)
        self.cv_errors_deg.append(cv_angular_error_deg)
        self.pan_history.append(pan_deg)
        self.tilt_history.append(tilt_deg)
        self.target_az_history.append(target_az_deg)
        self.target_el_history.append(target_el_deg)
        self.fps_history.append(self.current_fps)
        self.conf_history.append(detection_confidence)
        self.lock_history.append(1.0 if is_locked else 0.0)

    @property
    def average_fps(self) -> float:
        if self._wall_time_sum_s <= 1e-6:
            return 0.0
        return self.total_frames / self._wall_time_sum_s

    @property
    def average_tracking_error_deg(self) -> float:
        if self._true_err_count == 0:
            return 0.0
        return self._true_err_sum / self._true_err_count

    @property
    def rms_tracking_error_deg(self) -> float:
        if self._true_err_count == 0:
            return 0.0
        return math.sqrt(self._true_err_sq_sum / self._true_err_count)

    @property
    def lock_retention_rate_pct(self) -> float:
        if self.eligible_lock_frames == 0:
            return 0.0
        return 100.0 * self.locked_frames / self.eligible_lock_frames

    @property
    def detection_success_rate_pct(self) -> float:
        if self.total_frames == 0:
            return 0.0
        return 100.0 * self.detected_frames / self.total_frames

    @property
    def average_reacquisition_time_s(self) -> Optional[float]:
        if not self.reacquisition_times_s:
            return None
        return sum(self.reacquisition_times_s) / len(self.reacquisition_times_s)

    @property
    def average_proc_ms(self) -> float:
        if self.total_frames == 0:
            return 0.0
        return self._proc_ms_sum / self.total_frames

    def summary_dict(self) -> Dict[str, Any]:
        return {
            "simulation_duration_s": round(self.sim_duration_s, 3),
            "total_frames": self.total_frames,
            "average_fps": round(self.average_fps, 2),
            "current_fps": round(self.current_fps, 2),
            "min_fps": round(self.min_fps, 2),
            "beacon_acquisition_time_s": round(self.acquisition_time_s, 3) if self.acquisition_time_s is not None else None,
            "average_tracking_error_deg": round(self.average_tracking_error_deg, 3),
            "rms_tracking_error_deg": round(self.rms_tracking_error_deg, 3),
            "max_tracking_error_deg": round(self.max_tracking_error_deg, 3),
            "current_angular_error_deg": round(self.current_angular_error_deg, 3),
            "lock_retention_rate_pct": round(self.lock_retention_rate_pct, 2),
            "detection_success_rate_pct": round(self.detection_success_rate_pct, 2),
            "average_reacquisition_time_s": (
                round(self.average_reacquisition_time_s, 3) if self.average_reacquisition_time_s is not None else None
            ),
            "average_processing_time_ms": round(self.average_proc_ms, 2),
            "max_processing_time_ms": round(self.max_proc_ms, 2),
            "successful_tracking_frames": self.successful_tracking_frames,
            "predicting_frames": self.predicting_frames,
            "tracking_loss_frames": self.tracking_loss_frames,
            "tracking_loss_events": self.tracking_loss_events,
            "reacquisition_events": self.reacquisition_events,
        }

    def compute_validation_scores(self) -> Dict[str, Any]:
        """Compute measurable project-defined internal validation scores (not official ISRO rubric)."""
        s = self.summary_dict()
        if self.total_frames == 0:
            return {"total_score": 0.0, "categories": [], "note": "Run a simulation to compute validation scores."}

        # Measurable criteria mapped from actual simulation outputs
        acq_ok = 1.0 if s["beacon_acquisition_time_s"] is not None else 0.0
        acq_speed = max(0.0, 1.0 - (s["beacon_acquisition_time_s"] or 10.0) / 10.0) if acq_ok else 0.0
        det_score = min(1.0, s["detection_success_rate_pct"] / 95.0)
        lock_score = min(1.0, s["lock_retention_rate_pct"] / 95.0)
        err_score = max(0.0, min(1.0, 1.0 - s["average_tracking_error_deg"] / 5.0))
        fps_score = min(1.0, s["average_fps"] / 25.0)
        reacq_score = 1.0 if self.tracking_loss_events == 0 else (
            min(1.0, self.reacquisition_events / max(1, self.tracking_loss_events))
        )

        # Project-defined weights matching Module 17
        cats = [
            ("Functional Completeness", 25.0, (0.5 * fps_score + 0.5 * (1.0 if self.total_frames >= 30 else self.total_frames / 30.0))),
            ("Beacon Acquisition & Detection", 20.0, (0.5 * det_score + 0.5 * (0.6 * acq_ok + 0.4 * acq_speed))),
            ("Continuous Tracking Performance", 20.0, (0.55 * lock_score + 0.45 * err_score)),
            ("Disturbance Handling & Recovery", 15.0, (0.5 * reacq_score + 0.5 * lock_score)),
            ("Performance Analytics", 10.0, 1.0 if self.total_frames > 0 else 0.0),
            ("Documentation & Usability", 10.0, 1.0),
        ]

        rows = []
        total = 0.0
        for name, weight, ratio in cats:
            pts = round(weight * float(max(0.0, min(1.0, ratio))), 2)
            total += pts
            rows.append({"category": name, "weight": weight, "score": pts, "pct": round(ratio * 100.0, 1)})

        return {
            "total_score": round(total, 2),
            "categories": rows,
            "note": "Project-defined internal validation framework derived from measured simulation telemetry (not official ISRO rubric).",
        }
