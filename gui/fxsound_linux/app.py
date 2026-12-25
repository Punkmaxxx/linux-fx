"""FxSound for Linux - PySide6 desktop UI.

Layout follows FxSound: power switch, five effect sliders (Fidelity, Ambience,
Surround, Dynamic Boost, Bass), 10-band graphic EQ, preset list (built-in,
bonus, user), live spectrum display.  All changes go straight to the engine
through shared memory (state.shm), so they apply on the next audio block.
"""
from __future__ import annotations

import os
import socket
import sys
from pathlib import Path

from PySide6.QtCore import QObject, QRectF, QSocketNotifier, Qt, QTimer, Signal
from PySide6.QtGui import (QAction, QColor, QIcon, QKeySequence, QLinearGradient, QPainter,
                           QPainterPath, QPalette, QPen, QPixmap)
from PySide6.QtWidgets import (QApplication, QCheckBox, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QInputDialog, QLabel, QListWidget,
                               QListWidgetItem, QMainWindow, QMenu, QMessageBox,
                               QPushButton, QSizePolicy, QSlider, QSystemTrayIcon,
                               QVBoxLayout, QWidget)

from . import config as cfg
from .engine_ctl import Controller, engine_status
from .presets import parse_fac_file, preset_from_state, serialize_fac, user_presets_dir
from .shm import EFFECT_NAMES

APP_TITLE = "FxSound for Linux"

STYLE = """
QMainWindow, QWidget#root { background: #14171c; }
QWidget { color: #e8ecf2; font-size: 13px; }
QMenuBar { background: #1a1e25; color: #c9d3df; padding: 2px 6px; }
QMenuBar::item:selected { background: #2a313c; }
QMenu { background: #1d222a; border: 1px solid #2f3742; padding: 4px; }
QMenu::item:selected { background: #2f3a47; }
QFrame#card { background: #1b2027; border: 1px solid #262d37; border-radius: 10px; }
QLabel#section { color: #8fa1b3; font-size: 11px; font-weight: 600; letter-spacing: 1px; }
QLabel#title { font-size: 18px; font-weight: 700; color: #f2f5f9; }
QLabel#subtitle { color: #7f8ea0; font-size: 11px; }
QLabel#value { color: #9fd6ff; font-weight: 600; min-width: 34px; }
QLabel#statusPill { background: #1f2a33; color: #7fe3b0; border-radius: 11px;
                    padding: 3px 12px; font-size: 11px; font-weight: 600; }
QLabel#statusPill[state="off"] { color: #b6c2cf; background: #232a33; }
QLabel#statusPill[state="error"] { color: #ff9c8a; background: #33201e; }
QPushButton#power {
    background: #232a33; border: 2px solid #39434f; border-radius: 34px;
    color: #8b99aa; font-size: 22px; font-weight: 700;
}
QPushButton#power:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1f8f6a, stop:1 #27b884);
    border: 2px solid #3fe0a4; color: #06231a;
}
QPushButton#power:hover { border-color: #5b6b7d; }
QSlider::groove:horizontal { height: 6px; background: #262e38; border-radius: 3px; }
QSlider::sub-page:horizontal { background: #2f9ee6; border-radius: 3px; }
QSlider::handle:horizontal {
    background: #eaf6ff; width: 16px; height: 16px; margin: -5px 0; border-radius: 8px;
    border: 2px solid #2f9ee6;
}
QSlider::handle:horizontal:hover { background: #ffffff; }
QSlider#eqSlider::groove:vertical { width: 6px; background: #262e38; border-radius: 3px; }
QSlider#eqSlider::sub-page:vertical { background: #262e38; }
QSlider#eqSlider::add-page:vertical { background: #2f9ee6; border-radius: 3px; }
QSlider#eqSlider::handle:vertical {
    background: #eaf6ff; height: 14px; width: 20px; margin: 0 -7px; border-radius: 6px;
    border: 2px solid #2f9ee6;
}
QListWidget { background: #1b2027; border: 1px solid #262d37; border-radius: 8px;
              outline: none; padding: 4px; }
QListWidget::item { padding: 5px 8px; border-radius: 5px; color: #cfd9e4; }
QListWidget::item:selected { background: #273c50; color: #fff; }
QListWidget::item:disabled { color: #5e6c7c; font-size: 10px; font-weight: 700;
                             letter-spacing: 1px; padding-top: 8px; }
QPushButton { background: #232b35; border: 1px solid #333d49; border-radius: 6px;
              padding: 5px 12px; color: #d5dee8; }
QPushButton:hover { background: #2c3642; }
QPushButton:checked { background: #24425a; border-color: #2f9ee6; color: #eaf6ff; }
QCheckBox { color: #cfd9e4; }
QLabel#hint { color: #6e7c8c; font-size: 11px; }
"""


def load_app_style(app: QApplication):
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor("#14171c"))
    pal.setColor(QPalette.Base, QColor("#1b2027"))
    pal.setColor(QPalette.Text, QColor("#e8ecf2"))
    pal.setColor(QPalette.WindowText, QColor("#e8ecf2"))
    pal.setColor(QPalette.Button, QColor("#232b35"))
    pal.setColor(QPalette.ButtonText, QColor("#d5dee8"))
    pal.setColor(QPalette.Highlight, QColor("#2f9ee6"))
    pal.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    app.setPalette(pal)


