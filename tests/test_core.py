"""Unit tests for 3D coordinates, projection, virtual camera, and target generator."""

from __future__ import annotations

import math
import subprocess
import sys
from pathlib import Path

import numpy as np

from config.config_manager import load_default_config, validate_config
from core.coordinate_system import (
    angular_separation_deg,
    camera_basis_matrix,
    camera_to_world,
    pixel_to_angular_offset,
    project_world_point,
    spherical_to_world,
    world_to_camera,
    world_to_spherical,
)
from core.target_generator import TargetGenerator
from core.virtual_camera import VirtualCamera


def test_simulation_engine_import_avoids_desktop_and_optional_analytics():
    script = (
        "import sys; from core.simulation_engine import SimulationEngine; "
        "assert not any(name.startswith('PySide6') for name in sys.modules); "
        "assert 'analytics.report_generator' not in sys.modules; "
        "assert 'analytics.scenario_evaluator' not in sys.modules"
    )
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_spherical_world_roundtrip():
    for az, el, dist in [(0, 0, 100), (25, -12, 80), (-45, 30, 150)]:
        xyz = spherical_to_world(az, el, dist)
        az2, el2, dist2 = world_to_spherical(xyz)
        assert math.isclose(az, az2, abs_tol=1e-6)
        assert math.isclose(el, el2, abs_tol=1e-6)
        assert math.isclose(dist, dist2, abs_tol=1e-6)


def test_camera_basis_orthonormal():
    R = camera_basis_matrix(32.0, -18.0)
    eye = R @ R.T
    assert np.allclose(eye, np.eye(3), atol=1e-9)
    assert math.isclose(np.linalg.det(R), 1.0, abs_tol=1e-9)


def test_world_camera_roundtrip():
    pt = np.array([14.2, -7.8, 92.5])
    cam = world_to_camera(pt, 21.0, -9.0)
    back = camera_to_world(cam, 21.0, -9.0)
    assert np.allclose(pt, back, atol=1e-8)


def test_boresight_projects_to_center():
    pt = spherical_to_world(15.0, -8.0, 100.0)
    proj = project_world_point(pt, 15.0, -8.0, 1280, 720, 30.0, 20.0)
    assert proj.in_front and proj.in_fov
    assert math.isclose(proj.u_px, 639.5, abs_tol=0.1)
    assert math.isclose(proj.v_px, 359.5, abs_tol=0.1)
    assert math.isclose(proj.total_angular_error_deg, 0.0, abs_tol=1e-5)


def test_pixel_to_angular_offset_signs():
    # Right of center -> positive pan error; above center -> positive tilt error
    dp, dt = pixel_to_angular_offset(800.0, 200.0, 1280, 720, 30.0, 20.0)
    assert dp > 0.0
    assert dt > 0.0
    dp2, dt2 = pixel_to_angular_offset(400.0, 520.0, 1280, 720, 30.0, 20.0)
    assert dp2 < 0.0
    assert dt2 < 0.0


def test_target_outside_and_entering_fov():
    cfg = load_default_config()
    cam = VirtualCamera(cfg["camera"], cfg["simulation"])
    cam.set_angles(0.0, 0.0)
    far_tgt = spherical_to_world(45.0, 0.0, 100.0)
    assert not cam.is_in_fov(far_tgt)
    cam.set_angles(42.0, 0.0)
    assert cam.is_in_fov(far_tgt)


def test_camera_limits_and_speed_clamp():
    cfg = load_default_config()
    cam = VirtualCamera(cfg["camera"], cfg["simulation"])
    cam.set_angles(250.0, -250.0)
    assert cam.pan_deg == cfg["camera"]["pan_max_deg"]
    assert cam.tilt_deg == cfg["camera"]["tilt_min_deg"]
    cam.set_angles(0.0, 0.0)
    cam.apply_velocity_command(500.0, -500.0, 0.1)
    assert math.isclose(cam.pan_deg, cfg["camera"]["max_pan_speed_deg_s"] * 0.1, abs_tol=1e-5)
    assert math.isclose(cam.tilt_deg, -cfg["camera"]["max_tilt_speed_deg_s"] * 0.1, abs_tol=1e-5)


def test_multi_target_generator_and_trajectories():
    for traj in ("LINEAR", "CIRCULAR", "SINUSOIDAL", "RANDOM_SMOOTH"):
        cfg = {
            "count": 4,
            "primary_target_id": "BCN-02",
            "default_color": "GREEN",
            "items": [{"id": f"BCN-{i+1:02d}", "trajectory": traj} for i in range(4)],
        }
        tg = TargetGenerator(cfg, seed=7)
        assert len(tg.targets) == 4
        assert tg.get_primary_target().id == "BCN-02"
        p0 = tg.targets[0].position_xyz.copy()
        tg.update(2.5, dt=0.05)
        p1 = tg.targets[0].position_xyz.copy()
        assert np.linalg.norm(p1 - p0) > 0.1


def test_default_config_validates():
    valid, errors = validate_config(load_default_config())
    assert valid, f"Default config invalid: {errors}"
    assert angular_separation_deg(0, 0, 10, 0) > 9.9
