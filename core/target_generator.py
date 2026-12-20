"""3D optical beacon target generator with configurable trajectories."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

from .coordinate_system import spherical_to_world


COLOR_BGR_MAP: Dict[str, Tuple[int, int, int]] = {
    "GREEN": (60, 255, 80),
    "CYAN": (255, 240, 40),
    "RED": (50, 60, 255),
    "AMBER": (30, 195, 255),
    "WHITE": (255, 255, 255),
}


@dataclass
class BeaconTarget:
    """Represents a moving 3D optical beacon target."""

    id: str
    name: str = "Beacon"
    trajectory: str = "SINUSOIDAL"
    color: str = "GREEN"
    intensity: float = 0.95
    radius_m: float = 0.45
    distance_m: float = 100.0
    init_az_deg: float = 0.0
    init_el_deg: float = 0.0
    speed_deg_s: float = 5.0
    direction_deg: float = 0.0
    amplitude_az_deg: float = 16.0
    amplitude_el_deg: float = 8.0
    frequency_hz: float = 0.08
    phase_deg: float = 0.0
    is_decoy: bool = False
    is_primary: bool = False
    # Runtime state
    az_deg: float = 0.0
    el_deg: float = 0.0
    position_xyz: np.ndarray = field(default_factory=lambda: np.array([0.0, 0.0, 100.0], dtype=np.float64))
    velocity_xyz: np.ndarray = field(default_factory=lambda: np.zeros(3, dtype=np.float64))
    history_az_el: List[Tuple[float, float]] = field(default_factory=list)
    custom_fn: Optional[Callable[[float], Tuple[float, float]]] = None
    _smooth_phases: Tuple[float, float, float, float] = (0.0, 1.3, 2.7, 4.1)

    @property
    def bgr_color(self) -> Tuple[int, int, int]:
        return COLOR_BGR_MAP.get(self.color.upper(), COLOR_BGR_MAP["GREEN"])


class TargetGenerator:
    """Manages 1 to 5 moving 3D optical beacon targets."""

    def __init__(self, target_config: Dict[str, Any], seed: int = 42, pan_limits: Tuple[float, float] = (-90.0, 90.0), tilt_limits: Tuple[float, float] = (-45.0, 45.0)):
        self.rng = np.random.default_rng(seed)
        self.pan_min, self.pan_max = pan_limits
        self.tilt_min, self.tilt_max = tilt_limits
        self.targets: List[BeaconTarget] = []
        self.primary_id: str = str(target_config.get("primary_target_id", "BCN-01"))
        self._build_targets(target_config)
        self.update(0.0)

    def _build_targets(self, cfg: Dict[str, Any]) -> None:
        count = max(1, min(5, int(cfg.get("count", 1))))
        raw_items = cfg.get("items", [])
        default_colors = ["GREEN", "AMBER", "RED", "CYAN", "WHITE"]
        default_trajs = ["SINUSOIDAL", "CIRCULAR", "RANDOM_SMOOTH", "LINEAR", "SINUSOIDAL"]

        for idx in range(count):
            if idx < len(raw_items):
                item = raw_items[idx]
            else:
                # Synthesize additional well-separated beacons when count > len(items)
                col = default_colors[idx % len(default_colors)]
                if idx > 0 and col == str(cfg.get("default_color", "GREEN")).upper():
                    col = "AMBER" if idx % 2 == 1 else "RED"
                item = {
                    "id": f"BCN-{idx + 1:02d}",
                    "name": f"Secondary Beacon {idx}" if idx > 0 else "Primary FSOC Beacon",
                    "trajectory": default_trajs[idx % len(default_trajs)],
                    "color": col,
                    "intensity": float(cfg.get("default_intensity", 0.9)) * (0.85 if idx > 0 else 1.0),
                    "radius_m": float(cfg.get("default_radius_m", 0.45)),
                    "distance_m": 100.0 + idx * 12.0,
                    "init_az_deg": -12.0 + idx * 8.0,
                    "init_el_deg": -5.0 + (idx % 3) * 5.0,
                    "speed_deg_s": float(cfg.get("default_speed_deg_s", 5.0)),
                    "direction_deg": 15.0 * ((-1) ** idx),
                    "amplitude_az_deg": 15.0,
                    "amplitude_el_deg": 8.0,
                    "frequency_hz": 0.07 + idx * 0.015,
                    "phase_deg": idx * 72.0,
                    "is_decoy": idx > 0,
                }

            tid = str(item.get("id", f"BCN-{idx + 1:02d}"))
            phases = tuple(float(v) for v in self.rng.uniform(0.0, 2.0 * math.pi, size=4))
            target = BeaconTarget(
                id=tid,
                name=str(item.get("name", f"Beacon {idx + 1}")),
                trajectory=str(item.get("trajectory", "SINUSOIDAL")).upper(),
                color=str(item.get("color", default_colors[idx % len(default_colors)])).upper(),
                intensity=float(np.clip(item.get("intensity", 0.95), 0.1, 1.5)),
                radius_m=float(max(0.08, item.get("radius_m", 0.45))),
                distance_m=float(max(10.0, item.get("distance_m", 100.0))),
                init_az_deg=float(item.get("init_az_deg", 0.0)),
                init_el_deg=float(item.get("init_el_deg", 0.0)),
                speed_deg_s=float(max(0.0, item.get("speed_deg_s", 5.0))),
                direction_deg=float(item.get("direction_deg", 0.0)),
                amplitude_az_deg=float(max(0.5, item.get("amplitude_az_deg", 16.0))),
                amplitude_el_deg=float(max(0.5, item.get("amplitude_el_deg", 8.0))),
                frequency_hz=float(max(0.005, item.get("frequency_hz", 0.08))),
                phase_deg=float(item.get("phase_deg", 0.0)),
                is_decoy=bool(item.get("is_decoy", False)),
                _smooth_phases=phases,
            )
            self.targets.append(target)

        self.set_primary_target(self.primary_id)

    def set_primary_target(self, target_id: str) -> None:
        """Designate one target as the primary optical beacon."""
        found = any(t.id == target_id for t in self.targets)
        if not found and self.targets:
            target_id = self.targets[0].id
        self.primary_id = target_id
        for t in self.targets:
            t.is_primary = t.id == target_id

    def get_primary_target(self) -> Optional[BeaconTarget]:
        for t in self.targets:
            if t.is_primary:
                return t
        return self.targets[0] if self.targets else None

    def get_target(self, target_id: str) -> Optional[BeaconTarget]:
        for t in self.targets:
            if t.id == target_id:
                return t
        return None

    def _compute_az_el(self, target: BeaconTarget, t: float) -> Tuple[float, float]:
        traj = target.trajectory
        phase = math.radians(target.phase_deg)
        w = 2.0 * math.pi * target.frequency_hz
        # Scale angular velocity smoothly by speed_deg_s relative to baseline 5 deg/s
        speed_scale = max(0.0, target.speed_deg_s) / 5.0

        if traj == "CUSTOM" and target.custom_fn is not None:
            az, el = target.custom_fn(t)
        elif traj == "STATIC":
            az, el = target.init_az_deg, target.init_el_deg
        elif traj == "LINEAR":
            dir_rad = math.radians(target.direction_deg)
            # Bounce gently within safe margin inside gimbal limits
            az_bound = min(self.pan_max - 12.0, 55.0)
            el_bound = min(self.tilt_max - 8.0, 26.0)
            az_raw = target.init_az_deg + target.speed_deg_s * math.cos(dir_rad) * t
            el_raw = target.init_el_deg + target.speed_deg_s * math.sin(dir_rad) * t
            az = self._triangle_reflect(az_raw, -az_bound, az_bound)
            el = self._triangle_reflect(el_raw, -el_bound, el_bound)
        elif traj == "CIRCULAR":
            ang = w * max(0.15, speed_scale) * t + phase
            az = target.init_az_deg + target.amplitude_az_deg * math.cos(ang)
            el = target.init_el_deg + target.amplitude_el_deg * math.sin(ang)
        elif traj == "RANDOM_SMOOTH":
            p1, p2, p3, p4 = target._smooth_phases
            ws = w * max(0.2, speed_scale)
            az = target.init_az_deg + target.amplitude_az_deg * (
                0.62 * math.sin(ws * t + p1) + 0.38 * math.sin(1.73 * ws * t + p2)
            )
            el = target.init_el_deg + target.amplitude_el_deg * (
                0.58 * math.cos(0.89 * ws * t + p3) + 0.42 * math.sin(1.47 * ws * t + p4)
            )
        else:  # SINUSOIDAL (default)
            ws = w * max(0.15, speed_scale)
            az = target.init_az_deg + target.amplitude_az_deg * math.sin(ws * t + phase)
            el = target.init_el_deg + target.amplitude_el_deg * math.sin(1.5 * ws * t + phase * 0.7)

        # Clamp strictly within reachable pan-tilt envelope with margin
        az = float(np.clip(az, self.pan_min + 3.0, self.pan_max - 3.0))
        el = float(np.clip(el, self.tilt_min + 3.0, self.tilt_max - 3.0))
        return az, el

    @staticmethod
    def _triangle_reflect(value: float, low: float, high: float) -> float:
        span = high - low
        if span <= 1e-6:
            return low
        period = 2.0 * span
        m = (value - low) % period
        if m <= span:
            return low + m
        return high - (m - span)

    def update(self, sim_time_s: float, dt: float = 0.033) -> List[BeaconTarget]:
        """Advance all targets to simulation time `sim_time_s`."""
        for target in self.targets:
            prev_pos = target.position_xyz.copy()
            az, el = self._compute_az_el(target, sim_time_s)
            new_pos = spherical_to_world(az, el, target.distance_m)
            target.az_deg = az
            target.el_deg = el
            target.position_xyz = new_pos
            if dt > 1e-6 and sim_time_s > 0.0:
                target.velocity_xyz = (new_pos - prev_pos) / dt
            else:
                target.velocity_xyz = np.zeros(3, dtype=np.float64)
            target.history_az_el.append((az, el))
            if len(target.history_az_el) > 360:
                target.history_az_el.pop(0)
        return self.targets

    def reset(self, seed: Optional[int] = None) -> None:
        if seed is not None:
            self.rng = np.random.default_rng(seed)
            for t in self.targets:
                t._smooth_phases = tuple(float(v) for v in self.rng.uniform(0.0, 2.0 * math.pi, size=4))
        for t in self.targets:
            t.history_az_el.clear()
        self.update(0.0)
