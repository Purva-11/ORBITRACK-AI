"""Mission Dashboard view showing KPIs, status badges, scenario selector, and mission controls."""

from __future__ import annotations

from typing import Any, Callable, Dict, List

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.simulation_engine import FrameOutput
from ui.components import SectionHeader, StatusBadge, TelemetryCard
from ui.theme import PALETTE, STATE_HEX_COLORS


class MissionDashboard(QWidget):
    """Primary aerospace mission-control overview screen."""

    def __init__(
        self,
        scenario_names: List[str],
        callbacks: Dict[str, Callable],
        parent=None,
    ):
        super().__init__(parent)
        self.callbacks = callbacks
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(14)

        # Header row with app identity & live health badges
        hdr_row = QHBoxLayout()
        hdr_row.addWidget(
            SectionHeader(
                "Mission Control Dashboard",
                "ORBITRACK AI v1.0.0 — Virtual FSOC Pointing, Acquisition and Tracking Laboratory",
            )
        )
        hdr_row.addStretch()
        self.badge_sim = StatusBadge("INITIALIZED", PALETTE["cyan"])
        self.badge_track = StatusBadge("SEARCHING", PALETTE["cyan"])
        self.badge_health = StatusBadge("SYS HEALTH: NOMINAL", PALETTE["green"])
        hdr_row.addWidget(self.badge_sim)
        hdr_row.addWidget(self.badge_track)
        hdr_row.addWidget(self.badge_health)
        layout.addLayout(hdr_row)

        # Control Bar (all 7 required buttons)
        ctrl_frame = QFrame()
        ctrl_frame.setObjectName("Card")
        ctrl_lay = QHBoxLayout(ctrl_frame)
        ctrl_lay.setContentsMargins(12, 10, 12, 10)
        ctrl_lay.setSpacing(8)

        scen_lbl = QLabel("SCENARIO:")
        scen_lbl.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {PALETTE['text_secondary']};")
        ctrl_lay.addWidget(scen_lbl)
        self.combo_scenario = QComboBox()
        self.combo_scenario.addItems(scenario_names)
        self.combo_scenario.setMinimumWidth(240)
        self.combo_scenario.currentTextChanged.connect(lambda name: self.callbacks["on_scenario_selected"](name))
        ctrl_lay.addWidget(self.combo_scenario)
        ctrl_lay.addSpacing(10)

        self.btn_init = QPushButton("Initialize System")
        self.btn_start = QPushButton("Start Simulation")
        self.btn_start.setObjectName("PrimaryBtn")
        self.btn_pause = QPushButton("Pause")
        self.btn_resume = QPushButton("Resume")
        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setObjectName("DangerBtn")
        self.btn_reset = QPushButton("Reset Mission")
        self.btn_reset.setObjectName("WarningBtn")
        self.btn_export = QPushButton("Export Report")
        self.btn_export.setObjectName("SuccessBtn")

        self.btn_init.clicked.connect(lambda: self.callbacks["on_init"]())
        self.btn_start.clicked.connect(lambda: self.callbacks["on_start"]())
        self.btn_pause.clicked.connect(lambda: self.callbacks["on_pause"]())
        self.btn_resume.clicked.connect(lambda: self.callbacks["on_resume"]())
        self.btn_stop.clicked.connect(lambda: self.callbacks["on_stop"]())
        self.btn_reset.clicked.connect(lambda: self.callbacks["on_reset"]())
        self.btn_export.clicked.connect(lambda: self.callbacks["on_export_report"]())

        for b in (self.btn_init, self.btn_start, self.btn_pause, self.btn_resume, self.btn_stop, self.btn_reset, self.btn_export):
            ctrl_lay.addWidget(b)
        ctrl_lay.addStretch()
        layout.addWidget(ctrl_frame)

        # KPI Telemetry Grid (all required dashboard indicators)
        grid = QGridLayout()
        grid.setSpacing(10)

        self.card_mission = TelemetryCard("Mission Status", "READY", "", PALETTE["cyan"])
        self.card_acq = TelemetryCard("Target Acquisition", "PENDING", "", PALETTE["amber"])
        self.card_lock = TelemetryCard("Tracking Lock Status", "UNLOCKED", "", PALETTE["amber"])
        self.card_fps = TelemetryCard("Current FPS", "0.0", "FPS", PALETTE["cyan"])

        self.card_pan = TelemetryCard("Camera Pan Angle", "+0.00", "deg", PALETTE["cyan"])
        self.card_tilt = TelemetryCard("Camera Tilt Angle", "+0.00", "deg", PALETTE["cyan"])
        self.card_err = TelemetryCard("Current Tracking Error", "0.00", "deg", PALETTE["green"])
        self.card_tgt = TelemetryCard("Target Coordinates", "0.0, 0.0", "az/el", PALETTE["text_primary"])

        self.card_dur = TelemetryCard("Simulation Duration", "0.0", "s", PALETTE["cyan"])
        self.card_ret = TelemetryCard("Lock Retention", "0.0", "%", PALETTE["green"])
        self.card_det = TelemetryCard("Detection Success", "0.0", "%", PALETTE["green"])
        self.card_proc = TelemetryCard("Processing Time", "0.0", "ms/frame", PALETTE["blue"])

        cards = [
            (self.card_mission, 0, 0),
            (self.card_acq, 0, 1),
            (self.card_lock, 0, 2),
            (self.card_fps, 0, 3),
            (self.card_pan, 1, 0),
            (self.card_tilt, 1, 1),
            (self.card_err, 1, 2),
            (self.card_tgt, 1, 3),
            (self.card_dur, 2, 0),
            (self.card_ret, 2, 1),
            (self.card_det, 2, 2),
            (self.card_proc, 2, 3),
        ]
        for w, r, c in cards:
            grid.addWidget(w, r, c)
        layout.addLayout(grid)

        # Lower info split: Mission Event Console + Active Baseline Parameters Summary
        lower = QHBoxLayout()
        lower.setSpacing(12)

        ev_group = QGroupBox("LIVE MISSION EVENT CONSOLE")
        ev_lay = QVBoxLayout(ev_group)
        self.event_log = QTextEdit()
        self.event_log.setReadOnly(True)
        self.event_log.setMinimumHeight(180)
        self.event_log.setStyleSheet(
            f"font-family: Consolas, 'Courier New', monospace; font-size: 11px; color: {PALETTE['text_secondary']};"
        )
        ev_lay.addWidget(self.event_log)
        lower.addWidget(ev_group, stretch=3)

        info_group = QGroupBox("ACTIVE MISSION PROFILE")
        info_lay = QVBoxLayout(info_group)
        self.lbl_profile = QLabel()
        self.lbl_profile.setWordWrap(True)
        self.lbl_profile.setAlignment(Qt.AlignTop)
        self.lbl_profile.setStyleSheet(f"font-size: 11.5px; line-height: 1.5; color: {PALETTE['text_secondary']};")
        info_lay.addWidget(self.lbl_profile)
        lower.addWidget(info_group, stretch=2)

        layout.addLayout(lower, stretch=1)

    def append_event(self, text: str) -> None:
        self.event_log.append(text)

    def set_sim_status(self, status: str) -> None:
        color_map = {
            "RUNNING": PALETTE["green"],
            "PAUSED": PALETTE["amber"],
            "STOPPED": PALETTE["text_secondary"],
            "INITIALIZED": PALETTE["cyan"],
            "COMPLETE": PALETTE["green"],
            "ERROR": PALETTE["red"],
        }
        col = color_map.get(status, PALETTE["cyan"])
        self.badge_sim.set_status(status, col)
        self.card_mission.set_value(status, col)

    def update_profile_summary(self, config: Dict[str, Any], mission_id: str) -> None:
        sim = config["simulation"]
        cam = config["camera"]
        tgt = config["targets"]
        dist = config["disturbances"]
        scen = config.get("scenario", {})
        self.lbl_profile.setText(
            f"<b>Mission ID:</b> {mission_id}<br>"
            f"<b>Scenario:</b> {scen.get('name', 'Custom')}<br>"
            f"<b>Resolution:</b> {sim['resolution_width']} × {sim['resolution_height']} @ {sim['target_fps']} FPS<br>"
            f"<b>Duration:</b> {sim['duration_seconds']:.0f} s &nbsp;|&nbsp; <b>Seed:</b> {sim.get('random_seed', 42)}<br>"
            f"<b>Camera FOV:</b> {cam['hfov_deg']:.1f}° H × {cam['vfov_deg']:.1f}° V ({cam['mode']})<br>"
            f"<b>Targets:</b> {tgt['count']} (Primary: {tgt['primary_target_id']})<br>"
            f"<b>Disturbances:</b> {dist.get('preset', 'STABLE')}<br>"
            f"<b>Controller:</b> Dual-axis PID + 4-State Kalman Filter<br><br>"
            f"<span style='color:{PALETTE['text_muted']}; font-size:10.5px;'>"
            f"Note: Project baseline values for software-based coarse-alignment research."
            f"</span>"
        )

    def update_from_frame(self, out: FrameOutput) -> None:
        m = out.metrics_summary
        snap = out.tracking.tracker
        st = snap.state
        st_col = STATE_HEX_COLORS.get(st, PALETTE["cyan"])

        self.badge_track.set_status(st, st_col)
        self.card_mission.set_value(
            "ACTIVE",
            PALETTE["green"],
            f"ID: {out.mission_id} | Frame {out.frame_index}",
        )

        acq_t = m.get("beacon_acquisition_time_s")
        if acq_t is not None:
            self.card_acq.set_value(f"{acq_t:.2f} s", PALETTE["green"], "Beacon Acquired")
        else:
            self.card_acq.set_value("SEARCHING", PALETTE["amber"], "Awaiting Lock")

        if snap.is_locked:
            self.card_lock.set_value("LOCKED", PALETTE["green"], f"Conf: {snap.confidence * 100:.0f}%")
        elif st == "PREDICTING":
            self.card_lock.set_value("COASTING", PALETTE["amber"], f"Pred {snap.frames_since_detection}f")
        elif st == "TARGET LOST":
            self.card_lock.set_value("LOST", PALETTE["red"], "Reacquiring")
        else:
            self.card_lock.set_value("UNLOCKED", PALETTE["amber"], st)

        fps = m.get("current_fps", 0.0)
        fps_col = PALETTE["green"] if fps >= 20 else (PALETTE["amber"] if fps >= 10 else PALETTE["red"])
        self.card_fps.set_value(f"{fps:.1f}", fps_col, f"Avg {m.get('average_fps', 0):.1f} | Min {m.get('min_fps', 0):.1f}")

        cam = out.camera_state
        self.card_pan.set_value(f"{cam['pan_deg']:+.2f}", PALETTE["cyan"], f"Cmd {out.tracking.pan_rate_cmd_deg_s:+.1f} °/s")
        self.card_tilt.set_value(f"{cam['tilt_deg']:+.2f}", PALETTE["cyan"], f"Cmd {out.tracking.tilt_rate_cmd_deg_s:+.1f} °/s")

        err = out.true_angular_error_deg
        err_col = PALETTE["green"] if err <= 1.25 else (PALETTE["amber"] if err <= 3.5 else PALETTE["red"])
        self.card_err.set_value(f"{err:.2f}", err_col, f"Avg {m.get('average_tracking_error_deg', 0):.2f}° | Max {m.get('max_tracking_error_deg', 0):.2f}°")

        pinfo = out.primary_target_info
        if pinfo:
            self.card_tgt.set_value(
                f"{pinfo['az_deg']:+.1f}, {pinfo['el_deg']:+.1f}",
                PALETTE["text_primary"],
                f"{pinfo['id']} ({pinfo['color']}) | {'IN FOV' if pinfo['in_fov'] else 'OUT FOV'}",
            )

        self.card_dur.set_value(f"{out.sim_time_s:.1f}", PALETTE["cyan"], f"{m.get('total_frames', 0)} frames")
        ret = m.get("lock_retention_rate_pct", 0.0)
        ret_col = PALETTE["green"] if ret >= 80 else (PALETTE["amber"] if ret >= 50 else PALETTE["red"])
        self.card_ret.set_value(f"{ret:.1f}", ret_col, f"{m.get('successful_tracking_frames', 0)} track / {m.get('tracking_loss_frames', 0)} lost")

        det = m.get("detection_success_rate_pct", 0.0)
        self.card_det.set_value(f"{det:.1f}", PALETTE["green"] if det >= 80 else PALETTE["amber"], f"{len(out.tracking.detection.candidates)} cands")
        self.card_proc.set_value(f"{out.proc_time_ms:.1f}", PALETTE["blue"], f"Avg {m.get('average_processing_time_ms', 0):.1f} ms")

        if st == "TARGET LOST":
            self.badge_health.set_status("SYS HEALTH: DEGRADED", PALETTE["red"])
        elif out.occluded_primary or st == "PREDICTING":
            self.badge_health.set_status("SYS HEALTH: WARNING", PALETTE["amber"])
        else:
            self.badge_health.set_status("SYS HEALTH: NOMINAL", PALETTE["green"])
