# -*- coding: utf-8 -*-
"""
模块入口：python -m fuzzmvp

启动 GUI 主窗口。
"""

import os
import sys

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon

from .runtime import resource_path
from .ui.main_window import MainWindow
from .ui import theme


def main():
    # 高 DPI 适配
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app_icon = resource_path("assets", "telepathy.ico")
    if os.path.isfile(app_icon):
        app.setWindowIcon(QIcon(app_icon))
    theme.apply_theme(app)  # 应用 Mac 风格 QSS + 字体

    win = MainWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
