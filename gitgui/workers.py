# -*- coding: utf-8 -*-
"""오래 걸리는 git 작업(fetch/pull/push/merge/rebase)을 UI 스레드 밖에서 실행."""
from __future__ import annotations

from PySide6.QtCore import QObject, QThread, Signal


class GitTask(QObject):
    """콜러블 하나를 별도 스레드에서 실행하고 결과를 시그널로 보낸다."""

    finished = Signal(bool, str)   # (성공?, 메시지)

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self._fn = fn
        self._args = args
        self._kwargs = kwargs

    def run(self):
        try:
            out = self._fn(*self._args, **self._kwargs)
            self.finished.emit(True, out or "")
        except Exception as e:   # GitError 포함
            self.finished.emit(False, str(e))


def run_async(parent, fn, *args, on_done=None, **kwargs):
    """fn 을 스레드로 돌리고 끝나면 on_done(ok, msg) 를 메인스레드에서 호출한다.

    QThread/객체 수명을 parent 에 매달아 GC 로 사라지지 않게 한다.
    """
    thread = QThread(parent)
    task = GitTask(fn, *args, **kwargs)
    task.moveToThread(thread)
    thread.started.connect(task.run)

    def _cleanup(ok, msg):
        thread.quit()
        thread.wait()
        if on_done:
            on_done(ok, msg)
        task.deleteLater()
        thread.deleteLater()
        try:
            parent._tasks.discard((thread, task))
        except AttributeError:
            pass

    task.finished.connect(_cleanup)
    if not hasattr(parent, "_tasks"):
        parent._tasks = set()
    parent._tasks.add((thread, task))
    thread.start()
    return thread
