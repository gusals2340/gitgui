# -*- coding: utf-8 -*-
"""GitGui 앱 아이콘을 그려 gitgui/assets/ 에 저장한다(살구색 곱슬털 강아지 + 니트 목둘레·갈색 조끼).

    python tools/make_icon.py

결과: icon.png(256), icon_16/32/48/64/128.png, icon.ico. 아이콘 모양을 바꾸면 이 파일만 고치고 다시 돌린다.
"""
import math
import os
import sys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen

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

    def fluff(color, x, y, rx, ry, bump=24, angle=0):
        """가장자리에 둥근 털 뭉치를 둘러 곱슬곱슬하게 보이는 타원."""
        p.save()
        p.translate(x, y)
        p.rotate(angle)
        oval(color, 0, 0, rx, ry)
        n = int(math.pi * (rx + ry) / bump)
        for i in range(n):
            t = 2 * math.pi * i / n
            r = bump * (0.9, 0.65, 0.78)[i % 3]
            oval(color, (rx - r * 0.35) * math.cos(t), (ry - r * 0.35) * math.sin(t), r, r)
        p.restore()

    def curls(color, points, width=7):
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap))
        for x, y, r, start in points:
            p.drawArc(QRectF(x - r, y - r, 2 * r, 2 * r), start * 16, 120 * 16)

    dark, ear, fur, light, cream = "#2a1c16", "#c2925f", "#dcb585", "#ecd3ad", "#fbefdb"
    # 몸(바탕 밖으로 나가지 않게 자른다) + 갈색 조끼
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(16, 16, 480, 480), 120, 120)
    p.setClipPath(clip)
    fluff(fur, 256, 450, 134, 80)
    vest = QPainterPath(QPointF(182, 392))
    vest.lineTo(330, 392)
    vest.cubicTo(330, 450, 310, 480, 292, 496)
    vest.lineTo(220, 496)
    vest.cubicTo(202, 480, 182, 450, 182, 392)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#6b4332"))
    p.drawPath(vest)
    p.setPen(QPen(QColor("#8a5d47"), 6, Qt.DotLine, Qt.RoundCap))
    for x in (218, 256, 294):
        p.drawLine(QPointF(x, 414), QPointF(x, 492))
    # 처진 털귀(머리 뒤) → 머리 → 정수리 털
    fluff(ear, 108, 262, 56, 108, 26, 22)
    fluff(ear, 404, 262, 56, 108, 26, -22)
    fluff(fur, 256, 230, 146, 136, 28)
    for x, y, r, ang in ((226, 100, 34, -20), (262, 88, 38, 5), (298, 104, 30, 30)):
        fluff(light, x, y, r * 0.7, r, 16, ang)
    fluff(light, 256, 190, 92, 62, 22)
    # 눈 둘레 밝은 털 → 눈
    for cx in (190, 322):
        oval(dark, cx, 244, 25, 27)
        oval("white", cx + 8, 235, 9, 9)
        oval("white", cx - 8, 255, 4, 4)
    # 주둥이: 양옆으로 퍼지는 밝은 수염
    fluff(cream, 214, 322, 62, 44, 20, -14)
    fluff(cream, 298, 322, 62, 44, 20, 14)
    fluff(cream, 256, 300, 42, 40, 16)
    # 코 + 입
    oval(dark, 256, 296, 34, 25)
    oval("#8d7d76", 246, 287, 11, 6)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(dark), 9, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(256, 320), QPointF(256, 340))
    p.drawArc(QRectF(216, 312, 40, 36), 215 * 16, 110 * 16)
    p.drawArc(QRectF(256, 312, 40, 36), 215 * 16, 110 * 16)
    # 흰 니트 목둘레
    for i in range(9):
        t = math.radians(150 - i * 15)
        x, y = 256 + 132 * math.cos(t), 330 + 74 * math.sin(t)
        oval("#fffaf0", x, y, 23, 23)
        curls("#d8c9ad", [(x, y, 11, 200)], 6)
    # 곱슬 털 결
    curls("#b98a58", [(150, 190, 18, 40), (362, 190, 18, 20), (170, 140, 15, 60), (340, 138, 15, 0),
                      (98, 250, 20, 200), (110, 310, 18, 220), (414, 250, 20, 220), (402, 310, 18, 200)])
    curls("#d3b080", [(230, 150, 20, 30), (282, 152, 20, 40), (256, 120, 16, 20),
                      (178, 322, 22, 190), (334, 322, 22, 230)])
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
