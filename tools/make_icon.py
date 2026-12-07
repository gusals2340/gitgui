# -*- coding: utf-8 -*-
"""GitGui 앱 아이콘을 그려 gitgui/assets/ 에 저장한다(웃는 얼굴 + 머리 위 브랜치).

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

    # 머리 위 브랜치(안테나): 본줄기 + 옆가지, 끝에 동그란 커밋
    p.setPen(QPen(QColor("white"), 20, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(256, 190), QPointF(256, 96))
    p.drawLine(QPointF(256, 150), QPointF(352, 104))
    for (x, y, r, c) in ((256, 84, 30, "#3fb950"), (360, 98, 24, "#ff9f1c")):
        p.setPen(QPen(QColor("white"), 12))
        p.setBrush(QColor(c))
        p.drawEllipse(QPointF(x, y), r, r)

    # 눈: 흰자 + 눈동자 + 반짝이
    p.setPen(Qt.NoPen)
    for cx in (178, 334):
        p.setBrush(QColor("white"))
        p.drawEllipse(QPointF(cx, 262), 52, 62)
        p.setBrush(QColor("#14284b"))
        p.drawEllipse(QPointF(cx + 6, 272), 30, 38)
        p.setBrush(QColor("white"))
        p.drawEllipse(QPointF(cx + 16, 258), 10, 10)

    # 볼터치 + 웃는 입
    p.setBrush(QColor(255, 140, 170, 170))
    p.drawEllipse(QPointF(110, 352), 34, 22)
    p.drawEllipse(QPointF(402, 352), 34, 22)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#14284b"), 20, Qt.SolidLine, Qt.RoundCap))
    p.drawArc(QRectF(200, 318, 112, 80), 200 * 16, 140 * 16)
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
