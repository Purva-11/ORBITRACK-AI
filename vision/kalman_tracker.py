"""Constant-velocity 4-state Kalman Filter tracker and PAT tracking state machine."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

import numpy as np


# Tracking states required by specification
STATE_SEARCHING = "SEARCHING"
STATE_ACQUIRING = "ACQUIRING"
STATE_TRACKING = "TRACKING"
STATE_PREDICTING = "PREDICTING"
STATE_LOST = "TARGET LOST"
STATE_REACQUIRING = "REACQUIRING"


@dataclass
class TrackerSnapshot:
    """Published tracking filter estimate and state for one frame."""

    state: str
    initialized: bool
    x_px: float
    y_px: float
    vx_px_s: float
    vy_px_s: float
    confidence: float
    covariance_trace: float
    frames_since_detection: int
    consecutive_detections: int
    is_locked: bool
    has_measurement: bool
    innovation_px: float


class KalmanTracker:
    """2D image-plane constant-velocity Kalman Filter with state machine.

    State vector: x = [u, v, du/dt, dv/dt]^T
    Measurement:  z = [u_det, v_det]^T
    """

    def __init__(self, kalman_cfg: Dict[str, Any]):
        self.process_noise: float = float(max(0.01, kalman_cfg.get("process_noise", 18.0)))
        self.measurement_noise: float = float(max(0.01, kalman_cfg.get("measurement_noise", 3.5)))
        self.initial_covariance: float = float(max(1.0, kalman_cfg.get("initial_covariance", 250.0)))
        self.max_predict_frames: int = int(max(1, kalman_cfg.get("max_predict_frames", 22)))
        self.max_lost_frames: int = int(max(self.max_predict_frames + 1, kalman_cfg.get("max_lost_frames", 45)))
        self.lock_error_deg: float = float(max(0.05, kalman_cfg.get("lock_error_deg", 1.25)))
        self.lock_confirm_frames: int = int(max(1, kalman_cfg.get("lock_confirm_frames", 5)))

        self.H = np.array([[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]], dtype=np.float64)
        self.x = np.zeros((4, 1), dtype=np.float64)
        self.P = np.eye(4, dtype=np.float64) * self.initial_covariance
        self.initialized = False

        self.state = STATE_SEARCHING
        self.frames_since_detection = 0
        self.consecutive_detections = 0
        self.consecutive_lock_frames = 0
        self.ever_tracked = False
        self.confidence = 0.0
        self.last_innovation_px = 0.0
        self.is_locked = False

    def configure(self, kalman_cfg: Dict[str, Any]) -> None:
        if "process_noise" in kalman_cfg:
            self.process_noise = float(max(0.01, kalman_cfg["process_noise"]))
        if "measurement_noise" in kalman_cfg:
            self.measurement_noise = float(max(0.01, kalman_cfg["measurement_noise"]))
        if "initial_covariance" in kalman_cfg:
            self.initial_covariance = float(max(1.0, kalman_cfg["initial_covariance"]))
        if "max_predict_frames" in kalman_cfg:
            self.max_predict_frames = int(max(1, kalman_cfg["max_predict_frames"]))
        if "max_lost_frames" in kalman_cfg:
            self.max_lost_frames = int(max(self.max_predict_frames + 1, kalman_cfg["max_lost_frames"]))
        if "lock_error_deg" in kalman_cfg:
            self.lock_error_deg = float(max(0.05, kalman_cfg["lock_error_deg"]))
        if "lock_confirm_frames" in kalman_cfg:
            self.lock_confirm_frames = int(max(1, kalman_cfg["lock_confirm_frames"]))

    def reset(self) -> None:
        self.x = np.zeros((4, 1), dtype=np.float64)
        self.P = np.eye(4, dtype=np.float64) * self.initial_covariance
        self.initialized = False
        self.state = STATE_SEARCHING
        self.frames_since_detection = 0
        self.consecutive_detections = 0
        self.consecutive_lock_frames = 0
        self.ever_tracked = False
        self.confidence = 0.0
        self.last_innovation_px = 0.0
        self.is_locked = False

    def _transition_matrices(self, dt: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        dt = float(max(1e-4, dt))
        F = np.array(
            [
                [1.0, 0.0, dt, 0.0],
                [0.0, 1.0, 0.0, dt],
                [0.0, 0.0, 1.0, 0.0],
                [0.0, 0.0, 0.0, 1.0],
            ],
            dtype=np.float64,
        )
        # Discrete white-noise acceleration process covariance
        q = self.process_noise ** 2
        dt2 = dt * dt
        dt3 = dt2 * dt
        dt4 = dt3 * dt
        Q = q * np.array(
            [
                [0.25 * dt4, 0.0, 0.5 * dt3, 0.0],
                [0.0, 0.25 * dt4, 0.0, 0.5 * dt3],
                [0.5 * dt3, 0.0, dt2, 0.0],
                [0.0, 0.5 * dt3, 0.0, dt2],
            ],
            dtype=np.float64,
        )
        r = self.measurement_noise ** 2
        R = np.array([[r, 0.0], [0.0, r]], dtype=np.float64)
        return F, Q, R

    def predict(self, dt: float) -> Optional[Tuple[float, float]]:
        """Perform Kalman time-update (prediction) step."""
        if not self.initialized:
            return None
        F, Q, _ = self._transition_matrices(dt)
        self.x = F @ self.x
        self.P = F @ self.P @ F.T + Q
        return float(self.x[0, 0]), float(self.x[1, 0])

    def update(
        self,
        measurement_xy: Optional[Tuple[float, float]],
        detection_confidence: float = 0.0,
        angular_error_deg: Optional[float] = None,
        dt: float = 0.033,
    ) -> TrackerSnapshot:
        """Perform Kalman measurement update and advance tracking state machine."""
        has_meas = measurement_xy is not None

        if has_meas:
            mx, my = float(measurement_xy[0]), float(measurement_xy[1])
            _, _, R = self._transition_matrices(dt)

            if not self.initialized:
                self.x = np.array([[mx], [my], [0.0], [0.0]], dtype=np.float64)
                self.P = np.eye(4, dtype=np.float64) * self.initial_covariance
                self.initialized = True
                self.last_innovation_px = 0.0
            else:
                z = np.array([[mx], [my]], dtype=np.float64)
                y = z - (self.H @ self.x)
                # Inflate R slightly when detection confidence is weak
                conf_scale = 1.0 / max(0.25, detection_confidence)
                R_eff = R * conf_scale
                S = self.H @ self.P @ self.H.T + R_eff
                K = self.P @ self.H.T @ np.linalg.inv(S)
                self.x = self.x + K @ y
                I_KH = np.eye(4, dtype=np.float64) - K @ self.H
                # Joseph form guarantees symmetric positive semi-definite covariance
                self.P = I_KH @ self.P @ I_KH.T + K @ R_eff @ K.T
                self.last_innovation_px = float(math.hypot(float(y[0, 0]), float(y[1, 0])))

            self.frames_since_detection = 0
            self.consecutive_detections += 1
            self.confidence = float(np.clip(0.55 * self.confidence + 0.45 * detection_confidence, 0.0, 1.0))

            if self.consecutive_detections >= 3:
                self.state = STATE_TRACKING
                self.ever_tracked = True
            else:
                self.state = STATE_REACQUIRING if self.ever_tracked else STATE_ACQUIRING
        else:
            self.frames_since_detection += 1
            self.consecutive_detections = 0
            self.last_innovation_px = 0.0
            # Mild velocity damping during coasting prevents runaway prediction
            if self.initialized:
                self.x[2, 0] *= 0.96
                self.x[3, 0] *= 0.96
            self.confidence = float(max(0.0, self.confidence * 0.92))

            if not self.initialized:
                self.state = STATE_SEARCHING
            elif self.frames_since_detection <= self.max_predict_frames:
                self.state = STATE_PREDICTING
            elif self.frames_since_detection <= self.max_lost_frames:
                self.state = STATE_LOST
                self.is_locked = False
                self.consecutive_lock_frames = 0
            else:
                # Re-initialize track so reacquisition can grab a fresh detection anywhere in FOV
                self.initialized = False
                self.state = STATE_LOST if self.ever_tracked else STATE_SEARCHING
                self.is_locked = False
                self.consecutive_lock_frames = 0

        # Evaluate target-lock condition based on angular error and tracking state
        if (
            self.state in (STATE_TRACKING, STATE_PREDICTING)
            and angular_error_deg is not None
            and angular_error_deg <= self.lock_error_deg
            and (has_meas or self.frames_since_detection <= 6)
        ):
            self.consecutive_lock_frames += 1
        elif not has_meas and self.state == STATE_PREDICTING and self.frames_since_detection <= 5:
            # Brief occlusion grace period during active prediction
            pass
        else:
            self.consecutive_lock_frames = 0

        self.is_locked = self.consecutive_lock_frames >= self.lock_confirm_frames and self.state in (
            STATE_TRACKING,
            STATE_PREDICTING,
        )

        # Keep velocity estimate bounded for safety
        return TrackerSnapshot(
            state=self.state,
            initialized=self.initialized,
            x_px=float(self.x[0, 0]),
            y_px=float(self.x[1, 0]),
            vx_px_s=float(self.x[2, 0]),
            vy_px_s=float(self.x[3, 0]),
            confidence=self.confidence,
            covariance_trace=float(np.trace(self.P)),
            frames_since_detection=self.frames_since_detection,
            consecutive_detections=self.consecutive_detections,
            is_locked=self.is_locked,
            has_measurement=has_meas,
            innovation_px=self.last_innovation_px,
        )

    def shift_position(self, dx_px: float, dy_px: float) -> None:
        """Compensate Kalman pixel state for known camera gimbal rotation between frames."""
        if self.initialized:
            self.x[0, 0] -= dx_px
            self.x[1, 0] -= dy_px
