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


class _Cleanup(QObject):
    """task.finished 를 메인 스레드에서 받기 위한 QObject.

    일반 함수/클로저를 슬롯으로 연결하면 Qt 가 수신측 스레드 소속을 알 수 없어
    direct connection 으로 처리한다 — 그 결과 백그라운드 스레드에서 그대로
    on_done(결국 refresh(), GUI 코드)이 실행되어 세그폴트가 났다(pull 중 크래시).
    QObject 의 바운드 메서드를 슬롯으로 쓰면 이 QObject 가 사는 스레드(메인 스레드,
    parent 를 부모로 둬서 그대로 상속)로 Qt 가 자동으로 큐잉해 준다.
    """

    def __init__(self, parent, thread, task, on_done):
        super().__init__(parent)
        self._parent = parent
        self._thread = thread
        self._task = task
        self._on_done = on_done

    def run(self, ok, msg):
        self._thread.quit()
        self._thread.wait()
        if self._on_done:
            self._on_done(ok, msg)
        self._task.deleteLater()
        self._thread.deleteLater()
        try:
            self._parent._tasks.discard((self._thread, self._task))
        except AttributeError:
            pass
        self.deleteLater()


def run_async(parent, fn, *args, on_done=None, **kwargs):
    """fn 을 스레드로 돌리고 끝나면 on_done(ok, msg) 를 메인스레드에서 호출한다.

    QThread/객체 수명을 parent 에 매달아 GC 로 사라지지 않게 한다.
    """
    thread = QThread(parent)
    task = GitTask(fn, *args, **kwargs)
    task.moveToThread(thread)
    thread.started.connect(task.run)

    cleanup = _Cleanup(parent, thread, task, on_done)
    task.finished.connect(cleanup.run)

    if not hasattr(parent, "_tasks"):
        parent._tasks = set()
    parent._tasks.add((thread, task))
    thread.start()
    return thread
