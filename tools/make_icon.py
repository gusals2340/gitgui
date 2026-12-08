# -*- coding: utf-8 -*-
"""GitGui 앱 아이콘을 그려 gitgui/assets/ 에 저장한다(복슬복슬한 살구색 강아지 + 빨간 골지 옷·이름표).

    python tools/make_icon.py

결과: icon.png(256), icon_16/32/48/64/128.png, icon.ico. 아이콘 모양을 바꾸면 이 파일만 고치고 다시 돌린다.
"""
import math
import os
import random
import sys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
                           QRadialGradient)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gitgui", "assets")


def draw(size: int = 512) -> QImage:
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.scale(size / 512, size / 512)
    rnd = random.Random(7)   # 돌릴 때마다 같은 털 모양이 나오게

    def fill(brush, path_or_rect):
        p.setPen(Qt.NoPen)
        p.setBrush(brush)
        if isinstance(path_or_rect, QPainterPath):
            p.drawPath(path_or_rect)
        else:
            p.drawEllipse(path_or_rect)

    def oval(color, x, y, rx, ry):
        fill(QColor(color), QRectF(x - rx, y - ry, 2 * rx, 2 * ry))

    def furry(x, y, rx, ry, base, edge, strands, angle=0, flow=(0.0, 0.35), count=420, length=22):
        """음영 있는 타원 위에 털 가닥을 심는다. 가닥은 가운데에서 바깥쪽 + flow 방향으로 눕는다."""
        p.save()
        p.translate(x, y)
        p.rotate(angle)
        g = QRadialGradient(QPointF(-rx * 0.25, -ry * 0.35), max(rx, ry) * 1.35)
        g.setColorAt(0, QColor(base))
        g.setColorAt(1, QColor(edge))
        fill(QBrush(g), QRectF(-rx, -ry, 2 * rx, 2 * ry))
        for i in range(count):
            t = rnd.uniform(0, 2 * math.pi)
            r = math.sqrt(rnd.random()) if i % 3 else rnd.uniform(0.88, 1.0)   # 셋 중 하나는 가장자리
            sx, sy = rx * r * math.cos(t), ry * r * math.sin(t)
            dx, dy = math.cos(t) * r + flow[0], math.sin(t) * r + flow[1]
            n = math.hypot(dx, dy) or 1
            ln = length * rnd.uniform(0.6, 1.25)
            ex, ey = sx + dx / n * ln, sy + dy / n * ln
            bend = rnd.uniform(-0.45, 0.45) * ln
            path = QPainterPath(QPointF(sx, sy))
            path.quadTo((sx + ex) / 2 - dy / n * bend, (sy + ey) / 2 + dx / n * bend, ex, ey)
            c = QColor(strands[rnd.randrange(len(strands))])
            c.setAlpha(rnd.randint(150, 235))
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(c, rnd.uniform(3.0, 6.0), Qt.SolidLine, Qt.RoundCap))
            p.drawPath(path)
        p.restore()

    base, edge = "#f8d3a2", "#d9985a"
    strands = ["#f3c68c", "#e9b274", "#fbdcb0", "#d99a5e", "#ffe8c6"]
    ear_strands = ["#e3a263", "#cd8a4c", "#f0bd80", "#b9783f"]

    clip = QPainterPath()
    clip.addRoundedRect(QRectF(16, 16, 480, 480), 120, 120)
    p.setClipPath(clip)
    # 바탕: 사진의 전나무 느낌 초록 + 빨간 열매
    g = QLinearGradient(0, 0, 0, 512)
    g.setColorAt(0, QColor("#3f7a52"))
    g.setColorAt(1, QColor("#1f4a33"))
    p.fillRect(QRectF(0, 0, 512, 512), QBrush(g))
    for x, y in ((62, 92), (88, 74), (90, 108), (438, 112), (462, 90), (466, 128)):
        oval("#d7262f", x, y, 15, 15)
        oval("#ff8b86", x - 5, y - 5, 4, 4)

    # 빨간 골지 옷
    body = QPainterPath(QPointF(104, 520))
    body.cubicTo(108, 400, 170, 362, 256, 362)
    body.cubicTo(342, 362, 404, 400, 408, 520)
    g = QLinearGradient(104, 360, 408, 520)
    g.setColorAt(0, QColor("#f0414b"))
    g.setColorAt(1, QColor("#b3141f"))
    fill(QBrush(g), body)
    p.save()
    p.setClipPath(body, Qt.IntersectClip)
    p.setBrush(Qt.NoBrush)
    for x in range(110, 420, 22):
        p.setPen(QPen(QColor(120, 0, 10, 90), 5))
        p.drawLine(QPointF(x, 360), QPointF(256 + (x - 256) * 1.25, 520))
    p.restore()

    # 귀(머리 뒤) → 머리 → 정수리 털
    for side in (-1, 1):
        furry(256 + side * 144, 262, 54, 98, "#ecb375", "#c4813f", ear_strands, angle=-side * 20,
              flow=(side * 0.2, 0.9), count=300, length=28)
    furry(256, 220, 138, 128, base, edge, strands, count=720, length=24)
    furry(252, 108, 58, 42, "#fcdcae", "#e9b678", strands, flow=(0.15, -0.8), count=150, length=26)
    furry(256, 180, 74, 50, "#fde0b6", "#efc188", strands, flow=(0, -0.3), count=130, length=18)

    # 눈: 갈색 눈동자, 위를 올려다보게 반짝이를 위쪽에
    for cx in (194, 318):
        oval("#b67a46", cx, 232, 29, 28)
        oval("#2b1710", cx, 232, 24, 25)
        oval("#6e3d1e", cx, 240, 15, 12)
        oval("#1a0d08", cx, 229, 13, 14)
        oval("white", cx + 8, 222, 8, 8)
        oval("white", cx - 9, 240, 4, 4)

    # 주둥이 수염 → 코 → 입
    for side in (-1, 1):
        furry(256 + side * 40, 306, 54, 38, "#fff0d8", "#f3c993", ["#fff3df", "#f6d3a3", "#eab87c"],
              angle=side * 18, flow=(side * 0.6, 0.55), count=150, length=24)
    furry(256, 342, 44, 30, "#fde6c4", "#efc188", strands, flow=(0, 0.8), count=90, length=18)
    nose = QPainterPath(QPointF(224, 280))
    nose.cubicTo(232, 266, 280, 266, 288, 280)
    nose.cubicTo(292, 296, 272, 310, 256, 312)
    nose.cubicTo(240, 310, 220, 296, 224, 280)
    fill(QColor("#2a1712"), nose)
    oval("#8b6a60", 245, 278, 12, 6)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#6b3b25"), 8, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(256, 312), QPointF(256, 328))
    p.drawArc(QRectF(222, 306, 34, 32), 215 * 16, 110 * 16)
    p.drawArc(QRectF(256, 306, 34, 32), 215 * 16, 110 * 16)

    # 베이지 깃 + 고리 + 둥근 이름표
    collar = QPainterPath(QPointF(152, 366))
    collar.cubicTo(196, 400, 316, 400, 360, 366)
    collar.cubicTo(352, 420, 300, 442, 256, 442)
    collar.cubicTo(212, 442, 160, 420, 152, 366)
    g = QLinearGradient(0, 366, 0, 442)
    g.setColorAt(0, QColor("#f3e6cd"))
    g.setColorAt(1, QColor("#d3bf9b"))
    fill(QBrush(g), collar)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#c9a14a"), 8))
    p.drawEllipse(QPointF(256, 424), 12, 12)
    p.setPen(QPen(QColor("#4a3a30"), 7))
    p.setBrush(QColor("#fbf6ea"))
    p.drawEllipse(QPointF(256, 464), 33, 33)
    # 이름표 안의 커밋 그래프(점 두 개 + 가지)
    p.setPen(QPen(QColor("#4a3a30"), 6, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(248, 448), QPointF(248, 482))
    p.drawLine(QPointF(248, 470), QPointF(270, 456))
    for x, y in ((248, 450), (248, 480), (270, 454)):
        oval("#4a3a30", x, y, 6, 6)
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
