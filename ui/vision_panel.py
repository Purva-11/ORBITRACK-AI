"""Beacon Detection & Kalman Filter tuning panel with live HSV segmentation mask preview."""

from __future__ import annotations

from typing import Any, Callable, Dict

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core.simulation_engine import FrameOutput
from ui.components import LabeledSlider, SectionHeader, bgr_to_qpixmap
from ui.theme import PALETTE
from vision.beacon_detector import DEFAULT_HSV_PROFILES


class VisionDetectionPanel(QWidget):
    """Configures OpenCV beacon detector, HSV profiles, morphological filters, and Kalman tracker."""

    def __init__(self, config: Dict[str, Any], callbacks: Dict[str, Callable], parent=None):
        super().__init__(parent)
        self.callbacks = callbacks
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        layout.addWidget(
            SectionHeader(
                "Beacon Detection & Kalman Tracker",
                "Inspect the real-time HSV binary segmentation mask, tune color/contour thresholds, and adjust Kalman parameters.",
            )
        )

        main_row = QHBoxLayout()
        main_row.setSpacing(12)

        # Left column: HSV & Morphology controls
        left = QVBoxLayout()
        hsv_grp = QGroupBox("OPENCV HSV SEGMENTATION PROFILE")
        hl = QVBoxLayout(hsv_grp)

        prof_row = QHBoxLayout()
        prof_row.addWidget(QLabel("Beacon Color Profile:"))
        self.combo_profile = QComboBox()
        self.combo_profile.addItems(["GREEN", "CYAN", "RED", "AMBER", "WHITE"])
        self.combo_profile.setCurrentText(config["vision"].get("color_profile", "GREEN"))
        self.combo_profile.currentTextChanged.connect(self._on_profile_changed)
        prof_row.addWidget(self.combo_profile)
        hl.addLayout(prof_row)

        p = DEFAULT_HSV_PROFILES.get(config["vision"].get("color_profile", "GREEN"), DEFAULT_HSV_PROFILES["GREEN"])
        self.sld_h_low = LabeledSlider("Hue Low", 0, 180, p["h_low"], scale=1.0, suffix="", decimals=0, on_change=self._apply_hsv_override)
        self.sld_h_high = LabeledSlider("Hue High", 0, 180, p["h_high"], scale=1.0, suffix="", decimals=0, on_change=self._apply_hsv_override)
        self.sld_s_low = LabeledSlider("Saturation Low", 0, 255, p["s_low"], scale=1.0, suffix="", decimals=0, on_change=self._apply_hsv_override)
        self.sld_v_low = LabeledSlider("Value (Brightness) Low", 0, 255, p["v_low"], scale=1.0, suffix="", decimals=0, on_change=self._apply_hsv_override)
        for s in (self.sld_h_low, self.sld_h_high, self.sld_s_low, self.sld_v_low):
            hl.addWidget(s)

        self.chk_adaptive = QCheckBox("Enable Adaptive Brightness Compensation")
        self.chk_adaptive.setChecked(bool(config["vision"].get("adaptive_brightness", True)))
        self.chk_adaptive.toggled.connect(self._apply_vision_params)
        hl.addWidget(self.chk_adaptive)
        left.addWidget(hsv_grp)

        filt_grp = QGroupBox("MORPHOLOGY & CONTOUR FILTERING")
        ff = QFormLayout(filt_grp)
        vis = config["vision"]
        self.spn_gauss = QSpinBox()
        self.spn_gauss.setRange(1, 15)
        self.spn_gauss.setSingleStep(2)
        self.spn_gauss.setValue(int(vis.get("gaussian_kernel", 5)))
        self.spn_min_area = QDoubleSpinBox()
        self.spn_min_area.setRange(1.0, 500.0)
        self.spn_min_area.setValue(float(vis.get("min_contour_area", 8.0)))
        self.spn_min_circ = QDoubleSpinBox()
        self.spn_min_circ.setRange(0.05, 0.99)
        self.spn_min_circ.setSingleStep(0.05)
        self.spn_min_circ.setValue(float(vis.get("min_circularity", 0.35)))
        self.spn_min_conf = QDoubleSpinBox()
        self.spn_min_conf.setRange(0.05, 0.95)
        self.spn_min_conf.setSingleStep(0.05)
        self.spn_min_conf.setValue(float(vis.get("min_confidence", 0.32)))

        ff.addRow("Gaussian Kernel (odd):", self.spn_gauss)
        ff.addRow("Min Contour Area (px²):", self.spn_min_area)
        ff.addRow("Min Circularity:", self.spn_min_circ)
        ff.addRow("Min Confidence:", self.spn_min_conf)
        btn_vis = QPushButton("Apply Detection Parameters")
        btn_vis.setObjectName("PrimaryBtn")
        btn_vis.clicked.connect(self._apply_vision_params)
        ff.addRow(btn_vis)
        left.addWidget(filt_grp)

        main_row.addLayout(left, stretch=1)

        # Right column: Live mask preview + Kalman tuning
        right = QVBoxLayout()
        mask_frame = QFrame()
        mask_frame.setObjectName("SubPanel")
        ml = QVBoxLayout(mask_frame)
        mtitle = QLabel("LIVE BINARY SEGMENTATION MASK (POST-MORPHOLOGY)")
        mtitle.setStyleSheet(f"font-size: 10.5px; font-weight: 700; color: {PALETTE['cyan']};")
        ml.addWidget(mtitle)
        self.lbl_mask = QLabel("No Mask Yet")
        self.lbl_mask.setAlignment(Qt.AlignCenter)
        self.lbl_mask.setMinimumSize(360, 210)
        self.lbl_mask.setStyleSheet("background-color: #05080d; border: 1px solid #1e2d45; color: #64748b;")
        ml.addWidget(self.lbl_mask, stretch=1)
        self.lbl_det_stats = QLabel("Candidates: 0  |  Threshold V: —  |  Kalman Trace(P): —")
        self.lbl_det_stats.setStyleSheet(f"font-family: Consolas, monospace; font-size: 11px; color: {PALETTE['text_secondary']};")
        ml.addWidget(self.lbl_det_stats)
        right.addWidget(mask_frame, stretch=2)

        kf_grp = QGroupBox("KALMAN FILTER & LOCK CONDITIONS")
        kf_f = QFormLayout(kf_grp)
        kf = config["kalman"]
        self.spn_q = QDoubleSpinBox()
        self.spn_q.setRange(0.5, 200.0)
        self.spn_q.setValue(float(kf.get("process_noise", 18.0)))
        self.spn_r = QDoubleSpinBox()
        self.spn_r.setRange(0.2, 50.0)
        self.spn_r.setValue(float(kf.get("measurement_noise", 3.5)))
        self.spn_gate = QDoubleSpinBox()
        self.spn_gate.setRange(30.0, 500.0)
        self.spn_gate.setValue(float(kf.get("association_gate_px", 180.0)))
        self.spn_lock_err = QDoubleSpinBox()
        self.spn_lock_err.setRange(0.1, 8.0)
        self.spn_lock_err.setSingleStep(0.1)
        self.spn_lock_err.setSuffix("°")
        self.spn_lock_err.setValue(float(kf.get("lock_error_deg", 1.25)))
        self.spn_max_pred = QSpinBox()
        self.spn_max_pred.setRange(3, 90)
        self.spn_max_pred.setValue(int(kf.get("max_predict_frames", 22)))

        kf_f.addRow("Process Noise (Q):", self.spn_q)
        kf_f.addRow("Measurement Noise (R):", self.spn_r)
        kf_f.addRow("Association Gate (px):", self.spn_gate)
        kf_f.addRow("Lock Error Threshold:", self.spn_lock_err)
        kf_f.addRow("Max Predict Frames:", self.spn_max_pred)
        btn_kf = QPushButton("Apply Kalman Parameters")
        btn_kf.setObjectName("PrimaryBtn")
        btn_kf.clicked.connect(self._apply_kalman_params)
        kf_f.addRow(btn_kf)
        right.addWidget(kf_grp, stretch=1)

        main_row.addLayout(right, stretch=1)
        layout.addLayout(main_row, stretch=1)

    def _on_profile_changed(self, profile: str) -> None:
        p = DEFAULT_HSV_PROFILES.get(profile.upper(), DEFAULT_HSV_PROFILES["GREEN"])
        self.sld_h_low.set_value(p["h_low"], emit=False)
        self.sld_h_high.set_value(p["h_high"], emit=False)
        self.sld_s_low.set_value(p["s_low"], emit=False)
        self.sld_v_low.set_value(p["v_low"], emit=False)
        self.callbacks["on_config_update"]({"vision": {"color_profile": profile, "hsv_override": None}})

    def _apply_hsv_override(self, _val: float) -> None:
        profile = self.combo_profile.currentText()
        base = dict(DEFAULT_HSV_PROFILES.get(profile, DEFAULT_HSV_PROFILES["GREEN"]))
        base.update(
            {
                "h_low": int(self.sld_h_low.value()),
                "h_high": int(self.sld_h_high.value()),
                "s_low": int(self.sld_s_low.value()),
                "v_low": int(self.sld_v_low.value()),
            }
        )
        self.callbacks["on_config_update"]({"vision": {"hsv_override": base}})

    def _apply_vision_params(self) -> None:
        self.callbacks["on_config_update"](
            {
                "vision": {
                    "gaussian_kernel": int(self.spn_gauss.value()),
                    "min_contour_area": float(self.spn_min_area.value()),
                    "min_circularity": float(self.spn_min_circ.value()),
                    "min_confidence": float(self.spn_min_conf.value()),
                    "adaptive_brightness": self.chk_adaptive.isChecked(),
                }
            }
        )

    def _apply_kalman_params(self) -> None:
        self.callbacks["on_config_update"](
            {
                "kalman": {
                    "process_noise": float(self.spn_q.value()),
                    "measurement_noise": float(self.spn_r.value()),
                    "association_gate_px": float(self.spn_gate.value()),
                    "lock_error_deg": float(self.spn_lock_err.value()),
                    "max_predict_frames": int(self.spn_max_pred.value()),
                }
            }
        )

    def update_from_frame(self, out: FrameOutput) -> None:
        if out.mask_frame is not None:
            mw, mh = max(220, self.lbl_mask.width() - 4), max(150, self.lbl_mask.height() - 4)
            self.lbl_mask.setPixmap(bgr_to_qpixmap(out.mask_frame, mw, mh))
        d = out.tracking.detection
        snap = out.tracking.tracker
        self.lbl_det_stats.setText(
            f"Candidates: {len(d.candidates)}  |  Mean V: {d.mean_brightness:.1f}  |  "
            f"Thresh V: {d.threshold_v_used}  |  State: {snap.state}  |  Tr(P): {snap.covariance_trace:.1f}"
        )
