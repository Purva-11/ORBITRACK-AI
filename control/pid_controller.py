"""PID controller with anti-windup, derivative low-pass filtering, deadband, and output clamping."""

from __future__ import annotations

import numpy as np


class PIDController:
    """Discrete-time 1D PID controller for camera gimbal axis rate control."""

    def __init__(
        self,
        kp: float = 2.4,
        ki: float = 0.35,
        kd: float = 0.28,
        output_limit: float = 60.0,
        integral_limit: float = 20.0,
        deadband: float = 0.06,
        derivative_alpha: float = 0.35,
        output_smoothing: float = 0.65,
    ):
        self.kp = float(max(0.0, kp))
        self.ki = float(max(0.0, ki))
        self.kd = float(max(0.0, kd))
        self.output_limit = float(max(0.1, output_limit))
        self.integral_limit = float(max(0.1, integral_limit))
        self.deadband = float(max(0.0, deadband))
        self.derivative_alpha = float(np.clip(derivative_alpha, 0.05, 1.0))
        self.output_smoothing = float(np.clip(output_smoothing, 0.05, 1.0))

        self._integral = 0.0
        self._prev_error = 0.0
        self._filtered_deriv = 0.0
        self._prev_output = 0.0
        self._initialized = False

        # Telemetry terms for live display
        self.last_p = 0.0
        self.last_i = 0.0
        self.last_d = 0.0
        self.last_output = 0.0

    def configure(
        self,
        kp: float | None = None,
        ki: float | None = None,
        kd: float | None = None,
        output_limit: float | None = None,
        integral_limit: float | None = None,
        deadband: float | None = None,
        derivative_alpha: float | None = None,
        output_smoothing: float | None = None,
    ) -> None:
        if kp is not None:
            self.kp = float(max(0.0, kp))
        if ki is not None:
            self.ki = float(max(0.0, ki))
        if kd is not None:
            self.kd = float(max(0.0, kd))
        if output_limit is not None:
            self.output_limit = float(max(0.1, output_limit))
        if integral_limit is not None:
            self.integral_limit = float(max(0.1, integral_limit))
        if deadband is not None:
            self.deadband = float(max(0.0, deadband))
        if derivative_alpha is not None:
            self.derivative_alpha = float(np.clip(derivative_alpha, 0.05, 1.0))
        if output_smoothing is not None:
            self.output_smoothing = float(np.clip(output_smoothing, 0.05, 1.0))

    def reset(self) -> None:
        self._integral = 0.0
        self._prev_error = 0.0
        self._filtered_deriv = 0.0
        self._prev_output = 0.0
        self._initialized = False
        self.last_p = 0.0
        self.last_i = 0.0
        self.last_d = 0.0
        self.last_output = 0.0

    def compute(self, error: float, dt: float) -> float:
        """Compute clamped PID rate command for the given angular error."""
        dt = float(max(1e-4, dt))
        eff_error = 0.0 if abs(error) < self.deadband else float(error)

        p_term = self.kp * eff_error

        # Derivative term with low-pass filter to suppress high-frequency vision noise
        if not self._initialized:
            raw_d = 0.0
            self._initialized = True
        else:
            raw_d = (eff_error - self._prev_error) / dt
        self._filtered_deriv = self.derivative_alpha * raw_d + (1.0 - self.derivative_alpha) * self._filtered_deriv
        d_term = self.kd * self._filtered_deriv

        # Candidate integral update with conditional anti-windup clamping
        candidate_integral = float(
            np.clip(self._integral + eff_error * dt, -self.integral_limit, self.integral_limit)
        )
        raw_out = p_term + self.ki * candidate_integral + d_term
        saturated = abs(raw_out) >= self.output_limit
        # Only integrate if not saturated or if error pulls out of saturation
        if not saturated or (np.sign(eff_error) != np.sign(raw_out)):
            self._integral = candidate_integral

        i_term = self.ki * self._integral
        unclamped = p_term + i_term + d_term
        clamped = float(np.clip(unclamped, -self.output_limit, self.output_limit))

        # Smooth command transition to prevent abrupt gimbal chatter
        smoothed = self.output_smoothing * clamped + (1.0 - self.output_smoothing) * self._prev_output
        smoothed = float(np.clip(smoothed, -self.output_limit, self.output_limit))

        self._prev_error = eff_error
        self._prev_output = smoothed

        self.last_p = p_term
        self.last_i = i_term
        self.last_d = d_term
        self.last_output = smoothed
        return smoothed
