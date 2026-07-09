# -*- coding: utf-8 -*-
"""
FuzzMVP 主题。

这套 QSS 不追求像素级照搬预览图，而是抽象出其核心视觉规律：
  - 外层浅灰工作台，内层白色卡片
  - 留白优先于塞满控件
  - 输入、按钮、结果区都使用统一圆角与边框节奏
  - 通过标题层级、弱化说明文案和柔和底色降低拥挤感
"""

import os

from ..runtime import resource_path


_THEME_DIR = os.path.dirname(os.path.abspath(__file__))


def _asset_qss_path(*parts):
    if os.path.isdir(_THEME_DIR):
        local_path = os.path.join(_THEME_DIR, *parts)
        if os.path.exists(local_path):
            return local_path.replace("\\", "/")
    return resource_path("fuzzmvp", "ui", *parts).replace("\\", "/")

TOKENS = {
    "window_bg": "#f3f3f5",
    "window_border": "#d7d7dc",
    "card_bg": "#fcfcfd",
    "card_border": "#d9d9df",
    "tile_bg": "#f7f7fa",
    "tile_border": "#dfdfe5",
    "control_bg": "#ffffff",
    "control_border": "#d4d4db",
    "control_border_focus": "#1677ff",
    "text_primary": "#202124",
    "text_secondary": "#7c7d85",
    "text_muted": "#9a9ca5",
    "blue": "#1677ff",
    "blue_hover": "#2b86ff",
    "blue_pressed": "#0d67e0",
    "danger": "#f5aba5",
    "danger_hover": "#f29992",
    "danger_pressed": "#ea887f",
    "danger_text": "#ffffff",
    "button_bg": "#ececf1",
    "button_hover": "#e3e3e9",
    "button_pressed": "#d8d8df",
    "button_border": "#d6d6dd",
    "table_header_bg": "#f5f5f8",
    "table_grid": "#ececf1",
    "progress_bg": "#e5e6eb",
    "icon_triangle_down": _asset_qss_path("assets", "triangle-down.svg"),
    "icon_triangle_up": _asset_qss_path("assets", "triangle-up.svg"),
}

FONT_FAMILY = [
    "-apple-system",
    "SF Pro Display",
    "SF Pro Text",
    "Microsoft YaHei",
    "PingFang SC",
    "Helvetica Neue",
    "Arial",
]
FONT_SIZE = 8


