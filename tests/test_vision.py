"""Unit tests for OpenCV beacon detection, localization, and Kalman tracker."""

from __future__ import annotations

import math

import numpy as np

from config.config_manager import load_default_config
from core.coordinate_system import spherical_to_world
from core.scene_renderer import SceneRenderer
from core.target_generator import BeaconTarget
from core.virtual_camera import VirtualCamera
from vision.beacon_detector import BeaconDetector
from vision.kalman_tracker import (
    STATE_LOST,
    STATE_PREDICTING,
    STATE_REACQUIRING,
    STATE_SEARCHING,
    STATE_TRACKING,
    KalmanTracker,
)
from vision.target_localizer import TargetLocalizer


def test_beacon_detection_and_centroid_accuracy():
    cfg = load_default_config()
    cam = VirtualCamera(cfg["camera"], cfg["simulation"])
    renderer = SceneRenderer(cfg["simulation"], seed=42)
    tgt = BeaconTarget(id="BCN-01", color="GREEN", intensity=1.0, radius_m=0.5, position_xyz=spherical_to_world(4.0, -2.5, 100.0))
    proj = cam.project(tgt.position_xyz)
    frame = renderer.render(cam, [tgt])

    det = BeaconDetector(cfg["vision"]).detect(frame)
    assert len(det.candidates) >= 1
    best = det.candidates[0]
    err_px = math.hypot(best.x_px - proj.u_px, best.y_px - proj.v_px)
    assert err_px < 4.5, f"Centroid error too high: {err_px:.2f}px"
    assert best.confidence > 0.5


def test_no_detection_on_empty_frame():
    cfg = load_default_config()
    blank = np.zeros((360, 640, 3), dtype=np.uint8)
    det = BeaconDetector(cfg["vision"]).detect(blank)
    assert len(det.candidates) == 0


def test_multi_target_color_selectivity():
    cfg = load_default_config()
    cfg["vision"]["color_profile"] = "GREEN"
    cam = VirtualCamera(cfg["camera"], cfg["simulation"])
    renderer = SceneRenderer(cfg["simulation"], seed=1)
    t_green = BeaconTarget(id="BCN-01", color="GREEN", intensity=1.0, radius_m=0.5, position_xyz=spherical_to_world(-5.0, 2.0, 100.0))
    t_red = BeaconTarget(id="BCN-02", color="RED", intensity=1.0, radius_m=0.5, position_xyz=spherical_to_world(6.0, -3.0, 100.0))
    frame = renderer.render(cam, [t_green, t_red])
    det = BeaconDetector(cfg["vision"]).detect(frame)
    assert len(det.candidates) == 1
    proj_g = cam.project(t_green.position_xyz)
    assert math.hypot(det.candidates[0].x_px - proj_g.u_px, det.candidates[0].y_px - proj_g.v_px) < 5.0


def test_localizer_rejects_far_outlier_with_gate():
    cfg = load_default_config()
    from vision.beacon_detector import DetectionCandidate

    loc = TargetLocalizer(association_gate_px=80.0)
    far = DetectionCandidate(x_px=900, y_px=500, radius_px=8, bbox=(892, 492, 16, 16), area_px=180, circularity=0.9, mean_intensity=240, peak_intensity=255, confidence=0.95)
    assert loc.select_measurement([far], predicted_xy=(300.0, 300.0), use_gate=True) is None


def test_kalman_tracking_prediction_loss_and_reacquisition():
    cfg = load_default_config()
    cfg["kalman"]["max_predict_frames"] = 5
    cfg["kalman"]["max_lost_frames"] = 10
    kf = KalmanTracker(cfg["kalman"])

    assert kf.state == STATE_SEARCHING
    for i in range(8):
        kf.predict(0.05)
        snap = kf.update((100.0 + i * 5.0, 200.0), detection_confidence=0.9, angular_error_deg=0.4, dt=0.05)
    assert snap.state == STATE_TRACKING
    assert snap.is_locked

    # Simulate temporary occlusion -> PREDICTING
    kf.predict(0.05)
    snap_pred = kf.update(None, dt=0.05)
    assert snap_pred.state == STATE_PREDICTING
    assert snap_pred.x_px > 125.0

    # Continue missing detections -> TARGET LOST
    for _ in range(7):
        kf.predict(0.05)
        snap_lost = kf.update(None, dt=0.05)
    assert snap_lost.state == STATE_LOST
    assert not snap_lost.is_locked

    # Reacquisition upon fresh detection
    kf.predict(0.05)
    snap_re = kf.update((140.0, 200.0), detection_confidence=0.9, angular_error_deg=0.5, dt=0.05)
    assert snap_re.state == STATE_REACQUIRING
    for _ in range(3):
        kf.predict(0.05)
        snap_re = kf.update((142.0, 200.0), detection_confidence=0.9, angular_error_deg=0.3, dt=0.05)
    assert snap_re.state == STATE_TRACKING
