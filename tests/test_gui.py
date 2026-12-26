"""Offscreen GUI tests for FxSound for Linux (PySide6, no real engine needed).

Run:  QT_QPA_PLATFORM=offscreen /usr/bin/python3 tests/test_gui.py -v
"""
from __future__ import annotations

import json
import os
import struct
import sys
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "gui"))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QCloseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon  # noqa: E402

from fxsound_linux import app as appmod  # noqa: E402
from fxsound_linux import autostart  # noqa: E402
from fxsound_linux.engine_ctl import Controller  # noqa: E402
from fxsound_linux.presets import load_builtin_presets, preset_to_appl_eq  # noqa: E402
from fxsound_linux.shm import FxSharedState  # noqa: E402


class TestGui(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        appmod.load_app_style(cls.app)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.td = Path(self.tmp.name)
        self._old_no_tray = os.environ.get("FXSOUND_NO_TRAY")
        self._old_engine_mode = os.environ.get("FXSOUND_ENGINE_MODE")
        os.environ["FXSOUND_NO_TRAY"] = "1"
        os.environ["FXSOUND_ENGINE_MODE"] = "direct"
        os.environ["FXSOUND_CONFIG_DIR"] = str(self.td / "cfg")
        os.environ["FXSOUND_SHM"] = str(self.td / "state.shm")
        self._old_autostart_env = {k: os.environ.get(k) for k in
                                   ("FXSOUND_AUTOSTART_DIR", "FXSOUND_AUTOSTART_EXEC")}
        os.environ["FXSOUND_AUTOSTART_DIR"] = str(self.td / "autostart")
        fake_bin = self.td / "bin" / "fxsound-linux"
        fake_bin.parent.mkdir(parents=True, exist_ok=True)
        fake_bin.write_text("#!/bin/sh\n")
        os.environ["FXSOUND_AUTOSTART_EXEC"] = str(fake_bin)
        # Never touch a real engine from GUI tests: pretend the engine is
        # running and make ensure_engine a no-op (a previous version let the
        # power toggle spawn a real direct-mode pipewire that outlived the test).
        self._orig_engine_status = appmod.engine_status
        self._orig_ensure_engine = Controller.ensure_engine
        appmod.engine_status = lambda: {"running": True, "mode": "direct",
                                        "service_active": True, "node": {"capture_id": 1}}
        Controller.ensure_engine = lambda self_ctl: True
        self.ctl = Controller(config_directory=self.td / "cfg", shm_path=self.td / "state.shm")
        self.win = appmod.MainWindow(self.ctl)
        self.win.show()
        self.app.processEvents()

    def tearDown(self):
        try:
            self.win._timer.stop()
            self.win.close()
            self.app.processEvents()
            self.ctl.close()
        finally:
            appmod.engine_status = self._orig_engine_status
            Controller.ensure_engine = self._orig_ensure_engine
            for key, old in [("FXSOUND_NO_TRAY", self._old_no_tray),
                             ("FXSOUND_ENGINE_MODE", self._old_engine_mode),
                             *self._old_autostart_env.items()]:
                if old is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = old
            self.tmp.cleanup()

    def _shm(self) -> FxSharedState:
        return FxSharedState.from_buffer_copy(bytes(self.ctl.writer._mm))

    def test_initial_sliders_match_settings(self):
        s = self.ctl.settings
        self.assertEqual(s["preset"], "General")
        for i, slider in enumerate(self.win.fx_sliders):
            self.assertLess(abs(slider.value() / 1000.0 - s["effects"][i]), 0.002)
        for b, slider in enumerate(self.win.eq_sliders):
            self.assertEqual(slider.value(), int(round(s["eq"]["gains"][b] * 10)))

    def test_effect_slider_updates_state_and_shm(self):
        self.win.fx_sliders[4].setValue(900)
        self.assertAlmostEqual(self.ctl.settings["effects"][4], 0.9, places=3)
        self.assertTrue(self.ctl.settings["modified"])
        self.assertAlmostEqual(self._shm().effects[4], 0.9, places=3)
        self.assertEqual(self.win.fx_value_labels[4].text(), "9.0")

    def test_power_toggle_bypasses(self):
        self.win.power_btn.setChecked(False)
        self.app.processEvents()
        self.assertFalse(self.ctl.settings["power"])
        self.assertEqual(self._shm().bypass, 1)
        self.win.power_btn.setChecked(True)
        self.app.processEvents()
        self.assertTrue(self.ctl.settings["power"])
        self.assertEqual(self._shm().bypass, 0)

    def test_preset_selection_applies_everything(self):
        target = "Music"
        row = None
        for i in range(self.win.preset_list.count()):
            if self.win.preset_list.item(i).data(Qt.UserRole) == target:
                row = i
                break
        self.assertIsNotNone(row)
        self.win.preset_list.setCurrentRow(row)
        self.app.processEvents()
        self.assertEqual(self.ctl.settings["preset"], target)
        p = {x.name: x for x in load_builtin_presets()}[target]
        freqs, gains, eq_on = preset_to_appl_eq(p)
        for i in range(5):
            self.assertAlmostEqual(self.ctl.settings["effects"][i], p.effects[i], places=3)
            self.assertLess(abs(self.win.fx_sliders[i].value() / 1000.0 - p.effects[i]), 0.002)
        self.assertEqual(self.ctl.settings["eq"]["on"], eq_on)
        shm = self._shm()
        for b in range(10):
            self.assertAlmostEqual(shm.eq_gain[b], gains[b], places=2)
            self.assertEqual(self.win.eq_sliders[b].value(), int(round(gains[b] * 10)))

    def test_eq_slider_and_reset(self):
        self.win.eq_sliders[1].setValue(60)
        self.assertAlmostEqual(self.ctl.settings["eq"]["gains"][1], 6.0, places=3)
        self.assertEqual(self.win.eq_gain_labels[1].text(), "+6")
        self.assertAlmostEqual(self._shm().eq_gain[1], 6.0, places=3)
        self.win.eq_reset_btn.click()
        self.app.processEvents()
        self.assertTrue(all(abs(g) < 1e-6 for g in self.ctl.settings["eq"]["gains"]))
        self.assertEqual(self.win.eq_sliders[1].value(), 0)

    def test_eq_toggle(self):
        self.win.eq_check.setChecked(False)
        self.app.processEvents()
        self.assertFalse(self.ctl.settings["eq"]["on"])
        self.assertEqual(self._shm().eq_on, 0)

    def test_user_preset_list_save_and_delete(self):
        self.ctl.set_effect(4, 1.0)
        self.ctl.save_user_preset("Gui Test Preset")
        self.win._refresh_presets()
        row = None
        for i in range(self.win.preset_list.count()):
            if self.win.preset_list.item(i).data(Qt.UserRole) == "Gui Test Preset":
                row = i
                break
        self.assertIsNotNone(row)
        self.win.preset_list.setCurrentRow(row)
        self.app.processEvents()
        old_q = QMessageBox.question
        QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
        try:
            self.win._delete_preset()
        finally:
            QMessageBox.question = old_q
        self.assertNotIn("Gui Test Preset", [p.name for p in self.ctl.all_presets()["user"]])

    def test_spectrum_feedback(self):
        fb = {"spectrum": [0.1 * i for i in range(10)],
              "peak_left": 0.5, "peak_right": 0.25, "frames": 48000}
        self.win.spectrum.set_feedback(fb)
        self.assertAlmostEqual(self.win.spectrum.values[5], 0.5, places=3)
        self.assertAlmostEqual(self.win.spectrum.peaks[5], 0.5, places=3)
        self.assertAlmostEqual(self.win.spectrum.peak_l, 0.5, places=3)

    def test_status_pill(self):
        self.win._set_status(True, True)
        self.assertEqual(self.win.status_pill.text(), "Enhanced · system-wide")
        self.assertEqual(self.win.status_pill.property("state"), "on")
        self.win._set_status(False, True)
        self.assertEqual(self.win.status_pill.property("state"), "off")
        self.win._set_status(False, False)
        self.assertEqual(self.win.status_pill.property("state"), "error")

    def test_shm_write_helper(self):
        raw = (self.td / "state.shm").read_bytes()
        self.assertEqual(struct.unpack_from("<I", raw, 0)[0], 0x4658534C)
        self.assertEqual(len(raw), 416)


    def test_preset_search_filter(self):
        win = self.win
        all_acts = win._tray_preset_actions() if hasattr(win, "_tray_preset_actions") else None
        win.preset_search.setText("voice")
        self.app.processEvents()
        names = [win.preset_list.item(i).data(Qt.UserRole) for i in range(win.preset_list.count())
                 if win.preset_list.item(i).data(Qt.UserRole)]
        self.assertIn("Voice", names)
        self.assertTrue(all("voice" in n.lower() for n in names))
        win.preset_search.setText("zzzz-no-such-preset")
        self.app.processEvents()
        self.assertEqual(win.preset_list.count(), 0)
        win.preset_search.setText("")
        self.app.processEvents()
        names = [win.preset_list.item(i).data(Qt.UserRole) for i in range(win.preset_list.count())
                 if win.preset_list.item(i).data(Qt.UserRole)]
        self.assertIn("General", names)
        self.assertIn("Music", names)
        self.assertGreaterEqual(len(names), 31)


    def test_tray_autostart_setting(self):
        win = self.win
        self.assertFalse(autostart.autostart_enabled())
        self.assertFalse(win.tray_autostart_action.isChecked())
        self.assertTrue(win.tray_autostart_action.isCheckable())
        win.tray_autostart_action.trigger()
        self.app.processEvents()
        self.assertTrue(win.tray_autostart_action.isChecked())
        self.assertTrue(autostart.autostart_enabled())
        path = autostart.autostart_path()
        self.assertTrue(path.exists())
        text = path.read_text()
        self.assertIn("Exec=", text)
        self.assertIn("--minimized", text)
        self.assertIn(str(self.td / "bin" / "fxsound-linux"), text)
        self.assertIn("X-GNOME-Autostart-enabled=true", text)
        self.assertIn("StartupNotify=false", text)
        self.assertIn("X-GNOME-Autostart-Delay=", text)
        # refresh keeps the checked state in sync with the file
        win._refresh_tray_menu()
        self.assertTrue(win.tray_autostart_action.isChecked())
        # toggle off removes the autostart entry
        win.tray_autostart_action.trigger()
        self.app.processEvents()
        self.assertFalse(win.tray_autostart_action.isChecked())
        self.assertFalse(path.exists())
        self.assertFalse(autostart.autostart_enabled())
        # refresh syncs state if the file appears/disappears behind our back
        autostart.enable_autostart()
        win._refresh_tray_menu()
        self.assertTrue(win.tray_autostart_action.isChecked())
        autostart.disable_autostart()
        win._refresh_tray_menu()
        self.assertFalse(win.tray_autostart_action.isChecked())

    def test_autostart_enabled_respects_hidden_flags(self):
        path = autostart.autostart_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("[Desktop Entry]\nHidden=true\n")
        self.assertFalse(autostart.autostart_enabled())
        path.write_text("[Desktop Entry]\nX-GNOME-Autostart-enabled=false\n")
        self.assertFalse(autostart.autostart_enabled())
        path.write_text("[Desktop Entry]\nX-GNOME-Autostart-enabled=true\n")
        self.assertTrue(autostart.autostart_enabled())


    # ------------------------------------------------------------------ tray
    def _fake_tray(self):
        class FakeTray:
            def __init__(self):
                self.icon = None
                self.tip = None
                self.messages = []
                self.hidden = False
                self.shown = False

            def setIcon(self, icon):
                self.icon = icon

            def setToolTip(self, tip):
                self.tip = tip

            def supportsMessages(self):
                return True

            def showMessage(self, *args):
                self.messages.append(args)

            def hide(self):
                self.hidden = True

            def show(self):
                self.shown = True

            def setContextMenu(self, menu):
                self.menu = menu

        return FakeTray()

    def _tray_preset_actions(self):
        return [a for a in self.win.tray_presets_menu.actions() if a.isCheckable()]

    def test_tray_menu_structure(self):
        menu = self.win.tray_menu
        self.assertIsNotNone(menu)
        self.assertFalse(self.win.tray_status_action.isEnabled())
        self.assertIn("FxSound:", self.win.tray_status_action.text())
        self.assertTrue(self.win.tray_power_action.isCheckable())
        self.assertTrue(self.win.tray_power_action.isChecked())
        self.assertTrue(self.win.tray_close_tray_action.isCheckable())
        self.assertTrue(self.win.tray_close_tray_action.isChecked())
        acts = self._tray_preset_actions()
        self.assertGreaterEqual(len(acts), 31)  # 12 builtin + 19 bonus
        names = {a.data() for a in acts}
        self.assertIn("General", names)
        self.assertIn("Music", names)
        current = [a for a in acts if a.data() == "General"]
        self.assertTrue(current and current[0].isChecked())
        # headers are disabled
        disabled = [a.text() for a in self.win.tray_presets_menu.actions() if not a.isEnabled()]
        # headers for non-empty groups only (no user presets in a fresh config)
        self.assertEqual(disabled, ["BUILT-IN", "BONUS PRESETS"])

    def test_tray_select_preset(self):
        act = [a for a in self._tray_preset_actions() if a.data() == "Voice"][0]
        act.trigger()
        self.app.processEvents()
        self.assertEqual(self.ctl.settings["preset"], "Voice")
        self.assertFalse(self.ctl.settings["modified"])
        p = {x.name: x for x in load_builtin_presets()}["Voice"]
        self.assertAlmostEqual(self.ctl.settings["effects"][0], p.effects[0], places=3)
        self.assertLess(abs(self.win.fx_sliders[0].value() / 1000.0 - p.effects[0]), 0.002)
        # submenu was rebuilt and the new preset is checked
        current = [a for a in self._tray_preset_actions() if a.isChecked()]
        self.assertEqual([a.data() for a in current], ["Voice"])

    def test_tray_power_action_toggle(self):
        # off: no engine start involved
        self.win.tray_power_action.trigger()
        self.app.processEvents()
        self.assertFalse(self.ctl.settings["power"])
        self.assertEqual(self._shm().bypass, 1)
        self.assertFalse(self.win.power_btn.isChecked())
        self.assertFalse(self.win.tray_power_action.isChecked())
        # on: fake engine status so nothing real is started
        old_engine_status = appmod.engine_status
        old_start = self.win._engine_start
        appmod.engine_status = lambda: {"running": True}
        self.win._engine_start = lambda silent=False: True
        try:
            self.win.tray_power_action.trigger()
            self.app.processEvents()
        finally:
            appmod.engine_status = old_engine_status
            self.win._engine_start = old_start
        self.assertTrue(self.ctl.settings["power"])
        self.assertEqual(self._shm().bypass, 0)
        self.assertTrue(self.win.power_btn.isChecked())
        self.assertTrue(self.win.tray_power_action.isChecked())

    def test_tray_status_and_icon_follow_state(self):
        win = self.win
        fake = self._fake_tray()
        win.tray_icon = fake
        old_engine_status = appmod.engine_status
        appmod.engine_status = lambda: {"running": True}
        try:
            win._set_status(True, True)
            self.assertEqual(win._tray_state, "on")
            self.assertIn("Enhanced", win.tray_status_action.text())
            self.assertIn("Enhanced", fake.tip)
            self.assertIsNotNone(fake.icon)
            icon_on = fake.icon

            win._set_status(False, True)
            self.assertEqual(win._tray_state, "bypass")
            self.assertIn("Bypassed", win.tray_status_action.text())
            self.assertIn("Bypassed", fake.tip)
            icon_bypass = fake.icon
            self.assertFalse(icon_on.isNull() or icon_bypass.isNull())

            win._set_status(False, False)
            self.assertEqual(win._tray_state, "off")
            self.assertIn("Engine stopped", win.tray_status_action.text())
            self.assertIn("Engine stopped", fake.tip)
            self.assertIsNotNone(fake.icon)
            # back to on -> icon repainted again
            prev = fake.icon
            win._set_status(True, True)
            self.assertIsNot(fake.icon, prev)
        finally:
            appmod.engine_status = old_engine_status

    def test_tray_reset_eq(self):
        self.win.eq_sliders[0].setValue(60)
        self.assertAlmostEqual(self.ctl.settings["eq"]["gains"][0], 6.0, places=2)
        self.win.tray_reset_eq_action.trigger()
        self.app.processEvents()
        self.assertTrue(all(abs(g) < 1e-6 for g in self.ctl.settings["eq"]["gains"]))
        self.assertEqual(self.win.eq_sliders[0].value(), 0)

    def test_tray_close_to_tray_setting(self):
        self.assertTrue(self.ctl.settings["close_to_tray"])
        self.win.tray_close_tray_action.trigger()
        self.app.processEvents()
        self.assertFalse(self.ctl.settings["close_to_tray"])
        self.assertFalse(self.win.tray_close_tray_action.isChecked())
        self.win.tray_close_tray_action.trigger()
        self.app.processEvents()
        self.assertTrue(self.ctl.settings["close_to_tray"])
        self.assertTrue(self.win.tray_close_tray_action.isChecked())

    def test_close_hides_to_tray(self):
        win = self.win
        fake = self._fake_tray()
        win.tray_icon = fake
        win.show()
        self.app.processEvents()
        self.assertTrue(win.isVisible())
        ev = QCloseEvent()
        win.closeEvent(ev)
        self.assertFalse(ev.isAccepted())
        self.assertFalse(win.isVisible())
        self.assertEqual(len(fake.messages), 1)  # one-time notification
        self.assertTrue(win._tray_notice_shown)
        # second close: no duplicate notification
        win.show()
        ev2 = QCloseEvent()
        win.closeEvent(ev2)
        self.assertFalse(ev2.isAccepted())
        self.assertEqual(len(fake.messages), 1)
        # explicit quit path accepts close
        win._force_quit = True
        ev3 = QCloseEvent()
        win.closeEvent(ev3)
        self.assertTrue(ev3.isAccepted())

    def test_close_without_tray_accepts(self):
        win = self.win
        self.assertIsNone(win.tray_icon)
        ev = QCloseEvent()
        win.closeEvent(ev)
        self.assertTrue(ev.isAccepted())

    def test_close_to_tray_disabled_quits(self):
        win = self.win
        fake = self._fake_tray()
        win.tray_icon = fake
        win.ctl.settings["close_to_tray"] = False
        ev = QCloseEvent()
        win.closeEvent(ev)
        self.assertTrue(ev.isAccepted())
        self.assertEqual(fake.messages, [])

    def test_show_from_tray_and_activation(self):
        win = self.win
        win.hide()
        self.app.processEvents()
        self.assertFalse(win.isVisible())
        win._show_from_tray()
        self.app.processEvents()
        self.assertTrue(win.isVisible())
        win.hide()
        win._on_tray_activated(QSystemTrayIcon.DoubleClick)
        self.app.processEvents()
        self.assertTrue(win.isVisible())

    def test_tray_icon_art(self):
        self.assertFalse(appmod.make_tray_icon("on").isNull())
        for state in ("on", "bypass", "off"):
            pm = appmod.make_tray_pixmap(state, 32)
            self.assertFalse(pm.isNull())
            self.assertEqual(pm.width(), 32)
            self.assertIn(state, appmod.TRAY_TIPS)
        # status dot colors differ between states
        def dot_color(state):
            img = appmod.make_tray_pixmap(state, 64).toImage()
            return img.pixelColor(64 - 10, 64 - 10).name()
        self.assertEqual(dot_color("on"), "#35d07f")
        self.assertEqual(dot_color("bypass"), "#ffb347")
        self.assertEqual(dot_color("off"), "#e2574c")

    def test_instance_server_socket(self):
        sock_dir = Path(tempfile.mkdtemp(prefix="fx", dir=str(self.td)))
        sock_path = sock_dir / "gui.sock"
        tokens = []
        srv = appmod.InstanceServer(sock_path, lambda token=None: tokens.append(token))
        try:
            self.assertTrue(sock_path.exists())
            # legacy plain "show" message -> callback(None)
            self.assertTrue(appmod.notify_existing_instance(sock_path))
            deadline = time.time() + 1.5
            while time.time() < deadline and not tokens:
                self.app.processEvents()
                time.sleep(0.01)
            self.assertEqual(tokens, [None])
            # JSON message with activation token -> forwarded to callback
            msg = (json.dumps({"show": True, "xdg_activation_token": "tok-123"}) + "\n").encode()
            self.assertTrue(appmod.notify_existing_instance(sock_path, msg))
            deadline = time.time() + 1.5
            while time.time() < deadline and len(tokens) < 2:
                self.app.processEvents()
                time.sleep(0.01)
            self.assertEqual(tokens, [None, "tok-123"])
        finally:
            srv.close()
        self.assertFalse(sock_path.exists())
        self.assertFalse(appmod.notify_existing_instance(sock_path))

    def test_choose_qpa_platform(self):
        base = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0"}
        self.assertEqual(appmod.choose_qpa_platform(dict(base)), "xcb")
        self.assertIsNone(appmod.choose_qpa_platform({**base, "DISPLAY": ""}))
        self.assertIsNone(appmod.choose_qpa_platform({**base, "WAYLAND_DISPLAY": ""}))
        self.assertIsNone(appmod.choose_qpa_platform({**base, "QT_QPA_PLATFORM": "wayland"}))
        self.assertEqual(appmod.choose_qpa_platform({**base, "FXSOUND_QPA_PLATFORM": "wayland"}), "wayland")
        self.assertEqual(appmod.choose_qpa_platform({**base, "FXSOUND_QPA_PLATFORM": "x11"}), "xcb")
        self.assertIsNone(appmod.choose_qpa_platform({"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0"}))
        self.assertIsNone(appmod.choose_qpa_platform({"XDG_SESSION_TYPE": "wayland"}))

    def test_show_from_tray_forwards_activation_token(self):
        win = self.win
        old = os.environ.pop("XDG_ACTIVATION_TOKEN", None)
        try:
            win.hide()
            self.app.processEvents()
            win._show_from_tray("tok-abc")
            self.app.processEvents()
            self.assertEqual(os.environ.get("XDG_ACTIVATION_TOKEN"), "tok-abc")
            self.assertTrue(win.isVisible())
            # no token -> env untouched
            os.environ.pop("XDG_ACTIVATION_TOKEN", None)
            win.hide()
            win._show_from_tray()
            self.assertNotIn("XDG_ACTIVATION_TOKEN", os.environ)
        finally:
            if old is None:
                os.environ.pop("XDG_ACTIVATION_TOKEN", None)
            else:
                os.environ["XDG_ACTIVATION_TOKEN"] = old

    def test_engine_status_probe_does_not_block_ui(self):
        win = self.win
        old_status = appmod.engine_status

        def slow_status():
            time.sleep(0.25)
            return {"running": True, "mode": "direct", "service_active": True,
                    "node": {"capture_id": 1}}

        appmod.engine_status = slow_status
        try:
            win._status_future = None
            t0 = time.perf_counter()
            win._kick_status_probe()
            self.assertLess(time.perf_counter() - t0, 0.05)
            t0 = time.perf_counter()
            win._poll_async()
            self.assertLess(time.perf_counter() - t0, 0.05)
            deadline = time.time() + 2.0
            while time.time() < deadline and win.status_pill.text() != "Enhanced · system-wide":
                self.app.processEvents()
                time.sleep(0.02)
                win._poll_async()
            self.assertEqual(win.status_pill.text(), "Enhanced · system-wide")
        finally:
            appmod.engine_status = old_status
            win._status_future = None

    def test_engine_start_runs_in_background(self):
        win = self.win
        old_status = appmod.engine_status
        old_ensure = win.ctl.ensure_engine

        def slow_ensure():
            time.sleep(0.25)
            return True

        win.ctl.ensure_engine = slow_ensure
        appmod.engine_status = lambda: {"running": True, "mode": "direct",
                                        "service_active": True, "node": {"capture_id": 1}}
        try:
            win._engine_future = None
            t0 = time.perf_counter()
            win._engine_start(silent=True)
            self.assertLess(time.perf_counter() - t0, 0.05)
            self.assertIn("Starting engine", win.status_pill.text())
            deadline = time.time() + 2.0
            while time.time() < deadline and win._engine_future is not None:
                self.app.processEvents()
                time.sleep(0.02)
                win._poll_async()
            self.assertIsNone(win._engine_future)
            self.assertEqual(win.status_pill.text(), "Enhanced · system-wide")
        finally:
            appmod.engine_status = old_status
            win.ctl.ensure_engine = old_ensure
            win._engine_future = None


if __name__ == "__main__":
    unittest.main(verbosity=2)
