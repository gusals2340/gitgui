# -*- coding: utf-8 -*-
"""GitGui 앱 아이콘을 만들어 gitgui/assets/ 에 저장한다(강아지 그림 + 커밋 선 + 브랜치 배지).

    python tools/make_icon.py

원본 그림: tools/icon_source.webp (1024x1024). 결과: icon.png(256), icon_16/32/48/64/128.png, icon.ico.
"""
import os
import sys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "gitgui", "assets")
SOURCE = os.path.join(HERE, "icon_source.webp")
CROP = QRectF(122, 121, 780, 780)   # 원본의 둥근 타일 안쪽(바깥 흰 여백·그림자 제외)


def draw(size: int = 512) -> QImage:
    source = QImage(SOURCE)
    if source.isNull():
        raise SystemExit("원본 그림을 읽지 못했습니다: " + SOURCE)
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.scale(size / 512, size / 512)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(16, 16, 480, 480), 120, 120)
    p.setClipPath(clip)
    # 이후 좌표는 원본 그림 좌표로 쓴다
    p.translate(16, 16)
    p.scale(480 / CROP.width(), 480 / CROP.width())
    p.translate(-CROP.x(), -CROP.y())
    p.drawImage(0, 0, source)

    def node(x, y, r, color):
        p.setPen(QPen(QColor("white"), 8))
        p.setBrush(QColor(color))
        p.drawEllipse(QPointF(x, y), r, r)

    # 왼쪽 위(빈 곳): 커밋 선(본줄기 + 갈라진 가지)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#2f7bd6"), 16, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(180, 255), QPointF(180, 440))
    branch = QPainterPath(QPointF(180, 400))
    branch.cubicTo(180, 355, 236, 365, 236, 315)
    p.setPen(QPen(QColor("#2ca05a"), 16, Qt.SolidLine, Qt.RoundCap))
    p.drawPath(branch)
    node(180, 255, 24, "#2f7bd6")
    node(236, 308, 24, "#2ca05a")
    node(180, 440, 24, "#2f7bd6")

    # 오른쪽 아래: 브랜치 배지
    node(772, 782, 90, "#e8601c")
    white = QPen(QColor("white"), 17, Qt.SolidLine, Qt.RoundCap)
    p.setPen(white)
    p.setBrush(Qt.NoBrush)
    p.drawLine(QPointF(744, 742), QPointF(744, 822))
    fork = QPainterPath(QPointF(806, 756))
    fork.cubicTo(806, 794, 744, 778, 744, 808)
    p.drawPath(fork)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("white"))
    for x, y in ((744, 736), (744, 828), (806, 750)):
        p.drawEllipse(QPointF(x, y), 20, 20)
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
