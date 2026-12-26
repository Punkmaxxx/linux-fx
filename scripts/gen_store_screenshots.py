#!/usr/bin/env python3
"""Generate 1920x1080 Snap Store / App Store screenshots, offscreen-safe.

Run:  QT_QPA_PLATFORM=offscreen /usr/bin/python3 scripts/gen_store_screenshots.py
Outputs: packaging/store/screenshots/01-main.png, 02-presets.png, 03-tray.png
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "gui"))

from PySide6.QtCore import QPointF, QRectF, QSize, Qt  # noqa: E402
from PySide6.QtGui import (QColor, QFont, QImage, QLinearGradient, QPainter,  # noqa: E402
                           QPainterPath, QPen, QPixmap, QRadialGradient)
from PySide6.QtWidgets import QApplication, QMenu  # noqa: E402

from fxsound_linux import app as appmod  # noqa: E402
from fxsound_linux.engine_ctl import Controller  # noqa: E402

W, H = 1920, 1080
ICON = REPO / "gui/fxsound_linux/assets/fxsound-linux-512.png"
OUT = REPO / "packaging/store/screenshots"


def font(size: int, weight: QFont.Weight = QFont.Normal) -> QFont:
    f = QFont("DejaVu Sans")
    f.setPixelSize(size)
    f.setWeight(weight)
    return f


def draw_background(p: QPainter):
    g = QLinearGradient(0, 0, W, H)
    g.setColorAt(0.0, QColor("#09131d"))
    g.setColorAt(0.45, QColor("#102233"))
    g.setColorAt(1.0, QColor("#0b1620"))
    p.fillRect(0, 0, W, H, g)
    # soft blue glow top-right, subtle teal bottom-left
    for cx, cy, radius, col in ((1450, -120, 720, "#1f6fb2"), (120, 1080, 650, "#145252")):
        rg = QRadialGradient(QPointF(cx, cy), radius)
        c = QColor(col)
        c.setAlpha(110)
        rg.setColorAt(0.0, c)
        c2 = QColor(col)
        c2.setAlpha(0)
        rg.setColorAt(1.0, c2)
        p.fillRect(0, 0, W, H, rg)


def draw_header(p: QPainter, title: str, subtitle: str):
    icon = QPixmap(str(ICON)).scaled(QSize(92, 92), Qt.KeepAspectRatio, Qt.SmoothTransformation)
    p.drawPixmap(86, 66, icon)
    p.setPen(QColor("#f3f7fb"))
    p.setFont(font(52, QFont.Bold))
    p.drawText(202, 116, title)
    p.setPen(QColor("#9db3c9"))
    p.setFont(font(24))
    p.drawText(204, 154, subtitle)
    # brand pill on the right
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(31, 43, 57, 220))
    pill = QRectF(W - 355, 82, 275, 46)
    p.drawRoundedRect(pill, 23, 23)
    p.setPen(QColor("#9fe3ff"))
    p.setFont(font(18, QFont.DemiBold))
    p.drawText(pill, Qt.AlignCenter, "PipeWire · Ubuntu 26.04")


def draw_chips(p: QPainter, chips: list[str], y: int = 990):
    f = font(19, QFont.DemiBold)
    p.setFont(f)
    fm = p.fontMetrics()
    widths = [fm.horizontalAdvance(c) + 52 for c in chips]
    total = sum(widths) + 22 * (len(chips) - 1)
    x = (W - total) / 2
    for text, w in zip(chips, widths):
        rect = QRectF(x, y, w, 44)
        p.setPen(QPen(QColor("#2a4258"), 1.5))
        p.setBrush(QColor(20, 31, 43, 230))
        p.drawRoundedRect(rect, 22, 22)
        p.setPen(QColor("#c9d9e8"))
        p.drawText(rect, Qt.AlignCenter, text)
        x += w + 22


def draw_footer(p: QPainter):
    p.setPen(QColor("#687f96"))
    p.setFont(font(17))
    p.drawText(QRectF(0, H - 34, W, 24), Qt.AlignCenter,
               "github.com/Punkmaxxx/linux-fx  ·  AGPL-3.0-or-later  ·  local-first audio, no account required")


def paste_window(p: QPainter, shot: QPixmap, x: int, y: int, width: int):
    scaled = shot.scaledToWidth(width, Qt.SmoothTransformation)
    h = scaled.height()
    # shadow
    for i, alpha in enumerate((24, 34, 46, 60)):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, alpha))
        p.drawRoundedRect(QRectF(x - 14 - i * 5, y - 10 - i * 5,
                                 width + 28 + i * 10, h + 20 + i * 10), 26 + i * 4, 26 + i * 4)
    # rounded clip
    path = QPainterPath()
    path.addRoundedRect(QRectF(x - 2, y - 2, width + 4, h + 4), 18, 18)
    p.save()
    p.setClipPath(path)
    p.drawPixmap(x, y, scaled)
    p.restore()
    path2 = QPainterPath()
    path2.addRoundedRect(QRectF(x - 1.5, y - 1.5, width + 3, h + 3), 18, 18)
    p.setPen(QPen(QColor("#36506a"), 2.5))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path2)


def select_preset(win, name: str):
    for i in range(win.preset_list.count()):
        it = win.preset_list.item(i)
        if it.data(Qt.UserRole) == name:
            win.preset_list.setCurrentRow(i)
            break
    win.app.processEvents() if hasattr(win, "app") else None


def grab_window(win) -> QPixmap:
    return win.grab()


def setup_window(app) -> tuple[appmod.MainWindow, Controller, tempfile.TemporaryDirectory]:
    tmp = tempfile.TemporaryDirectory()
    td = Path(tmp.name)
    old = {k: os.environ.get(k) for k in
           ("FXSOUND_NO_TRAY", "FXSOUND_ENGINE_MODE", "FXSOUND_CONFIG_DIR", "FXSOUND_SHM",
            "FXSOUND_AUTOSTART_DIR", "FXSOUND_AUTOSTART_EXEC")}
    os.environ["FXSOUND_NO_TRAY"] = "1"
    os.environ["FXSOUND_ENGINE_MODE"] = "direct"
    os.environ["FXSOUND_CONFIG_DIR"] = str(td / "cfg")
    os.environ["FXSOUND_SHM"] = str(td / "state.shm")
    os.environ["FXSOUND_AUTOSTART_DIR"] = str(td / "autostart")
    fake_bin = td / "bin" / "fxsound-linux"
    fake_bin.parent.mkdir(parents=True, exist_ok=True)
    fake_bin.write_text("#!/bin/sh\n")
    os.environ["FXSOUND_AUTOSTART_EXEC"] = str(fake_bin)
    appmod.engine_status = lambda: {"running": True, "mode": "direct",
                                    "service_active": True, "node": {"capture_id": 1}}
    Controller.ensure_engine = lambda self_ctl: True
    ctl = Controller(config_directory=td / "cfg", shm_path=td / "state.shm")
    win = appmod.MainWindow(ctl)
    win.resize(1120, 640)
    win.show()
    app.processEvents()
    win._timer.stop()
    return win, ctl, tmp


def grab_tray_menu(win, app) -> QPixmap:
    menu: QMenu = win.tray_menu
    menu.ensurePolished()
    menu.adjustSize()
    menu.show()
    app.processEvents()
    pix = menu.grab()
    menu.hide()
    app.processEvents()
    return pix


def main() -> int:
    app = QApplication.instance() or QApplication([])
    appmod.load_app_style(app)
    OUT.mkdir(parents=True, exist_ok=True)

    win, ctl, tmp = setup_window(app)
    try:
        # 1) Main view, Music preset, enhanced
        select_preset(win, "Music")
        win.spectrum.set_feedback({"spectrum": [0.28, 0.5, 0.42, 0.62, 0.74, 0.58, 0.46, 0.38, 0.30, 0.22],
                                   "peak_left": 0.84, "peak_right": 0.70, "frames": 123456})
        app.processEvents()
        shot = grab_window(win)
        canvas = QImage(W, H, QImage.Format_ARGB32)
        canvas.fill(Qt.transparent)
        p = QPainter(canvas)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        draw_background(p)
        draw_header(p, "FxSound for Linux",
                    "The FxSound sound enhancer on PipeWire — equalizer, bass, clarity and surround")
        paste_window(p, shot, 290, 196, 1340)
        draw_chips(p, ["5 FxSound effects", "10-band EQ + live spectrum", "32 factory presets", "System-wide"])
        draw_footer(p)
        p.end()
        canvas.save(str(OUT / "01-main.png"))

        # 2) Bass Boost + bypassed state (A/B comparison), filtered preset list
        win.preset_search.setText("bass")
        app.processEvents()
        select_preset(win, "Bass Boost")
        win.power_btn.setChecked(False)
        win.spectrum.set_feedback({"spectrum": [0.55, 0.72, 0.66, 0.58, 0.52, 0.44, 0.38, 0.30, 0.24, 0.18],
                                   "peak_left": 0.90, "peak_right": 0.78, "frames": 123456})
        app.processEvents()
        shot2 = grab_window(win)
        canvas2 = QImage(W, H, QImage.Format_ARGB32)
        p = QPainter(canvas2)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        draw_background(p)
        draw_header(p, "Presets & instant bypass",
                    "Factory, bonus and user presets with one-click A/B bypass — import & export .fac files")
        paste_window(p, shot2, 290, 196, 1340)
        draw_chips(p, ["Bypass without leaving the app", "Save your own presets", "Search presets", "Tray quick presets"])
        draw_footer(p)
        p.end()
        canvas2.save(str(OUT / "02-presets.png"))

        # 3) Tray controls + autostart
        win.preset_search.setText("")
        win.power_btn.setChecked(True)
        app.processEvents()
        win._refresh_tray_menu()
        menu_pix = grab_tray_menu(win, app)
        canvas3 = QImage(W, H, QImage.Format_ARGB32)
        p = QPainter(canvas3)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        draw_background(p)
        draw_header(p, "Tray control & start at login",
                    "Status dot in the panel, quick power/preset/EQ actions, close-to-tray and login autostart")
        # Left card: three tray icon states
        card = QRectF(120, 250, 780, 640)
        p.setPen(QPen(QColor("#2a4258"), 1.5))
        p.setBrush(QColor(17, 27, 38, 220))
        p.drawRoundedRect(card, 22, 22)
        p.setPen(QColor("#cfe0ef"))
        p.setFont(font(26, QFont.Bold))
        p.drawText(168, 308, "Tray icon reflects engine state")
        p.setPen(QColor("#8fa8bf"))
        p.setFont(font(19))
        p.drawText(168, 342, "Right-click for quick control — double-click to open")
        states = [("on", "Enhanced", "FxSound for Linux — Enhanced (system-wide)"),
                  ("bypass", "Bypassed", "FxSound for Linux — Bypassed (engine still running)"),
                  ("off", "Engine stopped", "FxSound for Linux — Engine stopped")]
        y = 390
        for state, label, tip in states:
            pm = appmod.make_tray_pixmap(state, 118)
            p.drawPixmap(168, y, pm)
            p.setPen(QColor("#f0f5fa"))
            p.setFont(font(25, QFont.DemiBold))
            p.drawText(320, y + 48, label)
            p.setPen(QColor("#8fa8bf"))
            p.setFont(font(17))
            p.drawText(320, y + 82, tip)
            y += 155
        # Right: actual tray menu captured
        menu_scaled = menu_pix.scaledToWidth(470, Qt.SmoothTransformation)
        mx, my = 1010, 250
        # shadow
        for i, alpha in enumerate((22, 32, 44, 56)):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, alpha))
            p.drawRoundedRect(QRectF(mx - 10 - i * 4, my - 8 - i * 4,
                                     menu_scaled.width() + 20 + i * 8,
                                     menu_scaled.height() + 16 + i * 8), 16 + i * 3, 16 + i * 3)
        p.drawPixmap(mx, my, menu_scaled)
        # callout for autostart in menu
        caption_x = mx + menu_scaled.width() + 48
        p.setPen(QColor("#cfe0ef"))
        p.setFont(font(24, QFont.Bold))
        p.drawText(caption_x, my + 100, "Start automatically")
        p.drawText(caption_x, my + 132, "at login")
        p.setPen(QColor("#9fe3ff"))
        p.setFont(font(18))
        p.drawText(caption_x, my + 174, "Launches hidden in the tray.")
        p.setPen(QColor("#8fa8bf"))
        p.setFont(font(17))
        p.drawText(caption_x, my + 208, "Installs a standard XDG")
        p.drawText(caption_x, my + 234, "autostart entry for your")
        p.drawText(caption_x, my + 260, "user account — toggle it")
        p.drawText(caption_x, my + 286, "off anytime.")
        draw_chips(p, ["Close to tray", "Autostart at login", "Engine stop/start", "Preset shortcuts"])
        draw_footer(p)
        p.end()
        canvas3.save(str(OUT / "03-tray.png"))
    finally:
        win._timer.stop()
        win.close()
        app.processEvents()
        ctl.close()
        tmp.cleanup()
    print("wrote", *(str(OUT / n) for n in ("01-main.png", "02-presets.png", "03-tray.png")), sep="\n  ")
    return 0


if __name__ == "__main__":
    sys.exit(main())
