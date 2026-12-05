# -*- coding: utf-8 -*-
"""재사용 위젯: 단일 diff 뷰어 + 커밋 그래프 컬럼 델리게이트."""
from __future__ import annotations

import difflib
import re

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import (QColor, QFont, QIcon, QPainter, QPen, QPixmap,
                           QTextCharFormat, QTextCursor)
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog,
                               QDialogButtonBox, QHBoxLayout, QInputDialog,
                               QLabel, QMenu, QMessageBox, QPlainTextEdit,
                               QProgressBar, QPushButton, QSplitter,
                               QStackedWidget, QStyle, QStyledItemDelegate,
                               QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from .gitclient import GitError

# 레인 색상(8색 순환)
LANE_COLORS = [
    "#2f7bd6", "#2ca05a", "#c85b28", "#8a4fbd", "#c9a227",
    "#3aa8a8", "#c2417f", "#5b6b7a",
]


# 파일 상태 코드 -> (배경색, 기호). +(추가)/−(삭제)처럼 기호로도 구분되게 한다.
_FILE_STATUS_STYLE = {
    "A": ("#2ea043", "+"), "D": ("#f85149", "−"), "M": ("#d29922", "M"),
    "R": ("#8957e5", "R"), "C": ("#8957e5", "C"), "T": ("#388bfd", "T"),
    "?": ("#8b949e", "?"), "!": ("#8b949e", "!"), "U": ("#f85149", "!"),
}


def status_icon(code: str, size: int = 14) -> QIcon:
    """파일 상태 한 글자 코드를 색 배지 아이콘으로: 목록 텍스트("수정"/"추가" 등)를
    그대로 두고 아이콘만 덧붙여 한눈에 구분되게 한다(가시성 보강)."""
    color, symbol = _FILE_STATUS_STYLE.get(code, ("#8b949e", "?"))
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setBrush(QColor(color))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(0, 0, size, size, 3, 3)
    f = QFont()
    f.setBold(True)
    f.setPointSize(int(size * 0.55))
    p.setFont(f)
    p.setPen(QColor("white"))
    p.drawText(pix.rect(), Qt.AlignCenter, symbol)
    p.end()
    return QIcon(pix)


_AVATAR_COLORS = ["#5c6bc0", "#26a69a", "#ef5350", "#8d6e63", "#7e57c2",
                 "#26c6da", "#66bb6a", "#ffa726", "#ec407a", "#789262"]


def avatar_pixmap(name: str, size: int = 40) -> QPixmap:
    """작성자 이름을 해시한 색 원 안에 이니셜을 넣은 간단한 아바타(네트워크 없이 로컬 생성)."""
    name = (name or "?").strip()
    seed = sum(ord(ch) for ch in name) if name else 0
    color = _AVATAR_COLORS[seed % len(_AVATAR_COLORS)]
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setBrush(QColor(color))
    p.setPen(Qt.NoPen)
    p.drawEllipse(0, 0, size, size)
    f = QFont()
    f.setPointSize(int(size * 0.42))
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor("white"))
    p.drawText(pix.rect(), Qt.AlignCenter, name[:1].upper() or "?")
    p.end()
    return pix


class _LineNumberArea(QWidget):
    """DiffView 왼쪽에 붙는 줄 번호 거터."""

    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self):
        return QSize(self.editor._line_number_area_width(), 0)

    def paintEvent(self, event):
        self.editor._paint_line_numbers(event)


