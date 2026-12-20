"""Main ORBITRACK AI aerospace mission-control window with sidebar navigation."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any, Dict

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from analytics.report_generator import REPORTS_DIR, generate_pdf_report
from config.config_manager import (
    get_builtin_scenarios,
    load_config,
    save_config,
)
from core.simulation_engine import FrameOutput, SimulationEngine
from ui.analytics_panel import AnalyticsPanel
from ui.camera_control_panel import CameraControlPanel
from ui.components import StatusBadge
from ui.dashboard import MissionDashboard
from ui.disturbance_panel import DisturbancePanel
from ui.reports_panel import ReportsPanel
from ui.simulation_view import LiveSimulationView
from ui.system_info_panel import SystemInfoPanel
from ui.theme import MISSION_CONTROL_QSS, PALETTE, STATE_HEX_COLORS
from ui.vision_panel import VisionDetectionPanel
from ui.worker import ComparisonWorker, SimulationWorker


class OrbitrackMainWindow(QMainWindow):
    """Primary desktop window hosting all 8 ORBITRACK AI mission-control sections."""

    def __init__(self):
        super().__init__()
        self.setObjectName("RootWindow")
        self.setWindowTitle("ORBITRACK AI — Virtual FSOC Pointing, Acquisition and Tracking Laboratory")
        self.resize(1380, 840)
        self.setMinimumSize(1120, 700)
        self.setStyleSheet(MISSION_CONTROL_QSS)

        self.scenarios: Dict[str, Dict[str, Any]] = get_builtin_scenarios()
        self.current_config: Dict[str, Any] = copy.deepcopy(
            self.scenarios["Continuous Moving Beacon Tracking"]
        )
        self.engine = SimulationEngine(self.current_config)
        self.worker = SimulationWorker(self.engine, self)
        self.cmp_worker: ComparisonWorker | None = None
        self._last_chart_update_frame = -10
        self._last_event_count = 0

        self.callbacks = {
            "on_init": self.initialize_system,
            "on_start": self.start_simulation,
            "on_pause": self.pause_simulation,
            "on_resume": self.resume_simulation,
            "on_stop": self.stop_simulation,
            "on_reset": self.reset_mission,
            "on_export_report": self.export_pdf_report,
            "on_export_csv": self.export_csv,
            "on_export_json": self.export_json,
            "on_save_config": self.save_config_dialog,
            "on_load_config": self.load_config_dialog,
            "on_refresh_history": self.refresh_history,
            "on_scenario_selected": self.load_scenario,
            "on_config_update": self.apply_config_update,
            "on_set_camera_angles": self.set_camera_angles,
            "on_jog_camera": self.jog_camera,
            "on_reset_pid": self.reset_pid,
            "on_trigger_occlusion": self.trigger_occlusion,
            "on_inject_kick": self.inject_kick,
            "on_set_primary": self.set_primary_target,
            "on_target_count_changed": self.change_target_count,
            "on_speed_changed": self.change_speed,
            "on_run_comparison": self.run_comparison,
        }

        self._build_ui()
        self._connect_signals()
        self.dashboard.combo_scenario.setCurrentText("Continuous Moving Beacon Tracking")
        self.dashboard.update_profile_summary(self.current_config, self.engine.mission_id)
        self.dashboard.append_event(f"[SYS] ORBITRACK AI v1.0.0 initialized. Mission ID: {self.engine.mission_id}")
        self.refresh_history()

    def _build_ui(self) -> None:
        central = QWidget()
        root_lay = QHBoxLayout(central)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # Left Navigation Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(226)
        sl = QVBoxLayout(sidebar)
        sl.setContentsMargins(0, 0, 0, 12)
        sl.setSpacing(2)

        brand = QFrame()
        bl = QVBoxLayout(brand)
        bl.setContentsMargins(16, 18, 16, 14)
        bl.setSpacing(2)
        b_title = QLabel("ORBITRACK AI")
        b_title.setStyleSheet(f"font-size: 18px; font-weight: 800; letter-spacing: 1.2px; color: {PALETTE['cyan']};")
        b_sub = QLabel("FSOC PAT LABORATORY")
        b_sub.setStyleSheet(f"font-size: 9.5px; font-weight: 700; letter-spacing: 1.1px; color: {PALETTE['text_muted']};")
        bl.addWidget(b_title)
        bl.addWidget(b_sub)
        sl.addWidget(brand)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        nav_items = [
            "1.  Mission Dashboard",
            "2.  Live Simulation",
            "3.  Camera Control",
            "4.  Beacon Detection",
            "5.  Disturbance Config",
            "6.  Performance Analytics",
            "7.  Mission Reports",
            "8.  System Information",
        ]
        for idx, text in enumerate(nav_items):
            btn = QPushButton(text)
            btn.setObjectName("NavBtn")
            btn.setCheckable(True)
            btn.clicked.connect(lambda _=False, i=idx: self.pages.setCurrentIndex(i))
            self.nav_group.addButton(btn, idx)
            sl.addWidget(btn)
        self.nav_group.button(0).setChecked(True)

        sl.addStretch()
        foot = QLabel("v1.0.0  |  ISRO / MIC\nOffline Simulation Mode")
        foot.setStyleSheet(f"font-size: 10px; color: {PALETTE['text_muted']}; padding: 10px 16px;")
        sl.addWidget(foot)
        root_lay.addWidget(sidebar)

        # Right side: top bar + stacked pages
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)

        topbar = QFrame()
        topbar.setObjectName("TopBar")
        topbar.setFixedHeight(44)
        tl = QHBoxLayout(topbar)
        tl.setContentsMargins(16, 0, 16, 0)
        self.lbl_top_mission = QLabel(f"MISSION: {self.engine.mission_id}")
        self.lbl_top_mission.setStyleSheet(f"font-family: Consolas, monospace; font-size: 11.5px; color: {PALETTE['text_secondary']};")
        tl.addWidget(self.lbl_top_mission)
        tl.addStretch()
        self.top_badge_state = StatusBadge("SEARCHING", PALETTE["cyan"])
        self.top_badge_fps = StatusBadge("0.0 FPS", PALETTE["blue"])
        tl.addWidget(self.top_badge_fps)
        tl.addWidget(self.top_badge_state)
        right.addWidget(topbar)

        self.pages = QStackedWidget()
        self.dashboard = MissionDashboard(list(self.scenarios.keys()), self.callbacks)
        self.sim_view = LiveSimulationView(self.callbacks)
        self.cam_panel = CameraControlPanel(self.current_config, self.callbacks)
        self.vision_panel = VisionDetectionPanel(self.current_config, self.callbacks)
        self.dist_panel = DisturbancePanel(self.current_config, self.callbacks)
        self.analytics_panel = AnalyticsPanel(self.callbacks)
        self.reports_panel = ReportsPanel(self.callbacks)
        self.sys_panel = SystemInfoPanel()

        for p in (
            self.dashboard,
            self.sim_view,
            self.cam_panel,
            self.vision_panel,
            self.dist_panel,
            self.analytics_panel,
            self.reports_panel,
            self.sys_panel,
        ):
            self.pages.addWidget(p)

        right.addWidget(self.pages, stretch=1)
        root_lay.addLayout(right, stretch=1)
        self.setCentralWidget(central)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready — Select a scenario and press Start Simulation.")

    def _connect_signals(self) -> None:
        self.worker.frame_ready.connect(self._on_frame_ready)
        self.worker.status_changed.connect(self._on_status_changed)
        self.worker.mission_finished.connect(self._on_mission_finished)
        self.worker.error_occurred.connect(self._on_worker_error)
        self.pages.currentChanged.connect(self._on_page_changed)

    def _on_page_changed(self, idx: int) -> None:
        if idx == 5 and self.engine.metrics.total_frames > 0:
            self.analytics_panel.update_from_metrics(
                self.engine.metrics,
                lock_threshold_deg=self.engine.tracker_mgr.kalman.lock_error_deg,
                redraw_charts=True,
            )
        elif idx == 1 and self.engine.get_last_output() is not None:
            self.sim_view.update_from_frame(self.engine.get_last_output())

    # --- Mission Control Callbacks ---

    def initialize_system(self) -> None:
        if self.worker.isRunning():
            self.worker.stop_sim(finalize=False)
        mid = self.engine.initialize(self.current_config)
        self.lbl_top_mission.setText(f"MISSION: {mid}")
        self.dashboard.update_profile_summary(self.current_config, mid)
        self.dashboard.set_sim_status("INITIALIZED")
        self.dashboard.append_event(f"[INIT] System re-initialized. Mission ID: {mid}")
        self.analytics_panel.clear_display()
        self._last_chart_update_frame = -10
        self._last_event_count = 0
        self.sim_view.sync_targets([t.id for t in self.engine.target_gen.targets], self.engine.target_gen.primary_id)
        self.dist_panel.sync_from_config(self.current_config["disturbances"])
        self.status_bar.showMessage(f"Initialized mission {mid}.")

    def start_simulation(self) -> None:
        if self.worker.isRunning() and self.worker.is_paused():
            self.resume_simulation()
            return
        if not self.worker.isRunning():
            if self.engine.frame_index > 0 and self.engine._mission_finalized:
                self.initialize_system()
            self.worker.start_sim()
            self.dashboard.append_event(f"[START] Simulation started ({self.current_config['scenario']['name']}).")
            self.status_bar.showMessage("Simulation running...")

    def pause_simulation(self) -> None:
        if self.worker.isRunning():
            self.worker.pause_sim()
            self.dashboard.append_event("[PAUSE] Simulation paused.")
            self.status_bar.showMessage("Simulation paused.")

    def resume_simulation(self) -> None:
        if self.worker.isRunning():
            self.worker.resume_sim()
            self.dashboard.append_event("[RESUME] Simulation resumed.")
            self.status_bar.showMessage("Simulation resumed.")

    def stop_simulation(self) -> None:
        if self.worker.isRunning():
            self.worker.stop_sim(finalize=True)
            self.dashboard.append_event("[STOP] Simulation stopped and mission telemetry saved.")
            self.status_bar.showMessage("Simulation stopped. Logs saved.")
        else:
            self.dashboard.set_sim_status("STOPPED")

    def reset_mission(self) -> None:
        self.initialize_system()
        self.status_bar.showMessage("Mission reset.")

    def load_scenario(self, scenario_name: str) -> None:
        if scenario_name not in self.scenarios:
            return
        self.current_config = copy.deepcopy(self.scenarios[scenario_name])
        self.initialize_system()
        self.dashboard.append_event(f"[SCENARIO] Loaded '{scenario_name}'.")

    # --- Live Parameter Callbacks ---

    def apply_config_update(self, updates: Dict[str, Any]) -> None:
        from config.config_manager import deep_update

        self.current_config = deep_update(self.current_config, updates)
        if self.worker.isRunning():
            self.worker.enqueue(lambda eng: eng.apply_partial_config(updates))
        else:
            self.engine.apply_partial_config(updates)
        self.dashboard.update_profile_summary(self.current_config, self.engine.mission_id)

    def set_camera_angles(self, pan_deg: float, tilt_deg: float) -> None:
        if self.worker.isRunning():
            self.worker.enqueue(lambda eng: eng.camera.set_angles(pan_deg, tilt_deg))
        else:
            self.engine.camera.set_angles(pan_deg, tilt_deg)

    def jog_camera(self, d_pan: float, d_tilt: float) -> None:
        if self.worker.isRunning():
            self.worker.enqueue(lambda eng: eng.camera.apply_angle_delta(d_pan, d_tilt))
        else:
            self.engine.camera.apply_angle_delta(d_pan, d_tilt)

    def reset_pid(self) -> None:
        if self.worker.isRunning():
            self.worker.enqueue(lambda eng: eng.tracker_mgr.controller.reset())
        else:
            self.engine.tracker_mgr.controller.reset()
        self.dashboard.append_event("[CTRL] PID integrator reset.")

    def trigger_occlusion(self) -> None:
        def _cmd(eng: SimulationEngine):
            prim = eng.target_gen.get_primary_target()
            if prim:
                eng.disturbances.sensor_noise.trigger_occlusion(prim.id, eng.sim_time_s, 1.0)
        if self.worker.isRunning():
            self.worker.enqueue(_cmd)
        else:
            _cmd(self.engine)
        self.dashboard.append_event("[DIST] Manual 1.0 s primary beacon occlusion triggered.")

    def inject_kick(self) -> None:
        if self.worker.isRunning():
            self.worker.enqueue(lambda eng: eng.disturbances.vibration.inject_kick(6.5, -4.2))
        else:
            self.engine.disturbances.vibration.inject_kick(6.5, -4.2)
        self.dashboard.append_event("[DIST] Sudden gimbal disturbance kick injected (+6.5°, -4.2°).")

    def set_primary_target(self, target_id: str) -> None:
        self.apply_config_update({"targets": {"primary_target_id": target_id}})
        self.dashboard.append_event(f"[TGT] Primary tracking beacon set to {target_id}.")

    def change_target_count(self, count: int) -> None:
        self.current_config["targets"]["count"] = int(count)
        self.initialize_system()
        self.dashboard.append_event(f"[TGT] Target count changed to {count} (mission re-initialized).")

    def change_speed(self, speed: float) -> None:
        self.apply_config_update({"simulation": {"speed_multiplier": float(speed)}})

    # --- Reports & Config Management ---

    def _collect_time_series(self) -> Dict[str, list]:
        m = self.engine.metrics
        return {
            "times_s": list(m.times_s),
            "errors_deg": list(m.errors_deg),
            "pan_history": list(m.pan_history),
            "tilt_history": list(m.tilt_history),
            "target_az_history": list(m.target_az_history),
            "target_el_history": list(m.target_el_history),
            "fps_history": list(m.fps_history),
            "conf_history": list(m.conf_history),
            "lock_history": list(m.lock_history),
        }

    def export_pdf_report(self) -> None:
        default_name = str(REPORTS_DIR / f"{self.engine.mission_id}_mission_report.pdf")
        path, _ = QFileDialog.getSaveFileName(self, "Export PDF Mission Report", default_name, "PDF Files (*.pdf)")
        if not path:
            return
        try:
            events_list = [
                {"sim_time_s": round(e.sim_time_s, 3), "type": e.event_type, "description": e.description}
                for e in self.engine.metrics.events
            ]
            out = generate_pdf_report(
                output_path=path,
                mission_id=self.engine.mission_id,
                config=self.current_config,
                metrics_summary=self.engine.metrics.summary_dict(),
                disturbance_summary=self.engine.disturbances.get_summary_dict(),
                time_series=self._collect_time_series(),
                events=events_list,
                validation_scores=self.engine.metrics.compute_validation_scores(),
                outcome="COMPLETED" if self.engine._mission_finalized else "IN_PROGRESS_SNAPSHOT",
            )
            self.reports_panel.set_status(f"PDF report exported successfully: {out}")
            self.dashboard.append_event(f"[EXPORT] PDF report saved to {out}")
            QMessageBox.information(self, "Report Exported", f"Mission PDF report saved:\n{out}")
        except Exception as exc:
            QMessageBox.critical(self, "Export Failed", f"Could not generate PDF report:\n{exc}")

    def export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Telemetry CSV", f"{self.engine.mission_id}_telemetry.csv", "CSV Files (*.csv)"
        )
        if not path:
            return
        out = self.engine.logger.export_csv(path)
        self.reports_panel.set_status(f"CSV telemetry exported: {out}")
        QMessageBox.information(self, "CSV Exported", f"Telemetry CSV saved:\n{out}")

    def export_json(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Summary JSON", f"{self.engine.mission_id}_summary.json", "JSON Files (*.json)"
        )
        if not path:
            return
        payload = {
            "mission_id": self.engine.mission_id,
            "configuration": self.current_config,
            "metrics": self.engine.metrics.summary_dict(),
            "disturbances": self.engine.disturbances.get_summary_dict(),
            "validation": self.engine.metrics.compute_validation_scores(),
        }
        out = self.engine.logger.export_json(path, payload)
        self.reports_panel.set_status(f"JSON summary exported: {out}")
        QMessageBox.information(self, "JSON Exported", f"Mission summary JSON saved:\n{out}")

    def save_config_dialog(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save Simulation Config", "orbitrack_config.json", "JSON Files (*.json)")
        if not path:
            return
        try:
            out = save_config(self.current_config, path)
            self.reports_panel.set_status(f"Configuration saved: {out}")
        except Exception as exc:
            QMessageBox.critical(self, "Save Config Failed", str(exc))

    def load_config_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Load Simulation Config", "", "JSON Files (*.json)")
        if not path:
            return
        try:
            self.current_config = load_config(path)
            self.initialize_system()
            self.reports_panel.set_status(f"Loaded and validated config: {path}")
        except Exception as exc:
            QMessageBox.critical(self, "Load Config Failed", str(exc))

    def refresh_history(self) -> None:
        self.reports_panel.populate_history(self.engine.logger.load_history())

    def run_comparison(self) -> None:
        if self.cmp_worker is not None and self.cmp_worker.isRunning():
            return
        self.analytics_panel.btn_compare.setEnabled(False)
        self.analytics_panel.lbl_cmp_status.setText("Starting 3-condition headless benchmark...")
        self.cmp_worker = ComparisonWorker(self.current_config, duration_s=12.0, parent=self)
        self.cmp_worker.progress.connect(lambda msg: self.analytics_panel.lbl_cmp_status.setText(msg))
        self.cmp_worker.finished_results.connect(self.analytics_panel.set_comparison_results)
        self.cmp_worker.error_occurred.connect(
            lambda err: (
                self.analytics_panel.btn_compare.setEnabled(True),
                self.analytics_panel.lbl_cmp_status.setText(f"Benchmark error: {err}"),
            )
        )
        self.cmp_worker.start()

    # --- Thread Signal Slots ---

    def _on_frame_ready(self, out: FrameOutput) -> None:
        # Top bar badges
        st = out.tracking.tracker.state
        self.top_badge_state.set_status(st, STATE_HEX_COLORS.get(st, PALETTE["cyan"]))
        self.top_badge_fps.set_status(f"{out.metrics_summary.get('current_fps', 0):.1f} FPS", PALETTE["blue"])

        # Update active page + dashboard cards cleanly
        idx = self.pages.currentIndex()
        self.dashboard.update_from_frame(out)
        if idx == 1:
            self.sim_view.update_from_frame(out)
        elif idx == 2:
            self.cam_panel.update_from_frame(out)
        elif idx == 3:
            self.vision_panel.update_from_frame(out)

        redraw = (out.frame_index - self._last_chart_update_frame) >= 6
        if redraw:
            self._last_chart_update_frame = out.frame_index
        self.analytics_panel.update_from_metrics(
            self.engine.metrics,
            lock_threshold_deg=self.engine.tracker_mgr.kalman.lock_error_deg,
            redraw_charts=redraw and (idx == 5),
        )

        # Forward newly recorded mission events to dashboard console
        evs = self.engine.metrics.events
        while self._last_event_count < len(evs):
            ev = evs[self._last_event_count]
            self.dashboard.append_event(f"[{ev.event_type}] {ev.description}")
            self._last_event_count += 1

    def _on_status_changed(self, status: str) -> None:
        self.dashboard.set_sim_status(status)

    def _on_mission_finished(self, record: dict) -> None:
        self.refresh_history()
        self.dashboard.append_event(
            f"[SAVED] Mission {record.get('mission_id')} logged ({record.get('outcome')}). "
            f"Lock Retention: {record.get('metrics', {}).get('lock_retention_rate_pct', 0):.1f}%"
        )
        self.status_bar.showMessage(f"Mission {record.get('mission_id')} completed and saved to logs/.")

    def _on_worker_error(self, msg: str) -> None:
        self.dashboard.append_event(f"[ERROR] {msg}")
        self.status_bar.showMessage(f"Error: {msg}")

    def closeEvent(self, event) -> None:
        if self.worker.isRunning():
            self.worker.stop_sim(finalize=self.engine.frame_index > 10 and not self.engine._mission_finalized)
        if self.cmp_worker is not None and self.cmp_worker.isRunning():
            self.cmp_worker.wait(2000)
        event.accept()
