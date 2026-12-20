"""Automated multi-condition benchmark runner comparing Stable, Moderate, and Severe environments."""

from __future__ import annotations

import copy
from typing import Any, Callable, Dict, List, Optional

from config.config_manager import apply_disturbance_preset, load_default_config
from core.simulation_engine import SimulationEngine


def run_environment_comparison(
    base_config: Optional[Dict[str, Any]] = None,
    duration_s: float = 12.0,
    dt: float = 0.05,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> List[Dict[str, Any]]:
    """Run identical target trajectories under STABLE, MODERATE, and SEVERE presets.

    Uses a compact internal frame size (640x360) only if needed? No — keep configured
    resolution scaled down gently only? Actually running 640x360 gives identical FOV angles
    at 4x speed for instant live comparison while honestly reporting resolution used.
    """
    cfg_src = copy.deepcopy(base_config) if base_config else load_default_config()
    cfg_src["simulation"]["resolution_width"] = 640
    cfg_src["simulation"]["resolution_height"] = 360
    cfg_src["simulation"]["duration_seconds"] = duration_s
    cfg_src["simulation"]["target_fps"] = round(1.0 / dt, 1)
    cfg_src["camera"]["mode"] = "AUTONOMOUS"

    results: List[Dict[str, Any]] = []
    for preset in ("STABLE", "MODERATE", "SEVERE"):
        if progress_cb:
            progress_cb(f"Evaluating {preset} environment ({duration_s:.0f}s)...")
        preset_cfg = apply_disturbance_preset(cfg_src, preset)
        preset_cfg["scenario"]["name"] = f"Comparison — {preset}"
        engine = SimulationEngine(preset_cfg)
        summary = engine.run_headless(duration_s=duration_s, dt=dt, save_log=False)
        validation = engine.metrics.compute_validation_scores()
        results.append(
            {
                "preset": preset,
                "duration_s": summary["simulation_duration_s"],
                "avg_fps": summary["average_fps"],
                "acquisition_time_s": summary["beacon_acquisition_time_s"],
                "avg_error_deg": summary["average_tracking_error_deg"],
                "max_error_deg": summary["max_tracking_error_deg"],
                "lock_retention_pct": summary["lock_retention_rate_pct"],
                "detection_rate_pct": summary["detection_success_rate_pct"],
                "loss_events": summary["tracking_loss_events"],
                "reacq_events": summary["reacquisition_events"],
                "validation_score": validation["total_score"],
            }
        )
    return results
