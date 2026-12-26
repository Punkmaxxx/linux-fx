#!/usr/bin/env python3
"""Generate the FxSound-for-Linux app icon (PNG) with Qt, offscreen-safe."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import (QColor, QImage, QLinearGradient, QPainter, QPainterPath,
                           QPen, QPolygonF)
from PySide6.QtCore import QPointF


def draw_icon(size: int = 256) -> QImage:
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)

    # rounded square background with gradient
    rect = QRectF(size * 0.04, size * 0.04, size * 0.92, size * 0.92)
    grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
    grad.setColorAt(0.0, QColor("#22303f"))
    grad.setColorAt(0.55, QColor("#16202b"))
    grad.setColorAt(1.0, QColor("#0d131a"))
    path = QPainterPath()
    path.addRoundedRect(rect, size * 0.2, size * 0.2)
    p.fillPath(path, grad)
    p.setPen(QPen(QColor("#2f9ee6"), size * 0.015))
    p.drawPath(path)

    # equalizer bars
    bars = [0.32, 0.52, 0.74, 0.60, 0.90, 0.66, 0.46, 0.58]
    n = len(bars)
    pad = size * 0.17
    area_w = size - 2 * pad
    bw = area_w / (n * 1.55)
    gap = (area_w - n * bw) / max(n - 1, 1)
    base_y = size * 0.78
    max_h = size * 0.52
    for i, v in enumerate(bars):
        x = pad + i * (bw + gap)
        h = max_h * v
        r = QRectF(x, base_y - h, bw, h)
        g2 = QLinearGradient(r.topLeft(), r.bottomLeft())
        g2.setColorAt(0.0, QColor("#8fe7ff"))
        g2.setColorAt(0.5, QColor("#2f9ee6"))
        g2.setColorAt(1.0, QColor("#1b5d90"))
        p.setPen(Qt.NoPen)
        p.setBrush(g2)
        p.drawRoundedRect(r, bw * 0.35, bw * 0.35)

    # waveform accent line
    wave = QPainterPath()
    y0 = size * 0.84
    wave.moveTo(size * 0.16, y0)
    pts = [(0.26, 0.80), (0.34, 0.88), (0.42, 0.80), (0.50, 0.89), (0.58, 0.79),
           (0.66, 0.88), (0.74, 0.81), (0.84, 0.845)]
    for px, py in pts:
        wave.lineTo(size * px, size * py)
    p.setPen(QPen(QColor("#ff9a3d"), size * 0.022, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.drawPath(wave)
    p.end()
    return img


def main():
    out = Path(__file__).resolve().parent.parent / "gui" / "fxsound_linux" / "assets"
    out.mkdir(parents=True, exist_ok=True)
    for s in (512, 256, 128, 64, 48, 32):
        img = draw_icon(s)
        name = "fxsound-linux.png" if s == 256 else f"fxsound-linux-{s}.png"
        img.save(str(out / name))
        print("wrote", out / name)


if __name__ == "__main__":
    main()
