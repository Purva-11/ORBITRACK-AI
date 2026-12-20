"""Reusable aerospace mission-control UI components and image conversion helpers."""

from __future__ import annotations

from typing import Callable, Optional

import cv2
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ui.theme import PALETTE


def bgr_to_qpixmap(bgr_frame: np.ndarray, max_width: Optional[int] = None, max_height: Optional[int] = None) -> QPixmap:
    """Convert an OpenCV BGR uint8 frame to a scaled QPixmap cleanly."""
    if bgr_frame is None or bgr_frame.size == 0:
        return QPixmap()
    if bgr_frame.ndim == 2:
        rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_GRAY2RGB)
    else:
        rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
    h, w, ch = rgb.shape
    bytes_per_line = ch * w
    # Copy buffer so QImage owns memory safely
    qimg = QImage(rgb.data, w, h, bytes_per_line, QImage.Format_RGB888).copy()
    pm = QPixmap.fromImage(qimg)
    if max_width and max_height and max_width > 10 and max_height > 10:
        return pm.scaled(max_width, max_height, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    return pm


class TelemetryCard(QFrame):
    """Compact aerospace KPI readout card."""

    def __init__(self, title: str, initial_value: str = "—", unit: str = "", accent: str = "#38bdf8", parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.setMinimumHeight(76)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 9, 12, 9)
        layout.setSpacing(3)

        self.title_label = QLabel(title.upper())
        self.title_label.setStyleSheet(
            f"font-size: 10px; font-weight: 700; letter-spacing: 0.7px; color: {PALETTE['text_secondary']};"
        )
        layout.addWidget(self.title_label)

        val_row = QHBoxLayout()
        val_row.setSpacing(4)
        self.value_label = QLabel(initial_value)
        self.value_label.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {accent};")
        val_row.addWidget(self.value_label)

        self.unit_label = QLabel(unit)
        self.unit_label.setStyleSheet(f"font-size: 11px; color: {PALETTE['text_muted']}; padding-top: 4px;")
        val_row.addWidget(self.unit_label)
        val_row.addStretch()
        layout.addLayout(val_row)

        self.sub_label = QLabel("")
        self.sub_label.setStyleSheet(f"font-size: 10px; color: {PALETTE['text_muted']};")
        layout.addWidget(self.sub_label)

    def set_value(self, value: str, color: Optional[str] = None, subtitle: Optional[str] = None) -> None:
        self.value_label.setText(value)
        if color is not None:
            self.value_label.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {color};")
        if subtitle is not None:
            self.sub_label.setText(subtitle)


class StatusBadge(QLabel):
    """Crisp pill badge for tracking state or lock health."""

    def __init__(self, text: str = "IDLE", color: str = "#38bdf8", parent=None):
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignCenter)
        self.set_status(text, color)

    def set_status(self, text: str, color: str) -> None:
        self.setText(text)
        self.setStyleSheet(
            f"""
            QLabel {{
                background-color: #0e1828;
                color: {color};
                border: 1px solid {color};
                border-radius: 10px;
                padding: 3px 12px;
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 0.6px;
            }}
            """
        )


class SectionHeader(QWidget):
    """Consistent page title + concise subtitle block."""

    def __init__(self, title: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 4)
        layout.setSpacing(2)

        t = QLabel(title)
        t.setStyleSheet(f"font-size: 18px; font-weight: 700; color: {PALETTE['text_primary']};")
        layout.addWidget(t)

        if subtitle:
            s = QLabel(subtitle)
            s.setStyleSheet(f"font-size: 12px; color: {PALETTE['text_secondary']};")
            s.setWordWrap(True)
            layout.addWidget(s)


class LabeledSlider(QWidget):
    """Horizontal slider paired with title and live formatted value label."""

    def __init__(
        self,
        label: str,
        min_val: float,
        max_val: float,
        init_val: float,
        scale: float = 100.0,
        suffix: str = "%",
        decimals: int = 0,
        on_change: Optional[Callable[[float], None]] = None,
        parent=None,
    ):
        super().__init__(parent)
        self.scale = scale
        self.suffix = suffix
        self.decimals = decimals
        self._on_change = on_change

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(3)

        top = QHBoxLayout()
        lbl = QLabel(label)
        lbl.setStyleSheet(f"font-size: 11.5px; color: {PALETTE['text_secondary']};")
        self.val_lbl = QLabel()
        self.val_lbl.setStyleSheet(f"font-size: 11.5px; font-weight: 700; color: {PALETTE['cyan']};")
        top.addWidget(lbl)
        top.addStretch()
        top.addWidget(self.val_lbl)
        layout.addLayout(top)

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setMinimum(int(round(min_val * scale)))
        self.slider.setMaximum(int(round(max_val * scale)))
        self.slider.setValue(int(round(init_val * scale)))
        self.slider.valueChanged.connect(self._handle_change)
        layout.addWidget(self.slider)
        self._update_text(init_val)

    def _update_text(self, val: float) -> None:
        if self.suffix == "%":
            self.val_lbl.setText(f"{val * 100:.{self.decimals}f}%")
        else:
            self.val_lbl.setText(f"{val:.{self.decimals}f}{self.suffix}")

    def _handle_change(self, raw: int) -> None:
        val = raw / self.scale
        self._update_text(val)
        if self._on_change:
            self._on_change(val)

    def value(self) -> float:
        return self.slider.value() / self.scale

    def set_value(self, val: float, emit: bool = False) -> None:
        self.slider.blockSignals(not emit)
        self.slider.setValue(int(round(val * self.scale)))
        self._update_text(val)
        self.slider.blockSignals(False)
