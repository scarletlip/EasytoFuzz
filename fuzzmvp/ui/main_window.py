# -*- coding: utf-8 -*-
"""
主窗口（UI 层）。

职责：界面交互、构造 FuzzConfig、驱动 QtFuzzWorker、表格更新、导出。
不直接包含网络/调度逻辑——这些通过 core 引擎层与 storage 仓库层完成。
"""

import csv
import ctypes
import os
import sys
import time

from PyQt5.QtCore import QEasingCurve, QPoint, QPropertyAnimation, Qt
from PyQt5.QtGui import QColor, QPainter
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..config import FuzzConfig
from ..dictsource import expand_payloads, list_dict_files, load_dict_file
from ..runtime import default_dict_dir, results_db_path
from ..storage.repo import SQLiteResultRepository
from ..storage.taskstore import TaskStore
from ..utils import parse_code_filter, parse_headers
from .worker import QtFuzzWorker


class AnimatedProgressBar(QProgressBar):
    """带平滑过渡的进度条。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._animation = QPropertyAnimation(self, b"value", self)
        self._animation.setDuration(180)
        self._animation.setEasingCurve(QEasingCurve.OutCubic)

    def animate_to(self, target):
        self._animation.stop()
        self._animation.setStartValue(self.value())
        self._animation.setEndValue(target)
        self._animation.start()


class SortableTableWidgetItem(QTableWidgetItem):
    """支持数值排序的表格项。"""

    def __init__(self, text, sort_value=None):
        super().__init__(text)
        self.sort_value = text if sort_value is None else sort_value

    def __lt__(self, other):
        if isinstance(other, SortableTableWidgetItem):
            return self.sort_value < other.sort_value
        return super().__lt__(other)


class StatusBadgeDelegate(QStyledItemDelegate):
    """将状态码列渲染为带圆角的彩色徽章。"""

    COLORS = {
        "2xx": QColor("#34c759"),
        "3xx": QColor("#ff9f0a"),
        "4xx": QColor("#ff453a"),
        "5xx": QColor("#ff453a"),
        "err": QColor("#8e8e93"),
    }

    @classmethod
    def _color_for(cls, text):
        if text == "ERR":
            return cls.COLORS["err"]
        try:
            code = int(text)
        except (ValueError, TypeError):
            return cls.COLORS["err"]
        if 200 <= code < 300:
            return cls.COLORS["2xx"]
        if 300 <= code < 400:
            return cls.COLORS["3xx"]
        if 400 <= code < 600:
            return cls.COLORS["4xx"]
        return cls.COLORS["err"]

    def paint(self, painter, option, index):
        text = index.data() or ""
        color = self._color_for(text)
        rect = option.rect.adjusted(10, 6, -10, -6)

        painter.save()
        bg = option.backgroundBrush
        if bg and bg.style() != Qt.NoBrush:
            painter.fillRect(option.rect, bg)
        else:
            painter.fillRect(option.rect, QColor("#ffffff"))

        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(color)
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(rect, 9, 9)
        painter.setPen(QColor("#ffffff"))
        painter.setFont(option.font)
        painter.drawText(rect, Qt.AlignCenter, text)
        painter.restore()


def _lighten(hex_color):
    return QColor(hex_color).lighter(118).name()


def _darken(hex_color):
    return QColor(hex_color).darker(118).name()


class TitleBar(QWidget):
    """Mac 风格标题栏：标题居左，交通灯按钮居右。"""

    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.parent = parent
        self.setObjectName("titleBar")
        self.setFixedHeight(42)
        self.setMouseTracking(True)
        self._drag_pos = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 2, 16, 0)
        layout.setSpacing(0)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("titleLabel")
        layout.addWidget(self.title_label)
        layout.addStretch()

        actions = [
            ("#34c759", "最大化 / 还原", self._toggle_maximize),
            ("#ff9f0a", "最小化", self._minimize),
            ("#ff5f57", "关闭", self._close),
        ]
        for idx, (color, tip, callback) in enumerate(actions):
            btn = QPushButton()
            btn.setObjectName("trafficLight")
            btn.setFixedSize(14, 14)
            btn.setStyleSheet(
                """
                QPushButton#trafficLight {{
                    background: {base};
                    border: none;
                    border-radius: 7px;
                    min-width: 14px;
                    max-width: 14px;
                    min-height: 14px;
                    max-height: 14px;
                    padding: 0;
                }}
                QPushButton#trafficLight:hover {{ background: {hover}; }}
                QPushButton#trafficLight:pressed {{ background: {pressed}; }}
                """.format(
                    base=color,
                    hover=_lighten(color),
                    pressed=_darken(color),
                )
            )
            btn.setToolTip(tip)
            btn.clicked.connect(callback)
            layout.addWidget(btn)
            if idx < len(actions) - 1:
                layout.addSpacing(10)

    def set_title(self, title):
        self.title_label.setText(title)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.parent:
            self._drag_pos = event.globalPos() - self.parent.frameGeometry().topLeft()
            event.accept()
        else:
            event.ignore()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and self._drag_pos is not None and self.parent:
            self.parent.move(event.globalPos() - self._drag_pos)
            event.accept()
        else:
            event.ignore()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._toggle_maximize()

    def _minimize(self):
        if self.parent:
            self.parent.showMinimized()

    def _toggle_maximize(self):
        if not self.parent:
            return
        if self.parent.isMaximized():
            self.parent.showNormal()
        else:
            self.parent.showMaximized()

    def _close(self):
        if self.parent:
            self.parent.close()


class MainWindow(QMainWindow):
    """FuzzMVP 主窗口。"""

    COLOR_2XX = QColor(229, 247, 236)
    COLOR_3XX = QColor(255, 246, 225)
    COLOR_4XX_5XX = QColor(254, 236, 233)
    COLOR_ERR = QColor(241, 236, 239)
    COLOR_DEFAULT = QColor(255, 255, 255)

    TABLE_HEADERS = ["序号", "Payload", "状态码", "响应长度", "响应时间"]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Telepathy")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMinimumSize(820, 560)
        self.resize(920, 620)

        self.current_dict_dir = default_dict_dir()
        self.worker = None
        db_path = results_db_path()
        self._repo = SQLiteResultRepository(db_path)
        self._taskstore = TaskStore(db_path)
        self._current_task_id = None
        self._current_task_total = 0
        self._resume_base = 0
        self._active_code_filter = set()
        self._displayed_results = []
        self._sort_column = None
        self._sort_order = Qt.DescendingOrder
        self._reveal_played = False

        self._build_ui()
        self._refresh_dict_list()

    def _build_ui(self):
        central = QWidget()
        central.setObjectName("mainContainer")
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.title_bar = TitleBar(self.windowTitle(), self)
        root.addWidget(self.title_bar)

        scroll = QScrollArea()
        scroll.setObjectName("contentScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.verticalScrollBar().setSingleStep(16)
        scroll.horizontalScrollBar().setSingleStep(16)
        root.addWidget(scroll, 1)

        content = QWidget()
        content.setObjectName("content")
        scroll.setWidget(content)

        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(16, 4, 16, 16)
        content_layout.setSpacing(10)

        content_layout.addWidget(self._build_basic_card())
        content_layout.addWidget(self._build_advanced_card())
        content_layout.addWidget(self._build_more_card())
        content_layout.addWidget(self._build_action_strip())
        content_layout.addWidget(self._build_results_card())

        self.on_method_changed(self.method_combo.currentText())
        self.on_engine_mode_changed(self.engine_mode_combo.currentIndex())

    def _build_basic_card(self):
        card, layout = self._create_card("基本设置")

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 0)

        self.dict_file_combo = QComboBox()
        self.dict_file_combo.setMinimumWidth(260)
        self.dict_file_combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        btn_browse_file = QPushButton("浏览")
        btn_browse_file.setObjectName("toolBtn")
        btn_browse_file.clicked.connect(self.on_browse_dict_file)

        btn_refresh = QPushButton("刷新")
        btn_refresh.setObjectName("toolBtn")
        btn_refresh.clicked.connect(self._refresh_dict_list)

        dict_actions = QWidget()
        dict_actions.setObjectName("buttonCluster")
        dict_actions_layout = QHBoxLayout(dict_actions)
        dict_actions_layout.setContentsMargins(0, 0, 0, 0)
        dict_actions_layout.setSpacing(10)
        dict_actions_layout.addWidget(btn_browse_file)
        dict_actions_layout.addWidget(btn_refresh)

        self.url_edit = QLineEdit("http://example.com/FUZZ")
        self.method_combo = QComboBox()
        self.method_combo.addItems(["GET", "POST"])
        self.method_combo.setMinimumWidth(120)
        self.method_combo.currentTextChanged.connect(self.on_method_changed)

        self.post_data_edit = QLineEdit()
        self.post_data_edit.setPlaceholderText("仅 POST 时启用，可含 FUZZ，如 user=FUZZ&pass=123")
        self.post_data_edit.setEnabled(False)

        self.post_data_row = QWidget()
        post_data_row_layout = QGridLayout(self.post_data_row)
        post_data_row_layout.setContentsMargins(0, 0, 0, 0)
        post_data_row_layout.setHorizontalSpacing(16)
        post_data_row_layout.setVerticalSpacing(0)
        post_data_row_layout.setColumnStretch(1, 1)
        post_data_row_layout.addWidget(self._make_row_label("POST 数据"), 0, 0)
        post_data_row_layout.addWidget(self.post_data_edit, 0, 1, 1, 3)
        self.post_data_row.setVisible(False)

        grid.addWidget(self._make_row_label("字典文件"), 0, 0)
        grid.addWidget(self.dict_file_combo, 0, 1, 1, 2)
        grid.addWidget(dict_actions, 0, 3)
        grid.addWidget(self._make_row_label("目标 URL"), 1, 0)
        grid.addWidget(self.url_edit, 1, 1, 1, 2)
        grid.addWidget(self._make_row_label("请求方式"), 1, 3)
        grid.addWidget(self.method_combo, 1, 4)

        layout.addLayout(grid)
        layout.addWidget(self.post_data_row)
        return card

    def _build_advanced_card(self):
        card, layout = self._create_card("高级选项")

        self.engine_mode_combo = QComboBox()
        self.engine_mode_combo.addItems(["sync", "async"])
        self.engine_mode_combo.setCurrentIndex(1)
        self.engine_mode_combo.currentIndexChanged.connect(self.on_engine_mode_changed)

        self.rps_spin = QSpinBox()
        self.rps_spin.setRange(0, 10000)
        self.rps_spin.setValue(20)
        self.rps_spin.setSpecialValueText("不限")
        self.rps_spin.setToolTip("仅 async 模式生效；0 表示不限速")

        self.concurrency_spin = QSpinBox()
        self.concurrency_spin.setRange(1, 100)
        self.concurrency_spin.setValue(10)

        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(1, 60)
        self.timeout_spin.setValue(5)

        self.extensions_edit = QLineEdit()
        self.extensions_edit.setPlaceholderText("php,html,txt")
        self.extensions_edit.setToolTip("逗号分隔，留空不附加扩展名")

        self.code_filter_edit = QLineEdit()
        self.code_filter_edit.setPlaceholderText("200,301")
        self.code_filter_edit.setToolTip("如 200,301；留空显示全部，ERR 始终显示")

        self.random_ua_check = QCheckBox("随机 UA")
        self.random_ua_check.setChecked(True)
        self.random_ua_check.setToolTip("每次请求从内置 UA 池中随机选择")

        self.shuffle_check = QCheckBox("随机顺序")
        self.shuffle_check.setToolTip("打乱 payload 顺序，减少规则化扫描痕迹")

        self.follow_redirects_check = QCheckBox("跟随重定向")
        self.follow_redirects_check.setToolTip("默认不跟随，便于观察 3xx 原始响应")

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        for column in range(5):
            grid.setColumnStretch(column, 1)
        grid.setColumnStretch(0, 2)

        grid.addWidget(
            self._create_field_block("引擎模式", self.engine_mode_combo, "默认使用 async"),
            0,
            0,
        )
        grid.addWidget(
            self._create_field_block("RPS 限速", self.rps_spin, "仅 async 生效"),
            0,
            1,
        )
        grid.addWidget(
            self._create_field_block("并发", self.concurrency_spin, "同时发出的请求数"),
            0,
            2,
        )
        grid.addWidget(
            self._create_field_block("超时", self.timeout_spin, "单位：秒"),
            0,
            3,
        )
        grid.addWidget(
            self._create_field_block("状态筛选", self.code_filter_edit, "只展示命中的响应码"),
            0,
            4,
        )

        grid.addWidget(
            self._create_field_block("扩展名变体", self.extensions_edit, "为空则只使用原始 payload"),
            1,
            0,
            1,
            2,
        )
        grid.addWidget(
            self._create_toggle_tile(self.random_ua_check, "降低固定 UA 指纹痕迹"),
            1,
            2,
        )
        grid.addWidget(
            self._create_toggle_tile(self.shuffle_check, "让字典顺序更自然"),
            1,
            3,
        )
        grid.addWidget(
            self._create_toggle_tile(self.follow_redirects_check, "需要最终页面时再开启"),
            1,
            4,
        )

        layout.addLayout(grid)
        return card

    def _build_more_card(self):
        card, layout = self._create_card("更多选项")

        toggle_row = QHBoxLayout()
        toggle_row.setContentsMargins(0, 0, 0, 0)
        toggle_row.setSpacing(0)

        self.more_toggle = QToolButton()
        self.more_toggle.setObjectName("collapseToggle")
        self.more_toggle.setText("展开更多网络选项")
        self.more_toggle.setCheckable(True)
        self.more_toggle.setChecked(False)
        self.more_toggle.setArrowType(Qt.RightArrow)
        self.more_toggle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.more_toggle.toggled.connect(self._on_more_toggled)
        toggle_row.addWidget(self.more_toggle)
        toggle_row.addStretch(1)
        layout.addLayout(toggle_row)

        self.more_body = QWidget()
        self.more_body.setVisible(False)
        more_body_layout = QVBoxLayout(self.more_body)
        more_body_layout.setContentsMargins(0, 0, 0, 0)
        more_body_layout.setSpacing(10)

        self.verify_ssl_check = QCheckBox("校验 SSL")
        self.verify_ssl_check.setToolTip("启用 HTTPS 证书校验")

        self.delay_spin = QSpinBox()
        self.delay_spin.setRange(0, 5000)
        self.delay_spin.setValue(0)
        self.delay_spin.setSingleStep(50)
        self.delay_spin.setToolTip("请求前固定延迟（毫秒）")

        self.jitter_spin = QSpinBox()
        self.jitter_spin.setRange(0, 5000)
        self.jitter_spin.setValue(0)
        self.jitter_spin.setSingleStep(50)
        self.jitter_spin.setToolTip("请求前随机抖动（毫秒）")

        self.retry_spin = QSpinBox()
        self.retry_spin.setRange(0, 5)
        self.retry_spin.setValue(1)
        self.retry_spin.setToolTip("失败重试次数")

        self.headers_edit = QPlainTextEdit()
        self.headers_edit.setPlaceholderText(
            "每行一个，格式 Key: Value（# 开头为注释）\n"
            "示例：\n"
            "Cookie: session=abc123\n"
            "X-Forwarded-For: 127.0.0.1"
        )
        self.headers_edit.setFixedHeight(78)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        for column in range(4):
            grid.setColumnStretch(column, 1)

        grid.addWidget(
            self._create_toggle_tile(self.verify_ssl_check, "HTTPS 场景下才建议开启"),
            0,
            0,
        )
        grid.addWidget(
            self._create_field_block("固定延迟", self.delay_spin, "单位：毫秒"),
            0,
            1,
        )
        grid.addWidget(
            self._create_field_block("随机抖动", self.jitter_spin, "单位：毫秒"),
            0,
            2,
        )
        grid.addWidget(
            self._create_field_block("失败重试", self.retry_spin, "请求异常时重试"),
            0,
            3,
        )

        more_body_layout.addLayout(grid)
        more_body_layout.addWidget(
            self._create_field_block(
                "自定义请求头",
                self.headers_edit,
                "每行一个请求头，适合 Cookie、伪造来源或特定实验场景。",
            )
        )
        layout.addWidget(self.more_body)
        return card

    def _build_action_strip(self):
        strip = QFrame()
        strip.setObjectName("actionStrip")
        layout = QHBoxLayout(strip)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self.btn_start = QPushButton("开始 Fuzz")
        self.btn_start.setObjectName("primaryBtn")
        self.btn_start.setMinimumWidth(132)

        self.btn_stop = QPushButton("停止")
        self.btn_stop.setObjectName("dangerBtn")
        self.btn_stop.setMinimumWidth(92)
        self.btn_stop.setEnabled(False)

        self.btn_export = QPushButton("导出 CSV")
        self.btn_export.setObjectName("secondaryBtn")
        self.btn_export.setEnabled(False)

        self.btn_clear = QPushButton("清空结果")
        self.btn_clear.setObjectName("secondaryBtn")

        self.action_hint = QLabel("运行中会锁定输入。")
        self.action_hint.setObjectName("hintLabel")

        self.btn_start.clicked.connect(self.on_start)
        self.btn_stop.clicked.connect(self.on_stop)
        self.btn_export.clicked.connect(self.on_export)
        self.btn_clear.clicked.connect(self.on_clear)

        layout.addWidget(self.btn_start)
        layout.addWidget(self.btn_stop)
        layout.addWidget(self.action_hint)
        layout.addStretch(1)
        layout.addWidget(self.btn_export)
        layout.addWidget(self.btn_clear)
        return strip

    def _build_results_card(self):
        card, layout = self._create_card("结果列表")

        self.table = QTableWidget(0, len(self.TABLE_HEADERS))
        self.table.setHorizontalHeaderLabels(self.TABLE_HEADERS)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(False)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.setMinimumHeight(220)
        self.table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.table.verticalScrollBar().setSingleStep(16)
        self.table.horizontalScrollBar().setSingleStep(16)
        self.table.verticalHeader().setVisible(False)
        self.table.setItemDelegateForColumn(2, StatusBadgeDelegate(self))
        self.table.doubleClicked.connect(self.on_row_double_click)
        self.table.setSortingEnabled(False)

        header = self.table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignCenter)
        header.setSortIndicatorShown(True)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        header.sectionClicked.connect(self.on_table_header_clicked)

        self.progress = AnimatedProgressBar()
        self.progress.setValue(0)
        self.progress.setTextVisible(True)
        self.progress.setFormat("%v / %m")

        self.progress_label = QLabel("已发送 0/0")
        self.progress_label.setObjectName("progressLabel")

        self._status_label = QLabel("就绪")
        self._status_label.setObjectName("hintLabel")

        progress_row = QHBoxLayout()
        progress_row.setContentsMargins(0, 0, 0, 0)
        progress_row.setSpacing(10)
        progress_row.addWidget(self.progress, 1)
        progress_row.addWidget(self.progress_label)

        layout.addWidget(self.table)
        layout.addLayout(progress_row)
        layout.addWidget(self._status_label)
        return card

    def _create_card(self, title, description=""):
        card = QFrame()
        card.setObjectName("panelCard")
        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        title_label = QLabel(title)
        title_label.setObjectName("sectionTitle")
        layout.addWidget(title_label)

        if description:
            desc_label = QLabel(description)
            desc_label.setObjectName("sectionDescription")
            desc_label.setWordWrap(True)
            layout.addWidget(desc_label)

        return card, layout

    def _create_field_block(self, title, control, hint_text=""):
        block = QFrame()
        block.setObjectName("fieldBlock")
        layout = QVBoxLayout(block)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        title_label = QLabel(title)
        title_label.setObjectName("fieldLabel")
        layout.addWidget(title_label)
        layout.addWidget(control)

        if hint_text:
            hint_label = QLabel(hint_text)
            hint_label.setObjectName("fieldHint")
            hint_label.setWordWrap(True)
            layout.addWidget(hint_label)

        return block

    def _create_toggle_tile(self, checkbox, hint_text):
        tile = QFrame()
        tile.setObjectName("toggleTile")
        layout = QVBoxLayout(tile)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)
        layout.addWidget(checkbox)

        hint_label = QLabel(hint_text)
        hint_label.setObjectName("fieldHint")
        hint_label.setWordWrap(True)
        layout.addWidget(hint_label)
        layout.addStretch(1)
        return tile

    def _make_row_label(self, text):
        label = QLabel(text)
        label.setObjectName("rowLabel")
        label.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        return label

    def _on_more_toggled(self, checked):
        self.more_body.setVisible(checked)
        self.more_toggle.setArrowType(Qt.DownArrow if checked else Qt.RightArrow)
        self.more_toggle.setText("收起更多网络选项" if checked else "展开更多网络选项")

    def _refresh_dict_list(self):
        self.dict_file_combo.clear()
        files = list_dict_files(self.current_dict_dir)
        if files:
            self.dict_file_combo.addItems(files)
            self._show_status("已列出 {} 个字典文件：{}".format(len(files), self.current_dict_dir))
        else:
            self.dict_file_combo.addItem("（未找到 .txt 字典文件，请点浏览选择）")
            self._show_status("目录中无 .txt 字典文件：" + self.current_dict_dir)

    def on_browse_dict_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择字典文件", self.current_dict_dir, "文本文件 (*.txt);;所有文件 (*)"
        )
        if not path:
            return
        folder = os.path.dirname(path)
        name = os.path.basename(path)
        self.current_dict_dir = folder
        self._refresh_dict_list()
        idx = self.dict_file_combo.findText(name)
        if idx >= 0:
            self.dict_file_combo.setCurrentIndex(idx)
        else:
            self.dict_file_combo.insertItem(0, name)
            self.dict_file_combo.setCurrentIndex(0)

    def on_method_changed(self, text):
        is_post = text == "POST"
        self.post_data_row.setVisible(is_post)
        self.post_data_edit.setEnabled(is_post)

    def on_engine_mode_changed(self, _idx):
        self.rps_spin.setEnabled(self.engine_mode_combo.currentIndex() == 1)

    def _get_selected_dict_path(self):
        name = self.dict_file_combo.currentText()
        if not name or name.startswith("（"):
            return None
        return os.path.join(self.current_dict_dir, name)

    def on_start(self):
        url_template = self.url_edit.text().strip()
        if not url_template:
            QMessageBox.warning(self, "提示", "请填写目标 URL。")
            return
        if "FUZZ" not in url_template and "FUZZ" not in self.post_data_edit.text():
            ret = QMessageBox.question(
                self,
                "确认",
                "URL 与 POST 数据中均未发现 FUZZ 占位符，将仅发送一次原样请求。\n是否继续？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if ret != QMessageBox.Yes:
                return

        dict_path = self._get_selected_dict_path()
        if not dict_path:
            QMessageBox.warning(self, "提示", "请先选择一个字典文件。")
            return
        if not os.path.isfile(dict_path):
            QMessageBox.warning(self, "提示", "字典文件不存在：\n" + dict_path)
            return
        payloads = load_dict_file(dict_path)
        if not payloads:
            QMessageBox.warning(self, "提示", "字典文件为空或全部为注释/空行。")
            return

        import random as _r

        config = FuzzConfig(
            url_template=url_template,
            method=self.method_combo.currentText(),
            post_data=self.post_data_edit.text() if self.method_combo.currentText() == "POST" else "",
            timeout=self.timeout_spin.value(),
            verify_ssl=self.verify_ssl_check.isChecked(),
            follow_redirects=self.follow_redirects_check.isChecked(),
            random_ua=self.random_ua_check.isChecked(),
            delay_ms=self.delay_spin.value(),
            jitter_ms=self.jitter_spin.value(),
            retry=self.retry_spin.value(),
            extra_headers=parse_headers(self.headers_edit.toPlainText()),
            concurrency=self.concurrency_spin.value(),
            engine_mode=("async" if self.engine_mode_combo.currentIndex() == 1 else "sync"),
            rps=self.rps_spin.value(),
            extensions=self.extensions_edit.text().strip(),
            shuffle=self.shuffle_check.isChecked(),
            code_filter=parse_code_filter(self.code_filter_edit.text().strip()),
        )

        if config.extensions:
            before = len(payloads)
            payloads = expand_payloads(payloads, config.extensions)
            self._show_status("扩展名变体：{} → {} 项".format(before, len(payloads)))

        if config.shuffle:
            _r.shuffle(payloads)

        self._active_code_filter = config.code_filter

        dict_file_name = os.path.basename(dict_path)
        method = self.method_combo.currentText()
        last = self._taskstore.last_task()
        resumable = (
            last is not None
            and last["status"] == "running"
            and last["url_template"] == url_template
            and last["method"] == method
            and last["dict_file"] == dict_file_name
        )
        self._resume_base = 0

        if resumable:
            tested = set(r.get("payload") for r in self._repo.all())
            remaining = [p for p in payloads if p not in tested]
            done = len(payloads) - len(remaining)
            if remaining and done > 0:
                ret = QMessageBox.question(
                    self,
                    "续跑任务",
                    "检测到未完成任务：已完成 {}/{}。\n是否续跑剩余 {} 项？".format(
                        done, len(payloads), len(remaining)
                    ),
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.Yes,
                )
                if ret == QMessageBox.Yes:
                    payloads = remaining
                    self._resume_base = done
                    self._current_task_id = last["id"]
                    self._current_task_total = last["total"]
                else:
                    self._repo.clear()
                    self._current_task_id = self._taskstore.start(
                        url_template, method, dict_file_name, len(payloads)
                    )
                    self._current_task_total = len(payloads)
            else:
                self._repo.clear()
                self._current_task_id = self._taskstore.start(
                    url_template, method, dict_file_name, len(payloads)
                )
                self._current_task_total = len(payloads)
        else:
            self._repo.clear()
            self._current_task_id = self._taskstore.start(
                url_template, method, dict_file_name, len(payloads)
            )
            self._current_task_total = len(payloads)

        requester = config.build_requester()

        if self._resume_base == 0:
            self.table.setRowCount(0)
            self._displayed_results = []
            self.progress.setValue(0)

        self.progress.setValue(self._resume_base)
        self.progress.setMaximum(max(self._current_task_total, 1))
        self._update_progress_label(self._resume_base, self._current_task_total)
        self.btn_start.setEnabled(False)
        self.btn_export.setEnabled(False)
        self._set_inputs_enabled(False)

        self.worker = QtFuzzWorker(payloads, requester, config.concurrency)
        self.worker.batch_ready.connect(self.on_batch)
        self.worker.progress_update.connect(self.on_progress)
        self.worker.status_msg.connect(self._show_status)
        self.worker.finished_signal.connect(self.on_finished)
        self.btn_stop.setEnabled(True)
        self.worker.start()

    def on_stop(self):
        if self.worker and self.worker.isRunning():
            self.worker.request_stop()
        self.btn_stop.setEnabled(False)

    def on_finished(self):
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self._set_inputs_enabled(True)
        self.btn_export.setEnabled(self._repo.count() > 0)
        if self._current_task_id is not None and self.progress.value() >= self._current_task_total:
            self._taskstore.finish(self._current_task_id)

    def _set_inputs_enabled(self, enabled):
        for widget in (
            self.url_edit,
            self.method_combo,
            self.post_data_edit,
            self.dict_file_combo,
            self.engine_mode_combo,
            self.rps_spin,
            self.concurrency_spin,
            self.timeout_spin,
            self.random_ua_check,
            self.shuffle_check,
            self.follow_redirects_check,
            self.extensions_edit,
            self.code_filter_edit,
            self.more_toggle,
            self.verify_ssl_check,
            self.delay_spin,
            self.jitter_spin,
            self.retry_spin,
            self.headers_edit,
        ):
            widget.setEnabled(enabled)

        if enabled:
            self.post_data_row.setVisible(self.method_combo.currentText() == "POST")
            self.post_data_edit.setEnabled(self.method_combo.currentText() == "POST")
            self.rps_spin.setEnabled(self.engine_mode_combo.currentIndex() == 1)

    def _show_status(self, msg):
        self._status_label.setText(msg)

    def _update_progress_label(self, done, total):
        self.progress_label.setText("已发送 {}/{}".format(done, total))

    def _pass_filter(self, status_str):
        if not self._active_code_filter:
            return True
        if status_str == "ERR":
            return True
        try:
            return int(status_str) in self._active_code_filter
        except (ValueError, TypeError):
            return False

    def on_batch(self, results):
        display = [result for result in results if self._pass_filter(result.get("status", ""))]
        if not display:
            return

        self._repo.add_many(display)
        self._displayed_results.extend(display)
        self.table.setSortingEnabled(False)
        self.table.setUpdatesEnabled(False)

        for result in display:
            row = self.table.rowCount()
            self.table.insertRow(row)
            length = result.get("length")
            status_text = str(result.get("status", ""))
            length_str = "-" if length is None or length == "" else str(length)
            time_str = "{} ms".format(result.get("time_ms", ""))
            items = [
                (str(result.get("seq", row + 1)), int(result.get("seq", row + 1))),
                (result.get("payload", ""), result.get("payload", "").lower()),
                (status_text, self._status_sort_value(status_text)),
                (length_str, self._length_sort_value(length)),
                (time_str, self._time_sort_value(result.get("time_ms"))),
            ]
            color = self._color_for_status(result.get("status", ""))
            for col, (text, sort_value) in enumerate(items):
                item = SortableTableWidgetItem(text, sort_value)
                item.setTextAlignment(Qt.AlignCenter)
                item.setBackground(color)
                item.setData(Qt.UserRole, result)
                self.table.setItem(row, col, item)

        self.table.setUpdatesEnabled(True)
        if self._sort_column in (2, 3):
            self.table.setSortingEnabled(True)
            self.table.sortItems(self._sort_column, self._sort_order)
        else:
            self.table.setSortingEnabled(False)
        self.table.scrollToBottom()

    def on_progress(self, done, total):
        current = self._resume_base + done
        self.progress.animate_to(current)
        self._update_progress_label(current, self._current_task_total)

    def _color_for_status(self, status_str):
        if status_str == "ERR":
            return self.COLOR_ERR
        try:
            code = int(status_str)
        except (ValueError, TypeError):
            return self.COLOR_DEFAULT
        if 200 <= code < 300:
            return self.COLOR_2XX
        if 300 <= code < 400:
            return self.COLOR_3XX
        if 400 <= code < 600:
            return self.COLOR_4XX_5XX
        return self.COLOR_DEFAULT

    def _status_sort_value(self, status_text):
        try:
            return int(status_text)
        except (ValueError, TypeError):
            return -1

    def _length_sort_value(self, length):
        if length in (None, ""):
            return -1
        try:
            return int(length)
        except (ValueError, TypeError):
            return -1

    def _time_sort_value(self, time_ms):
        try:
            return int(time_ms)
        except (ValueError, TypeError):
            return -1

    def on_table_header_clicked(self, column):
        if column not in (2, 3):
            return
        if self._sort_column == column and self._sort_order == Qt.DescendingOrder:
            self._sort_order = Qt.AscendingOrder
        else:
            self._sort_column = column
            self._sort_order = Qt.DescendingOrder
        self.table.setSortingEnabled(True)
        self.table.sortItems(self._sort_column, self._sort_order)
        self.table.horizontalHeader().setSortIndicator(self._sort_column, self._sort_order)

    def on_row_double_click(self, index):
        row = index.row()
        item = self.table.item(row, 0)
        if not item:
            return
        result = item.data(Qt.UserRole)
        if not result:
            return
        msg = "序号：{}\nPayload：{}\n状态码：{}\n响应长度：{}\n耗时：{} ms\nURL：{}\n错误：{}".format(
            result.get("seq"),
            result.get("payload"),
            result.get("status"),
            result.get("length") or "-",
            result.get("time_ms"),
            result.get("url", ""),
            result.get("error_msg") or "无",
        )
        QMessageBox.information(self, "请求详情", msg)

    def on_clear(self):
        self.table.setRowCount(0)
        self._displayed_results = []
        self._repo.clear()
        self.progress.setValue(0)
        self.progress.setMaximum(1)
        self._update_progress_label(0, 0)
        self.btn_export.setEnabled(False)
        self._show_status("已清空结果")

    def on_export(self):
        results = self._repo.all()
        if not results:
            QMessageBox.information(self, "提示", "当前没有可导出的结果。")
            return

        default_name = "telepathy_result_{}.csv".format(time.strftime("%Y%m%d_%H%M%S"))
        path, _ = QFileDialog.getSaveFileName(self, "导出 CSV", default_name, "CSV 文件 (*.csv)")
        if not path:
            return

        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as handle:
                writer = csv.writer(handle)
                writer.writerow(["序号", "Payload", "状态码", "响应长度", "响应时间(ms)", "URL", "错误信息"])
                for result in results:
                    writer.writerow(
                        [
                            result.get("seq"),
                            result.get("payload"),
                            result.get("status"),
                            result.get("length"),
                            result.get("time_ms"),
                            result.get("url", ""),
                            result.get("error_msg", ""),
                        ]
                    )
            self._show_status("已导出：" + path)
            QMessageBox.information(self, "导出成功", "结果已保存至：\n" + path)
        except Exception as exc:
            QMessageBox.critical(self, "导出失败", str(exc))

    def nativeEvent(self, eventType, message):
        """Windows 下实现无边框窗口的边框缩放。"""
        if sys.platform != "win32":
            return False, 0
        if eventType not in ("windows_generic_MSG", "windows_dispatcher_MSG"):
            return False, 0

        try:
            msg = ctypes.wintypes.MSG.from_address(int(message))
        except Exception:
            return False, 0

        if msg.message == 0x84:
            if self.isMaximized():
                return False, 0

            x = msg.lParam & 0xFFFF
            y = (msg.lParam >> 16) & 0xFFFF
            if x >= 0x8000:
                x -= 0x10000
            if y >= 0x8000:
                y -= 0x10000

            pos = self.mapFromGlobal(QPoint(x, y))
            border = 8
            width, height = self.width(), self.height()

            if pos.x() < border and pos.y() < border:
                return 13, True
            if pos.x() > width - border and pos.y() < border:
                return 14, True
            if pos.x() < border and pos.y() > height - border:
                return 16, True
            if pos.x() > width - border and pos.y() > height - border:
                return 17, True
            if pos.x() < border:
                return 10, True
            if pos.x() > width - border:
                return 11, True
            if pos.y() < border:
                return 12, True
            if pos.y() > height - border:
                return 15, True

        return 0, False

    def closeEvent(self, event):
        try:
            self._repo.close()
        except Exception:
            pass
        try:
            self._taskstore.close()
        except Exception:
            pass
        super().closeEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
