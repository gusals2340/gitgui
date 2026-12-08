# -*- coding: utf-8 -*-
"""QApplication 부트스트랩."""
from __future__ import annotations

import os
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from . import crashlog
from .mainwindow import MainWindow
from .widgets import SmoothScroll


def main(argv=None):
    crashlog.install()
    argv = list(argv or [])
    app = QApplication(sys.argv[:1] + argv)
    app.setApplicationName("GitGui")
    app.setOrganizationName("gitgui")
    if sys.platform == "win32":
        # 이게 없으면 작업 표시줄이 앱을 python 으로 묶어 파이썬 아이콘을 보여준다.
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("gitgui.GitGui")
    app.setWindowIcon(QIcon(os.path.join(os.path.dirname(__file__), "assets", "icon.png")))

    app.installEventFilter(SmoothScroll(app))   # 창을 만들기 전에 걸어야 모든 목록에 적용된다

    start = argv[0] if argv else ""
    win = MainWindow(start)
    win.show()
    return app.exec()
