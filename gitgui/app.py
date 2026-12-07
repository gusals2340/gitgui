# -*- coding: utf-8 -*-
"""QApplication 부트스트랩."""
from __future__ import annotations

import os
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from . import crashlog
from .mainwindow import MainWindow


def main(argv=None):
    crashlog.install()
    argv = list(argv or [])
    app = QApplication(sys.argv[:1] + argv)
    app.setApplicationName("GitGui")
    app.setOrganizationName("gitgui")

    start = argv[0] if argv else ""
    win = MainWindow(start)
    win.show()
    return app.exec()
