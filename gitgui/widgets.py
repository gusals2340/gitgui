# -*- coding: utf-8 -*-
"""재사용 위젯: 단일 diff 뷰어 + 커밋 그래프 컬럼 델리게이트."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import (QColor, QFont, QPainter, QPen, QTextCharFormat,
                           QTextCursor)
from PySide6.QtWidgets import QPlainTextEdit, QStyledItemDelegate

# 레인 색상(8색 순환)
LANE_COLORS = [
    "#2f7bd6", "#2ca05a", "#c85b28", "#8a4fbd", "#c9a227",
    "#3aa8a8", "#c2417f", "#5b6b7a",
]


class DiffView(QPlainTextEdit):
    """+/- 라인에 색을 입힌 통합 diff 뷰어(읽기 전용)."""

    def __init__(self, parent=None):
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

    @staticmethod
    def _mk(bg, fg):
        fmt = QTextCharFormat()
        if bg:
            fmt.setBackground(QColor(bg))
        if fg:
            fmt.setForeground(QColor(fg))
        return fmt

    def show_text(self, text: str):
        self.clear()
        if not text:
            self.setPlainText("(변경 없음)")
            return
        self.setPlainText(text)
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
        if option.state & 0x00000020:  # QStyle.State_Selected
            painter.fillRect(option.rect, option.palette.highlight())
            text_color = option.palette.highlightedText().color()
        else:
            text_color = option.palette.text().color()

        r = option.rect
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
        for name, kind in _parse_refs(commit.refs):
            bg = {"head": "#ffd54f", "local": "#c8e6c9",
                  "remote": "#bbdefb", "tag": "#e1bee7"}.get(kind, "#eceff1")
            w = fm.horizontalAdvance(name) + 10
            painter.setBrush(QColor(bg))
            painter.setPen(QPen(QColor("#90a4ae")))
            painter.drawRoundedRect(x, r.top() + 3, w, r.height() - 6, 3, 3)
            painter.setPen(QPen(QColor("#263238")))
            painter.drawText(x + 5, midy + fm.ascent() // 2 - 1, name)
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
