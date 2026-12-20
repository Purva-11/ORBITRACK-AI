"""Unit tests for PID controller and disturbance models."""

from __future__ import annotations

import numpy as np

from config.config_manager import DISTURBANCE_PRESETS, load_default_config
from control.pid_controller import PIDController
from disturbances.disturbance_manager import DisturbanceManager
from vision.beacon_detector import BeaconDetector


def test_pid_direction_deadband_and_clamp():
    pid = PIDController(kp=3.0, ki=0.5, kd=0.2, output_limit=30.0, deadband=0.1, output_smoothing=1.0)
    assert pid.compute(0.05, 0.033) == 0.0
    out_pos = pid.compute(5.0, 0.033)
    assert out_pos > 0.0
    out_sat = pid.compute(50.0, 0.033)
    assert abs(out_sat) <= 30.0
    pid.reset()
    assert pid.last_output == 0.0


def test_disturbances_modify_rendered_frame():
    base = np.full((240, 320, 3), 20, dtype=np.uint8)
    dm = DisturbanceManager(DISTURBANCE_PRESETS["SEVERE"], seed=99)
    cam_off, jit, scint, _ = dm.step_pre_render(["BCN-01"], 1.2, 0.033)
    noisy = dm.apply_post_render(base, 1.2)
    assert not np.array_equal(base, noisy)
    assert np.std(noisy.astype(np.float32) - base.astype(np.float32)) > 5.0
    assert "BCN-01" in scint


def test_high_noise_does_not_crash_detector():
    cfg = load_default_config()
    frame = np.full((360, 640, 3), 18, dtype=np.uint8)
    dm = DisturbanceManager(DISTURBANCE_PRESETS["SEVERE"], seed=123)
    noisy = dm.apply_post_render(frame, 0.5)
    det = BeaconDetector(cfg["vision"]).detect(noisy)
    assert isinstance(det.candidates, list)