class DiffView(QPlainTextEdit):
    """+/- 라인에 색을 입힌 통합 diff 뷰어(읽기 전용), 왼쪽에 줄 번호 표시.

    interactive=True 이면 헝크(@@ 블록) 위에서 우클릭해
    스테이지/언스테이지/되돌리기를 헝크 단위로 할 수 있다.
    """

    def __init__(self, parent=None, interactive: bool = False):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        f = QFont("Consolas")
        f.setStyleHint(QFont.Monospace)
        f.setPointSize(10)
        self.setFont(f)
        self._fmt_add = self._mk("#e6ffed", "#22863a")
        self._fmt_del = self._mk("#ffeef0", "#b31d28")
        self._fmt_hunk = self._mk("#f1f8ff", "#005cc5")
        self._fmt_meta = self._mk(None, "#6a737d")

        self._interactive = interactive
        self._ctx_path = None
        self._ctx_staged = False
        self._header = ""
        self._hunk_spans: list = []   # [(start_block, end_block, hunk_text), ...]
        self._nav_hunks: list = []    # [(start_block, end_block), ...] — 다음/이전 변경 이동용(파일 여러 개 섞여도 동작)
        self._nav_index = -1
        self._nav_highlight = None    # (start_block_no, end_block_no) — 테두리로 감싸 강조할 범위
        self.on_hunk_action = None    # Callable[[str, str, str], None] (action, path, patch)
        if interactive:
            self.setContextMenuPolicy(Qt.CustomContextMenu)
            self.customContextMenuRequested.connect(self._show_hunk_menu)

        self._line_number_area = _LineNumberArea(self)
        self.blockCountChanged.connect(lambda _: self._update_line_number_area_width())
        self.updateRequest.connect(self._update_line_number_area)
        self._update_line_number_area_width()

    # ------------------------------------------------------ 줄 번호 거터
    def _line_number_area_width(self) -> int:
        digits = len(str(max(1, self.blockCount())))
        return 8 + self.fontMetrics().horizontalAdvance("9") * digits

    def _update_line_number_area_width(self):
        self.setViewportMargins(self._line_number_area_width(), 0, 0, 0)

    def _update_line_number_area(self, rect, dy):
        if dy:
            self._line_number_area.scroll(0, dy)
        else:
            self._line_number_area.update(0, rect.y(), self._line_number_area.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_line_number_area_width()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cr = self.contentsRect()
        self._line_number_area.setGeometry(
            QRect(cr.left(), cr.top(), self._line_number_area_width(), cr.height()))

    def _paint_line_numbers(self, event):
        painter = QPainter(self._line_number_area)
        painter.fillRect(event.rect(), QColor("#f0f1f2"))
        block = self.firstVisibleBlock()
        block_number = block.blockNumber()
        top = int(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + int(self.blockBoundingRect(block).height())
        painter.setPen(QColor("#9aa0a6"))
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                painter.drawText(0, top, self._line_number_area.width() - 4,
                                 self.fontMetrics().height(), Qt.AlignRight, str(block_number + 1))
            block = block.next()
            top = bottom
            bottom = top + int(self.blockBoundingRect(block).height())
            block_number += 1

    @staticmethod
    def _mk(bg, fg):
        fmt = QTextCharFormat()
        if bg:
            fmt.setBackground(QColor(bg))
        if fg:
            fmt.setForeground(QColor(fg))
        return fmt

    def show_text(self, text: str, path: str = None, staged: bool = False):
        self.clear()
        self._ctx_path, self._ctx_staged = path, staged
        self._header, self._hunk_spans, self._nav_hunks, self._nav_index = "", [], [], -1
        self._nav_highlight = None
        if not text:
            self.setPlainText("(변경 없음)")
            return
        self.setPlainText(text)

        lines = text.split("\n")
        if lines and lines[-1] == "":
            lines = lines[:-1]
        if self._interactive and path and lines and lines[0].startswith("diff --git"):
            first = next((i for i, l in enumerate(lines) if l.startswith("@@")), None)
            if first is not None:
                self._header = "\n".join(lines[:first]) + "\n"
                start = first
                for i in range(first + 1, len(lines) + 1):
                    if i == len(lines) or lines[i].startswith("@@"):
                        self._hunk_spans.append((start, i - 1, "\n".join(lines[start:i]) + "\n"))
                        start = i

        # 다음/이전 변경 이동용 헝크 경계 — 파일 여러 개가 섞인 diff(커밋 전체 diff)도 지원.
        # 헝크(@@)부터 다음 헝크나 다음 파일 헤더(diff --git) 직전까지를 한 구간으로 본다.
        starts = [i for i, l in enumerate(lines) if l.startswith("@@")]
        for idx, s in enumerate(starts):
            end = starts[idx + 1] - 1 if idx + 1 < len(starts) else len(lines) - 1
            for j in range(s + 1, end + 1):
                if lines[j].startswith("diff --git"):
                    end = j - 1
                    break
            self._nav_hunks.append((s, end))

        cur = self.textCursor()
        block = self.document().firstBlock()
        while block.isValid():
            line = block.text()
            fmt = None
            if line.startswith("@@"):
                fmt = self._fmt_hunk
            elif line.startswith(("+++", "---", "diff ", "index ", "new file", "deleted file",
                                  "similarity ", "rename ", "old mode", "new mode")):
                fmt = self._fmt_meta
            elif line.startswith("+"):
                fmt = self._fmt_add
            elif line.startswith("-"):
                fmt = self._fmt_del
            if fmt is not None:
                cur.setPosition(block.position())
                cur.setPosition(block.position() + block.length() - 1, QTextCursor.KeepAnchor)
                cur.setCharFormat(fmt)
            block = block.next()
        self.moveCursor(QTextCursor.Start)

    # ------------------------------------------------- 이전/다음 변경으로 이동
    def goto_next_hunk(self):
        self._goto_hunk(1)

    def goto_prev_hunk(self):
        self._goto_hunk(-1)

    def _goto_hunk(self, direction: int):
        if not self._nav_hunks:
            return
        self._nav_index = (self._nav_index + direction) % len(self._nav_hunks)
        start_block, end_block = self._nav_hunks[self._nav_index]
        start = self.document().findBlockByNumber(start_block)
        end = self.document().findBlockByNumber(end_block)
        if not start.isValid():
            return
        # 캐럿은 헝크 맨 앞(칸 0)에만 둔다 — 범위 전체를 실제 선택(selection)으로
        # 잡으면 Qt 가 선택 끝(긴 줄의 맨 오른쪽일 수 있음)을 보여주려고 가로
        # 스크롤을 제멋대로 옆으로 끌고 간다("스크롤이 옆으로 드래그되면 안 돼" 버그).
        # 강조 표시는 실제 선택이 아니라 ExtraSelection 배경색으로만 한다.
        self.setTextCursor(QTextCursor(start))
        self.centerCursor()
        self.horizontalScrollBar().setValue(0)
        self._nav_highlight = (start_block, end_block)
        self.viewport().update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._nav_highlight is None:
            return
        start_no, end_no = self._nav_highlight
        start = self.document().findBlockByNumber(start_no)
        end = self.document().findBlockByNumber(end_no)
        if not start.isValid() or not end.isValid():
            return
        top = int(self.blockBoundingGeometry(start).translated(self.contentOffset()).top())
        bottom = int(self.blockBoundingGeometry(end).translated(self.contentOffset()).bottom())
        if bottom < 0 or top > self.viewport().height():
            return   # 강조한 헝크가 지금 화면 밖이면 그릴 필요 없음
        pen_w = 4
        rect = QRect(pen_w // 2, top + pen_w // 2,
                    self.viewport().width() - pen_w, max(1, bottom - top - pen_w))
        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setBrush(QColor(255, 82, 0, 35))      # 은은한 채움으로 눈에 더 띄게
        painter.setPen(QPen(QColor("#e65100"), pen_w))  # 두껍고 진한 주황 테두리
        painter.drawRoundedRect(rect, 5, 5)

    def _show_hunk_menu(self, pos):
        if not self._hunk_spans or not self.on_hunk_action:
            return
        block_no = self.cursorForPosition(pos).blockNumber()
        hunk = next((t for s, e, t in self._hunk_spans if s <= block_no <= e), None)
        if hunk is None:
            return
        patch = self._header + hunk
        menu = QMenu(self)
        if self._ctx_staged:
            menu.addAction("이 헝크 언스테이지",
                           lambda: self.on_hunk_action("unstage", self._ctx_path, patch))
        else:
            menu.addAction("이 헝크 스테이지",
                           lambda: self.on_hunk_action("stage", self._ctx_path, patch))
            menu.addAction("이 헝크 되돌리기",
                           lambda: self.on_hunk_action("discard", self._ctx_path, patch))
        menu.exec(self.viewport().mapToGlobal(pos))


class _DiffPane(QPlainTextEdit):
    """나란히 보기의 한쪽 컬럼(읽기 전용)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        f = QFont("Consolas")
        f.setStyleHint(QFont.Monospace)
        f.setPointSize(10)
        self.setFont(f)


class SideBySideDiffView(QWidget):
    """unified diff 텍스트를 좌(이전)/우(이후) 두 컬럼으로 나눠 보여준다.

    같은 헝크 안에서 연속된 '-' 줄들과 연속된 '+' 줄들을 줄 단위로 나란히
    짝지어 배치한다(개수가 다르면 짧은 쪽을 빈 줄로 채움) — diff-to-side-by-side
    변환의 표준적인 방식으로, 완벽한 줄 단위 정렬은 아니지만 리뷰용으로 충분하다.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(1)
        self.left = _DiffPane(self)
        self.right = _DiffPane(self)
        lay.addWidget(self.left)
        lay.addWidget(self.right)

        self._syncing = False
        self.left.verticalScrollBar().valueChanged.connect(
            lambda v: self._sync(self.right, v))
        self.right.verticalScrollBar().valueChanged.connect(
            lambda v: self._sync(self.left, v))

    def _sync(self, other, value):
        if self._syncing:
            return
        self._syncing = True
        other.verticalScrollBar().setValue(value)
        self._syncing = False

    def show_text(self, text: str):
        left_lines, right_lines, lfmt, rfmt = self._split(text or "")
        self._fill(self.left, left_lines, lfmt)
        self._fill(self.right, right_lines, rfmt)

    @staticmethod
    def _fill(pane, lines, fmts):
        pane.setPlainText("\n".join(lines))
        cur = pane.textCursor()
        block = pane.document().firstBlock()
        i = 0
        while block.isValid():
            fmt = fmts[i] if i < len(fmts) else None
            if isinstance(fmt, list):
                # 글자 단위 구간 목록 — 수정된 줄에서 실제로 달라진 부분만 진하게.
                for start, end, f in fmt:
                    cur.setPosition(block.position() + start)
                    cur.setPosition(block.position() + end, QTextCursor.KeepAnchor)
                    cur.setCharFormat(f)
            elif fmt is not None:
                cur.setPosition(block.position())
                cur.setPosition(block.position() + block.length() - 1, QTextCursor.KeepAnchor)
                cur.setCharFormat(fmt)
            block = block.next()
            i += 1

    @staticmethod
    def _split(text):
        fmt_add = DiffView._mk("#e6ffed", "#22863a")
        fmt_del = DiffView._mk("#ffeef0", "#b31d28")
        fmt_add_strong = DiffView._mk("#8ae69a", "#0b4a1e")   # 수정된 줄에서 실제로 바뀐 글자
        fmt_del_strong = DiffView._mk("#ffb3bd", "#6e0a16")
        fmt_hunk = DiffView._mk("#f1f8ff", "#005cc5")
        fmt_meta = DiffView._mk(None, "#6a737d")

        def char_spans(old: str, new: str, is_left: bool) -> list:
            """같은 줄이 양쪽에 다 있을 때(수정된 줄) 어느 글자가 바뀌었는지
            찾아 그 구간만 진한 색으로, 그대로인 구간은 옅은 색으로 돌려준다
            (줄 전체가 아니라 '여기가 바뀌었다'를 한눈에 보여주기 위함)."""
            base, strong = (fmt_del, fmt_del_strong) if is_left else (fmt_add, fmt_add_strong)
            sm = difflib.SequenceMatcher(None, old, new)
            spans = []
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                start, end = (i1, i2) if is_left else (j1, j2)
                if end <= start:
                    continue
                spans.append((start, end, base if tag == "equal" else strong))
            return spans

        left, right, lfmt, rfmt = [], [], [], []
        dels, adds = [], []

        def flush():
            n = max(len(dels), len(adds))
            for i in range(n):
                d = dels[i] if i < len(dels) else ""
                a = adds[i] if i < len(adds) else ""
                left.append(d)
                right.append(a)
                if d and a:
                    lfmt.append(char_spans(d, a, is_left=True))
                    rfmt.append(char_spans(d, a, is_left=False))
                else:
                    lfmt.append(fmt_del if d else None)
                    rfmt.append(fmt_add if a else None)
            dels.clear()
            adds.clear()

        lines = text.split("\n")
        if lines and lines[-1] == "":
            lines = lines[:-1]
        for line in lines:
            if line.startswith(("diff ", "index ", "+++", "---", "new file",
                                "deleted file", "similarity ", "rename ",
                                "old mode", "new mode")):
                flush()
                left.append(line); lfmt.append(fmt_meta)
                right.append(line); rfmt.append(fmt_meta)
            elif line.startswith("@@"):
                flush()
                left.append(line); lfmt.append(fmt_hunk)
                right.append(line); rfmt.append(fmt_hunk)
            elif line.startswith("-"):
                dels.append(line)
            elif line.startswith("+"):
                adds.append(line)
            else:
                flush()
                left.append(line); lfmt.append(None)
                right.append(line); rfmt.append(None)
        flush()
        return left, right, lfmt, rfmt


class DiffPanel(QWidget):
    """통합 diff 뷰 / 나란히 보기를 토글할 수 있는 diff 패널.

    DiffView 와 같은 show_text(text, path, staged) 인터페이스를 그대로 쓸 수
    있게 감싸서, 기존 mainwindow.py 호출부를 바꾸지 않아도 되게 한다.
    """

    def __init__(self, parent=None, interactive: bool = False):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)

        toggle_row = QHBoxLayout()
        self._prev_hunk_btn = QPushButton("▲ 이전 변경")
        self._prev_hunk_btn.setToolTip("이전으로 변경된 부분으로 이동해 강조 표시")
        self._prev_hunk_btn.clicked.connect(lambda: self.unified.goto_prev_hunk())
        self._next_hunk_btn = QPushButton("▼ 다음 변경")
        self._next_hunk_btn.setToolTip("다음으로 변경된 부분으로 이동해 강조 표시")
        self._next_hunk_btn.clicked.connect(lambda: self.unified.goto_next_hunk())
        toggle_row.addWidget(self._prev_hunk_btn)
        toggle_row.addWidget(self._next_hunk_btn)
        toggle_row.addStretch(1)
        self._side_cb = QCheckBox("나란히 보기")
        self._side_cb.toggled.connect(self._toggle)
        toggle_row.addWidget(self._side_cb)
        lay.addLayout(toggle_row)

        self._stack = QStackedWidget()
        self.unified = DiffView(interactive=interactive)
        self._side = SideBySideDiffView()
        self._stack.addWidget(self.unified)
        self._stack.addWidget(self._side)
        lay.addWidget(self._stack)

        self._last_text = ""

    @property
    def on_hunk_action(self):
        return self.unified.on_hunk_action

    @on_hunk_action.setter
    def on_hunk_action(self, fn):
        self.unified.on_hunk_action = fn

    def _toggle(self, checked):
        self._stack.setCurrentIndex(1 if checked else 0)
        if checked:
            self._side.show_text(self._last_text)

    def show_text(self, text: str, path: str = None, staged: bool = False):
        self._last_text = text or ""
        self.unified.show_text(text, path=path, staged=staged)
        if self._side_cb.isChecked():
            self._side.show_text(self._last_text)
        has_hunks = bool(self.unified._nav_hunks)
        self._prev_hunk_btn.setEnabled(has_hunks)
        self._next_hunk_btn.setEnabled(has_hunks)


class TextDialog(QDialog):
    """Blame / 파일 히스토리처럼 읽기 전용 텍스트를 보여주는 간단한 창."""

    def __init__(self, parent, title: str, text: str):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(900, 600)
        view = QPlainTextEdit(self)
        view.setReadOnly(True)
        view.setLineWrapMode(QPlainTextEdit.NoWrap)
        f = QFont("Consolas")
        f.setStyleHint(QFont.Monospace)
        f.setPointSize(10)
        view.setFont(f)
        view.setPlainText(text)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.addWidget(view)


class ProgressDialog(QDialog):
    """fetch/pull/push 가 git --progress 로 내보내는 줄을 실시간으로 보여주는 창.

    퍼센트("45%")가 보이면 그 값으로 진행바를 채우고, 아직 안 보이면(압축 전
    단계 등) 진행바를 불확정(인디터미닛) 모드로 돌린다.
    """

    _PERCENT = re.compile(r"(\d{1,3})%")

    def __init__(self, parent, title: str):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(False)
        self.resize(440, 120)
        lay = QVBoxLayout(self)
        self.label = QLabel("준비 중…")
        lay.addWidget(self.label)
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        lay.addWidget(self.bar)

    def update_line(self, line: str):
        self.label.setText(line)
        m = self._PERCENT.search(line)
        if m:
            self.bar.setRange(0, 100)
            self.bar.setValue(min(100, int(m.group(1))))
        else:
            self.bar.setRange(0, 0)


class GitignoreDialog(QDialog):
    """저장소 루트의 .gitignore 를 직접 편집하는 창."""

    def __init__(self, parent, text: str):
        super().__init__(parent)
        self.setWindowTitle(".gitignore 편집")
        self.resize(700, 500)
        lay = QVBoxLayout(self)
        self.editor = QPlainTextEdit(self)
        self.editor.setLineWrapMode(QPlainTextEdit.NoWrap)
        f = QFont("Consolas")
        f.setStyleHint(QFont.Monospace)
        f.setPointSize(10)
        self.editor.setFont(f)
        self.editor.setPlainText(text)
        lay.addWidget(self.editor)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def text(self) -> str:
        return self.editor.toPlainText()


class InteractiveRebaseDialog(QDialog):
    """pick/edit/squash/drop 순서를 정해 비대화형 'git rebase -i' 를 위한 todo 를 만드는 창."""

    ACTIONS = ["pick", "edit", "squash", "drop"]

    def __init__(self, parent, commits: list):
        super().__init__(parent)
        self.setWindowTitle("인터랙티브 리베이스")
        self.resize(640, 420)
        self._commits = list(commits)   # 과거 -> 최신 순, 화면도 같은 순서(위 = 과거)

        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(
            "위에서 아래로 적용됩니다(위 = 과거 커밋). 행을 선택하고 ▲▼로 순서를 바꿀 수 있습니다."))

        self.table = QTableWidget(len(self._commits), 3)
        self.table.setHorizontalHeaderLabels(["동작", "커밋", "메시지"])
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setColumnWidth(0, 90)
        self.table.setColumnWidth(1, 80)
        for row, c in enumerate(self._commits):
            combo = QComboBox()
            combo.addItems(self.ACTIONS)
            self.table.setCellWidget(row, 0, combo)
            for col, text in ((1, c.short), (2, c.subject)):
                item = QTableWidgetItem(text)
                item.setFlags(Qt.ItemIsEnabled)
                self.table.setItem(row, col, item)
        lay.addWidget(self.table)

        btn_row = QHBoxLayout()
        up = QPushButton("▲ 위로")
        up.clicked.connect(lambda: self._move(-1))
        down = QPushButton("▼ 아래로")
        down.clicked.connect(lambda: self._move(1))
        btn_row.addWidget(up)
        btn_row.addWidget(down)
        btn_row.addStretch(1)
        lay.addLayout(btn_row)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def _move(self, delta: int):
        row = self.table.currentRow()
        target = row + delta
        if row < 0 or target < 0 or target >= self.table.rowCount():
            return
        a, b = self.table.cellWidget(row, 0), self.table.cellWidget(target, 0)
        ai, bi = a.currentIndex(), b.currentIndex()
        a.setCurrentIndex(bi)
        b.setCurrentIndex(ai)
        for col in (1, 2):
            a_item, b_item = self.table.item(row, col), self.table.item(target, col)
            a_text, b_text = a_item.text(), b_item.text()
            a_item.setText(b_text)
            b_item.setText(a_text)
        self._commits[row], self._commits[target] = self._commits[target], self._commits[row]
        self.table.selectRow(target)

    def build_todo(self) -> str:
        code = {"pick": "p", "edit": "e", "squash": "s"}
        lines = []
        for row, c in enumerate(self._commits):
            action = self.table.cellWidget(row, 0).currentText()
            if action == "drop":
                continue
            lines.append(f"{code[action]} {c.short} {c.subject}")
        return "\n".join(lines) + ("\n" if lines else "")


