"""Live Simulation view: dual camera feeds (Raw & Processed CV), sky map, and live controls."""

from __future__ import annotations

from typing import Callable, Dict, List

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core.simulation_engine import FrameOutput
from ui.components import SectionHeader, SkyPointingMap, StatusBadge, bgr_to_qpixmap
from ui.theme import PALETTE, STATE_HEX_COLORS


class LiveSimulationView(QWidget):
    """Dual-viewport real-time virtual camera and computer vision tracking screen."""

    def __init__(self, callbacks: Dict[str, Callable], parent=None):
        super().__init__(parent)
        self.callbacks = callbacks
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)

        # Header + quick badges
        top = QHBoxLayout()
        top.addWidget(SectionHeader("Live Simulation & Tracking Feeds", "Real-time virtual camera rendering and OpenCV + Kalman processing"))
        top.addStretch()
        self.badge_state = StatusBadge("SEARCHING", PALETTE["cyan"])
        self.badge_lock = StatusBadge("UNLOCKED", PALETTE["amber"])
        self.badge_mode = StatusBadge("AUTONOMOUS", PALETTE["blue"])
        top.addWidget(self.badge_mode)
        top.addWidget(self.badge_state)
        top.addWidget(self.badge_lock)
        layout.addLayout(top)

        # Dual camera feeds
        feeds_row = QHBoxLayout()
        feeds_row.setSpacing(12)

        raw_box, self.lbl_raw = self._make_feed_panel("ORIGINAL SIMULATED CAMERA FEED")
        proc_box, self.lbl_proc = self._make_feed_panel("PROCESSED COMPUTER VISION & TRACKING FEED")
        feeds_row.addWidget(raw_box, stretch=1)
        feeds_row.addWidget(proc_box, stretch=1)
        layout.addLayout(feeds_row, stretch=3)

        # Sky map + compact live telemetry
        mid_row = QHBoxLayout()
        mid_row.setSpacing(12)

        map_frame = QFrame()
        map_frame.setObjectName("SubPanel")
        map_lay = QVBoxLayout(map_frame)
        map_lay.setContentsMargins(8, 6, 8, 6)
        self.sky_map = SkyPointingMap()
        map_lay.addWidget(self.sky_map)
        mid_row.addWidget(map_frame, stretch=3)

        stats_frame = QFrame()
        stats_frame.setObjectName("Card")
        stats_lay = QVBoxLayout(stats_frame)
        stats_lay.setContentsMargins(14, 10, 14, 10)
        stats_lay.setSpacing(6)
        title = QLabel("LIVE TARGET & CONTROL READOUT")
        title.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {PALETTE['cyan']};")
        stats_lay.addWidget(title)

        self.lbl_readout = QLabel("Press Start Simulation to begin live tracking.")
        self.lbl_readout.setStyleSheet(f"font-family: Consolas, monospace; font-size: 11.5px; color: {PALETTE['text_primary']};")
        self.lbl_readout.setWordWrap(True)
        stats_lay.addWidget(self.lbl_readout)

        # Quick live demo triggers
        demo_row = QHBoxLayout()
        btn_occ = QPushButton("Trigger 1s Occlusion")
        btn_kick = QPushButton("Inject Gimbal Kick")
        btn_occ.clicked.connect(lambda: self.callbacks["on_trigger_occlusion"]())
        btn_kick.clicked.connect(lambda: self.callbacks["on_inject_kick"]())
        demo_row.addWidget(btn_occ)
        demo_row.addWidget(btn_kick)
        stats_lay.addLayout(demo_row)

        # Primary beacon selector & target count quick control
        tgt_row = QHBoxLayout()
        tgt_row.addWidget(QLabel("Primary:"))
        self.combo_primary = QComboBox()
        self.combo_primary.addItems(["BCN-01"])
        self.combo_primary.currentTextChanged.connect(lambda tid: tid and self.callbacks["on_set_primary"](tid))
        tgt_row.addWidget(self.combo_primary)
        tgt_row.addWidget(QLabel("Targets:"))
        self.spin_targets = QSpinBox()
        self.spin_targets.setRange(1, 5)
        self.spin_targets.setValue(1)
        self.spin_targets.valueChanged.connect(lambda n: self.callbacks["on_target_count_changed"](n))
        tgt_row.addWidget(self.spin_targets)
        stats_lay.addLayout(tgt_row)

        stats_lay.addStretch()
        mid_row.addWidget(stats_frame, stretch=2)
        layout.addLayout(mid_row, stretch=2)

        # Simulation Control Bar
        bar = QFrame()
        bar.setObjectName("Card")
        bar_lay = QHBoxLayout(bar)
        bar_lay.setContentsMargins(12, 8, 12, 8)
        bar_lay.setSpacing(8)

        b_start = QPushButton("Start")
        b_start.setObjectName("PrimaryBtn")
        b_pause = QPushButton("Pause")
        b_resume = QPushButton("Resume")
        b_stop = QPushButton("Stop")
        b_stop.setObjectName("DangerBtn")
        b_reset = QPushButton("Reset")
        b_reset.setObjectName("WarningBtn")

        b_start.clicked.connect(lambda: self.callbacks["on_start"]())
        b_pause.clicked.connect(lambda: self.callbacks["on_pause"]())
        b_resume.clicked.connect(lambda: self.callbacks["on_resume"]())
        b_stop.clicked.connect(lambda: self.callbacks["on_stop"]())
        b_reset.clicked.connect(lambda: self.callbacks["on_reset"]())

        for b in (b_start, b_pause, b_resume, b_stop, b_reset):
            bar_lay.addWidget(b)

        bar_lay.addSpacing(14)
        bar_lay.addWidget(QLabel("Speed:"))
        self.spin_speed = QDoubleSpinBox()
        self.spin_speed.setRange(0.25, 4.0)
        self.spin_speed.setSingleStep(0.25)
        self.spin_speed.setValue(1.0)
        self.spin_speed.setSuffix("x")
        self.spin_speed.valueChanged.connect(lambda v: self.callbacks["on_speed_changed"](v))
        bar_lay.addWidget(self.spin_speed)

        bar_lay.addStretch()
        self.lbl_time = QLabel("T + 00.0 s  |  FPS: 0.0")
        self.lbl_time.setStyleSheet(f"font-family: Consolas, monospace; font-size: 12px; font-weight: 700; color: {PALETTE['cyan']};")
        bar_lay.addWidget(self.lbl_time)
        layout.addWidget(bar)

    def _make_feed_panel(self, title: str) -> tuple[QFrame, QLabel]:
        frame = QFrame()
        frame.setObjectName("SubPanel")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)
        hdr = QLabel(title)
        hdr.setStyleSheet(f"font-size: 10.5px; font-weight: 700; color: {PALETTE['text_secondary']}; letter-spacing: 0.6px;")
        hdr.setAlignment(Qt.AlignCenter)
        lay.addWidget(hdr)

        lbl = QLabel("No Frame")
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setMinimumSize(360, 220)
        lbl.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        lbl.setStyleSheet("background-color: #070b12; border: 1px solid #1d2b44; border-radius: 3px; color: #64748b;")
        lay.addWidget(lbl, stretch=1)
        return frame, lbl

    def sync_targets(self, target_ids: List[str], primary_id: str) -> None:
        self.combo_primary.blockSignals(True)
        self.combo_primary.clear()
        self.combo_primary.addItems(target_ids)
        idx = self.combo_primary.findText(primary_id)
        if idx >= 0:
            self.combo_primary.setCurrentIndex(idx)
        self.combo_primary.blockSignals(False)

        self.spin_targets.blockSignals(True)
        self.spin_targets.setValue(len(target_ids))
        self.spin_targets.blockSignals(False)

    def update_from_frame(self, out: FrameOutput) -> None:
        rw, rh = max(200, self.lbl_raw.width() - 4), max(150, self.lbl_raw.height() - 4)
        self.lbl_raw.setPixmap(bgr_to_qpixmap(out.raw_frame, rw, rh))

        pw, ph = max(200, self.lbl_proc.width() - 4), max(150, self.lbl_proc.height() - 4)
        self.lbl_proc.setPixmap(bgr_to_qpixmap(out.processed_frame, pw, ph))

        snap = out.tracking.tracker
        st = snap.state
        self.badge_state.set_status(st, STATE_HEX_COLORS.get(st, PALETTE["cyan"]))
        self.badge_lock.set_status("LOCKED" if snap.is_locked else "UNLOCKED", PALETTE["green"] if snap.is_locked else PALETTE["amber"])
        cam = out.camera_state
        self.badge_mode.set_status(cam["mode"], PALETTE["cyan"] if cam["mode"] == "AUTONOMOUS" else PALETTE["amber"])

        self.sky_map.update_state(cam, out.all_targets_info, snap.is_locked)

        # Update target combo if list changed
        ids = [t["id"] for t in out.all_targets_info]
        if ids and [self.combo_primary.itemText(i) for i in range(self.combo_primary.count())] != ids:
            self.sync_targets(ids, out.primary_target_info.get("id", ids[0]))

        p = out.primary_target_info
        sc = out.tracking.selected_candidate
        det_str = f"({sc.x_px:.1f}, {sc.y_px:.1f}) px | {sc.confidence * 100:.0f}%" if sc else "No Detection"
        self.lbl_readout.setText(
            f"Primary Target : {p.get('id', '—')}  Az {p.get('az_deg', 0):+.2f}° / El {p.get('el_deg', 0):+.2f}°\n"
            f"Camera Gimbal  : Pan {cam['pan_deg']:+.2f}° / Tilt {cam['tilt_deg']:+.2f}°\n"
            f"True Error     : {out.true_angular_error_deg:.3f}°  |  CV Error: {out.tracking.total_error_deg:.3f}°\n"
            f"Detected Centr.: {det_str}\n"
            f"Kalman State   : ({snap.x_px:.1f}, {snap.y_px:.1f}) px  v=({snap.vx_px_s:+.1f}, {snap.vy_px_s:+.1f})\n"
            f"Disturb. Offset: Pan {out.cam_disturbance_deg[0]:+.2f}° / Tilt {out.cam_disturbance_deg[1]:+.2f}°"
        )
        m = out.metrics_summary
        self.lbl_time.setText(
            f"T + {out.sim_time_s:05.1f} s  |  FPS: {m.get('current_fps', 0):.1f}  |  Proc: {out.proc_time_ms:.1f} ms"
        )
