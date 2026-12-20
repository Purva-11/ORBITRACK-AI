"""Sensor noise and temporary occlusion disturbance model."""

from __future__ import annotations

from typing import Any, Dict, List, Set

import numpy as np


class SensorNoiseModel:
    """Applies Gaussian noise, salt-and-pepper noise, brightness flicker, and temporary occlusion."""

    def __init__(self, cfg: Dict[str, Any], seed: int = 42):
        self.rng = np.random.default_rng(seed)
        self.enabled: bool = bool(cfg.get("enabled", False))
        self.intensity: float = float(np.clip(cfg.get("intensity", 0.0), 0.0, 1.0))
        self.gaussian_sigma: float = float(max(0.0, cfg.get("gaussian_sigma", 0.0)))
        self.salt_pepper_ratio: float = float(np.clip(cfg.get("salt_pepper_ratio", 0.0), 0.0, 0.08))
        self.brightness_fluctuation: float = float(np.clip(cfg.get("brightness_fluctuation", 0.0), 0.0, 0.6))
        self.occlusion_prob: float = float(np.clip(cfg.get("occlusion_prob", 0.0), 0.0, 0.5))
        self.occlusion_duration_s: float = float(max(0.05, cfg.get("occlusion_duration_s", 0.45)))

        self._occlusion_until: Dict[str, float] = {}
        self.manual_occlusion_active: bool = False

    def configure(self, cfg: Dict[str, Any]) -> None:
        self.enabled = bool(cfg.get("enabled", self.enabled))
        self.intensity = float(np.clip(cfg.get("intensity", self.intensity), 0.0, 1.0))
        self.gaussian_sigma = float(max(0.0, cfg.get("gaussian_sigma", self.gaussian_sigma)))
        self.salt_pepper_ratio = float(np.clip(cfg.get("salt_pepper_ratio", self.salt_pepper_ratio), 0.0, 0.08))
        self.brightness_fluctuation = float(np.clip(cfg.get("brightness_fluctuation", self.brightness_fluctuation), 0.0, 0.6))
        self.occlusion_prob = float(np.clip(cfg.get("occlusion_prob", self.occlusion_prob), 0.0, 0.5))
        self.occlusion_duration_s = float(max(0.05, cfg.get("occlusion_duration_s", self.occlusion_duration_s)))

    def set_intensity(self, intensity: float) -> None:
        val = float(np.clip(intensity, 0.0, 1.0))
        self.intensity = val
        self.gaussian_sigma = val * 24.0
        self.salt_pepper_ratio = val * 0.008
        self.brightness_fluctuation = val * 0.28
        self.occlusion_prob = val * 0.022

    def reset(self, seed: int | None = None) -> None:
        if seed is not None:
            self.rng = np.random.default_rng(seed)
        self._occlusion_until.clear()
        self.manual_occlusion_active = False

    def trigger_occlusion(self, target_id: str, sim_time_s: float, duration_s: float = 0.8) -> None:
        """Force a temporary beacon occlusion event for testing/demonstration."""
        self._occlusion_until[target_id] = max(self._occlusion_until.get(target_id, 0.0), sim_time_s + duration_s)

    def get_occluded_targets(self, target_ids: List[str], sim_time_s: float) -> Set[str]:
        occluded: Set[str] = set()
        if self.manual_occlusion_active:
            return set(target_ids)

        for tid in target_ids:
            if sim_time_s < self._occlusion_until.get(tid, -1.0):
                occluded.add(tid)
                continue
            if self.enabled and self.intensity > 1e-4 and self.occlusion_prob > 0.0:
                if self.rng.random() < self.occlusion_prob:
                    dur = float(self.rng.uniform(0.5, 1.3) * self.occlusion_duration_s)
                    self._occlusion_until[tid] = sim_time_s + dur
                    occluded.add(tid)
        return occluded

    def apply_to_frame(self, frame: np.ndarray) -> np.ndarray:
        """Apply brightness fluctuation, Gaussian noise, and salt-and-pepper noise to BGR frame."""
        if not self.enabled or self.intensity <= 1e-4:
            return frame

        out = frame.astype(np.float32)

        # Brightness fluctuation (global gain & offset shift)
        b_amp = self.brightness_fluctuation if self.brightness_fluctuation > 0 else self.intensity * 0.18
        if b_amp > 0.005:
            gain = float(1.0 + self.rng.normal(0.0, b_amp * 0.5))
            bias = float(self.rng.normal(0.0, b_amp * 28.0))
            out = out * gain + bias

        # Gaussian readout noise
        sigma = self.gaussian_sigma if self.gaussian_sigma > 0 else self.intensity * 16.0
        if sigma > 0.2:
            noise = self.rng.normal(0.0, sigma, size=out.shape).astype(np.float32)
            out = out + noise

        result = np.clip(out, 0.0, 255.0).astype(np.uint8)

        # Salt-and-pepper impulse noise
        sp = self.salt_pepper_ratio if self.salt_pepper_ratio > 0 else self.intensity * 0.003
        if sp > 1e-5:
            h, w = result.shape[:2]
            n_pixels = max(1, int(h * w * sp))
            # Salt (bright white specks)
            n_salt = n_pixels // 2
            ys = self.rng.integers(0, h, size=n_salt)
            xs = self.rng.integers(0, w, size=n_salt)
            result[ys, xs] = 255
            # Pepper (black dead pixels)
            n_pep = n_pixels - n_salt
            ys = self.rng.integers(0, h, size=n_pep)
            xs = self.rng.integers(0, w, size=n_pep)
            result[ys, xs] = 0

        return result
