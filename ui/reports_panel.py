"""Mission Reports, CSV/JSON/PDF export, Config Save/Load, and Mission History view."""

from __future__ import annotations

from typing import Any, Callable, Dict, List

from PySide6.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ui.components import SectionHeader
from ui.theme import PALETTE


class ReportsPanel(QWidget):
    """Exports mission reports & logs, manages JSON configs, and browses mission history."""

    def __init__(self, callbacks: Dict[str, Callable], parent=None):
        super().__init__(parent)
        self.callbacks = callbacks
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        layout.addWidget(
            SectionHeader(
                "Mission Reports & History",
                "Export actual mission telemetry as CSV, JSON, or PDF report, manage JSON configs, and inspect past missions.",
            )
        )

        # Export & Config Actions
        act_grp = QGroupBox("EXPORT CURRENT MISSION & CONFIGURATION MANAGEMENT")
        al = QHBoxLayout(act_grp)
        b_pdf = QPushButton("Export PDF Mission Report")
        b_pdf.setObjectName("SuccessBtn")
        b_csv = QPushButton("Export CSV Telemetry")
        b_json = QPushButton("Export JSON Summary")
        b_save_cfg = QPushButton("Save Config JSON")
        b_load_cfg = QPushButton("Load Config JSON")
        b_ref = QPushButton("Refresh History")

        b_pdf.clicked.connect(lambda: self.callbacks["on_export_report"]())
        b_csv.clicked.connect(lambda: self.callbacks["on_export_csv"]())
        b_json.clicked.connect(lambda: self.callbacks["on_export_json"]())
        b_save_cfg.clicked.connect(lambda: self.callbacks["on_save_config"]())
        b_load_cfg.clicked.connect(lambda: self.callbacks["on_load_config"]())
        b_ref.clicked.connect(lambda: self.callbacks["on_refresh_history"]())

        for b in (b_pdf, b_csv, b_json, b_save_cfg, b_load_cfg, b_ref):
            al.addWidget(b)
        al.addStretch()
        layout.addWidget(act_grp)

        # Status feedback
        self.lbl_status = QLabel("All completed/stopped missions are automatically logged to ORBITRACK_AI/logs/ with unique IDs.")
        self.lbl_status.setStyleSheet(f"font-size: 11.5px; color: {PALETTE['cyan']};")
        self.lbl_status.setWordWrap(True)
        layout.addWidget(self.lbl_status)

        # Mission History Table
        hist_grp = QGroupBox("RECORDED MISSION HISTORY (APPEND-ONLY)")
        hl = QVBoxLayout(hist_grp)
        self.tbl_history = QTableWidget(0, 9)
        self.tbl_history.setHorizontalHeaderLabels(
            ["Mission ID", "Timestamp", "Scenario", "Outcome", "Dur. (s)", "Frames", "Avg Err (°)", "Lock (%)", "Preset"]
        )
        self.tbl_history.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tbl_history.setAlternatingRowColors(True)
        self.tbl_history.setEditTriggers(QTableWidget.NoEditTriggers)
        hl.addWidget(self.tbl_history)
        layout.addWidget(hist_grp, stretch=1)

    def set_status(self, text: str) -> None:
        self.lbl_status.setText(text)

    def populate_history(self, history: List[Dict[str, Any]]) -> None:
        self.tbl_history.setRowCount(len(history))
        for i, rec in enumerate(reversed(history)):
            vals = [
                str(rec.get("mission_id", "")),
                str(rec.get("timestamp", ""))[:19],
                str(rec.get("scenario_name", "")),
                str(rec.get("outcome", "")),
                f"{rec.get('duration_s', 0):.1f}",
                str(rec.get("frames", 0)),
                f"{rec.get('avg_error_deg', 0):.2f}",
                f"{rec.get('lock_retention_pct', 0):.1f}%",
                str(rec.get("disturbance_preset", "")),
            ]
            for c, v in enumerate(vals):
                self.tbl_history.setItem(i, c, QTableWidgetItem(v))
