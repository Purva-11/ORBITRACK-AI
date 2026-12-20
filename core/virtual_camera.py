"""Virtual pan-tilt gimbal camera model with FOV containment and angular error utilities."""

from __future__ import annotations

from typing import Any, Dict, Tuple

import numpy as np

from .coordinate_system import (
    ProjectionResult,
    camera_forward_vector,
    pixel_to_angular_offset,
    project_world_point,
)


class VirtualCamera:
    """Physically constrained virtual pan-tilt camera platform."""

    def __init__(self, camera_cfg: Dict[str, Any], sim_cfg: Dict[str, Any]):
        self.width: int = int(sim_cfg.get("resolution_width", 1280))
        self.height: int = int(sim_cfg.get("resolution_height", 720))
        self.hfov_deg: float = float(camera_cfg.get("hfov_deg", 30.0))
        self.vfov_deg: float = float(camera_cfg.get("vfov_deg", 20.0))

        self.pan_min_deg: float = float(camera_cfg.get("pan_min_deg", -90.0))
        self.pan_max_deg: float = float(camera_cfg.get("pan_max_deg", 90.0))
        self.tilt_min_deg: float = float(camera_cfg.get("tilt_min_deg", -45.0))
        self.tilt_max_deg: float = float(camera_cfg.get("tilt_max_deg", 45.0))

        self.max_pan_speed_deg_s: float = float(camera_cfg.get("max_pan_speed_deg_s", 60.0))
        self.max_tilt_speed_deg_s: float = float(camera_cfg.get("max_tilt_speed_deg_s", 45.0))

        self.initial_pan_deg: float = float(camera_cfg.get("initial_pan_deg", 0.0))
        self.initial_tilt_deg: float = float(camera_cfg.get("initial_tilt_deg", 0.0))
        self.mode: str = str(camera_cfg.get("mode", "AUTONOMOUS")).upper()

        self.origin_xyz: np.ndarray = np.zeros(3, dtype=np.float64)

        # Commanded gimbal angles (only changed by PID controller or operator commands)
        self.pan_deg: float = float(np.clip(self.initial_pan_deg, self.pan_min_deg, self.pan_max_deg))
        self.tilt_deg: float = float(np.clip(self.initial_tilt_deg, self.tilt_min_deg, self.tilt_max_deg))

        # Instantaneous disturbance offsets (platform vibration / sudden camera motion)
        self.disturbance_pan_deg: float = 0.0
        self.disturbance_tilt_deg: float = 0.0

    @property
    def effective_pan_deg(self) -> float:
        """Actual optical axis pan including mechanical disturbances."""
        return float(np.clip(self.pan_deg + self.disturbance_pan_deg, -179.9, 179.9))

    @property
    def effective_tilt_deg(self) -> float:
        """Actual optical axis tilt including mechanical disturbances."""
        return float(np.clip(self.tilt_deg + self.disturbance_tilt_deg, -89.0, 89.0))

    @property
    def boresight_vector(self) -> np.ndarray:
        return camera_forward_vector(self.effective_pan_deg, self.effective_tilt_deg)

    def reset(self) -> None:
        self.pan_deg = float(np.clip(self.initial_pan_deg, self.pan_min_deg, self.pan_max_deg))
        self.tilt_deg = float(np.clip(self.initial_tilt_deg, self.tilt_min_deg, self.tilt_max_deg))
        self.disturbance_pan_deg = 0.0
        self.disturbance_tilt_deg = 0.0

    def set_angles(self, pan_deg: float, tilt_deg: float) -> Tuple[float, float]:
        """Directly set commanded angles, clamped to mechanical limits."""
        self.pan_deg = float(np.clip(pan_deg, self.pan_min_deg, self.pan_max_deg))
        self.tilt_deg = float(np.clip(tilt_deg, self.tilt_min_deg, self.tilt_max_deg))
        return self.pan_deg, self.tilt_deg

    def apply_velocity_command(self, pan_rate_deg_s: float, tilt_rate_deg_s: float, dt: float) -> Tuple[float, float]:
        """Integrate pan/tilt angular velocity command subject to speed and angle limits."""
        pan_rate = float(np.clip(pan_rate_deg_s, -self.max_pan_speed_deg_s, self.max_pan_speed_deg_s))
        tilt_rate = float(np.clip(tilt_rate_deg_s, -self.max_tilt_speed_deg_s, self.max_tilt_speed_deg_s))
        return self.set_angles(self.pan_deg + pan_rate * dt, self.tilt_deg + tilt_rate * dt)

    def apply_angle_delta(self, delta_pan_deg: float, delta_tilt_deg: float) -> Tuple[float, float]:
        """Step camera gimbal by an angular increment."""
        return self.set_angles(self.pan_deg + delta_pan_deg, self.tilt_deg + delta_tilt_deg)

    def set_disturbance_offset(self, d_pan_deg: float, d_tilt_deg: float) -> None:
        """Apply external vibration / jitter disturbance to actual optical pointing."""
        self.disturbance_pan_deg = float(d_pan_deg)
        self.disturbance_tilt_deg = float(d_tilt_deg)

    def project(self, point_xyz: np.ndarray, use_effective_pose: bool = True) -> ProjectionResult:
        """Project a 3D world point through the virtual camera optics."""
        pan = self.effective_pan_deg if use_effective_pose else self.pan_deg
        tilt = self.effective_tilt_deg if use_effective_pose else self.tilt_deg
        return project_world_point(
            point_xyz=point_xyz,
            pan_deg=pan,
            tilt_deg=tilt,
            width=self.width,
            height=self.height,
            hfov_deg=self.hfov_deg,
            vfov_deg=self.vfov_deg,
            origin_xyz=self.origin_xyz,
        )

    def is_in_fov(self, point_xyz: np.ndarray) -> bool:
        return self.project(point_xyz).in_fov

    def pixel_to_angular_error(self, u_px: float, v_px: float) -> Tuple[float, float]:
        """Compute angular error (pan_err, tilt_err) in degrees from image pixel coordinates."""
        return pixel_to_angular_offset(u_px, v_px, self.width, self.height, self.hfov_deg, self.vfov_deg)

    def get_fov_bounds(self) -> Tuple[float, float, float, float]:
        """Return approximate (az_min, az_max, el_min, el_max) of current FOV."""
        p = self.effective_pan_deg
        t = self.effective_tilt_deg
        return (p - self.hfov_deg * 0.5, p + self.hfov_deg * 0.5, t - self.vfov_deg * 0.5, t + self.vfov_deg * 0.5)

    def get_state_dict(self) -> Dict[str, Any]:
        return {
            "pan_deg": round(self.pan_deg, 3),
            "tilt_deg": round(self.tilt_deg, 3),
            "effective_pan_deg": round(self.effective_pan_deg, 3),
            "effective_tilt_deg": round(self.effective_tilt_deg, 3),
            "hfov_deg": self.hfov_deg,
            "vfov_deg": self.vfov_deg,
            "width": self.width,
            "height": self.height,
            "mode": self.mode,
        }