class ConflictResolveDialog(QDialog):
    """충돌 파일의 base/ours/theirs 를 나란히 보여주고, 고친 내용을 저장+스테이지한다."""

    def __init__(self, parent, path: str, base_text: str, ours_text: str,
                theirs_text: str, merged_text: str):
        super().__init__(parent)
        self.setWindowTitle(f"충돌 해결 — {path}")
        self.resize(1000, 650)

        lay = QVBoxLayout(self)
        top = QSplitter(Qt.Horizontal)
        top.addWidget(self._readonly_pane("BASE(공통 조상)", base_text))
        top.addWidget(self._readonly_pane("OURS(내 쪽)", ours_text))
        top.addWidget(self._readonly_pane("THEIRS(상대 쪽)", theirs_text))
        lay.addWidget(top, 3)

        lay.addWidget(QLabel("<b>결과(직접 편집 후 저장)</b>"))
        self.editor = QPlainTextEdit()
        self.editor.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.editor.setFont(self._mono_font())
        self.editor.setPlainText(merged_text)
        lay.addWidget(self.editor, 2)

        btn_row = QHBoxLayout()
        use_ours = QPushButton("우리 것 전체 사용")
        use_ours.clicked.connect(lambda: self.editor.setPlainText(ours_text))
        use_theirs = QPushButton("상대 것 전체 사용")
        use_theirs.clicked.connect(lambda: self.editor.setPlainText(theirs_text))
        btn_row.addWidget(use_ours)
        btn_row.addWidget(use_theirs)
        btn_row.addStretch(1)
        lay.addLayout(btn_row)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    @staticmethod
    def _mono_font() -> QFont:
        f = QFont("Consolas")
        f.setStyleHint(QFont.Monospace)
        f.setPointSize(10)
        return f

    @classmethod
    def _readonly_pane(cls, title: str, text: str) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.addWidget(QLabel(f"<b>{title}</b>"))
        view = QPlainTextEdit()
        view.setReadOnly(True)
        view.setLineWrapMode(QPlainTextEdit.NoWrap)
        view.setFont(cls._mono_font())
        view.setPlainText(text or "(없음 — 추가/삭제된 쪽)")
        lay.addWidget(view)
        return w

    def resolved_text(self) -> str:
        return self.editor.toPlainText()


