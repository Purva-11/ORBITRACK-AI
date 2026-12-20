"""Environmental disturbance configuration panel with presets and independent controls."""

from __future__ import annotations

from typing import Any, Callable, Dict

from PySide6.QtWidgets import (
    QCheckBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from config.config_manager import DISTURBANCE_PRESETS
from ui.components import LabeledSlider, SectionHeader, StatusBadge
from ui.theme import PALETTE


class DisturbancePanel(QWidget):
    """Configures atmospheric turbulence, platform vibration, camera motion, and sensor noise."""

    def __init__(self, config: Dict[str, Any], callbacks: Dict[str, Callable], parent=None):
        super().__init__(parent)
        self.callbacks = callbacks
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        hdr = QHBoxLayout()
        hdr.addWidget(
            SectionHeader(
                "Environmental Disturbance Configuration",
                "All disturbances act directly on the rendered camera feed, beacon optics, or physical gimbal orientation.",
            )
        )
        hdr.addStretch()
        self.badge_preset = StatusBadge("PRESET: STABLE", PALETTE["green"])
        hdr.addWidget(self.badge_preset)
        layout.addLayout(hdr)

        # Preset buttons row
        preset_grp = QGroupBox("QUICK ENVIRONMENT PRESETS")
        pl = QHBoxLayout(preset_grp)
        for name, label, obj in [
            ("STABLE", "Stable Environment", "SuccessBtn"),
            ("MODERATE", "Moderate Disturbance", "WarningBtn"),
            ("SEVERE", "Severe Disturbance", "DangerBtn"),
        ]:
            btn = QPushButton(label)
            btn.setObjectName(obj)
            btn.clicked.connect(lambda _=False, n=name: self.apply_preset(n))
            pl.addWidget(btn)
        btn_occ = QPushButton("Force 1s Occlusion")
        btn_kick = QPushButton("Inject Gimbal Kick")
        btn_occ.clicked.connect(lambda: self.callbacks["on_trigger_occlusion"]())
        btn_kick.clicked.connect(lambda: self.callbacks["on_inject_kick"]())
        pl.addSpacing(16)
        pl.addWidget(btn_occ)
        pl.addWidget(btn_kick)
        pl.addStretch()
        layout.addWidget(preset_grp)

        # 2x2 independent disturbance cards
        row1 = QHBoxLayout()
        row1.setSpacing(12)

        # A. Atmospheric turbulence
        atm_grp = QGroupBox("A. ATMOSPHERIC TURBULENCE")
        al = QVBoxLayout(atm_grp)
        self.chk_atm = QCheckBox("Enable Atmospheric Turbulence")
        self.sld_atm = LabeledSlider("Turbulence Intensity", 0.0, 1.0, 0.0, scale=100.0, suffix="%", on_change=lambda _: self._emit_custom())
        self.sld_atm_jit = LabeledSlider("Beam Wander Jitter", 0.0, 10.0, 0.0, scale=10.0, suffix=" px", decimals=1, on_change=lambda _: self._emit_custom())
        self.sld_atm_scint = LabeledSlider("Scintillation (Brightness Flicker)", 0.0, 1.0, 0.0, scale=100.0, suffix="%", on_change=lambda _: self._emit_custom())
        self.chk_atm.toggled.connect(lambda _: self._emit_custom())
        for w in (self.chk_atm, self.sld_atm, self.sld_atm_jit, self.sld_atm_scint):
            al.addWidget(w)
        row1.addWidget(atm_grp)

        # B. Platform vibrations
        vib_grp = QGroupBox("B. PLATFORM VIBRATIONS")
        vl = QVBoxLayout(vib_grp)
        self.chk_vib = QCheckBox("Enable Platform Vibrations")
        self.sld_vib = LabeledSlider("Vibration Intensity", 0.0, 1.0, 0.0, scale=100.0, suffix="%", on_change=lambda _: self._emit_custom())
        self.sld_vib_amp = LabeledSlider("Sinusoidal Amplitude", 0.0, 1.5, 0.0, scale=100.0, suffix="°", decimals=2, on_change=lambda _: self._emit_custom())
        self.sld_vib_freq = LabeledSlider("Vibration Frequency", 0.5, 15.0, 4.0, scale=10.0, suffix=" Hz", decimals=1, on_change=lambda _: self._emit_custom())
        self.chk_vib.toggled.connect(lambda _: self._emit_custom())
        for w in (self.chk_vib, self.sld_vib, self.sld_vib_amp, self.sld_vib_freq):
            vl.addWidget(w)
        row1.addWidget(vib_grp)
        layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(12)

        # C. Camera motion disturbances
        mot_grp = QGroupBox("C. CAMERA MOTION DISTURBANCES")
        ml = QVBoxLayout(mot_grp)
        self.chk_mot = QCheckBox("Enable Camera Motion Disturbances")
        self.sld_mot = LabeledSlider("Motion Intensity", 0.0, 1.0, 0.0, scale=100.0, suffix="%", on_change=lambda _: self._emit_custom())
        self.sld_mot_drift = LabeledSlider("Platform Drift Rate", 0.0, 2.5, 0.0, scale=100.0, suffix=" °/s", decimals=2, on_change=lambda _: self._emit_custom())
        self.sld_mot_step = LabeledSlider("Sudden Step Magnitude", 0.0, 5.0, 0.0, scale=10.0, suffix="°", decimals=1, on_change=lambda _: self._emit_custom())
        self.chk_mot.toggled.connect(lambda _: self._emit_custom())
        for w in (self.chk_mot, self.sld_mot, self.sld_mot_drift, self.sld_mot_step):
            ml.addWidget(w)
        row2.addWidget(mot_grp)

        # D. Sensor and image noise
        noi_grp = QGroupBox("D. SENSOR & IMAGE NOISE")
        nl = QVBoxLayout(noi_grp)
        self.chk_noi = QCheckBox("Enable Sensor & Image Noise")
        self.sld_noi = LabeledSlider("Noise Intensity", 0.0, 1.0, 0.0, scale=100.0, suffix="%", on_change=lambda _: self._emit_custom())
        self.sld_noi_gauss = LabeledSlider("Gaussian Readout Sigma", 0.0, 40.0, 0.0, scale=2.0, suffix=" DN", decimals=1, on_change=lambda _: self._emit_custom())
        self.sld_noi_occ = LabeledSlider("Occlusion Probability / Frame", 0.0, 0.05, 0.0, scale=1000.0, suffix="%", decimals=2, on_change=lambda _: self._emit_custom())
        self.chk_noi.toggled.connect(lambda _: self._emit_custom())
        for w in (self.chk_noi, self.sld_noi, self.sld_noi_gauss, self.sld_noi_occ):
            nl.addWidget(w)
        row2.addWidget(noi_grp)
        layout.addLayout(row2)

        note = QLabel(
            "Note: Changing any individual toggle or slider automatically switches the active profile to CUSTOM and updates the running simulation immediately."
        )
        note.setStyleSheet(f"font-size: 11px; color: {PALETTE['text_muted']};")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch()

        self.sync_from_config(config["disturbances"])

    def sync_from_config(self, dist: Dict[str, Any]) -> None:
        preset = str(dist.get("preset", "STABLE")).upper()
        p_col = {"STABLE": PALETTE["green"], "MODERATE": PALETTE["amber"], "SEVERE": PALETTE["red"]}.get(preset, PALETTE["cyan"])
        self.badge_preset.set_status(f"PRESET: {preset}", p_col)

        widgets_to_block = [
            self.chk_atm, self.chk_vib, self.chk_mot, self.chk_noi,
        ]
        for w in widgets_to_block:
            w.blockSignals(True)

        atm = dist.get("atmospheric", {})
        self.chk_atm.setChecked(bool(atm.get("enabled", False)))
        self.sld_atm.set_value(float(atm.get("intensity", 0.0)))
        self.sld_atm_jit.set_value(float(atm.get("jitter_px", 0.0)))
        self.sld_atm_scint.set_value(float(atm.get("scintillation", 0.0)))

        vib = dist.get("vibration", {})
        self.chk_vib.setChecked(bool(vib.get("enabled", False)))
        self.sld_vib.set_value(float(vib.get("intensity", 0.0)))
        self.sld_vib_amp.set_value(float(vib.get("amplitude_deg", 0.0)))
        self.sld_vib_freq.set_value(float(vib.get("frequency_hz", 4.0)))

        mot = dist.get("camera_motion", {})
        self.chk_mot.setChecked(bool(mot.get("enabled", False)))
        self.sld_mot.set_value(float(mot.get("intensity", 0.0)))
        self.sld_mot_drift.set_value(float(mot.get("drift_deg_s", 0.0)))
        self.sld_mot_step.set_value(float(mot.get("sudden_step_deg", 0.0)))

        noi = dist.get("sensor_noise", {})
        self.chk_noi.setChecked(bool(noi.get("enabled", False)))
        self.sld_noi.set_value(float(noi.get("intensity", 0.0)))
        self.sld_noi_gauss.set_value(float(noi.get("gaussian_sigma", 0.0)))
        self.sld_noi_occ.set_value(float(noi.get("occlusion_prob", 0.0)))

        for w in widgets_to_block:
            w.blockSignals(False)

    def apply_preset(self, preset_name: str) -> None:
        dist = DISTURBANCE_PRESETS[preset_name.upper()]
        self.sync_from_config(dist)
        self.callbacks["on_config_update"]({"disturbances": dist})

    def _emit_custom(self) -> None:
        dist = {
            "preset": "CUSTOM",
            "atmospheric": {
                "enabled": self.chk_atm.isChecked(),
                "intensity": self.sld_atm.value(),
                "jitter_px": self.sld_atm_jit.value(),
                "blur_strength": self.sld_atm.value() * 0.85,
                "scintillation": self.sld_atm_scint.value(),
                "warp_strength": self.sld_atm.value() * 0.8,
            },
            "vibration": {
                "enabled": self.chk_vib.isChecked(),
                "intensity": self.sld_vib.value(),
                "amplitude_deg": self.sld_vib_amp.value(),
                "frequency_hz": self.sld_vib_freq.value(),
                "random_jitter_deg": self.sld_vib.value() * 0.3,
                "impulse_prob": self.sld_vib.value() * 0.025,
                "impulse_deg": self.sld_vib.value() * 2.0,
            },
            "camera_motion": {
                "enabled": self.chk_mot.isChecked(),
                "intensity": self.sld_mot.value(),
                "drift_deg_s": self.sld_mot_drift.value(),
                "sudden_step_prob": self.sld_mot.value() * 0.015,
                "sudden_step_deg": self.sld_mot_step.value(),
            },
            "sensor_noise": {
                "enabled": self.chk_noi.isChecked(),
                "intensity": self.sld_noi.value(),
                "gaussian_sigma": self.sld_noi_gauss.value(),
                "salt_pepper_ratio": self.sld_noi.value() * 0.006,
                "brightness_fluctuation": self.sld_noi.value() * 0.25,
                "occlusion_prob": self.sld_noi_occ.value(),
                "occlusion_duration_s": 0.45,
            },
        }
        self.badge_preset.set_status("PRESET: CUSTOM", PALETTE["cyan"])
        self.callbacks["on_config_update"]({"disturbances": dist})
