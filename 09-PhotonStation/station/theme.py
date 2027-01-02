"""Dual-unslop refined optical instrument palette for 09-PhotonStation. Instrument traces remain independent."""

WHITE = "#FFFFFF"
PANEL = "#F6F7F9"
INK = "#111827"
MUTED = "#6B7280"
PRIMARY = "#3A6A9B"
HOVER = "#2C537A"
DOWN = "#203F61"
SELECTED = "#EEF3F8"
RAISED = "#EEF0F4"
BORDER = "#E2E5EA"
GRID = "#ECEEF2"
DISABLED = "#F3F4F6"
QUIET = "#9CA3AF"
RED = "#B91C1C"
BLUE = "#177CA0"
TEAL = "#166534"
AMBER = "#DF8139"
PATH = "#5597B9"
POINT = "#E76727"

STYLE = f"""
QWidget {{ color:{INK}; font: 13px 'Microsoft YaHei UI'; }}
QMainWindow, QStackedWidget, QFrame#canvas, QFrame#card, QFrame#bar {{ background:{WHITE}; }}
QFrame#bar {{ border-bottom:1px solid {BORDER}; }}
QFrame#side {{ background:{PANEL}; border-right:1px solid {GRID}; }}
QFrame#foot, QFrame#lower {{ background:{WHITE}; border-top:1px solid {GRID}; }}
QFrame#column {{ border-left:1px solid {GRID}; }}
QFrame#rule {{ background:{GRID}; }}
QLabel {{ background:transparent; }}
QLabel#brand {{ font:600 17px 'Microsoft YaHei UI','Segoe UI'; color:{INK}; }}
QLabel#title {{ font-weight:600; font-size:15px; color:{INK}; }}
QLabel#sub {{ color:{MUTED}; font-size:12px; }}
QLabel#metric {{ color:{MUTED}; font-size:13px; }}
QLabel#big {{ font:600 30px 'Segoe UI','Microsoft YaHei UI'; color:{INK}; }}
QLabel#number {{ font:13px 'Consolas','Segoe UI'; color:#4B5563; }}
QLabel#mono {{ font:12.5px 'Consolas'; color:{MUTED}; }}
QPushButton {{ padding:6px 12px; border-radius:8px; border:1px solid {BORDER}; background:{WHITE}; color:{INK}; }}
QPushButton:hover {{ background:#F1F3F6; color:{INK}; border-color:#CBD2D9; }}
QPushButton:pressed {{ background:#E5E7EB; color:{DOWN}; }}
QPushButton#go {{ background:{PRIMARY}; color:{WHITE}; border:1px solid {PRIMARY}; padding:8px 16px; font-weight:600; }}
QPushButton#go:hover {{ background:{HOVER}; border-color:{HOVER}; }}
QPushButton#go:pressed {{ background:{DOWN}; border-color:{DOWN}; }}
QPushButton#nav, QPushButton#link, QPushButton#tab {{ border:0; background:transparent; padding:7px 12px; border-radius:8px; color:#4B5563; }}
QPushButton#tab {{ padding:4px 10px; color:{MUTED}; font-size:12px; border-radius:6px; }}
QPushButton#link {{ color:{PRIMARY}; padding:4px 6px; }}
QPushButton#nav:hover, QPushButton#link:hover, QPushButton#tab:hover {{ background:#F1F3F6; color:{INK}; }}
QPushButton#nav:checked, QPushButton#tab:checked {{ background:{RAISED}; color:{INK}; font-weight:600; }}
QPushButton:focus {{ border:1px solid {PRIMARY}; }}
QPushButton:disabled, QPushButton#go:disabled {{ color:{QUIET}; background:{DISABLED}; border:1px solid {DISABLED}; }}
QPushButton#link:disabled {{ background:transparent; border:0; color:{QUIET}; }}
QLineEdit, QComboBox, QDoubleSpinBox {{ border:1px solid {BORDER}; background:{WHITE}; padding:5px 10px; border-radius:8px; min-height:22px; selection-background-color:{PRIMARY}; }}
QLineEdit, QDoubleSpinBox {{ font-family:'Consolas','Microsoft YaHei UI'; }}
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus {{ border:1px solid {PRIMARY}; }}
QLineEdit:disabled, QComboBox:disabled, QDoubleSpinBox:disabled {{ color:{MUTED}; background:{PANEL}; }}
QComboBox::drop-down {{ border:none; width:24px; }}
QComboBox QAbstractItemView {{ border:1px solid {BORDER}; background:{WHITE}; selection-background-color:{SELECTED}; selection-color:{PRIMARY}; }}
QTableWidget {{ background:{WHITE}; alternate-background-color:{PANEL}; border:none; selection-background-color:{SELECTED}; selection-color:{DOWN}; outline:0; }}
QHeaderView::section {{ background:{PANEL}; color:{MUTED}; padding:7px 4px; border:none; border-bottom:1px solid {GRID}; font-size:12px; }}
QTableWidget::item {{ border-bottom:1px solid {GRID}; padding:3px; }}
QScrollArea {{ border:0; background:{WHITE}; }}
QProgressBar {{ background:{GRID}; border:0; border-radius:2px; }}
QProgressBar::chunk {{ background:{PRIMARY}; border-radius:2px; }}
QSlider::groove:horizontal {{ height:3px; background:{BORDER}; border-radius:2px; }}
QSlider::sub-page:horizontal {{ background:{PRIMARY}; }}
QSlider::handle:horizontal {{ width:11px; margin:-4px 0; background:{PRIMARY}; border-radius:5px; }}
QSlider::handle:horizontal:disabled {{ background:{BORDER}; }}
QToolTip {{ color:{INK}; background:{WHITE}; border:1px solid {BORDER}; padding:6px 8px; }}
"""