class RemoteManagerDialog(QDialog):
    """원격(remote) 추가/삭제/이름변경/URL변경을 즉시 적용하는 창."""

    def __init__(self, parent, client):
        super().__init__(parent)
        self.client = client
        self.setWindowTitle("원격 관리")
        self.resize(560, 320)
        lay = QVBoxLayout(self)

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["이름", "URL"])
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        lay.addWidget(self.table)

        btn_row = QHBoxLayout()
        for text, slot in [("추가…", self._add), ("삭제", self._remove),
                           ("이름 변경…", self._rename), ("URL 변경…", self._set_url)]:
            b = QPushButton(text)
            b.clicked.connect(slot)
            btn_row.addWidget(b)
        btn_row.addStretch(1)
        lay.addLayout(btn_row)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.accept)
        lay.addWidget(buttons)

        self._reload()

    def _reload(self):
        self.table.setRowCount(0)
        for name in self.client.remotes():
            try:
                url = self.client.remote_url(name)
            except GitError:
                url = ""
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(name))
            self.table.setItem(row, 1, QTableWidgetItem(url))

    def _selected_name(self):
        row = self.table.currentRow()
        return self.table.item(row, 0).text() if row >= 0 else None

    def _run(self, fn):
        try:
            fn()
        except GitError as e:
            QMessageBox.critical(self, "git 오류", str(e))
        self._reload()

    def _add(self):
        name, ok = QInputDialog.getText(self, "원격 추가", "이름:")
        if not ok or not name:
            return
        url, ok = QInputDialog.getText(self, "원격 추가", "URL:")
        if not ok or not url:
            return
        self._run(lambda: self.client.remote_add(name, url))

    def _remove(self):
        name = self._selected_name()
        if not name:
            return
        if QMessageBox.question(self, "원격 삭제", f"'{name}' 을(를) 삭제할까요?") != QMessageBox.Yes:
            return
        self._run(lambda: self.client.remote_remove(name))

    def _rename(self):
        name = self._selected_name()
        if not name:
            return
        new, ok = QInputDialog.getText(self, "이름 변경", "새 이름:", text=name)
        if not ok or not new or new == name:
            return
        self._run(lambda: self.client.remote_rename(name, new))

    def _set_url(self):
        name = self._selected_name()
        if not name:
            return
        cur_url = self.table.item(self.table.currentRow(), 1).text()
        url, ok = QInputDialog.getText(self, "URL 변경", "새 URL:", text=cur_url)
        if not ok or not url:
            return
        self._run(lambda: self.client.remote_set_url(name, url))


