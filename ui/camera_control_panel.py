"""Camera Control & PID Controller configuration panel."""

from __future__ import annotations

from typing import Any, Callable, Dict

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.simulation_engine import FrameOutput
from ui.components import LabeledSlider, SectionHeader
from ui.theme import PALETTE


class CameraControlPanel(QWidget):
    """Manual/autonomous virtual gimbal control, optical FOV config, and live PID tuning."""

    def __init__(self, config: Dict[str, Any], callbacks: Dict[str, Callable], parent=None):
        super().__init__(parent)
        self.callbacks = callbacks
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        layout.addWidget(
            SectionHeader(
                "Camera & PID Gimbal Control",
                "Switch between Manual and Autonomous modes, jog the virtual pan-tilt platform, and tune PID gains live.",
            )
        )

        top_row = QHBoxLayout()
        top_row.setSpacing(12)

        # Operating Mode & Manual Gimbal Steering
        gimbal_grp = QGroupBox("PAN-TILT GIMBAL CONTROL")
        gl = QVBoxLayout(gimbal_grp)

        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("Operating Mode:"))
        self.combo_mode = QComboBox()
        self.combo_mode.addItems(["AUTONOMOUS", "MANUAL"])
        self.combo_mode.setCurrentText(config["camera"].get("mode", "AUTONOMOUS"))
        self.combo_mode.currentTextChanged.connect(self._apply_camera)
        mode_row.addWidget(self.combo_mode)
        mode_row.addStretch()
        gl.addLayout(mode_row)

        self.sld_pan = LabeledSlider("Manual Pan Angle", -90, 90, config["camera"]["initial_pan_deg"], scale=2.0, suffix="°", decimals=1, on_change=self._manual_angle_changed)
        self.sld_tilt = LabeledSlider("Manual Tilt Angle", -45, 45, config["camera"]["initial_tilt_deg"], scale=2.0, suffix="°", decimals=1, on_change=self._manual_angle_changed)
        gl.addWidget(self.sld_pan)
        gl.addWidget(self.sld_tilt)

        # Directional jog pad
        pad = QGridLayout()
        b_up = QPushButton("▲ Tilt +2°")
        b_dn = QPushButton("▼ Tilt -2°")
        b_lt = QPushButton("◄ Pan -2°")
        b_rt = QPushButton("► Pan +2°")
        b_ctr = QPushButton("Center (0°, 0°)")
        b_up.clicked.connect(lambda: self._jog(0.0, 2.0))
        b_dn.clicked.connect(lambda: self._jog(0.0, -2.0))
        b_lt.clicked.connect(lambda: self._jog(-2.0, 0.0))
        b_rt.clicked.connect(lambda: self._jog(2.0, 0.0))
        b_ctr.clicked.connect(lambda: self.callbacks["on_set_camera_angles"](0.0, 0.0))
        pad.addWidget(b_up, 0, 1)
        pad.addWidget(b_lt, 1, 0)
        pad.addWidget(b_ctr, 1, 1)
        pad.addWidget(b_rt, 1, 2)
        pad.addWidget(b_dn, 2, 1)
        gl.addLayout(pad)
        top_row.addWidget(gimbal_grp, stretch=1)

        # Camera Optical Parameters
        opt_grp = QGroupBox("OPTICAL & MECHANICAL PARAMETERS")
        fl = QFormLayout(opt_grp)
        cam = config["camera"]
        sim = config["simulation"]

        self.combo_res = QComboBox()
        self.combo_res.addItems(["1280 x 720", "960 x 540", "640 x 360", "1920 x 1080"])
        self.combo_res.setCurrentText(f"{sim['resolution_width']} x {sim['resolution_height']}")

        self.spn_hfov = self._dbl(cam["hfov_deg"], 5.0, 90.0, 1.0, "°")
        self.spn_vfov = self._dbl(cam["vfov_deg"], 5.0, 75.0, 1.0, "°")
        self.spn_pan_lim = self._dbl(cam["pan_max_deg"], 15.0, 120.0, 5.0, "°")
        self.spn_tilt_lim = self._dbl(cam["tilt_max_deg"], 10.0, 80.0, 5.0, "°")
        self.spn_pan_spd = self._dbl(cam["max_pan_speed_deg_s"], 5.0, 180.0, 5.0, " °/s")
        self.spn_tilt_spd = self._dbl(cam["max_tilt_speed_deg_s"], 5.0, 150.0, 5.0, " °/s")
        self.spn_fps = self._dbl(sim["target_fps"], 5.0, 60.0, 5.0, " FPS")

        fl.addRow("Resolution (applies on Reset):", self.combo_res)
        fl.addRow("Target Frame Rate:", self.spn_fps)
        fl.addRow("Horizontal FOV:", self.spn_hfov)
        fl.addRow("Vertical FOV:", self.spn_vfov)
        fl.addRow("Pan Limit (±):", self.spn_pan_lim)
        fl.addRow("Tilt Limit (±):", self.spn_tilt_lim)
        fl.addRow("Max Pan Speed:", self.spn_pan_spd)
        fl.addRow("Max Tilt Speed:", self.spn_tilt_spd)

        btn_apply_cam = QPushButton("Apply Camera Settings")
        btn_apply_cam.setObjectName("PrimaryBtn")
        btn_apply_cam.clicked.connect(self._apply_camera)
        fl.addRow(btn_apply_cam)
        top_row.addWidget(opt_grp, stretch=1)
        layout.addLayout(top_row)

        # PID Gains & Live Telemetry
        pid_grp = QGroupBox("AUTONOMOUS PID CONTROLLER TUNING & LIVE TELEMETRY")
        pid_row = QHBoxLayout(pid_grp)

        p_form = QFormLayout()
        pid = config["pid"]
        self.spn_pan_kp = self._dbl(pid["pan_kp"], 0.0, 15.0, 0.1, "")
        self.spn_pan_ki = self._dbl(pid["pan_ki"], 0.0, 5.0, 0.05, "")
        self.spn_pan_kd = self._dbl(pid["pan_kd"], 0.0, 5.0, 0.02, "")
        p_form.addRow("Pan Kp:", self.spn_pan_kp)
        p_form.addRow("Pan Ki:", self.spn_pan_ki)
        p_form.addRow("Pan Kd:", self.spn_pan_kd)
        pid_row.addLayout(p_form)

        t_form = QFormLayout()
        self.spn_tilt_kp = self._dbl(pid["tilt_kp"], 0.0, 15.0, 0.1, "")
        self.spn_tilt_ki = self._dbl(pid["tilt_ki"], 0.0, 5.0, 0.05, "")
        self.spn_tilt_kd = self._dbl(pid["tilt_kd"], 0.0, 5.0, 0.02, "")
        t_form.addRow("Tilt Kp:", self.spn_tilt_kp)
        t_form.addRow("Tilt Ki:", self.spn_tilt_ki)
        t_form.addRow("Tilt Kd:", self.spn_tilt_kd)
        pid_row.addLayout(t_form)

        c_form = QFormLayout()
        self.spn_deadband = self._dbl(pid["deadband_deg"], 0.0, 2.0, 0.02, "°")
        self.spn_int_lim = self._dbl(pid["integral_limit"], 1.0, 100.0, 2.0, "")
        btn_apply_pid = QPushButton("Apply PID Gains")
        btn_apply_pid.setObjectName("PrimaryBtn")
        btn_apply_pid.clicked.connect(self._apply_pid)
        btn_reset_pid = QPushButton("Reset PID Integrator")
        btn_reset_pid.clicked.connect(lambda: self.callbacks["on_reset_pid"]())
        c_form.addRow("Deadband:", self.spn_deadband)
        c_form.addRow("Anti-Windup Limit:", self.spn_int_lim)
        c_form.addRow(btn_apply_pid)
        c_form.addRow(btn_reset_pid)
        pid_row.addLayout(c_form)

        self.lbl_pid_live = QLabel("PAN  P: +0.00  I: +0.00  D: +0.00  CMD: +0.00 °/s\nTILT P: +0.00  I: +0.00  D: +0.00  CMD: +0.00 °/s\nERR  Pan: +0.00°  Tilt: +0.00°  Total: 0.00°")
        self.lbl_pid_live.setAlignment(Qt.AlignVCenter)
        self.lbl_pid_live.setStyleSheet(f"font-family: Consolas, monospace; font-size: 11.5px; color: {PALETTE['cyan']}; padding: 10px;")
        pid_row.addWidget(self.lbl_pid_live, stretch=1)

        layout.addWidget(pid_grp)
        layout.addStretch()

    @staticmethod
    def _dbl(val: float, lo: float, hi: float, step: float, suffix: str) -> QDoubleSpinBox:
        sp = QDoubleSpinBox()
        sp.setRange(lo, hi)
        sp.setSingleStep(step)
        sp.setDecimals(2)
        sp.setValue(float(val))
        if suffix:
            sp.setSuffix(suffix)
        return sp

    def _jog(self, d_pan: float, d_tilt: float) -> None:
        if self.combo_mode.currentText() != "MANUAL":
            self.combo_mode.setCurrentText("MANUAL")
        self.callbacks["on_jog_camera"](d_pan, d_tilt)

    def _manual_angle_changed(self, _val: float) -> None:
        if self.combo_mode.currentText() == "MANUAL":
            self.callbacks["on_set_camera_angles"](self.sld_pan.value(), self.sld_tilt.value())

    def _apply_camera(self) -> None:
        parts = self.combo_res.currentText().split("x")
        w, h = int(parts[0].strip()), int(parts[1].strip())
        updates = {
            "simulation": {"resolution_width": w, "resolution_height": h, "target_fps": self.spn_fps.value()},
            "camera": {
                "mode": self.combo_mode.currentText(),
                "hfov_deg": self.spn_hfov.value(),
                "vfov_deg": self.spn_vfov.value(),
                "pan_min_deg": -self.spn_pan_lim.value(),
                "pan_max_deg": self.spn_pan_lim.value(),
                "tilt_min_deg": -self.spn_tilt_lim.value(),
                "tilt_max_deg": self.spn_tilt_lim.value(),
                "max_pan_speed_deg_s": self.spn_pan_spd.value(),
                "max_tilt_speed_deg_s": self.spn_tilt_spd.value(),
            },
        }
        self.callbacks["on_config_update"](updates)

    def _apply_pid(self) -> None:
        updates = {
            "pid": {
                "pan_kp": self.spn_pan_kp.value(),
                "pan_ki": self.spn_pan_ki.value(),
                "pan_kd": self.spn_pan_kd.value(),
                "tilt_kp": self.spn_tilt_kp.value(),
                "tilt_ki": self.spn_tilt_ki.value(),
                "tilt_kd": self.spn_tilt_kd.value(),
                "deadband_deg": self.spn_deadband.value(),
                "integral_limit": self.spn_int_lim.value(),
            }
        }
        self.callbacks["on_config_update"](updates)

    def update_from_frame(self, out: FrameOutput) -> None:
        pt = out.tracking.pid_telemetry
        self.lbl_pid_live.setText(
            f"PAN  P: {pt['pan_p']:+6.2f}  I: {pt['pan_i']:+6.2f}  D: {pt['pan_d']:+6.2f}  CMD: {pt['pan_cmd_deg_s']:+6.2f} °/s\n"
            f"TILT P: {pt['tilt_p']:+6.2f}  I: {pt['tilt_i']:+6.2f}  D: {pt['tilt_d']:+6.2f}  CMD: {pt['tilt_cmd_deg_s']:+6.2f} °/s\n"
            f"ERR  Pan: {out.tracking.pan_error_deg:+6.2f}°  Tilt: {out.tracking.tilt_error_deg:+6.2f}°  Total: {out.tracking.total_error_deg:5.2f}°"
        )
        if out.camera_state["mode"] == "AUTONOMOUS":
            self.sld_pan.set_value(out.camera_state["pan_deg"], emit=False)
            self.sld_tilt.set_value(out.camera_state["tilt_deg"], emit=False)
