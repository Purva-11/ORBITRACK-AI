"""2D celestial pointing / FOV map showing gimbal range, camera boresight, FOV box, and targets."""

from __future__ import annotations

from typing import Any, Dict, List

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget


BEACON_QCOLORS = {
    "GREEN": QColor("#22c55e"),
    "CYAN": QColor("#22d3ee"),
    "RED": QColor("#ef4444"),
    "AMBER": QColor("#f59e0b"),
    "WHITE": QColor("#f8fafc"),
}


class SkyPointingMap(QWidget):
    """Crisp QPainter tactical azimuth-elevation sky pointing display."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(180)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.pan_min = -90.0
        self.pan_max = 90.0
        self.tilt_min = -45.0
        self.tilt_max = 45.0
        self.cam_pan = 0.0
        self.cam_tilt = 0.0
        self.hfov = 30.0
        self.vfov = 20.0
        self.is_locked = False
        self.targets: List[Dict[str, Any]] = []

    def update_state(self, camera_state: Dict[str, Any], targets: List[Dict[str, Any]], is_locked: bool) -> None:
        self.cam_pan = float(camera_state.get("effective_pan_deg", camera_state.get("pan_deg", 0.0)))
        self.cam_tilt = float(camera_state.get("effective_tilt_deg", camera_state.get("tilt_deg", 0.0)))
        self.hfov = float(camera_state.get("hfov_deg", 30.0))
        self.vfov = float(camera_state.get("vfov_deg", 20.0))
        self.targets = targets
        self.is_locked = is_locked
        self.update()

    def _to_px(self, az: float, el: float, plot: QRectF) -> QPointF:
        nx = (az - self.pan_min) / max(1.0, (self.pan_max - self.pan_min))
        ny = (self.tilt_max - el) / max(1.0, (self.tilt_max - self.tilt_min))
        return QPointF(plot.left() + nx * plot.width(), plot.top() + ny * plot.height())

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        rect = self.rect()
        p.fillRect(rect, QColor("#0d1422"))

        margin_l, margin_r, margin_t, margin_b = 38, 16, 22, 24
        plot = QRectF(margin_l, margin_t, rect.width() - margin_l - margin_r, rect.height() - margin_t - margin_b)
        if plot.width() < 40 or plot.height() < 40:
            return

        p.fillRect(plot, QColor("#0f1a2c"))
        p.setPen(QPen(QColor("#22314d"), 1))
        p.drawRect(plot)

        # Header
        p.setPen(QColor("#93a4bd"))
        p.setFont(QFont("Segoe UI", 8, QFont.Bold))
        p.drawText(margin_l, 14, "SKY POINTING MAP  (AZIMUTH / ELEVATION ENVELOPE)")

        # Grid lines
        p.setFont(QFont("Segoe UI", 7))
        grid_pen = QPen(QColor("#1c2b45"), 1, Qt.DashLine)
        for az in (-60, -30, 0, 30, 60):
            pt = self._to_px(az, 0, plot)
            p.setPen(grid_pen if az != 0 else QPen(QColor("#2c4166"), 1))
            p.drawLine(QPointF(pt.x(), plot.top()), QPointF(pt.x(), plot.bottom()))
            p.setPen(QColor("#64748b"))
            p.drawText(int(pt.x() - 14), int(plot.bottom() + 14), f"{az:+d}°")

        for el in (-30, -15, 0, 15, 30):
            pt = self._to_px(0, el, plot)
            p.setPen(grid_pen if el != 0 else QPen(QColor("#2c4166"), 1))
            p.drawLine(QPointF(plot.left(), pt.y()), QPointF(plot.right(), pt.y()))
            p.setPen(QColor("#64748b"))
            p.drawText(4, int(pt.y() + 4), f"{el:+d}°")

        # Draw target trajectories & markers
        for tgt in self.targets:
            col = BEACON_QCOLORS.get(str(tgt.get("color", "GREEN")).upper(), QColor("#22c55e"))
            hist = tgt.get("history", [])
            if len(hist) >= 2:
                pen = QPen(QColor(col.red(), col.green(), col.blue(), 110), 1.4)
                p.setPen(pen)
                for i in range(1, len(hist)):
                    p1 = self._to_px(hist[i - 1][0], hist[i - 1][1], plot)
                    p2 = self._to_px(hist[i][0], hist[i][1], plot)
                    p.drawLine(p1, p2)

            pos = self._to_px(float(tgt.get("az_deg", 0.0)), float(tgt.get("el_deg", 0.0)), plot)
            is_prim = bool(tgt.get("is_primary", False))
            r = 5.5 if is_prim else 3.8
            p.setBrush(col)
            p.setPen(QPen(QColor("#ffffff") if is_prim else col, 1.3))
            p.drawEllipse(pos, r, r)
            p.setPen(col)
            p.setFont(QFont("Segoe UI", 7, QFont.Bold if is_prim else QFont.Normal))
            p.drawText(int(pos.x() + 7), int(pos.y() + 3), str(tgt.get("id", "BCN")))

        # Draw camera FOV rectangle & boresight crosshair
        tl = self._to_px(self.cam_pan - self.hfov * 0.5, self.cam_tilt + self.vfov * 0.5, plot)
        br = self._to_px(self.cam_pan + self.hfov * 0.5, self.cam_tilt - self.vfov * 0.5, plot)
        fov_rect = QRectF(tl, br)
        fov_color = QColor("#22c55e") if self.is_locked else QColor("#38bdf8")
        p.setBrush(QColor(fov_color.red(), fov_color.green(), fov_color.blue(), 26))
        p.setPen(QPen(fov_color, 1.6))
        p.drawRect(fov_rect)

        bs = self._to_px(self.cam_pan, self.cam_tilt, plot)
        p.setPen(QPen(fov_color, 1.5))
        p.drawLine(QPointF(bs.x() - 7, bs.y()), QPointF(bs.x() + 7, bs.y()))
        p.drawLine(QPointF(bs.x(), bs.y() - 7), QPointF(bs.x(), bs.y() + 7))
