# -*- coding: utf-8 -*-
"""QApplication 부트스트랩."""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from .mainwindow import MainWindow


def main(argv=None):
    argv = list(argv or [])
    app = QApplication(sys.argv[:1] + argv)
    app.setApplicationName("GitGui")
    app.setOrganizationName("gitgui")

    start = argv[0] if argv else ""
    win = MainWindow(start)
    win.show()
    return app.exec()
