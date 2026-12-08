# -*- coding: utf-8 -*-
"""GitGui 앱 아이콘을 그려 gitgui/assets/ 에 저장한다(귀 늘어진 강아지 + 커밋 모양 이름표).

    python tools/make_icon.py

결과: icon.png(256), icon_16/32/48/64/128.png, icon.ico. 아이콘 모양을 바꾸면 이 파일만 고치고 다시 돌린다.
"""
import os
import sys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QLinearGradient, QPainter, QPen

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gitgui", "assets")


def draw(size: int = 512) -> QImage:
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.scale(size / 512, size / 512)

    # 바탕: 둥근 사각형 + 파란 그라데이션
    g = QLinearGradient(0, 0, 0, 512)
    g.setColorAt(0, QColor("#6aaeff"))
    g.setColorAt(1, QColor("#1f6feb"))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(g))
    p.drawRoundedRect(QRectF(16, 16, 480, 480), 120, 120)

    def oval(color, x, y, rx, ry, angle=0):
        p.save()
        p.translate(x, y)
        p.rotate(angle)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawEllipse(QPointF(0, 0), rx, ry)
        p.restore()

    dark, brown, tan, cream = "#3b2418", "#8a5230", "#e8a85c", "#fff4e0"
    # 늘어진 귀(머리 뒤) → 머리 → 이마 흰 줄 → 주둥이
    oval(brown, 104, 248, 66, 142, 24)
    oval(brown, 408, 248, 66, 142, -24)
    oval(tan, 256, 262, 172, 164)
    oval(cream, 256, 196, 34, 100)
    oval(cream, 256, 340, 112, 84)
    # 눈: 크고 까맣게 + 반짝이 두 개
    for cx in (184, 328):
        oval(dark, cx, 254, 34, 40)
        oval("white", cx + 11, 238, 13, 13)
        oval("white", cx - 10, 270, 6, 6)
    # 볼터치
    for cx in (130, 382):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 120, 150, 150))
        p.drawEllipse(QPointF(cx, 322), 30, 19)
    # 혀(입 선 뒤) → 코 → 입
    oval("#ff7d93", 256, 388, 30, 36)
    p.setPen(QPen(QColor("#e0556f"), 6, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(256, 380), QPointF(256, 404))
    oval(dark, 256, 306, 38, 27)
    oval("white", 245, 296, 11, 7)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(dark), 13, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(256, 330), QPointF(256, 354))
    p.drawArc(QRectF(200, 314, 56, 54), 200 * 16, 140 * 16)
    p.drawArc(QRectF(256, 314, 56, 54), 200 * 16, 140 * 16)
    # 목걸이 + 커밋 모양 이름표
    p.setPen(QPen(QColor("#e5484d"), 26, Qt.SolidLine, Qt.RoundCap))
    p.drawArc(QRectF(140, 300, 232, 142), 218 * 16, 104 * 16)
    p.setPen(QPen(QColor("white"), 10))
    p.setBrush(QColor("#3fb950"))
    p.drawEllipse(QPointF(256, 452), 28, 28)
    p.end()
    return img


def main():
    os.makedirs(OUT, exist_ok=True)
    big = draw(512)
    for s in (16, 32, 48, 64, 128, 256):
        im = big.scaled(s, s, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        im.save(os.path.join(OUT, "icon.png" if s == 256 else "icon_%d.png" % s))
    big.scaled(256, 256, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).save(os.path.join(OUT, "icon.ico"))
    print("저장:", os.path.abspath(OUT))


if __name__ == "__main__":
    sys.exit(main())