class SpectrumWidget(QWidget):
    """10-band spectrum bars + peak meter from shared memory."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.values = [0.0] * 10
        self.peaks = [0.0] * 10
        self.peak_l = 0.0
        self.peak_r = 0.0
        self.setMinimumHeight(74)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_feedback(self, fb):
        if not fb:
            return
        spec = fb.get("spectrum") or []
        for i in range(10):
            v = float(spec[i]) if i < len(spec) else 0.0
            v = max(0.0, min(1.0, v))
            self.values[i] = v
            self.peaks[i] = max(v, self.peaks[i] * 0.94)
        self.peak_l = float(fb.get("peak_left") or 0.0)
        self.peak_r = float(fb.get("peak_right") or 0.0)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#1b2027"))
        n = 10
        gap = 6
        bw = max(8.0, (w - 2 * gap * n) / n)
        base_y = h - 8
        max_h = h - 14
        grad = QLinearGradient(0, base_y - max_h, 0, base_y)
        grad.setColorAt(0.0, QColor("#7fe0ff"))
        grad.setColorAt(0.55, QColor("#2f9ee6"))
        grad.setColorAt(1.0, QColor("#1c4e78"))
        for i in range(n):
            x = gap + i * (bw + gap)
            vh = max(2.0, self.values[i] * max_h)
            p.setPen(Qt.NoPen)
            p.setBrush(grad)
            p.drawRoundedRect(int(x), int(base_y - vh), int(bw), int(vh), 2, 2)
            ph = self.peaks[i] * max_h
            if ph > 3:
                p.setPen(QPen(QColor("#d7f4ff"), 2))
                p.drawLine(int(x), int(base_y - ph), int(x + bw), int(base_y - ph))
        p.setPen(QColor("#7f8ea0"))
        p.setFont(self.font())
        p.drawText(8, h - 12, "L")
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#2f9ee6"))
        p.drawRect(20, h - 20, int(min(1.0, self.peak_l) * 60), 6)
        p.setPen(QColor("#7f8ea0"))
        p.drawText(88, h - 12, "R")
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#2f9ee6"))
        p.drawRect(100, h - 20, int(min(1.0, self.peak_r) * 60), 6)
        p.end()


TRAY_STATE_COLORS = {"on": "#35d07f", "bypass": "#ffb347", "off": "#e2574c"}
TRAY_TIPS = {
    "on": "FxSound for Linux — Enhanced (system-wide)",
    "bypass": "FxSound for Linux — Bypassed (engine still running)",
    "off": "FxSound for Linux — Engine stopped",
}


def make_tray_pixmap(state: str, size: int) -> QPixmap:
    """Draw the tray icon for a state: equalizer bars + status dot.

    Small sizes (<= 26 px, what panels actually show) use a simplified three-bar
    glyph so the shapes stay crisp; larger sizes get the full badge artwork.
    """
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    s = float(size)
    if state == "on":
        c_top, c_bottom = QColor("#9fe3ff"), QColor("#2f9ee6")
    elif state == "bypass":
        c_top, c_bottom = QColor("#b7c8d9"), QColor("#62788c")
    else:
        c_top, c_bottom = QColor("#93a0ae"), QColor("#6b7785")
    dot_color = QColor(TRAY_STATE_COLORS.get(state, TRAY_STATE_COLORS["off"]))

    if size <= 26:
        bars = [0.52, 0.92, 0.68]
        n = len(bars)
        pad = s * 0.07
        bw = s * 0.16
        gap = s * 0.055
        base = s * 0.93
        maxh = s * 0.80
        for i, v in enumerate(bars):
            x = pad + i * (bw + gap)
            h = max(s * 0.10, maxh * v)
            r = QRectF(x, base - h, bw, h)
            g = QLinearGradient(r.topLeft(), r.bottomLeft())
            g.setColorAt(0.0, c_top)
            g.setColorAt(1.0, c_bottom)
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawRoundedRect(r, bw * 0.4, bw * 0.4)
        d = s * 0.42
        cx = s - d * 0.55
        cy = s - d * 0.55
        p.setPen(QPen(QColor("#0d131a"), max(1.0, s * 0.06)))
        p.setBrush(dot_color)
        p.drawEllipse(QRectF(cx - d / 2, cy - d / 2, d, d))
        p.end()
        return pm

    m = s * 0.06
    bg = QPainterPath()
    bg.addRoundedRect(QRectF(m, m, s - 2 * m, s - 2 * m), s * 0.22, s * 0.22)
    p.fillPath(bg, QColor("#18232f"))
    p.setPen(QPen(QColor("#3a4b5e"), max(1.0, s * 0.03)))
    p.setBrush(Qt.NoBrush)
    p.drawPath(bg)
    bars = [0.34, 0.58, 0.78, 0.52, 0.92, 0.66]
    n = len(bars)
    pad = s * 0.20
    area = s - 2 * pad
    bw = area / (n * 1.7)
    gap = (area - n * bw) / max(n - 1, 1)
    base = s * 0.72
    maxh = s * 0.46
    for i, v in enumerate(bars):
        x = pad + i * (bw + gap)
        h = max(s * 0.06, maxh * v)
        r = QRectF(x, base - h, bw, h)
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0.0, c_top)
        g.setColorAt(1.0, c_bottom)
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(r, bw * 0.35, bw * 0.35)
    d = s * 0.30
    cx, cy = s - m - d * 0.55, s - m - d * 0.55
    p.setPen(QPen(QColor("#101820"), max(1.0, s * 0.04)))
    p.setBrush(dot_color)
    p.drawEllipse(QRectF(cx - d / 2, cy - d / 2, d, d))
    p.end()
    return pm


def make_tray_icon(state: str) -> QIcon:
    icon = QIcon()
    for sz in (22, 24, 32, 48, 64):
        icon.addPixmap(make_tray_pixmap(state, sz))
    return icon


def notify_existing_instance(sock_path: Path, message: bytes = b"show\n") -> bool:
    """Ask a running GUI instance to raise its window (single-instance)."""
    try:
        if not Path(sock_path).exists():
            return False
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(0.6)
        s.connect(str(sock_path))
        s.sendall(message)
        s.close()
        return True
    except OSError:
        return False


class InstanceServer(QObject):
    """Unix-socket listener so a second launch raises the existing window."""

    def __init__(self, sock_path: Path, callback, parent=None):
        super().__init__(parent)
        self.path = Path(sock_path)
        self.callback = callback
        self._sock = None
        self._notifier = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            try:
                self.path.unlink()
            except OSError:
                pass
            srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            srv.bind(str(self.path))
            srv.listen(4)
            srv.setblocking(False)
            self._sock = srv
            self._notifier = QSocketNotifier(srv.fileno(), QSocketNotifier.Read, self)
            self._notifier.activated.connect(self._on_activated)
        except OSError:
            self.close()

    def _on_activated(self, *_args):
        if not self._sock:
            return
        try:
            conn, _ = self._sock.accept()
        except OSError:
            return
        try:
            conn.settimeout(0.2)
            try:
                conn.recv(64)
            except OSError:
                pass
        finally:
            conn.close()
        if os.environ.get("FXSOUND_DEBUG") == "1":
            print("fxdebug: instance socket activation", flush=True)
        if self.callback:
            self.callback()

    def close(self):
        if self._notifier is not None:
            try:
                self._notifier.setEnabled(False)
                self._notifier.deleteLater()
            except Exception:
                pass
            self._notifier = None
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
        try:
            if self.path.exists():
                self.path.unlink()
        except OSError:
            pass


class MainWindow(QMainWindow):
    def __init__(self, controller: Controller):
        super().__init__()
        self.ctl = controller
        self._updating = False
        self._force_quit = False
        self._tray_notice_shown = False
        self._last_enhanced = False
        self._last_running = False
        self._tray_state = None
        self._tray_icon_painted = None
        self._tray_menu_sig = None
        self.setWindowTitle(APP_TITLE)
        self.resize(1120, 700)
        self.setMinimumSize(960, 640)
        icon_path = Path(__file__).resolve().parent / "assets" / "fxsound-linux.png"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        self._build_menu()
        self._build_ui()
        self._setup_tray()
        self._load_settings_into_ui()
        self._refresh_presets()
        self._refresh_engine_status()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(40)
        self._status_timer_counter = 0

    # ------------------------------------------------------------------ menu
    def _build_menu(self):
        mb = self.menuBar()
        m_file = mb.addMenu("&File")
        act_save = QAction("Save preset as…", self)
        act_save.setShortcut(QKeySequence("Ctrl+S"))
        act_save.triggered.connect(self._save_preset)
        m_file.addAction(act_save)
        act_import = QAction("Import .fac preset…", self)
        act_import.triggered.connect(self._import_preset)
        m_file.addAction(act_import)
        act_export = QAction("Export current as .fac…", self)
        act_export.triggered.connect(self._export_preset)
        m_file.addAction(act_export)
        m_file.addSeparator()
        act_hide = QAction("Hide to tray", self)
        act_hide.setShortcut(QKeySequence("Ctrl+W"))
        act_hide.triggered.connect(self._hide_to_tray)
        m_file.addAction(act_hide)
        act_quit = QAction("Quit (leave engine running)", self)
        act_quit.setShortcut(QKeySequence("Ctrl+Q"))
        act_quit.triggered.connect(self._quit_keep_engine)
        m_file.addAction(act_quit)
        act_quit_off = QAction("Disable FxSound && Quit", self)
        act_quit_off.triggered.connect(self._disable_and_quit)
        m_file.addAction(act_quit_off)

        m_engine = mb.addMenu("&Engine")
        a = QAction("Start / ensure engine running", self)
        a.triggered.connect(self._engine_start)
        m_engine.addAction(a)
        a = QAction("Restart engine", self)
        a.triggered.connect(self._engine_restart)
        m_engine.addAction(a)
        a = QAction("Stop engine (disable system-wide processing)", self)
        a.triggered.connect(self._engine_stop)
        m_engine.addAction(a)
        m_engine.addSeparator()
        a = QAction("Open config folder", self)
        a.triggered.connect(self._open_config_folder)
        m_engine.addAction(a)

        m_help = mb.addMenu("&Help")
        a = QAction("About / Credits", self)
        a.triggered.connect(self._about)
        m_help.addAction(a)

    # -------------------------------------------------------------------- ui
    def _build_ui(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(16, 12, 16, 12)
        outer.setSpacing(10)

        # --- header row
        header = QHBoxLayout()
        header.setSpacing(12)
        self.power_btn = QPushButton("⏻")
        self.power_btn.setObjectName("power")
        self.power_btn.setCheckable(True)
        self.power_btn.setFixedSize(68, 68)
        self.power_btn.setCursor(Qt.PointingHandCursor)
        self.power_btn.toggled.connect(self._on_power_toggle)
        header.addWidget(self.power_btn)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        title = QLabel("FxSound for Linux")
        title.setObjectName("title")
        subtitle = QLabel("Equalizer · Bass · Clarity · Surround · Dynamic Boost")
        subtitle.setObjectName("subtitle")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        header.addLayout(title_col)
        header.addStretch(1)

        self.status_pill = QLabel("Starting…")
        self.status_pill.setObjectName("statusPill")
        header.addWidget(self.status_pill)
        outer.addLayout(header)

        # --- body: main column + presets column
        body = QHBoxLayout()
        body.setSpacing(12)
        outer.addLayout(body, 1)

        left = QVBoxLayout()
        left.setSpacing(10)
        body.addLayout(left, 1)

        # --- effects card
        fx_card = QFrame()
        fx_card.setObjectName("card")
        fx_lay = QVBoxLayout(fx_card)
        fx_lay.setContentsMargins(14, 10, 14, 12)
        fx_lay.setSpacing(8)
        fx_lay.addWidget(self._section_label("EFFECTS"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(6)
        self.fx_sliders = []
        self.fx_value_labels = []
        for i, name in enumerate(EFFECT_NAMES):
            lbl = QLabel(name)
            lbl.setMinimumWidth(106)
            slider = QSlider(Qt.Horizontal)
            slider.setRange(0, 1000)
            slider.setSingleStep(10)
            slider.setPageStep(50)
            slider.valueChanged.connect(lambda v, idx=i: self._on_effect_changed(idx, v))
            val = QLabel("0.0")
            val.setObjectName("value")
            val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            row = i // 2
            col = (i % 2) * 3
            if i == 4:
                row = 2
                col = 0
            grid.addWidget(lbl, row, col)
            grid.addWidget(slider, row, col + 1)
            grid.addWidget(val, row, col + 2)
            self.fx_sliders.append(slider)
            self.fx_value_labels.append(val)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(4, 1)
        fx_lay.addLayout(grid)
        left.addWidget(fx_card)

        # --- spectrum card
        spec_card = QFrame()
        spec_card.setObjectName("card")
        spec_lay = QVBoxLayout(spec_card)
        spec_lay.setContentsMargins(14, 8, 14, 8)
        spec_lay.setSpacing(4)
        spec_lay.addWidget(self._section_label("SPECTRUM"))
        self.spectrum = SpectrumWidget()
        spec_lay.addWidget(self.spectrum)
        left.addWidget(spec_card)

        # --- EQ card
        eq_card = QFrame()
        eq_card.setObjectName("card")
        eq_lay = QVBoxLayout(eq_card)
        eq_lay.setContentsMargins(14, 10, 14, 10)
        eq_lay.setSpacing(6)
        eq_head = QHBoxLayout()
        eq_head.addWidget(self._section_label("GRAPHIC EQUALIZER"))
        eq_head.addStretch(1)
        self.eq_check = QCheckBox("EQ on")
        self.eq_check.toggled.connect(self._on_eq_toggle)
        eq_head.addWidget(self.eq_check)
        self.eq_reset_btn = QPushButton("Reset")
        self.eq_reset_btn.clicked.connect(self._on_eq_reset)
        eq_head.addWidget(self.eq_reset_btn)
        eq_lay.addLayout(eq_head)

        self.eq_sliders = []
        self.eq_gain_labels = []
        self.eq_freq_labels = []
        eq_row = QHBoxLayout()
        eq_row.setSpacing(4)
        for b in range(10):
            col = QVBoxLayout()
            col.setSpacing(2)
            gl = QLabel("0")
            gl.setObjectName("value")
            gl.setAlignment(Qt.AlignCenter)
            s = QSlider(Qt.Vertical)
            s.setObjectName("eqSlider")
            s.setRange(-120, 120)
            s.setTickInterval(30)
            s.setTickPosition(QSlider.NoTicks)
            s.setMinimumHeight(120)
            s.valueChanged.connect(lambda v, idx=b: self._on_eq_slider(idx, v))
            s.setContextMenuPolicy(Qt.DefaultContextMenu)
            s.setToolTip("dB (double-click to zero)")
            s.installEventFilter(self)
            fl = QLabel("62")
            fl.setAlignment(Qt.AlignCenter)
            fl.setObjectName("hint")
            col.addWidget(gl)
            col.addWidget(s, 0, Qt.AlignHCenter)
            col.addWidget(fl)
            eq_row.addLayout(col, 1)
            self.eq_sliders.append(s)
            self.eq_gain_labels.append(gl)
            self.eq_freq_labels.append(fl)
        eq_lay.addLayout(eq_row)
        left.addWidget(eq_card)

        hint = QLabel("System-wide processing via a PipeWire smart filter: apps play into the default output "
                      "and WirePlumber routes them through FxSound automatically.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        left.addWidget(hint)

        # --- presets panel
        right = QVBoxLayout()
        right.setSpacing(8)
        body.addLayout(right)
        right_frame = QFrame()
        right_frame.setObjectName("card")
        right_frame.setFixedWidth(250)
        rf_lay = QVBoxLayout(right_frame)
        rf_lay.setContentsMargins(10, 10, 10, 10)
        rf_lay.setSpacing(6)
        rf_lay.addWidget(self._section_label("PRESETS"))
        self.preset_list = QListWidget()
        self.preset_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.preset_list.setTextElideMode(Qt.ElideRight)
        self.preset_list.currentItemChanged.connect(self._on_preset_selected)
        rf_lay.addWidget(self.preset_list, 1)
        btns = QHBoxLayout()
        save_btn = QPushButton("Save…")
        save_btn.clicked.connect(self._save_preset)
        imp_btn = QPushButton("Import…")
        imp_btn.clicked.connect(self._import_preset)
        btns.addWidget(save_btn)
        btns.addWidget(imp_btn)
        rf_lay.addLayout(btns)
        self.del_btn = QPushButton("Delete user preset")
        self.del_btn.clicked.connect(self._delete_preset)
        rf_lay.addWidget(self.del_btn)
        right.addWidget(right_frame, 1)

    def _section_label(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("section")
        return lbl

    # ------------------------------------------------------------- system tray
    def _setup_tray(self):
        self.tray_menu = self._build_tray_menu()
        self.tray_icon = None
        if os.environ.get("FXSOUND_NO_TRAY") == "1":
            return
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        tray = QSystemTrayIcon(self)
        tray.setContextMenu(self.tray_menu)
        tray.activated.connect(self._on_tray_activated)
        self.tray_icon = tray
        self._refresh_tray_menu()
        self._update_tray_icon()
        tray.show()

    def _build_tray_menu(self) -> QMenu:
        menu = QMenu(self)
        self.tray_status_action = QAction("FxSound", menu)
        self.tray_status_action.setEnabled(False)
        menu.addAction(self.tray_status_action)
        menu.addSeparator()

        act = QAction("Open FxSound", menu)
        act.triggered.connect(lambda checked=False: self._show_from_tray())
        menu.addAction(act)

        self.tray_power_action = QAction("Enhancement on (power)", menu)
        self.tray_power_action.setCheckable(True)
        self.tray_power_action.setChecked(bool(self.ctl.settings.get("power", True)))
        self.tray_power_action.triggered.connect(lambda checked=False: self._tray_toggle_power())
        menu.addAction(self.tray_power_action)

        self.tray_presets_menu = menu.addMenu("Presets")
        self.tray_reset_eq_action = QAction("Reset EQ", menu)
        self.tray_reset_eq_action.triggered.connect(lambda checked=False: self._tray_reset_eq())
        menu.addAction(self.tray_reset_eq_action)
        menu.addSeparator()

        act = QAction("Start engine", menu)
        act.triggered.connect(lambda checked=False: self._engine_start(silent=True))
        menu.addAction(act)
        act = QAction("Restart engine", menu)
        act.triggered.connect(lambda checked=False: self._engine_restart())
        menu.addAction(act)
        act = QAction("Stop engine (disable system-wide)", menu)
        act.triggered.connect(lambda checked=False: self._engine_stop())
        menu.addAction(act)
        menu.addSeparator()

        self.tray_close_tray_action = QAction("Close button hides to tray", menu)
        self.tray_close_tray_action.setCheckable(True)
        self.tray_close_tray_action.setChecked(bool(self.ctl.settings.get("close_to_tray", True)))
        self.tray_close_tray_action.triggered.connect(lambda checked=False: self._tray_set_close_to_tray())
        menu.addAction(self.tray_close_tray_action)
        menu.addSeparator()

        act = QAction("Quit (keep engine running)", menu)
        act.triggered.connect(lambda checked=False: self._quit_keep_engine())
        menu.addAction(act)
        act = QAction("Disable FxSound && Quit", menu)
        act.triggered.connect(lambda checked=False: self._disable_and_quit())
        menu.addAction(act)
        return menu

    def _refresh_tray_menu(self):
        menu = getattr(self, "tray_menu", None)
        if menu is None:
            return
        enhanced, running = self._last_enhanced, self._last_running
        if not running:
            status = "FxSound: Engine stopped"
        elif enhanced:
            status = "FxSound: Enhanced · system-wide"
        else:
            status = "FxSound: Bypassed (engine running)"
        self.tray_status_action.setText(status)
        power = bool(self.ctl.settings.get("power", True))
        self.tray_power_action.blockSignals(True)
        self.tray_power_action.setChecked(power)
        self.tray_power_action.blockSignals(False)
        self.tray_close_tray_action.blockSignals(True)
        self.tray_close_tray_action.setChecked(bool(self.ctl.settings.get("close_to_tray", True)))
        self.tray_close_tray_action.blockSignals(False)

        groups = self.ctl.all_presets()
        current = self.ctl.settings.get("preset", "")
        modified = bool(self.ctl.settings.get("modified"))
        sig = (current, modified,
               tuple((g, tuple(p.name for p in items)) for g, items in groups.items()))
        if sig == self._tray_menu_sig:
            return
        self._tray_menu_sig = sig
        presets_menu = self.tray_presets_menu
        presets_menu.clear()
        titles = {"builtin": "Built-in", "bonus": "Bonus Presets", "user": "User Presets"}
        for gname in ("builtin", "bonus", "user"):
            items = groups.get(gname, [])
            if not items:
                continue
            hdr = QAction(titles[gname].upper(), presets_menu)
            hdr.setEnabled(False)
            presets_menu.addAction(hdr)
            for p in items:
                label = p.name + (" *" if (p.name == current and modified) else "")
                act = QAction(label, presets_menu)
                act.setCheckable(True)
                act.setChecked(p.name == current)
                act.setData(p.name)
                act.triggered.connect(lambda checked=False, n=p.name: self._tray_select_preset(n))
                presets_menu.addAction(act)

    def _update_tray_icon(self):
        state = "off" if not self._last_running else ("on" if self._last_enhanced else "bypass")
        self._tray_state = state
        tray = getattr(self, "tray_icon", None)
        if tray is None:
            return
        if self._tray_icon_painted != state:
            self._tray_icon_painted = state
            tray.setIcon(make_tray_icon(state))
        tray.setToolTip(TRAY_TIPS.get(state, TRAY_TIPS["off"]))

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self._show_from_tray()

    def _show_from_tray(self):
        if os.environ.get("FXSOUND_DEBUG") == "1":
            print("fxdebug: _show_from_tray visible before", self.isVisible(), flush=True)
        self.showNormal()
        self.raise_()
        self.activateWindow()
        if os.environ.get("FXSOUND_DEBUG") == "1":
            print("fxdebug: _show_from_tray visible after", self.isVisible(), flush=True)

    def _hide_to_tray(self):
        if getattr(self, "tray_icon", None) is not None:
            self.hide()
        else:
            self.showMinimized()

    def _tray_toggle_power(self):
        want = bool(self.tray_power_action.isChecked())
        if self.power_btn.isChecked() != want:
            self.power_btn.setChecked(want)  # runs _on_power_toggle
        else:
            self.ctl.set_power(want)
            if want and not engine_status().get("running"):
                self._engine_start(silent=True)
            else:
                self._refresh_engine_status()
        self._refresh_tray_menu()

    def _tray_select_preset(self, name: str):
        if self.ctl.select_preset(name):
            self._load_settings_into_ui()
            self._refresh_presets()
            self._refresh_tray_menu()

    def _tray_reset_eq(self):
        self.ctl.reset_eq()
        self._load_settings_into_ui()
        self._refresh_tray_menu()

    def _tray_set_close_to_tray(self):
        self.ctl.settings["close_to_tray"] = bool(self.tray_close_tray_action.isChecked())
        self.ctl.save()
        self._refresh_tray_menu()

    def _quit_keep_engine(self):
        self._force_quit = True
        try:
            self.ctl.save()
        except Exception:
            pass
        if getattr(self, "tray_icon", None) is not None:
            try:
                self.tray_icon.hide()
            except Exception:
                pass
        self.close()
        QApplication.instance().quit()

    # ------------------------------------------------------------- data sync
    def _load_settings_into_ui(self):
        s = self.ctl.settings
        self._updating = True
        try:
            self.power_btn.setChecked(bool(s["power"]))
            self.power_btn.setText("⏻")
            for i, slider in enumerate(self.fx_sliders):
                v = int(round(s["effects"][i] * 1000))
                slider.setValue(v)
                self.fx_value_labels[i].setText(f"{s['effects'][i] * 10:.1f}")
            self.eq_check.setChecked(bool(s["eq"]["on"]))
            for b, slider in enumerate(self.eq_sliders):
                gains = s["eq"]["gains"]
                freqs = s["eq"]["freqs"]
                g = gains[b] if b < len(gains) else 0.0
                f = freqs[b] if b < len(freqs) else 0.0
                slider.setEnabled(b < len(gains))
                slider.setValue(int(round(g * 10)))
                self.eq_gain_labels[b].setText(f"{g:+.0f}" if abs(g) >= 0.05 else "0")
                self.eq_freq_labels[b].setText(self._fmt_freq(f))
        finally:
            self._updating = False
        self._refresh_tray_menu()

    @staticmethod
    def _fmt_freq(f):
        if f >= 1000:
            s = f"{f / 1000:.1f}".rstrip("0").rstrip(".")
            return f"{s}k"
        return f"{f:.0f}"
    # ------------------------------------------------------------ preset list
    def _refresh_presets(self):
        self._updating = True
        try:
            self.preset_list.clear()
            groups = self.ctl.all_presets()
            titles = {"builtin": "BUILT-IN", "bonus": "BONUS PRESETS", "user": "USER PRESETS"}
            current = self.ctl.settings["preset"]
            for gname in ("builtin", "bonus", "user"):
                items = groups.get(gname, [])
                if not items:
                    continue
                hdr = QListWidgetItem(titles[gname])
                hdr.setFlags(Qt.NoItemFlags)
                hdr.setData(Qt.UserRole, None)
                self.preset_list.addItem(hdr)
                for p in items:
                    label = p.name + (" *" if (p.name == current and self.ctl.settings["modified"]) else "")
                    it = QListWidgetItem(label)
                    it.setData(Qt.UserRole, p.name)
                    it.setData(Qt.UserRole + 1, gname)
                    self.preset_list.addItem(it)
                    if p.name == current:
                        self.preset_list.setCurrentItem(it)
        finally:
            self._updating = False
        self._refresh_tray_menu()

    def _on_preset_selected(self, current, previous):
        if self._updating or current is None:
            return
        name = current.data(Qt.UserRole)
        if not name:
            return
        if name == self.ctl.settings["preset"] and not self.ctl.settings["modified"]:
            return
        if self.ctl.select_preset(name):
            self._load_settings_into_ui()

    # ----------------------------------------------------------- UI callbacks
    def _on_power_toggle(self, checked):
        if self._updating:
            return
        self.ctl.set_power(checked)
        if checked:
            st = engine_status()
            if not st["running"]:
                self._engine_start(silent=True)
        self._refresh_engine_status()
        self._refresh_tray_menu()

    def _on_effect_changed(self, idx, value):
        if self._updating:
            return
        v01 = value / 1000.0
        self.fx_value_labels[idx].setText(f"{v01 * 10:.1f}")
        self.ctl.set_effect(idx, v01)
        self._mark_modified()

    def _on_eq_slider(self, band, value):
        if self._updating:
            return
        db = value / 10.0
        self.eq_gain_labels[band].setText(f"{db:+.0f}" if abs(db) >= 0.05 else "0")
        self.ctl.set_eq_gain(band, db)
        self._mark_modified()

    def _on_eq_toggle(self, on):
        if self._updating:
            return
        self.ctl.set_eq_on(on)

    def _on_eq_reset(self):
        self.ctl.reset_eq()
        self._load_settings_into_ui()

    def _mark_modified(self):
        cur = self.ctl.settings["preset"]
        for i in range(self.preset_list.count()):
            it = self.preset_list.item(i)
            if it.data(Qt.UserRole) == cur:
                it.setText(cur + " *")
                break
        self._refresh_tray_menu()

    def _on_preset_tab_changed(self):
        pass

    def _save_preset(self):
        name, ok = QInputDialog.getText(self, "Save preset", "Preset name:")
        if not ok or not name.strip():
            return
        name = name.strip()
        try:
            path = self.ctl.save_user_preset(name)
        except Exception as e:
            QMessageBox.warning(self, "Save preset", f"Could not save preset: {e}")
            return
        self._refresh_presets()
        self.statusBar().showMessage(f"Saved preset to {path}", 4000)

    def _import_preset(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import FxSound preset", str(Path.home()),
                                              "FxSound presets (*.fac);;All files (*)")
        if not path:
            return
        p = parse_fac_file(Path(path), source="user")
        if not p:
            QMessageBox.warning(self, "Import preset", "Not a valid .fac preset file.")
            return
        folder = self.ctl.config_dir / "presets"
        folder.mkdir(parents=True, exist_ok=True)
        safe = "".join(c if c.isalnum() or c in " -_()" else "_" for c in p.name).strip() or "Imported"
        dest = folder / f"{safe}.fac"
        if dest.exists():
            resp = QMessageBox.question(self, "Import preset",
                                        f"A user preset named '{p.name}' already exists. Overwrite?")
            if resp != QMessageBox.Yes:
                return
        dest.write_text(serialize_fac(p), encoding="utf-8")
        self._refresh_presets()
        self.ctl.select_preset(p.name)
        self._load_settings_into_ui()
        self.statusBar().showMessage(f"Imported '{p.name}'", 4000)

    def _export_preset(self):
        s = self.ctl.settings
        name = s["preset"] or "MyPreset"
        p = preset_from_state(name, s["effects"], s["eq"]["freqs"], s["eq"]["gains"], s["eq"]["on"])
        path, _ = QFileDialog.getSaveFileName(self, "Export preset", str(Path.home() / f"{name}.fac"),
                                              "FxSound presets (*.fac)")
        if not path:
            return
        if not path.lower().endswith(".fac"):
            path += ".fac"
        Path(path).write_text(serialize_fac(p), encoding="utf-8")
        self.statusBar().showMessage(f"Exported to {path}", 4000)

    def _delete_preset(self):
        it = self.preset_list.currentItem()
        if not it:
            return
        name = it.data(Qt.UserRole)
        group = it.data(Qt.UserRole + 1)
        if not name or group != "user":
            QMessageBox.information(self, "Delete preset", "Only user presets can be deleted.")
            return
        if QMessageBox.question(self, "Delete preset", f"Delete user preset '{name}'?") != QMessageBox.Yes:
            return
        self.ctl.delete_user_preset(name)
        self._refresh_presets()

    # ------------------------------------------------------------- engine ops
    def _refresh_engine_status(self):
        try:
            st = engine_status()
        except Exception:
            st = {"running": False}
        running = bool(st.get("running"))
        power = bool(self.ctl.settings.get("power", True))
        self._set_status(running and power, running)
        self.power_btn.setEnabled(True)

    def _set_status(self, enhanced, running):
        if not running:
            self.status_pill.setText("Engine stopped")
            self.status_pill.setProperty("state", "error")
        elif enhanced:
            self.status_pill.setText("Enhanced · system-wide")
            self.status_pill.setProperty("state", "on")
        else:
            self.status_pill.setText("Bypassed")
            self.status_pill.setProperty("state", "off")
        self.status_pill.style().unpolish(self.status_pill)
        self.status_pill.style().polish(self.status_pill)
        self._last_enhanced = bool(enhanced)
        self._last_running = bool(running)
        self._refresh_tray_menu()
        self._update_tray_icon()

    def _engine_start(self, silent=False):
        self.status_pill.setText("Starting engine…")
        self.status_pill.setProperty("state", "off")
        self.status_pill.style().unpolish(self.status_pill)
        self.status_pill.style().polish(self.status_pill)
        QApplication.processEvents()
        try:
            ok = self.ctl.ensure_engine()
        except Exception as e:
            ok = False
            if not silent:
                QMessageBox.warning(self, "Engine", f"Could not start the engine:\n{e}")
        self._refresh_engine_status()
        if not ok and not silent:
            QMessageBox.warning(self, "Engine",
                                "The FxSound engine did not start. Make sure PipeWire and WirePlumber are "
                                "running and the plugin is installed.")
        return ok

    def _engine_stop(self):
        try:
            self.ctl.stop_engine()
        except Exception as e:
            QMessageBox.warning(self, "Engine", f"Could not stop the engine:\n{e}")
        self._refresh_engine_status()

    def _engine_restart(self):
        try:
            self.ctl.restart_engine()
        except Exception as e:
            QMessageBox.warning(self, "Engine", f"Could not restart the engine:\n{e}")
        self._refresh_engine_status()

    def _disable_and_quit(self):
        try:
            self.ctl.stop_engine()
        except Exception:
            pass
        self._force_quit = True
        try:
            self.ctl.save()
        except Exception:
            pass
        if getattr(self, "tray_icon", None) is not None:
            try:
                self.tray_icon.hide()
            except Exception:
                pass
        self._refresh_engine_status()
        self.close()
        QApplication.instance().quit()

    def _open_config_folder(self):
        import subprocess
        folder = str(self.ctl.config_dir)
        Path(folder).mkdir(parents=True, exist_ok=True)
        subprocess.Popen(["xdg-open", folder], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _about(self):
        QMessageBox.about(
            self, f"About {APP_TITLE}",
            "<b>FxSound for Linux</b><br><br>"
            "Linux/PipeWire port of the FxSound audio enhancer.<br>"
            "DSP engine: FxSound open-source DSP (<i>fxsound2/fxsound-app</i>), "
            "Copyright © 2025 FxSound LLC, AGPL-3.0-or-later, plus Power Technology "
            "DFX/DfxDsp code.<br><br>"
            "This port: AGPL-3.0-or-later.<br>"
            "https://github.com/Punkmaxxx/linux-fx<br><br>"
            "Not affiliated with or endorsed by FxSound LLC.")

    # ---------------------------------------------------------------- events
    def eventFilter(self, obj, event):
        if event.type() == event.Type.MouseButtonDblClick and isinstance(obj, QSlider):
            if obj in self.eq_sliders:
                idx = self.eq_sliders.index(obj)
                obj.setValue(0)
                return True
        return super().eventFilter(obj, event)

    def _tick(self):
        fb = self.ctl.feedback()
        if fb:
            self.spectrum.set_feedback(fb)
        self._status_timer_counter += 1
        if self._status_timer_counter >= 50:  # ~2s
            self._status_timer_counter = 0
            self._refresh_engine_status()

    def closeEvent(self, event):
        try:
            self.ctl.save()
        except Exception:
            pass
        tray = getattr(self, "tray_icon", None)
        if (not self._force_quit and tray is not None
                and bool(self.ctl.settings.get("close_to_tray", True))):
            event.ignore()
            self.hide()
            if not self._tray_notice_shown:
                self._tray_notice_shown = True
                try:
                    if tray.supportsMessages():
                        msg = ("Still running in the system tray — your audio stays enhanced."
                               if self._last_running else "Still running in the system tray.")
                        tray.showMessage(APP_TITLE, msg, QSystemTrayIcon.Information, 4000)
                except Exception:
                    pass
            return
        event.accept()

    def showEvent(self, event):
        super().showEvent(event)
        self._refresh_engine_status()


def main(argv=None) -> int:
    import argparse
    parser = argparse.ArgumentParser(prog="fxsound-linux", add_help=True)
    parser.add_argument("--config-dir", help="override config directory")
    parser.add_argument("--shm", help="override shared-memory state file")
    parser.add_argument("--no-engine", action="store_true", help="do not auto-start the engine")
    parser.add_argument("--no-tray", action="store_true", help="disable the system tray icon")
    parser.add_argument("--version", action="store_true", help="print version and exit")
    args, qt_args = parser.parse_known_args(argv)
    if args.version:
        print("fxsound-linux 0.1.0")
        return 0
    if args.no_tray:
        os.environ["FXSOUND_NO_TRAY"] = "1"
    if args.config_dir:
        os.environ["FXSOUND_CONFIG_DIR"] = args.config_dir
        cfg.settings_path = lambda: Path(args.config_dir) / "settings.json"
    sock_path = None
    if not args.config_dir and not args.shm and os.environ.get("FXSOUND_NO_TRAY") != "1":
        rt = os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/fxsound-linux-{os.getuid()}"
        sock_path = Path(rt) / "fxsound-linux" / "gui.sock"
        if notify_existing_instance(sock_path):
            print("FxSound for Linux is already running — showing its window.")
            return 0
    app = QApplication([sys.argv[0]] + qt_args)
    app.setApplicationName(APP_TITLE)
    app.setDesktopFileName("fxsound-linux")
    load_app_style(app)
    try:
        ctl = Controller(config_directory=Path(args.config_dir) if args.config_dir else None,
                         shm_path=Path(args.shm) if args.shm else None)
    except Exception as e:
        QMessageBox.critical(None, APP_TITLE, f"Could not initialise FxSound for Linux:\n{e}")
        return 1
    win = MainWindow(ctl)
    win.show()
    instance_server = None
    if sock_path is not None:
        instance_server = InstanceServer(sock_path, win._show_from_tray, parent=win)
        app.aboutToQuit.connect(instance_server.close)
    if win.tray_icon is not None:
        app.setQuitOnLastWindowClosed(False)
    if not args.no_engine:
        QTimer.singleShot(60, lambda: win._engine_start(silent=True))
    rc = app.exec()
    ctl.close()
    return rc


if __name__ == "__main__":
    sys.exit(main())
