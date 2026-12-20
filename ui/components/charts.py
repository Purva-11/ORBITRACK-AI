"""Real-time Matplotlib telemetry charts embedded in PySide6."""

from __future__ import annotations

from typing import Optional

import matplotlib
matplotlib.use("QtAgg")
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from analytics.performance_metrics import PerformanceMetrics


class LiveTelemetryCharts(QWidget):
    """Six live-updating analytical charts matching ORBITRACK AI requirements."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.fig = Figure(figsize=(10.5, 6.2), facecolor="#0d1422")
        self.canvas = FigureCanvas(self.fig)
        self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        layout.addWidget(self.canvas)

        gs = self.fig.add_gridspec(3, 2, hspace=0.48, wspace=0.24, left=0.07, right=0.97, top=0.94, bottom=0.08)
        self.ax_err = self.fig.add_subplot(gs[0, 0])
        self.ax_pan = self.fig.add_subplot(gs[0, 1])
        self.ax_tilt = self.fig.add_subplot(gs[1, 0])
        self.ax_fps = self.fig.add_subplot(gs[1, 1])
        self.ax_conf = self.fig.add_subplot(gs[2, 0])
        self.ax_lock = self.fig.add_subplot(gs[2, 1])

        self._style_axes()

        # Pre-create line objects for fast live updates
        (self.line_err,) = self.ax_err.plot([], [], color="#38bdf8", linewidth=1.6, label="Angular Error")
        (self.line_err_thresh,) = self.ax_err.plot([], [], color="#f59e0b", linestyle="--", linewidth=1.0, label="Lock Limit")

        (self.line_tgt_az,) = self.ax_pan.plot([], [], color="#94a3b8", linestyle="--", linewidth=1.2, label="Target Az")
        (self.line_pan,) = self.ax_pan.plot([], [], color="#38bdf8", linewidth=1.6, label="Camera Pan")

        (self.line_tgt_el,) = self.ax_tilt.plot([], [], color="#94a3b8", linestyle="--", linewidth=1.2, label="Target El")
        (self.line_tilt,) = self.ax_tilt.plot([], [], color="#2dd4bf", linewidth=1.6, label="Camera Tilt")

        (self.line_fps,) = self.ax_fps.plot([], [], color="#a78bfa", linewidth=1.5)
        (self.line_conf,) = self.ax_conf.plot([], [], color="#22c55e", linewidth=1.5)
        (self.line_lock,) = self.ax_lock.step([], [], color="#22c55e", linewidth=1.6, where="post")

        for ax in (self.ax_err, self.ax_pan, self.ax_tilt):
            ax.legend(loc="upper right", fontsize=7.5, facecolor="#111a2b", edgecolor="#22314d", labelcolor="#cbd5e1")

    def _style_axes(self) -> None:
        titles = [
            (self.ax_err, "Tracking Error vs Time", "deg"),
            (self.ax_pan, "Pan Angle vs Target Azimuth", "deg"),
            (self.ax_tilt, "Tilt Angle vs Target Elevation", "deg"),
            (self.ax_fps, "Frame Rate (FPS) vs Time", "FPS"),
            (self.ax_conf, "Detection Confidence vs Time", "%"),
            (self.ax_lock, "Lock Status (1=Locked, 0=Unlocked)", "Lock"),
        ]
        for ax, title, ylabel in titles:
            ax.set_facecolor("#111a2b")
            ax.set_title(title, color="#e2e8f0", fontsize=9.5, fontweight="bold", pad=6)
            ax.set_ylabel(ylabel, color="#94a3b8", fontsize=8)
            ax.set_xlabel("Time (s)", color="#64748b", fontsize=7.5)
            ax.tick_params(colors="#94a3b8", labelsize=7.5)
            ax.grid(True, color="#1f2e47", linewidth=0.6, alpha=0.85)
            for spine in ax.spines.values():
                spine.set_color("#22314d")

    def update_from_metrics(self, metrics: PerformanceMetrics, lock_threshold_deg: float = 1.25) -> None:
        t = list(metrics.times_s)
        if not t:
            return
        t_min, t_max = t[0], max(t[0] + 1.0, t[-1])

        errs = list(metrics.errors_deg)
        self.line_err.set_data(t, errs)
        self.line_err_thresh.set_data([t_min, t_max], [lock_threshold_deg, lock_threshold_deg])
        self.ax_err.set_xlim(t_min, t_max)
        self.ax_err.set_ylim(0, max(2.5, max(errs, default=1.0) * 1.15))

        taz = list(metrics.target_az_history)
        pan = list(metrics.pan_history)
        self.line_tgt_az.set_data(t, taz)
        self.line_pan.set_data(t, pan)
        self.ax_pan.set_xlim(t_min, t_max)
        lo = min(min(taz, default=-5), min(pan, default=-5)) - 3
        hi = max(max(taz, default=5), max(pan, default=5)) + 3
        self.ax_pan.set_ylim(lo, hi)

        tel = list(metrics.target_el_history)
        tilt = list(metrics.tilt_history)
        self.line_tgt_el.set_data(t, tel)
        self.line_tilt.set_data(t, tilt)
        self.ax_tilt.set_xlim(t_min, t_max)
        lo = min(min(tel, default=-5), min(tilt, default=-5)) - 3
        hi = max(max(tel, default=5), max(tilt, default=5)) + 3
        self.ax_tilt.set_ylim(lo, hi)

        fps = list(metrics.fps_history)
        self.line_fps.set_data(t, fps)
        self.ax_fps.set_xlim(t_min, t_max)
        self.ax_fps.set_ylim(0, max(35.0, max(fps, default=30.0) * 1.15))

        conf = [c * 100.0 for c in metrics.conf_history]
        self.line_conf.set_data(t, conf)
        self.ax_conf.set_xlim(t_min, t_max)
        self.ax_conf.set_ylim(-4, 105)

        lock = list(metrics.lock_history)
        self.line_lock.set_data(t, lock)
        self.ax_lock.set_xlim(t_min, t_max)
        self.ax_lock.set_ylim(-0.1, 1.25)

        self.canvas.draw_idle()

    def clear_charts(self) -> None:
        for line in (
            self.line_err,
            self.line_err_thresh,
            self.line_tgt_az,
            self.line_pan,
            self.line_tgt_el,
            self.line_tilt,
            self.line_fps,
            self.line_conf,
            self.line_lock,
        ):
            line.set_data([], [])
        self.canvas.draw_idle()
