"""LZYUI palette. Instrument traces remain independent of widget colors."""

WHITE = "#FFFFFF"
PANEL = "#F4F5F7"
INK = "#2C313A"
MUTED = "#616A76"
PRIMARY = "#3A6A9B"
HOVER = "#2C537A"
DOWN = "#203F61"
SELECTED = "#ECF1F6"
BORDER = "#DCDDDE"
GRID = "#E9E9EA"
DISABLED = "#E2E3E6"
QUIET = "#787B82"
RED = "#B03636"
BLUE = "#177CA0"
TEAL = "#007F75"
AMBER = "#DF8139"
PATH = "#5597B9"
POINT = "#E76727"

STYLE = f"""
QWidget {{ color:{INK}; font: 13px 'Microsoft YaHei UI'; }}
QMainWindow, QStackedWidget, QFrame#canvas, QFrame#card, QFrame#bar {{ background:{WHITE}; }}
QFrame#bar {{border-bottom:1px solid {BORDER};}}
QFrame#side {{background:{PANEL}; border-right:1px solid {GRID};}}
QFrame#foot, QFrame#lower {{background:{WHITE};border-top:1px solid {GRID};}}
QFrame#column {{border-left:1px solid {GRID};}}
QFrame#rule {{background:{BORDER};}}
QLabel {{background:transparent;}}
QLabel#brand {{font:600 19px 'Segoe UI';}}
QLabel#title {{font-weight:600;font-size:16px;}}
QLabel#sub {{color:{MUTED};font-size:12px;}}
QLabel#metric {{color:{MUTED};font-size:14px;}}
QLabel#big {{font: 600 28px 'Segoe UI';}}
QLabel#number {{font:14px 'Segoe UI';}}
QLabel#mono {{font:13px 'Consolas';color:{MUTED};}}
QPushButton {{padding:6px 12px;border-radius:6px;border:1px solid {BORDER};background:{WHITE};}}
QPushButton:hover {{background:{SELECTED};color:{HOVER};border-color:{PRIMARY};}}
QPushButton:pressed {{background:{BORDER};color:{DOWN};}}
QPushButton#go {{background:{PRIMARY};color:{WHITE};border:1px solid {PRIMARY};padding:8px 14px;font-weight:600;}}
QPushButton#go:hover {{background:{HOVER};border-color:{HOVER};}}
QPushButton#go:pressed {{background:{DOWN};border-color:{DOWN};}}
QPushButton#nav,QPushButton#link,QPushButton#tab {{border:0;background:transparent;padding:8px 12px;}}
QPushButton#tab {{padding:4px 10px;color:{MUTED};font-size:12px;}}
QPushButton#link {{color:{PRIMARY};padding:4px 5px;}}
QPushButton#nav:hover,QPushButton#link:hover,QPushButton#tab:hover {{background:{PANEL};color:{HOVER};}}
QPushButton#nav:checked,QPushButton#tab:checked {{background:{SELECTED};color:{PRIMARY};font-weight:600;}}
QPushButton:focus {{border:1px solid {PRIMARY};}}
QPushButton:disabled,QPushButton#go:disabled {{color:{QUIET};background:{DISABLED};border:1px solid {DISABLED};}}
QPushButton#link:disabled {{background:transparent;border:0;color:{QUIET};}}
QLineEdit,QComboBox,QDoubleSpinBox {{border:1px solid {BORDER};background:{WHITE};padding:5px 8px;border-radius:4px;min-height:20px;selection-background-color:{PRIMARY};}}
QLineEdit:focus,QComboBox:focus,QDoubleSpinBox:focus {{border:1px solid {PRIMARY};}}
QLineEdit:disabled,QComboBox:disabled,QDoubleSpinBox:disabled {{color:{MUTED};background:{PANEL};}}
QComboBox::drop-down {{border:none;width:24px;}}
QComboBox QAbstractItemView {{border:1px solid {BORDER};background:{WHITE};selection-background-color:{SELECTED};selection-color:{PRIMARY};}}
QTableWidget {{background:{WHITE};alternate-background-color:{PANEL};border:none;selection-background-color:{SELECTED};selection-color:{DOWN};outline:0;}}
QHeaderView::section {{background:{PANEL};color:{MUTED};padding:5px 1px;border:none;font-size:12px;}}
QTableWidget::item {{border-bottom:1px solid {GRID};padding:1px;}}
QScrollArea {{border:0;background:{WHITE};}}
QProgressBar {{background:{DISABLED};border:0;border-radius:2px;}}
QProgressBar::chunk {{background:{PRIMARY};border-radius:2px;}}
QSlider::groove:horizontal {{height:3px;background:{BORDER};border-radius:1px;}}
QSlider::sub-page:horizontal {{background:{PRIMARY};}}
QSlider::handle:horizontal {{width:11px;margin:-4px 0;background:{PRIMARY};border-radius:5px;}}
QSlider::handle:horizontal:disabled {{background:{BORDER};}}
QToolTip {{color:{WHITE};background:{INK};border:none;padding:5px;}}
"""
