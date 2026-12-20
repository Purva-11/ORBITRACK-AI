"""Atmospheric turbulence model: beam wander jitter, scintillation, blur, and optical warp."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Set, Tuple

import cv2
import numpy as np


class AtmosphericTurbulence:
    """Simulates optical atmospheric turbulence effects on rendered frames and beacons."""

    def __init__(self, cfg: Dict[str, Any], seed: int = 42):
        self.rng = np.random.default_rng(seed)
        self.enabled: bool = bool(cfg.get("enabled", False))
        self.intensity: float = float(np.clip(cfg.get("intensity", 0.0), 0.0, 1.0))
        self.jitter_px: float = float(cfg.get("jitter_px", 0.0))
        self.blur_strength: float = float(np.clip(cfg.get("blur_strength", 0.0), 0.0, 1.0))
        self.scintillation: float = float(np.clip(cfg.get("scintillation", 0.0), 0.0, 1.0))
        self.warp_strength: float = float(np.clip(cfg.get("warp_strength", 0.0), 0.0, 1.0))

        self._jitter_x = 0.0
        self._jitter_y = 0.0
        self._scint_state: Dict[str, float] = {}
        self._map_x_base: np.ndarray | None = None
        self._map_y_base: np.ndarray | None = None
        self._cached_shape: Tuple[int, int] = (0, 0)

    def configure(self, cfg: Dict[str, Any]) -> None:
        self.enabled = bool(cfg.get("enabled", self.enabled))
        self.intensity = float(np.clip(cfg.get("intensity", self.intensity), 0.0, 1.0))
        self.jitter_px = float(max(0.0, cfg.get("jitter_px", self.jitter_px)))
        self.blur_strength = float(np.clip(cfg.get("blur_strength", self.blur_strength), 0.0, 1.0))
        self.scintillation = float(np.clip(cfg.get("scintillation", self.scintillation), 0.0, 1.0))
        self.warp_strength = float(np.clip(cfg.get("warp_strength", self.warp_strength), 0.0, 1.0))

    def set_intensity(self, intensity: float) -> None:
        val = float(np.clip(intensity, 0.0, 1.0))
        self.intensity = val
        self.jitter_px = val * 7.0
        self.blur_strength = val * 0.9
        self.scintillation = val * 0.7
        self.warp_strength = val * 0.85

    def reset(self, seed: int | None = None) -> None:
        if seed is not None:
            self.rng = np.random.default_rng(seed)
        self._jitter_x = 0.0
        self._jitter_y = 0.0
        self._scint_state.clear()

    def step_beacon_effects(self, target_ids: List[str], sim_time_s: float) -> Tuple[Tuple[float, float], Dict[str, float]]:
        """Return (jitter_xy_px, {target_id: brightness_multiplier})."""
        if not self.enabled or self.intensity <= 1e-4:
            return (0.0, 0.0), {tid: 1.0 for tid in target_ids}

        # Temporally correlated Ornstein-Uhlenbeck wander
        sigma_j = max(self.jitter_px, self.intensity * 6.0)
        self._jitter_x = 0.65 * self._jitter_x + float(self.rng.normal(0.0, sigma_j * 0.75))
        self._jitter_y = 0.65 * self._jitter_y + float(self.rng.normal(0.0, sigma_j * 0.75))

        scint_map: Dict[str, float] = {}
        amp = max(self.scintillation, self.intensity * 0.55)
        for tid in target_ids:
            prev = self._scint_state.get(tid, 1.0)
            fluct = float(self.rng.normal(0.0, amp * 0.55)) + 0.15 * amp * math.sin(2.0 * math.pi * 2.3 * sim_time_s)
            val = float(np.clip(0.68 * prev + 0.32 * (1.0 + fluct), 0.25, 1.38))
            self._scint_state[tid] = val
            scint_map[tid] = val

        return (self._jitter_x, self._jitter_y), scint_map

    def apply_to_frame(self, frame: np.ndarray, sim_time_s: float) -> np.ndarray:
        """Apply atmospheric optical blur and mild low-frequency refraction warp to frame."""
        if not self.enabled or self.intensity <= 1e-4:
            return frame

        out = frame
        h, w = out.shape[:2]

        # Subtle sinusoidal refraction warp (downsampled grid remap for speed)
        warp_amp = self.warp_strength if self.warp_strength > 0 else self.intensity * 0.6
        if warp_amp > 0.08:
            amp_px = warp_amp * 2.8
            grid_w, grid_h = 32, 18
            gx, gy = np.meshgrid(
                np.linspace(0, w - 1, grid_w, dtype=np.float32),
                np.linspace(0, h - 1, grid_h, dtype=np.float32),
            )
            phase = sim_time_s * 5.2
            dx = (amp_px * np.sin(gy * 0.035 + phase) + amp_px * 0.4 * self.rng.uniform(-1.0, 1.0, gx.shape)).astype(np.float32)
            dy = (amp_px * np.cos(gx * 0.030 - phase * 1.1) + amp_px * 0.4 * self.rng.uniform(-1.0, 1.0, gy.shape)).astype(np.float32)
            map_x = cv2.resize(gx + dx, (w, h), interpolation=cv2.INTER_LINEAR)
            map_y = cv2.resize(gy + dy, (w, h), interpolation=cv2.INTER_LINEAR)
            out = cv2.remap(out, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

        # Atmospheric seeing blur
        blur_s = self.blur_strength if self.blur_strength > 0 else self.intensity * 0.6
        if blur_s > 0.08:
            k = int(1 + 2 * round(blur_s * 2.5))
            k = max(3, min(11, k if k % 2 == 1 else k + 1))
            sigma = 0.5 + blur_s * 1.6
            out = cv2.GaussianBlur(out, (k, k), sigma)

        return out
