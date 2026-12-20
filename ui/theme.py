"""Aerospace mission-control dark QSS theme for ORBITRACK AI."""

PALETTE = {
    "bg_root": "#090e17",
    "bg_sidebar": "#0d1422",
    "bg_panel": "#111a2b",
    "bg_card": "#152035",
    "bg_input": "#0f1726",
    "border": "#22314d",
    "border_active": "#2f9fd9",
    "text_primary": "#e6edf7",
    "text_secondary": "#93a4bd",
    "text_muted": "#64748b",
    "cyan": "#38bdf8",
    "blue": "#3b82f6",
    "green": "#22c55e",
    "amber": "#f59e0b",
    "red": "#ef4444",
}

STATE_HEX_COLORS = {
    "SEARCHING": "#38bdf8",
    "ACQUIRING": "#f59e0b",
    "TRACKING": "#22c55e",
    "PREDICTING": "#fbbf24",
    "TARGET LOST": "#ef4444",
    "REACQUIRING": "#0ea5e9",
}

MISSION_CONTROL_QSS = f"""
* {{
    font-family: "Segoe UI", "Inter", "Arial", sans-serif;
    color: {PALETTE['text_primary']};
}}
QMainWindow, QWidget#RootWindow {{
    background-color: {PALETTE['bg_root']};
}}
QWidget {{
    background-color: transparent;
}}
QFrame#Sidebar {{
    background-color: {PALETTE['bg_sidebar']};
    border-right: 1px solid {PALETTE['border']};
}}
QFrame#TopBar {{
    background-color: {PALETTE['bg_sidebar']};
    border-bottom: 1px solid {PALETTE['border']};
}}
QFrame#Card, QFrame#Panel {{
    background-color: {PALETTE['bg_card']};
    border: 1px solid {PALETTE['border']};
    border-radius: 6px;
}}
QFrame#SubPanel {{
    background-color: {PALETTE['bg_panel']};
    border: 1px solid {PALETTE['border']};
    border-radius: 6px;
}}
QGroupBox {{
    background-color: {PALETTE['bg_card']};
    border: 1px solid {PALETTE['border']};
    border-radius: 6px;
    margin-top: 12px;
    padding: 12px 10px 10px 10px;
    font-weight: 600;
    font-size: 12px;
    color: {PALETTE['cyan']};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: {PALETTE['cyan']};
    letter-spacing: 0.5px;
}}
QPushButton {{
    background-color: #1b2a44;
    border: 1px solid {PALETTE['border']};
    border-radius: 4px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: 600;
    color: {PALETTE['text_primary']};
}}
QPushButton:hover {{
    background-color: #243656;
    border-color: {PALETTE['cyan']};
}}
QPushButton:pressed {{
    background-color: #152238;
}}
QPushButton:disabled {{
    background-color: #121a28;
    color: {PALETTE['text_muted']};
    border-color: #1c273c;
}}
QPushButton#PrimaryBtn {{
    background-color: #0e6ca8;
    border: 1px solid {PALETTE['cyan']};
    color: #ffffff;
}}
QPushButton#PrimaryBtn:hover {{
    background-color: #1280c7;
}}
QPushButton#SuccessBtn {{
    background-color: #14532d;
    border: 1px solid {PALETTE['green']};
    color: #dcfce7;
}}
QPushButton#SuccessBtn:hover {{
    background-color: #166534;
}}
QPushButton#WarningBtn {{
    background-color: #78350f;
    border: 1px solid {PALETTE['amber']};
    color: #fef3c7;
}}
QPushButton#WarningBtn:hover {{
    background-color: #92400e;
}}
QPushButton#DangerBtn {{
    background-color: #7f1d1d;
    border: 1px solid {PALETTE['red']};
    color: #fee2e2;
}}
QPushButton#DangerBtn:hover {{
    background-color: #991b1b;
}}
QPushButton#NavBtn {{
    background-color: transparent;
    border: 1px solid transparent;
    border-left: 3px solid transparent;
    border-radius: 0px;
    text-align: left;
    padding: 10px 14px;
    font-size: 12.5px;
    font-weight: 500;
    color: {PALETTE['text_secondary']};
}}
QPushButton#NavBtn:hover {{
    background-color: #152035;
    color: {PALETTE['text_primary']};
}}
QPushButton#NavBtn:checked {{
    background-color: #16243d;
    border-left: 3px solid {PALETTE['cyan']};
    color: {PALETTE['cyan']};
    font-weight: 600;
}}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit {{
    background-color: {PALETTE['bg_input']};
    border: 1px solid {PALETTE['border']};
    border-radius: 4px;
    padding: 5px 8px;
    font-size: 12px;
    color: {PALETTE['text_primary']};
    selection-background-color: #0e6ca8;
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border-color: {PALETTE['cyan']};
}}
QComboBox QAbstractItemView {{
    background-color: {PALETTE['bg_card']};
    border: 1px solid {PALETTE['border']};
    selection-background-color: #0e6ca8;
    color: {PALETTE['text_primary']};
}}
QSlider::groove:horizontal {{
    border: 1px solid {PALETTE['border']};
    height: 6px;
    background: {PALETTE['bg_input']};
    border-radius: 3px;
}}
QSlider::sub-page:horizontal {{
    background: {PALETTE['cyan']};
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: #e6edf7;
    border: 2px solid {PALETTE['cyan']};
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}}
QCheckBox {{
    spacing: 7px;
    font-size: 12px;
    color: {PALETTE['text_primary']};
}}
QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border-radius: 3px;
    border: 1px solid {PALETTE['border']};
    background-color: {PALETTE['bg_input']};
}}
QCheckBox::indicator:checked {{
    background-color: {PALETTE['cyan']};
    border-color: {PALETTE['cyan']};
}}
QTableWidget {{
    background-color: {PALETTE['bg_panel']};
    alternate-background-color: #142034;
    border: 1px solid {PALETTE['border']};
    border-radius: 4px;
    gridline-color: #1d2b44;
    font-size: 11.5px;
    selection-background-color: #0e4a73;
}}
QHeaderView::section {{
    background-color: #0d1626;
    color: {PALETTE['cyan']};
    border: none;
    border-bottom: 1px solid {PALETTE['border']};
    border-right: 1px solid #1c2a42;
    padding: 6px 8px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.4px;
}}
QScrollArea {{
    border: none;
    background-color: transparent;
}}
QScrollBar:vertical {{
    background: {PALETTE['bg_root']};
    width: 8px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical {{
    background: #2a3c5e;
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: {PALETTE['cyan']};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QStatusBar {{
    background-color: {PALETTE['bg_sidebar']};
    border-top: 1px solid {PALETTE['border']};
    color: {PALETTE['text_secondary']};
    font-size: 11px;
}}
"""
