"""Offscreen GUI tests for FxSound for Linux (PySide6, no real engine needed).

Run:  QT_QPA_PLATFORM=offscreen /usr/bin/python3 tests/test_gui.py -v
"""
from __future__ import annotations

import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "gui"))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from fxsound_linux import app as appmod  # noqa: E402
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
        os.environ["FXSOUND_CONFIG_DIR"] = str(self.td / "cfg")
        os.environ["FXSOUND_SHM"] = str(self.td / "state.shm")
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
