"""End-to-end closed-loop tracking, analytics, logging, and PDF report generation tests."""

from __future__ import annotations

from pathlib import Path

from analytics.data_logger import DataLogger
from analytics.performance_metrics import PerformanceMetrics
from analytics.report_generator import generate_pdf_report
from config.config_manager import DISTURBANCE_PRESETS, get_builtin_scenarios
from core.simulation_engine import SimulationEngine


def test_metrics_zero_frames_safe():
    pm = PerformanceMetrics()
    s = pm.summary_dict()
    assert s["average_fps"] == 0.0
    assert s["lock_retention_rate_pct"] == 0.0
    assert s["detection_success_rate_pct"] == 0.0
    val = pm.compute_validation_scores()
    assert val["total_score"] == 0.0


def test_end_to_end_acquisition_and_tracking():
    scenarios = get_builtin_scenarios()
    cfg = scenarios["Basic Target Acquisition"]
    cfg["simulation"]["resolution_width"] = 640
    cfg["simulation"]["resolution_height"] = 360
    cfg["simulation"]["duration_seconds"] = 8.0
    cfg["simulation"]["target_fps"] = 20.0

    engine = SimulationEngine(cfg)
    summary = engine.run_headless(duration_s=8.0, dt=0.05, save_log=False)
    assert summary["beacon_acquisition_time_s"] is not None
    assert summary["detection_success_rate_pct"] > 75.0
    assert summary["lock_retention_rate_pct"] > 60.0
    assert summary["average_tracking_error_deg"] < 2.0


def test_end_to_end_occlusion_recovery():
    scenarios = get_builtin_scenarios()
    cfg = scenarios["Basic Target Acquisition"]
    cfg["simulation"]["resolution_width"] = 640
    cfg["simulation"]["resolution_height"] = 360
    cfg["simulation"]["target_fps"] = 20.0

    engine = SimulationEngine(cfg)
    for _ in range(60):
        engine.step(dt=0.05)
    assert engine.tracker_mgr.kalman.state == "TRACKING"

    # Trigger brief occlusion (0.4s) -> Kalman should predict/coast and recover cleanly
    primary = engine.target_gen.get_primary_target()
    engine.disturbances.sensor_noise.trigger_occlusion(primary.id, engine.sim_time_s, 0.4)
    states_seen = set()
    for _ in range(25):
        out = engine.step(dt=0.05)
        states_seen.add(out.tracking.tracker.state)
    assert "PREDICTING" in states_seen
    assert engine.tracker_mgr.kalman.state == "TRACKING"


def test_logging_and_pdf_report(tmp_path: Path):
    scenarios = get_builtin_scenarios()
    cfg = scenarios["Basic Target Acquisition"]
    cfg["simulation"]["resolution_width"] = 640
    cfg["simulation"]["resolution_height"] = 360
    cfg["disturbances"] = DISTURBANCE_PRESETS["MODERATE"]

    engine = SimulationEngine(cfg)
    engine.logger = DataLogger(logs_dir=tmp_path / "logs")
    engine.logger.start_mission("ORB-TEST-001")
    engine.mission_id = "ORB-TEST-001"
    engine.run_headless(duration_s=3.0, dt=0.05, save_log=False)
    rec = engine.finalize_mission(outcome="TEST_DONE")

    assert Path(rec["csv_path"]).exists()
    assert Path(rec["json_path"]).exists()
    history = engine.logger.load_history()
    assert len(history) == 1

    pdf_path = tmp_path / "test_report.pdf"
    ts = {
        "times_s": list(engine.metrics.times_s),
        "errors_deg": list(engine.metrics.errors_deg),
        "pan_history": list(engine.metrics.pan_history),
        "tilt_history": list(engine.metrics.tilt_history),
        "target_az_history": list(engine.metrics.target_az_history),
        "target_el_history": list(engine.metrics.target_el_history),
        "fps_history": list(engine.metrics.fps_history),
        "conf_history": list(engine.metrics.conf_history),
        "lock_history": list(engine.metrics.lock_history),
    }
    out_pdf = generate_pdf_report(
        output_path=pdf_path,
        mission_id="ORB-TEST-001",
        config=cfg,
        metrics_summary=engine.metrics.summary_dict(),
        disturbance_summary=engine.disturbances.get_summary_dict(),
        time_series=ts,
        events=[],
        validation_scores=engine.metrics.compute_validation_scores(),
        outcome="TEST_DONE",
    )
    assert out_pdf.exists() and out_pdf.stat().st_size > 15000