MAC_QSS = """
QWidget {{
    background: transparent;
    color: {text_primary};
    font-family: -apple-system, "SF Pro Display", "SF Pro Text",
                 "Microsoft YaHei", "PingFang SC", "Helvetica Neue", Arial;
    font-size: 8pt;
}}

QMainWindow {{
    background: transparent;
}}

QWidget#mainContainer {{
    background: {window_bg};
    border: 1px solid {window_border};
    border-radius: 16px;
}}

QWidget#content,
QScrollArea#contentScroll,
QScrollArea#contentScroll > QWidget > QWidget {{
    background: transparent;
}}

QWidget#titleBar {{
    background: transparent;
    border-top-left-radius: 16px;
    border-top-right-radius: 16px;
}}

QLabel#titleLabel {{
    color: {text_primary};
    font-size: 15px;
    font-weight: 600;
    letter-spacing: 0.2px;
}}

QFrame#panelCard {{
    background: {card_bg};
    border: 1px solid {card_border};
    border-radius: 18px;
}}

QFrame#actionStrip {{
    background: transparent;
    border: none;
}}

QLabel#sectionTitle {{
    color: {text_primary};
    font-size: 13px;
    font-weight: 600;
}}

QLabel#sectionDescription {{
    color: {text_secondary};
    font-size: 8pt;
    line-height: 1.35;
}}

QLabel#rowLabel {{
    color: {text_secondary};
    font-size: 8.2pt;
    font-weight: 600;
    min-width: 64px;
}}

QLabel#fieldLabel {{
    color: {text_secondary};
    font-size: 8pt;
    font-weight: 600;
}}

QLabel#fieldHint,
QLabel#hintLabel,
QLabel#progressLabel {{
    color: {text_muted};
    font-size: 7.6pt;
}}

QLabel#progressLabel {{
    min-width: 74px;
}}

QLineEdit,
QSpinBox,
QComboBox,
QPlainTextEdit {{
    background: {control_bg};
    border: 1px solid {control_border};
    border-radius: 10px;
    padding: 5px 9px;
    color: {text_primary};
    selection-background-color: {blue};
    selection-color: #ffffff;
    min-height: 18px;
}}

QComboBox {{
    combobox-popup: 0;
}}

QLineEdit:focus,
QSpinBox:focus,
QComboBox:focus,
QPlainTextEdit:focus {{
    border: 1.5px solid {control_border_focus};
}}

QLineEdit:disabled,
QSpinBox:disabled,
QComboBox:disabled,
QPlainTextEdit:disabled {{
    background: #f6f6f8;
    color: {text_muted};
}}

QPlainTextEdit {{
    padding-top: 8px;
}}

QComboBox::drop-down {{
    border: none;
    width: 20px;
}}

QComboBox::down-arrow {{
    image: url("{icon_triangle_down}");
    width: 10px;
    height: 6px;
    margin-right: 8px;
}}

QComboBox QAbstractItemView {{
    background: {control_bg};
    border: 1px solid {control_border};
    border-radius: 10px;
    selection-background-color: {blue};
    selection-color: #ffffff;
    padding: 4px;
    outline: none;
}}

QComboBox QAbstractItemView::item {{
    min-height: 20px;
    padding: 4px 8px;
    border: none;
}}

QComboBoxPrivateContainer {{
    background: {control_bg};
    border: 1px solid {control_border};
    border-radius: 10px;
    padding: 4px;
}}

QSpinBox::up-button,
QSpinBox::down-button {{
    width: 18px;
    background: #f4f5f8;
    border-left: 1px solid #d7d9e0;
    margin: 1px 1px 1px 0;
}}

QSpinBox::up-button:hover,
QSpinBox::down-button:hover {{
    background: #e9ebf2;
    border-left-color: #c8ccd7;
}}

QSpinBox::up-button {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    border-top-right-radius: 9px;
    border-bottom: none;
    height: 11px;
}}

QSpinBox::down-button {{
    subcontrol-origin: padding;
    subcontrol-position: bottom right;
    border-bottom-right-radius: 9px;
    height: 11px;
}}

QSpinBox::up-arrow {{
    image: url("{icon_triangle_up}");
    width: 8px;
    height: 5px;
}}

QSpinBox::down-arrow {{
    image: url("{icon_triangle_down}");
    width: 8px;
    height: 5px;
}}

QPushButton {{
    background: {button_bg};
    color: {text_primary};
    border: 1px solid {button_border};
    border-radius: 11px;
    padding: 6px 14px;
    min-height: 18px;
    font-weight: 600;
}}

QPushButton:hover {{
    background: {button_hover};
}}

QPushButton:pressed {{
    background: {button_pressed};
}}

QPushButton:disabled {{
    background: #f2f2f5;
    color: {text_muted};
    border-color: #e6e6eb;
}}

QPushButton#primaryBtn {{
    background: {blue};
    border-color: {blue};
    color: #ffffff;
}}

QPushButton#primaryBtn:hover {{
    background: {blue_hover};
    border-color: {blue_hover};
}}

QPushButton#primaryBtn:pressed {{
    background: {blue_pressed};
    border-color: {blue_pressed};
}}

QPushButton#primaryBtn:disabled {{
    background: #aecdff;
    border-color: #aecdff;
    color: #ffffff;
}}

QPushButton#dangerBtn {{
    background: {danger};
    border-color: {danger};
    color: {danger_text};
}}

QPushButton#dangerBtn:hover {{
    background: {danger_hover};
    border-color: {danger_hover};
}}

QPushButton#dangerBtn:pressed {{
    background: {danger_pressed};
    border-color: {danger_pressed};
}}

QPushButton#dangerBtn:disabled {{
    background: #f7d0cc;
    border-color: #f7d0cc;
    color: #ffffff;
}}

QPushButton#secondaryBtn,
QPushButton#toolBtn {{
    background: #f2f2f6;
    border-color: #e1e1e7;
    color: {text_primary};
}}

QPushButton#secondaryBtn:hover,
QPushButton#toolBtn:hover {{
    background: #e9e9ef;
}}

QPushButton#secondaryBtn:pressed,
QPushButton#toolBtn:pressed {{
    background: #dddde5;
}}

QToolButton#collapseToggle {{
    background: transparent;
    border: none;
    padding: 0;
    color: {blue};
    font-size: 8pt;
    font-weight: 600;
}}

QToolButton#collapseToggle:hover {{
    color: {blue_hover};
}}

QToolButton#collapseToggle::menu-indicator {{
    image: none;
}}

QCheckBox {{
    background: transparent;
    color: {text_primary};
    spacing: 8px;
    font-size: 8pt;
    font-weight: 600;
}}

QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border: 1.5px solid {control_border};
    border-radius: 6px;
    background: #ffffff;
}}

QCheckBox::indicator:hover {{
    border-color: {blue};
}}

QCheckBox::indicator:checked {{
    background: {blue};
    border-color: {blue};
}}

QFrame#toggleTile {{
    background: {tile_bg};
    border: 1px solid {tile_border};
    border-radius: 14px;
}}

QTableWidget {{
    background: #ffffff;
    border: 1px solid {card_border};
    border-radius: 14px;
    gridline-color: transparent;
    outline: none;
    selection-background-color: {blue};
}}

QTableWidget::item {{
    padding: 6px 8px;
    border: none;
}}

QTableWidget::item:selected {{
    background: {blue};
    color: #ffffff;
}}

QHeaderView::section {{
    background: {table_header_bg};
    color: {text_secondary};
    padding: 8px 8px;
    border: none;
    border-bottom: 1px solid {table_grid};
    font-size: 8pt;
    font-weight: 600;
}}

QTableCornerButton::section {{
    background: {table_header_bg};
    border: none;
    border-bottom: 1px solid {table_grid};
}}

QProgressBar {{
    background: {progress_bg};
    border: none;
    border-radius: 9px;
    min-height: 16px;
    text-align: center;
    color: #ffffff;
    font-size: 8pt;
    font-weight: 600;
}}

QProgressBar::chunk {{
    background: {blue};
    border-radius: 10px;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}

QScrollBar::handle:vertical {{
    background: #c6c7cf;
    border-radius: 5px;
    min-height: 30px;
}}

QScrollBar::handle:vertical:hover {{
    background: #b4b5be;
}}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {{
    height: 0;
}}

QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {{
    background: transparent;
}}

QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}

QScrollBar::handle:horizontal {{
    background: #c6c7cf;
    border-radius: 5px;
    min-width: 30px;
}}

QScrollBar::handle:horizontal:hover {{
    background: #b4b5be;
}}

QScrollBar::add-line:horizontal,
QScrollBar::sub-line:horizontal {{
    width: 0;
}}

QScrollBar::add-page:horizontal,
QScrollBar::sub-page:horizontal {{
    background: transparent;
}}

QToolTip {{
    background: #1f2024;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 6px 10px;
}}

QMessageBox {{
    background: #ffffff;
}}

QMessageBox QLabel {{
    color: {text_primary};
    background: #ffffff;
    min-width: 320px;
}}

QMessageBox QPushButton {{
    min-width: 88px;
}}
""".format(**TOKENS)


def apply_theme(app):
    """对 QApplication 应用主题（QSS + 字体）。"""
    from PyQt5.QtGui import QFont

    app.setStyleSheet(MAC_QSS)
    font = QFont()
    font.setFamilies(FONT_FAMILY)
    font.setPointSize(FONT_SIZE)
    app.setFont(font)
