"""System Information, Baseline Parameters, and ISRO Problem Statement Attribution panel."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QGroupBox,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ui.components import SectionHeader
from ui.theme import PALETTE


class SystemInfoPanel(QWidget):
    """Documents system identity, offline stack, baseline parameters, and scope disclaimers."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        layout.addWidget(
            SectionHeader(
                "System Information & Architecture",
                "ORBITRACK AI v1.0.0 — Offline Open-Source FSOC Coarse-Alignment Simulation Platform",
            )
        )

        id_grp = QGroupBox("PROBLEM STATEMENT & APPLICATION IDENTITY")
        il = QVBoxLayout(id_grp)
        lbl = QLabel(
            "<b>Application:</b> ORBITRACK AI — AI-Assisted Virtual Camera Tracking and Coarse Alignment Simulator for FSOC<br>"
            "<b>Problem Statement:</b> Development of an AI-Based Virtual Camera Tracking System for Coarse Alignment of Mobile Free Space Optical Communication (FSOC) Terminals<br>"
            "<b>Problem Creator:</b> Sarim Moin &nbsp;|&nbsp; <b>Organization:</b> Indian Space Research Organisation (ISRO) &nbsp;|&nbsp; "
            "<b>Department:</b> Ministry of Education's Innovation Cell (MIC)<br>"
            "<b>Technology Stack:</b> Python, PySide6, NumPy, OpenCV, Matplotlib, ReportLab, SciPy, Pytest (100% Free, Open-Source, Offline)"
        )
        lbl.setWordWrap(True)
        lbl.setStyleSheet(f"font-size: 12px; line-height: 1.55; color: {PALETTE['text_primary']};")
        il.addWidget(lbl)
        layout.addWidget(id_grp)

        base_grp = QGroupBox("PROPOSED PROJECT BASELINE PARAMETERS (NOT OFFICIAL ISRO SPECIFICATIONS)")
        bl = QVBoxLayout(base_grp)
        rows = [
            ("Resolution", "1280 × 720 px"),
            ("Frame Rate", "30 FPS"),
            ("Horizontal / Vertical FOV", "30° H × 20° V"),
            ("Pan / Tilt Gimbal Range", "Pan -90° to +90° | Tilt -45° to +45°"),
            ("Target Count", "1–5 moving optical beacons"),
            ("Acquisition Timeout", "10 seconds"),
            ("Controller", "Dual-axis PID with anti-windup & deadband"),
            ("State Estimator", "4-State Constant-Velocity Kalman Filter"),
            ("Beacon Detection", "OpenCV HSV + adaptive brightness + morphology + contours"),
            ("Operating Modes", "Manual / Autonomous"),
            ("Disturbance Intensity", "0–100% (Atmospheric, Vibration, Motion, Noise)"),
        ]
        tbl = QTableWidget(len(rows), 2)
        tbl.setHorizontalHeaderLabels(["Parameter", "Initial Baseline Value"])
        tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        tbl.verticalHeader().setVisible(False)
        tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        for i, (k, v) in enumerate(rows):
            tbl.setItem(i, 0, QTableWidgetItem(k))
            tbl.setItem(i, 1, QTableWidgetItem(v))
        bl.addWidget(tbl)
        layout.addWidget(base_grp, stretch=1)

        disc_grp = QGroupBox("SCOPE & ENGINEERING DISCLAIMER")
        dl = QVBoxLayout(disc_grp)
        d_lbl = QLabel(
            "ORBITRACK AI is a software-based virtual camera tracking research and development laboratory intended for "
            "coarse-alignment algorithm validation, disturbance stress-testing, and academic demonstration. "
            "All metrics reported by this tool are derived from simulated camera frames and synthetic dynamics; "
            "it is not intended for live laser transmission, hardware PAT certification, or microradian fine optical alignment."
        )
        d_lbl.setWordWrap(True)
        d_lbl.setStyleSheet(f"font-size: 11.5px; color: {PALETTE['amber']};")
        dl.addWidget(d_lbl)
        layout.addWidget(disc_grp)