class GraphDelegate(QStyledItemDelegate):
    """LogModel 0번 컬럼: 왼쪽에 그래프 레인, 오른쪽에 refs 배지 + 메시지."""

    COL_W = 14          # 레인 간격(px)
    DOT_R = 4           # 노드 반지름

    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.model = model

    def _graph_px(self):
        return self.model.graph_width * self.COL_W + 8

    def paint(self, painter: QPainter, option, index):
        commit = index.data(Qt.UserRole)
        if commit is None:
            super().paint(painter, option, index)
            return

        painter.save()
        is_current = getattr(commit, "current", False)
        if option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(option.rect, option.palette.highlight())
            text_color = option.palette.highlightedText().color()
        else:
            if is_current:
                painter.fillRect(option.rect, QColor(67, 160, 71, 40))
            text_color = option.palette.text().color()

        r = option.rect
        if is_current:
            painter.setPen(QPen(QColor("#2e7d32"), 3))
            painter.drawLine(r.left() + 1, r.top(), r.left() + 1, r.bottom())
        painter.setRenderHint(QPainter.Antialiasing, True)
        cx0 = r.left() + 6
        midy = r.center().y() + 1

        def lane_x(col):
            return cx0 + col * self.COL_W + self.COL_W / 2

        def color(col):
            return QColor(LANE_COLORS[col % len(LANE_COLORS)])

        # 통과 레인
        for col in commit.passthru:
            painter.setPen(QPen(color(col), 2))
            x = lane_x(col)
            painter.drawLine(x, r.top(), x, r.bottom())

        nx = lane_x(commit.lane)
        # 위쪽(자식)에서 들어오는 선
        for col in commit.child_lanes:
            painter.setPen(QPen(color(col), 2))
            painter.drawLine(lane_x(col), r.top(), nx, midy)
        # 노드 위 절반(자식 방향으로 이어지는 세로선)
        painter.setPen(QPen(color(commit.lane), 2))
        painter.drawLine(nx, r.top(), nx, midy)
        # 아래쪽(부모)으로 나가는 선
        for col in commit.parent_lanes:
            painter.setPen(QPen(color(col), 2))
            painter.drawLine(nx, midy, lane_x(col), r.bottom())

        # 노드
        painter.setPen(QPen(color(commit.lane).darker(130), 1))
        painter.setBrush(color(commit.lane))
        painter.drawEllipse(int(nx - self.DOT_R), int(midy - self.DOT_R),
                            self.DOT_R * 2, self.DOT_R * 2)

        # refs 배지 + 메시지
        x = cx0 + self._graph_px()
        painter.setRenderHint(QPainter.Antialiasing, False)
        fm = option.fontMetrics
        if is_current:
            label = "현재 위치"
            w = fm.horizontalAdvance(label) + 10
            painter.setBrush(QColor("#a5d6a7"))
            painter.setPen(QPen(QColor("#2e7d32")))
            painter.drawRoundedRect(x, r.top() + 3, w, r.height() - 6, 3, 3)
            bold = QFont(option.font)
            bold.setBold(True)
            painter.setFont(bold)
            painter.setPen(QPen(QColor("#1b5e20")))
            painter.drawText(x + 5, midy + fm.ascent() // 2 - 1, label)
            painter.setFont(option.font)
            x += w + 4
        for name, kind in _parse_refs(commit.refs):
            bg = {"head": "#ffd54f", "local": "#c8e6c9",
                  "remote": "#bbdefb", "tag": "#e1bee7"}.get(kind, "#eceff1")
            # 원격 배지는 이름에 "origin/..." 이 붙어 로컬과 구분되지만, 로컬/HEAD
            # 배지는 색만 다르고 글자로는 구분이 안 됐다 — "로컬이면 로컬이라고
            # 옆에 붙이라"는 지적대로 글자를 덧붙인다(색만으로 구분 금지).
            label = f"{name} (로컬)" if kind in ("head", "local") else name
            w = fm.horizontalAdvance(label) + 10
            painter.setBrush(QColor(bg))
            painter.setPen(QPen(QColor("#90a4ae")))
            painter.drawRoundedRect(x, r.top() + 3, w, r.height() - 6, 3, 3)
            painter.setPen(QPen(QColor("#263238")))
            painter.drawText(x + 5, midy + fm.ascent() // 2 - 1, label)
            x += w + 4

        painter.setPen(QPen(text_color))
        msg_rect = r.adjusted(x - r.left() + 2, 0, -4, 0)
        elided = fm.elidedText(commit.subject, Qt.ElideRight, msg_rect.width())
        painter.drawText(msg_rect, Qt.AlignVCenter | Qt.AlignLeft, elided)
        painter.restore()

    def sizeHint(self, option, index):
        return QSize(self._graph_px() + 240, 22)


def _parse_refs(decoration: str):
    """git %D 문자열 -> [(표시이름, 종류), ...]"""
    out = []
    if not decoration:
        return out
    for raw in decoration.split(", "):
        raw = raw.strip()
        if not raw:
            continue
        if raw.startswith("HEAD -> "):
            out.append((raw[8:], "head"))
        elif raw == "HEAD":
            out.append(("HEAD", "head"))
        elif raw.startswith("tag: "):
            out.append((raw[5:], "tag"))
        elif "/" in raw:
            out.append((raw, "remote"))
        else:
            out.append((raw, "local"))
    return out
