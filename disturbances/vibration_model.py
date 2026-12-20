"""Platform vibration and sudden camera-motion disturbance models."""

from __future__ import annotations

import math
from typing import Any, Dict, Tuple

import numpy as np


class VibrationAndMotionModel:
    """Combines structural platform vibrations and sudden camera-motion disturbances."""

    def __init__(self, vib_cfg: Dict[str, Any], motion_cfg: Dict[str, Any], seed: int = 42):
        self.rng = np.random.default_rng(seed)

        # Platform vibration parameters
        self.vib_enabled: bool = bool(vib_cfg.get("enabled", False))
        self.vib_intensity: float = float(np.clip(vib_cfg.get("intensity", 0.0), 0.0, 1.0))
        self.amplitude_deg: float = float(max(0.0, vib_cfg.get("amplitude_deg", 0.0)))
        self.frequency_hz: float = float(max(0.2, vib_cfg.get("frequency_hz", 4.0)))
        self.random_jitter_deg: float = float(max(0.0, vib_cfg.get("random_jitter_deg", 0.0)))
        self.impulse_prob: float = float(np.clip(vib_cfg.get("impulse_prob", 0.0), 0.0, 1.0))
        self.impulse_deg: float = float(max(0.0, vib_cfg.get("impulse_deg", 0.0)))

        # Camera motion disturbance parameters
        self.motion_enabled: bool = bool(motion_cfg.get("enabled", False))
        self.motion_intensity: float = float(np.clip(motion_cfg.get("intensity", 0.0), 0.0, 1.0))
        self.drift_deg_s: float = float(max(0.0, motion_cfg.get("drift_deg_s", 0.0)))
        self.sudden_step_prob: float = float(np.clip(motion_cfg.get("sudden_step_prob", 0.0), 0.0, 1.0))
        self.sudden_step_deg: float = float(max(0.0, motion_cfg.get("sudden_step_deg", 0.0)))

        # Internal state
        self._impulse_pan = 0.0
        self._impulse_tilt = 0.0
        self._drift_pan = 0.0
        self._drift_tilt = 0.0
        self._drift_dir_pan = 1.0
        self._drift_dir_tilt = -0.6

    def configure_vibration(self, cfg: Dict[str, Any]) -> None:
        self.vib_enabled = bool(cfg.get("enabled", self.vib_enabled))
        self.vib_intensity = float(np.clip(cfg.get("intensity", self.vib_intensity), 0.0, 1.0))
        self.amplitude_deg = float(max(0.0, cfg.get("amplitude_deg", self.amplitude_deg)))
        self.frequency_hz = float(max(0.2, cfg.get("frequency_hz", self.frequency_hz)))
        self.random_jitter_deg = float(max(0.0, cfg.get("random_jitter_deg", self.random_jitter_deg)))
        self.impulse_prob = float(np.clip(cfg.get("impulse_prob", self.impulse_prob), 0.0, 1.0))
        self.impulse_deg = float(max(0.0, cfg.get("impulse_deg", self.impulse_deg)))

    def configure_motion(self, cfg: Dict[str, Any]) -> None:
        self.motion_enabled = bool(cfg.get("enabled", self.motion_enabled))
        self.motion_intensity = float(np.clip(cfg.get("intensity", self.motion_intensity), 0.0, 1.0))
        self.drift_deg_s = float(max(0.0, cfg.get("drift_deg_s", self.drift_deg_s)))
        self.sudden_step_prob = float(np.clip(cfg.get("sudden_step_prob", self.sudden_step_prob), 0.0, 1.0))
        self.sudden_step_deg = float(max(0.0, cfg.get("sudden_step_deg", self.sudden_step_deg)))

    def set_vibration_intensity(self, intensity: float) -> None:
        v = float(np.clip(intensity, 0.0, 1.0))
        self.vib_intensity = v
        self.amplitude_deg = v * 0.85
        self.random_jitter_deg = v * 0.35
        self.impulse_prob = v * 0.03
        self.impulse_deg = v * 2.2

    def set_motion_intensity(self, intensity: float) -> None:
        m = float(np.clip(intensity, 0.0, 1.0))
        self.motion_intensity = m
        self.drift_deg_s = m * 1.15
        self.sudden_step_prob = m * 0.018
        self.sudden_step_deg = m * 3.2

    def reset(self, seed: int | None = None) -> None:
        if seed is not None:
            self.rng = np.random.default_rng(seed)
        self._impulse_pan = 0.0
        self._impulse_tilt = 0.0
        self._drift_pan = 0.0
        self._drift_tilt = 0.0

    def step(self, sim_time_s: float, dt: float) -> Tuple[float, float]:
        """Compute instantaneous pointing disturbance (d_pan_deg, d_tilt_deg)."""
        d_pan = 0.0
        d_tilt = 0.0

        # Decay transient mechanical impulse
        decay = math.exp(-max(0.001, dt) * 4.5)
        self._impulse_pan *= decay
        self._impulse_tilt *= decay

        if self.vib_enabled and self.vib_intensity > 1e-4:
            amp = self.amplitude_deg if self.amplitude_deg > 0 else self.vib_intensity * 0.75
            jit = self.random_jitter_deg if self.random_jitter_deg > 0 else self.vib_intensity * 0.25
            w = 2.0 * math.pi * self.frequency_hz
            d_pan += amp * math.sin(w * sim_time_s) + float(self.rng.normal(0.0, jit))
            d_tilt += amp * 0.82 * math.cos(w * 1.17 * sim_time_s + 0.4) + float(self.rng.normal(0.0, jit))

            if self.rng.random() < self.impulse_prob:
                mag = self.impulse_deg if self.impulse_deg > 0 else self.vib_intensity * 1.8
                self._impulse_pan += float(self.rng.choice([-1.0, 1.0]) * self.rng.uniform(0.5, 1.0) * mag)
                self._impulse_tilt += float(self.rng.choice([-1.0, 1.0]) * self.rng.uniform(0.4, 0.9) * mag)

        if self.motion_enabled and self.motion_intensity > 1e-4:
            drift_rate = self.drift_deg_s if self.drift_deg_s > 0 else self.motion_intensity * 0.9
            # Slow platform wander bounded smoothly so gimbal can counter it
            self._drift_dir_pan += float(self.rng.normal(0.0, 0.12))
            self._drift_dir_tilt += float(self.rng.normal(0.0, 0.12))
            self._drift_dir_pan = float(np.clip(self._drift_dir_pan, -1.0, 1.0))
            self._drift_dir_tilt = float(np.clip(self._drift_dir_tilt, -1.0, 1.0))
            self._drift_pan = float(np.clip(self._drift_pan + self._drift_dir_pan * drift_rate * dt, -6.0, 6.0))
            self._drift_tilt = float(np.clip(self._drift_tilt + self._drift_dir_tilt * drift_rate * dt, -4.0, 4.0))

            if self.rng.random() < self.sudden_step_prob:
                step_mag = self.sudden_step_deg if self.sudden_step_deg > 0 else self.motion_intensity * 2.5
                self._impulse_pan += float(self.rng.choice([-1.0, 1.0]) * self.rng.uniform(0.55, 1.0) * step_mag)
                self._impulse_tilt += float(self.rng.choice([-1.0, 1.0]) * self.rng.uniform(0.45, 0.9) * step_mag)
        else:
            # Relax drift back to zero when disabled
            self._drift_pan *= 0.85
            self._drift_tilt *= 0.85

        return d_pan + self._impulse_pan + self._drift_pan, d_tilt + self._impulse_tilt + self._drift_tilt

    def inject_kick(self, d_pan_deg: float, d_tilt_deg: float) -> None:
        """Manually inject a sudden camera disturbance kick (useful for live demos & tests)."""
        self._impulse_pan += float(d_pan_deg)
        self._impulse_tilt += float(d_tilt_deg)
