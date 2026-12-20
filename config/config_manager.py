"""Configuration management, validation, presets, and built-in scenarios for ORBITRACK AI."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple


CONFIG_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CONFIG_DIR.parent
DEFAULT_CONFIG_PATH = CONFIG_DIR / "default_config.json"


DISTURBANCE_PRESETS: Dict[str, Dict[str, Any]] = {
    "STABLE": {
        "preset": "STABLE",
        "atmospheric": {
            "enabled": False,
            "intensity": 0.0,
            "jitter_px": 0.0,
            "blur_strength": 0.0,
            "scintillation": 0.0,
            "warp_strength": 0.0,
        },
        "vibration": {
            "enabled": False,
            "intensity": 0.0,
            "amplitude_deg": 0.0,
            "frequency_hz": 4.0,
            "random_jitter_deg": 0.0,
            "impulse_prob": 0.0,
            "impulse_deg": 0.0,
        },
        "camera_motion": {
            "enabled": False,
            "intensity": 0.0,
            "drift_deg_s": 0.0,
            "sudden_step_prob": 0.0,
            "sudden_step_deg": 0.0,
        },
        "sensor_noise": {
            "enabled": False,
            "intensity": 0.0,
            "gaussian_sigma": 0.0,
            "salt_pepper_ratio": 0.0,
            "brightness_fluctuation": 0.0,
            "occlusion_prob": 0.0,
            "occlusion_duration_s": 0.4,
        },
    },
    "MODERATE": {
        "preset": "MODERATE",
        "atmospheric": {
            "enabled": True,
            "intensity": 0.40,
            "jitter_px": 2.4,
            "blur_strength": 0.35,
            "scintillation": 0.25,
            "warp_strength": 0.30,
        },
        "vibration": {
            "enabled": True,
            "intensity": 0.40,
            "amplitude_deg": 0.28,
            "frequency_hz": 5.5,
            "random_jitter_deg": 0.10,
            "impulse_prob": 0.01,
            "impulse_deg": 0.7,
        },
        "camera_motion": {
            "enabled": True,
            "intensity": 0.30,
            "drift_deg_s": 0.35,
            "sudden_step_prob": 0.005,
            "sudden_step_deg": 1.2,
        },
        "sensor_noise": {
            "enabled": True,
            "intensity": 0.35,
            "gaussian_sigma": 9.0,
            "salt_pepper_ratio": 0.0015,
            "brightness_fluctuation": 0.10,
            "occlusion_prob": 0.006,
            "occlusion_duration_s": 0.35,
        },
    },
    "SEVERE": {
        "preset": "SEVERE",
        "atmospheric": {
            "enabled": True,
            "intensity": 0.80,
            "jitter_px": 5.5,
            "blur_strength": 0.75,
            "scintillation": 0.55,
            "warp_strength": 0.70,
        },
        "vibration": {
            "enabled": True,
            "intensity": 0.80,
            "amplitude_deg": 0.65,
            "frequency_hz": 7.5,
            "random_jitter_deg": 0.28,
            "impulse_prob": 0.025,
            "impulse_deg": 1.8,
        },
        "camera_motion": {
            "enabled": True,
            "intensity": 0.70,
            "drift_deg_s": 0.85,
            "sudden_step_prob": 0.012,
            "sudden_step_deg": 2.6,
        },
        "sensor_noise": {
            "enabled": True,
            "intensity": 0.75,
            "gaussian_sigma": 18.0,
            "salt_pepper_ratio": 0.005,
            "brightness_fluctuation": 0.22,
            "occlusion_prob": 0.018,
            "occlusion_duration_s": 0.65,
        },
    },
}


def deep_update(base: Dict[str, Any], updates: Dict[str, Any]) -> Dict[str, Any]:
    """Recursively update a dict without mutating the original."""
    result = copy.deepcopy(base)
    for key, val in updates.items():
        if isinstance(val, dict) and isinstance(result.get(key), dict):
            result[key] = deep_update(result[key], val)
        else:
            result[key] = copy.deepcopy(val)
    return result


def load_default_config() -> Dict[str, Any]:
    """Load the baseline default configuration."""
    with open(DEFAULT_CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def apply_disturbance_preset(config: Dict[str, Any], preset_name: str) -> Dict[str, Any]:
    """Apply a named disturbance preset (STABLE, MODERATE, SEVERE) to a config copy."""
    key = preset_name.upper()
    if key not in DISTURBANCE_PRESETS:
        raise ValueError(f"Unknown disturbance preset: {preset_name}")
    cfg = copy.deepcopy(config)
    cfg["disturbances"] = copy.deepcopy(DISTURBANCE_PRESETS[key])
    return cfg


def get_builtin_scenarios() -> Dict[str, Dict[str, Any]]:
    """Return the four built-in executable simulation scenarios."""
    base = load_default_config()

    # 1. Basic Target Acquisition
    s1 = deep_update(
        base,
        {
            "scenario": {
                "name": "Basic Target Acquisition",
                "description": (
                    "Slowly drifting primary optical beacon initially offset from boresight. "
                    "Validates initial acquisition, centroid estimation, and settling time."
                ),
            },
            "simulation": {"duration_seconds": 30.0, "random_seed": 101},
            "camera": {"initial_pan_deg": 0.0, "initial_tilt_deg": 0.0, "mode": "AUTONOMOUS"},
            "targets": {
                "count": 1,
                "primary_target_id": "BCN-01",
                "items": [
                    {
                        "id": "BCN-01",
                        "name": "Acquisition Beacon",
                        "trajectory": "LINEAR",
                        "color": "GREEN",
                        "intensity": 1.0,
                        "radius_m": 0.50,
                        "distance_m": 100.0,
                        "init_az_deg": 9.5,
                        "init_el_deg": -5.5,
                        "speed_deg_s": 1.8,
                        "direction_deg": 20.0,
                        "amplitude_az_deg": 12.0,
                        "amplitude_el_deg": 6.0,
                        "frequency_hz": 0.05,
                        "phase_deg": 0.0,
                        "is_decoy": False,
                    }
                ],
            },
            "disturbances": copy.deepcopy(DISTURBANCE_PRESETS["STABLE"]),
        },
    )

    # 2. Continuous Moving Beacon Tracking
    s2 = deep_update(
        base,
        {
            "scenario": {
                "name": "Continuous Moving Beacon Tracking",
                "description": (
                    "Continuous closed-loop tracking of a fast circular/sinusoidal mobile FSOC terminal "
                    "beacon with active pan-tilt PID steering and Kalman state prediction."
                ),
            },
            "simulation": {"duration_seconds": 45.0, "random_seed": 202},
            "targets": {
                "count": 1,
                "primary_target_id": "BCN-01",
                "items": [
                    {
                        "id": "BCN-01",
                        "name": "Mobile FSOC Terminal",
                        "trajectory": "CIRCULAR",
                        "color": "GREEN",
                        "intensity": 0.96,
                        "radius_m": 0.45,
                        "distance_m": 100.0,
                        "init_az_deg": 0.0,
                        "init_el_deg": 0.0,
                        "speed_deg_s": 7.0,
                        "direction_deg": 0.0,
                        "amplitude_az_deg": 18.0,
                        "amplitude_el_deg": 10.0,
                        "frequency_hz": 0.11,
                        "phase_deg": 15.0,
                        "is_decoy": False,
                    }
                ],
            },
            "disturbances": copy.deepcopy(DISTURBANCE_PRESETS["MODERATE"]),
        },
    )

    # 3. Multi-Target Detection
    s3 = deep_update(
        base,
        {
            "scenario": {
                "name": "Multi-Target Detection",
                "description": (
                    "Three optical beacons in the scene (one designated primary GREEN target and two "
                    "secondary decoy/distractor beacons). Validates selective locking and clutter rejection."
                ),
            },
            "simulation": {"duration_seconds": 45.0, "random_seed": 303},
            "targets": {
                "count": 3,
                "primary_target_id": "BCN-01",
                "items": [
                    {
                        "id": "BCN-01",
                        "name": "Primary FSOC Beacon",
                        "trajectory": "SINUSOIDAL",
                        "color": "GREEN",
                        "intensity": 0.98,
                        "radius_m": 0.46,
                        "distance_m": 100.0,
                        "init_az_deg": -6.0,
                        "init_el_deg": 2.0,
                        "speed_deg_s": 5.0,
                        "direction_deg": 12.0,
                        "amplitude_az_deg": 16.0,
                        "amplitude_el_deg": 8.0,
                        "frequency_hz": 0.09,
                        "phase_deg": 0.0,
                        "is_decoy": False,
                    },
                    {
                        "id": "BCN-02",
                        "name": "Decoy Beacon A",
                        "trajectory": "CIRCULAR",
                        "color": "AMBER",
                        "intensity": 0.85,
                        "radius_m": 0.42,
                        "distance_m": 110.0,
                        "init_az_deg": 6.0,
                        "init_el_deg": -3.0,
                        "speed_deg_s": 6.5,
                        "direction_deg": -20.0,
                        "amplitude_az_deg": 14.0,
                        "amplitude_el_deg": 7.0,
                        "frequency_hz": 0.12,
                        "phase_deg": 120.0,
                        "is_decoy": True,
                    },
                    {
                        "id": "BCN-03",
                        "name": "Background Glint B",
                        "trajectory": "RANDOM_SMOOTH",
                        "color": "RED",
                        "intensity": 0.80,
                        "radius_m": 0.36,
                        "distance_m": 120.0,
                        "init_az_deg": -2.0,
                        "init_el_deg": -5.0,
                        "speed_deg_s": 4.2,
                        "direction_deg": 35.0,
                        "amplitude_az_deg": 13.0,
                        "amplitude_el_deg": 7.5,
                        "frequency_hz": 0.07,
                        "phase_deg": 210.0,
                        "is_decoy": True,
                    },
                ],
            },
            "disturbances": copy.deepcopy(DISTURBANCE_PRESETS["STABLE"]),
        },
    )

    # 4. Tracking Under Severe Disturbances
    s4 = deep_update(
        base,
        {
            "scenario": {
                "name": "Tracking Under Severe Disturbances",
                "description": (
                    "Stress-test scenario with strong atmospheric turbulence, platform vibrations, "
                    "camera motion disturbances, sensor noise, and intermittent beacon occlusion."
                ),
            },
            "simulation": {"duration_seconds": 45.0, "random_seed": 404},
            "targets": {
                "count": 2,
                "primary_target_id": "BCN-01",
                "items": [
                    {
                        "id": "BCN-01",
                        "name": "Primary FSOC Beacon",
                        "trajectory": "RANDOM_SMOOTH",
                        "color": "GREEN",
                        "intensity": 0.92,
                        "radius_m": 0.48,
                        "distance_m": 100.0,
                        "init_az_deg": -4.0,
                        "init_el_deg": 3.0,
                        "speed_deg_s": 6.0,
                        "direction_deg": 15.0,
                        "amplitude_az_deg": 16.0,
                        "amplitude_el_deg": 9.0,
                        "frequency_hz": 0.10,
                        "phase_deg": 0.0,
                        "is_decoy": False,
                    },
                    {
                        "id": "BCN-02",
                        "name": "Interferer Beacon",
                        "trajectory": "LINEAR",
                        "color": "AMBER",
                        "intensity": 0.78,
                        "radius_m": 0.38,
                        "distance_m": 115.0,
                        "init_az_deg": -12.0,
                        "init_el_deg": -4.0,
                        "speed_deg_s": 3.2,
                        "direction_deg": 12.0,
                        "amplitude_az_deg": 15.0,
                        "amplitude_el_deg": 6.0,
                        "frequency_hz": 0.06,
                        "phase_deg": 60.0,
                        "is_decoy": True,
                    },
                ],
            },
            "disturbances": copy.deepcopy(DISTURBANCE_PRESETS["SEVERE"]),
        },
    )

    return {
        "Basic Target Acquisition": s1,
        "Continuous Moving Beacon Tracking": s2,
        "Multi-Target Detection": s3,
        "Tracking Under Severe Disturbances": s4,
    }


def validate_config(config: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Validate simulation configuration parameters and return (is_valid, errors)."""
    errors: List[str] = []

    sim = config.get("simulation", {})
    w = sim.get("resolution_width", 0)
    h = sim.get("resolution_height", 0)
    if not (320 <= int(w) <= 3840 and 240 <= int(h) <= 2160):
        errors.append(f"Invalid resolution: {w}x{h} (expected 320x240 to 3840x2160).")
    fps = float(sim.get("target_fps", 0))
    if not (1.0 <= fps <= 120.0):
        errors.append(f"Invalid target_fps: {fps} (expected 1 to 120).")
    dur = float(sim.get("duration_seconds", 0))
    if not (1.0 <= dur <= 3600.0):
        errors.append(f"Invalid duration_seconds: {dur} (expected 1 to 3600).")

    cam = config.get("camera", {})
    hfov = float(cam.get("hfov_deg", 0))
    vfov = float(cam.get("vfov_deg", 0))
    if not (2.0 <= hfov <= 120.0 and 2.0 <= vfov <= 100.0):
        errors.append(f"Invalid FOV: {hfov}x{vfov} deg (expected H: 2-120, V: 2-100).")
    if float(cam.get("pan_min_deg", 0)) >= float(cam.get("pan_max_deg", 0)):
        errors.append("pan_min_deg must be strictly less than pan_max_deg.")
    if float(cam.get("tilt_min_deg", 0)) >= float(cam.get("tilt_max_deg", 0)):
        errors.append("tilt_min_deg must be strictly less than tilt_max_deg.")

    targets = config.get("targets", {})
    count = int(targets.get("count", 0))
    if not (1 <= count <= 5):
        errors.append(f"Invalid target count: {count} (expected 1 to 5).")

    pid = config.get("pid", {})
    for axis in ("pan", "tilt"):
        if float(pid.get(f"{axis}_kp", -1)) < 0:
            errors.append(f"{axis}_kp must be non-negative.")
        if float(pid.get(f"{axis}_ki", -1)) < 0:
            errors.append(f"{axis}_ki must be non-negative.")
        if float(pid.get(f"{axis}_kd", -1)) < 0:
            errors.append(f"{axis}_kd must be non-negative.")

    kf = config.get("kalman", {})
    if float(kf.get("process_noise", 0)) <= 0 or float(kf.get("measurement_noise", 0)) <= 0:
        errors.append("Kalman process_noise and measurement_noise must be > 0.")
    if float(kf.get("lock_error_deg", 0)) <= 0:
        errors.append("Kalman lock_error_deg must be > 0.")

    vis = config.get("vision", {})
    if float(vis.get("min_contour_area", 0)) < 0:
        errors.append("vision.min_contour_area must be >= 0.")
    if not (0.0 <= float(vis.get("min_confidence", 0)) <= 1.0):
        errors.append("vision.min_confidence must be in [0, 1].")

    return (len(errors) == 0, errors)


def save_config(config: Dict[str, Any], path: Path | str) -> Path:
    """Validate and save configuration JSON to disk."""
    valid, errors = validate_config(config)
    if not valid:
        raise ValueError("Configuration validation failed: " + "; ".join(errors))
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)
    return out


def load_config(path: Path | str) -> Dict[str, Any]:
    """Load configuration JSON merged onto defaults and validated."""
    base = load_default_config()
    with open(path, "r", encoding="utf-8") as f:
        loaded = json.load(f)
    merged = deep_update(base, loaded)
    valid, errors = validate_config(merged)
    if not valid:
        raise ValueError("Loaded configuration is invalid: " + "; ".join(errors))
    return merged
