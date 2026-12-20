"""Dual-axis pan-tilt PID controller for autonomous and manual virtual camera steering."""

from __future__ import annotations

from typing import Any, Dict, Tuple

from .pid_controller import PIDController


class PanTiltController:
    """Pairs two independent PID controllers for horizontal pan and vertical tilt axes."""

    def __init__(self, pid_cfg: Dict[str, Any], camera_cfg: Dict[str, Any]):
        self.pan_pid = PIDController(
            kp=float(pid_cfg.get("pan_kp", 2.4)),
            ki=float(pid_cfg.get("pan_ki", 0.35)),
            kd=float(pid_cfg.get("pan_kd", 0.28)),
            output_limit=float(camera_cfg.get("max_pan_speed_deg_s", 60.0)),
            integral_limit=float(pid_cfg.get("integral_limit", 20.0)),
            deadband=float(pid_cfg.get("deadband_deg", 0.06)),
            derivative_alpha=float(pid_cfg.get("derivative_alpha", 0.35)),
            output_smoothing=float(pid_cfg.get("output_smoothing", 0.65)),
        )
        self.tilt_pid = PIDController(
            kp=float(pid_cfg.get("tilt_kp", 2.4)),
            ki=float(pid_cfg.get("tilt_ki", 0.35)),
            kd=float(pid_cfg.get("tilt_kd", 0.28)),
            output_limit=float(camera_cfg.get("max_tilt_speed_deg_s", 45.0)),
            integral_limit=float(pid_cfg.get("integral_limit", 20.0)),
            deadband=float(pid_cfg.get("deadband_deg", 0.06)),
            derivative_alpha=float(pid_cfg.get("derivative_alpha", 0.35)),
            output_smoothing=float(pid_cfg.get("output_smoothing", 0.65)),
        )

    def configure(self, pid_cfg: Dict[str, Any], camera_cfg: Dict[str, Any] | None = None) -> None:
        self.pan_pid.configure(
            kp=pid_cfg.get("pan_kp"),
            ki=pid_cfg.get("pan_ki"),
            kd=pid_cfg.get("pan_kd"),
            output_limit=camera_cfg.get("max_pan_speed_deg_s") if camera_cfg else None,
            integral_limit=pid_cfg.get("integral_limit"),
            deadband=pid_cfg.get("deadband_deg"),
            derivative_alpha=pid_cfg.get("derivative_alpha"),
            output_smoothing=pid_cfg.get("output_smoothing"),
        )
        self.tilt_pid.configure(
            kp=pid_cfg.get("tilt_kp"),
            ki=pid_cfg.get("tilt_ki"),
            kd=pid_cfg.get("tilt_kd"),
            output_limit=camera_cfg.get("max_tilt_speed_deg_s") if camera_cfg else None,
            integral_limit=pid_cfg.get("integral_limit"),
            deadband=pid_cfg.get("deadband_deg"),
            derivative_alpha=pid_cfg.get("derivative_alpha"),
            output_smoothing=pid_cfg.get("output_smoothing"),
        )

    def reset(self) -> None:
        self.pan_pid.reset()
        self.tilt_pid.reset()

    def compute(self, pan_error_deg: float, tilt_error_deg: float, dt: float) -> Tuple[float, float]:
        """Compute (pan_rate_deg_s, tilt_rate_deg_s) commands."""
        pan_rate = self.pan_pid.compute(pan_error_deg, dt)
        tilt_rate = self.tilt_pid.compute(tilt_error_deg, dt)
        return pan_rate, tilt_rate

    def get_telemetry(self) -> Dict[str, float]:
        return {
            "pan_p": round(self.pan_pid.last_p, 3),
            "pan_i": round(self.pan_pid.last_i, 3),
            "pan_d": round(self.pan_pid.last_d, 3),
            "pan_cmd_deg_s": round(self.pan_pid.last_output, 3),
            "tilt_p": round(self.tilt_pid.last_p, 3),
            "tilt_i": round(self.tilt_pid.last_i, 3),
            "tilt_d": round(self.tilt_pid.last_d, 3),
            "tilt_cmd_deg_s": round(self.tilt_pid.last_output, 3),
        }
