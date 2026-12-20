"""Coordinates atmospheric, vibration, camera motion, and sensor noise disturbances."""

from __future__ import annotations

from typing import Any, Dict, List, Set, Tuple

import numpy as np

from .atmospheric_turbulence import AtmosphericTurbulence
from .sensor_noise import SensorNoiseModel
from .vibration_model import VibrationAndMotionModel


class DisturbanceManager:
    """Unified manager for all environmental and sensor disturbance models."""

    def __init__(self, dist_cfg: Dict[str, Any], seed: int = 42):
        self.preset_name: str = str(dist_cfg.get("preset", "STABLE")).upper()
        self.atmospheric = AtmosphericTurbulence(dist_cfg.get("atmospheric", {}), seed=seed + 11)
        self.vibration = VibrationAndMotionModel(
            dist_cfg.get("vibration", {}),
            dist_cfg.get("camera_motion", {}),
            seed=seed + 23,
        )
        self.sensor_noise = SensorNoiseModel(dist_cfg.get("sensor_noise", {}), seed=seed + 37)

    def apply_config(self, dist_cfg: Dict[str, Any]) -> None:
        self.preset_name = str(dist_cfg.get("preset", "CUSTOM")).upper()
        self.atmospheric.configure(dist_cfg.get("atmospheric", {}))
        self.vibration.configure_vibration(dist_cfg.get("vibration", {}))
        self.vibration.configure_motion(dist_cfg.get("camera_motion", {}))
        self.sensor_noise.configure(dist_cfg.get("sensor_noise", {}))

    def reset(self, seed: int = 42) -> None:
        self.atmospheric.reset(seed + 11)
        self.vibration.reset(seed + 23)
        self.sensor_noise.reset(seed + 37)

    def step_pre_render(
        self, target_ids: List[str], sim_time_s: float, dt: float
    ) -> Tuple[Tuple[float, float], Tuple[float, float], Dict[str, float], Set[str]]:
        """Compute disturbances active before/during rendering.

        Returns:
            cam_offset_deg: (d_pan_deg, d_tilt_deg)
            beacon_jitter_px: (jx, jy)
            scintillation_factors: {target_id: multiplier}
            occluded_ids: set of temporarily occluded target IDs
        """
        cam_offset = self.vibration.step(sim_time_s, dt)
        beacon_jitter, scint_map = self.atmospheric.step_beacon_effects(target_ids, sim_time_s)
        occluded = self.sensor_noise.get_occluded_targets(target_ids, sim_time_s)
        return cam_offset, beacon_jitter, scint_map, occluded

    def apply_post_render(self, frame: np.ndarray, sim_time_s: float) -> np.ndarray:
        """Apply atmospheric optical distortion/blur and camera sensor noise."""
        out = self.atmospheric.apply_to_frame(frame, sim_time_s)
        out = self.sensor_noise.apply_to_frame(out)
        return out

    def get_summary_dict(self) -> Dict[str, Any]:
        return {
            "preset": self.preset_name,
            "atmospheric": {
                "enabled": self.atmospheric.enabled,
                "intensity": round(self.atmospheric.intensity, 3),
                "jitter_px": round(self.atmospheric.jitter_px, 2),
                "blur_strength": round(self.atmospheric.blur_strength, 2),
                "scintillation": round(self.atmospheric.scintillation, 2),
            },
            "vibration": {
                "enabled": self.vibration.vib_enabled,
                "intensity": round(self.vibration.vib_intensity, 3),
                "amplitude_deg": round(self.vibration.amplitude_deg, 3),
                "frequency_hz": round(self.vibration.frequency_hz, 2),
            },
            "camera_motion": {
                "enabled": self.vibration.motion_enabled,
                "intensity": round(self.vibration.motion_intensity, 3),
                "drift_deg_s": round(self.vibration.drift_deg_s, 3),
            },
            "sensor_noise": {
                "enabled": self.sensor_noise.enabled,
                "intensity": round(self.sensor_noise.intensity, 3),
                "gaussian_sigma": round(self.sensor_noise.gaussian_sigma, 2),
                "salt_pepper_ratio": round(self.sensor_noise.salt_pepper_ratio, 5),
                "occlusion_prob": round(self.sensor_noise.occlusion_prob, 4),
            },
        }
