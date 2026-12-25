"""End-to-end pipeline tests for FxSound for Linux (stdlib unittest).

Run:  python3 tests/test_pipeline.py -v
Requires `make all tests` first (or the test builds on demand via make).
"""
from __future__ import annotations

import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import wave
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "gui"))

from fxsound_linux import presets as presets_mod  # noqa: E402
from fxsound_linux.engine_ctl import Controller, plugin_path, engine_status  # noqa: E402
from fxsound_linux.shm import (SharedStateWriter, StateReader, FxSharedState, FX_SHM_MAGIC,  # noqa: E402
                               FX_SHM_VERSION, DEFAULT_EQ_FREQS_10)

PLUGIN = REPO / "build" / "libfxsound_ladspa.so"
PROBE = REPO / "build" / "ladspa_probe"


def _ensure_built():
    if not PLUGIN.exists() or not PROBE.exists():
        subprocess.run(["make", "-j4", "all", "tests"], cwd=REPO, check=True)


class TestShm(unittest.TestCase):
    def test_struct_layout(self):
        import ctypes
        self.assertEqual(ctypes.sizeof(FxSharedState), 416)

    def test_roundtrip_and_feedback(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "state.shm"
            w = SharedStateWriter(p)
            raw = p.read_bytes()
            self.assertEqual(struct.unpack_from("<I", raw, 0)[0], FX_SHM_MAGIC)
            self.assertEqual(struct.unpack_from("<I", raw, 4)[0], FX_SHM_VERSION)
            state = {"bypass": False, "effects": [0.1, 0.2, 0.3, 0.4, 0.5],
                     "eq": {"on": True, "num_bands": 10, "freqs": DEFAULT_EQ_FREQS_10,
                            "gains": [1.0] * 10}}
            w.apply_state(state)
            mm = w._mm
            seq = struct.unpack_from("<I", mm, FxSharedState.seq.offset)[0]
            self.assertEqual(seq & 1, 0)  # writer finished
            self.assertAlmostEqual(FxSharedState.from_buffer_copy(p.read_bytes()).effects[4], 0.5, places=4)
            # feedback via reader after fake publish
            rawb = bytearray(p.read_bytes())
            struct.pack_into("<f", rawb, FxSharedState.peak_left.offset, 0.25)
            struct.pack_into("<I", rawb, FxSharedState.spectrum_seq.offset, 7)
            p.write_bytes(rawb)
            fb = StateReader(p).read_feedback()
            self.assertIsNotNone(fb)
            self.assertAlmostEqual(fb["peak_left"], 0.25, places=3)
            self.assertEqual(fb["spectrum_seq"], 7)
            w.close()


class TestPresets(unittest.TestCase):
    def test_builtin_presets(self):
        ps = presets_mod.load_builtin_presets()
        self.assertEqual(len(ps), 12)
        by = {p.name: p for p in ps}
        self.assertIn("Music", by)
        self.assertIn("Transcription", by)
        # Music: Fidelity 50/127, Surround 35/127, Ambience 35/127, DynBoost 20/127, Bass 60/127
        m = by["Music"]
        self.assertEqual(m.main[:6], [50, 35, 0, 35, 20, 60])
        eff = m.effects
        self.assertAlmostEqual(eff[0], 50 / 127, places=3)
        self.assertAlmostEqual(eff[2], 35 / 127, places=3)
        self.assertAlmostEqual(eff[1], 35 / 127, places=3)
        self.assertAlmostEqual(eff[3], 20 / 127, places=3)
        self.assertAlmostEqual(eff[4], 60 / 127, places=3)
        freqs, gains, eq_on = presets_mod.preset_to_appl_eq(m)
        self.assertTrue(eq_on)
        self.assertEqual(len(freqs), 10)
        self.assertAlmostEqual(freqs[0], 62.5)

    def test_bonus_and_user_roundtrip(self):
        bonus = presets_mod.load_bonus_presets()
        self.assertGreaterEqual(len(bonus), 19)
        with tempfile.TemporaryDirectory() as td:
            p = presets_mod.preset_from_state("My Test", [0.5, 0.1, 0.2, 0.3, 0.9],
                                              DEFAULT_EQ_FREQS_10, [1.0] * 10, True)
            path = presets_mod.save_user_preset(p, Path(td) / "My Test.fac")
            back = presets_mod.parse_fac_file(path, source="user")
            self.assertEqual(back.name, "My Test")
            self.assertEqual(back.main[0], round(0.5 * 127))
            self.assertEqual(len(back.eq_bands), 10)
            self.assertAlmostEqual(back.eq_bands[0][1], 1.0)


class TestDspProbe(unittest.TestCase):
    def _probe(self, shm_path, freq, amp=0.25, secs=0.6, extra_env=None):
        env = {**os.environ, "FXSOUND_SHM": str(shm_path), "XDG_RUNTIME_DIR": "/run/user/1000"}
        if extra_env:
            env.update(extra_env)
        r = subprocess.run([str(PROBE), str(PLUGIN), str(freq), str(amp), str(secs)],
                           capture_output=True, text=True, timeout=120, env=env)
        self.assertEqual(r.returncode, 0, r.stderr[:500])
        return json.loads(r.stdout.strip().splitlines()[-1])

    def _state(self, **over):
        base = {"bypass": False, "effects": [0.0] * 5,
                "eq": {"on": True, "num_bands": 10, "freqs": DEFAULT_EQ_FREQS_10,
                       "gains": [0.0] * 10},
                "master_gain": 0.0, "balance": 0.0, "filter_q": 1.0,
                "volume_leveling": 0.0, "normalization": 0.0, "music_mode": 2, "headphone": 0}
        base.update(over)
        return base

    def test_plugin_metrics(self):
        with tempfile.TemporaryDirectory() as td:
            shm = Path(td) / "state.shm"
            w = SharedStateWriter(shm)
            # neutral
            w.apply_state(self._state())
            d = self._probe(shm, 1000)
            self.assertEqual(d["bad"], 0)
            self.assertLess(abs(d["gain_db"] + 0.3), 1.0)
            self.assertLess(d["thd_db"], -30)
            self.assertGreater(d["spec_seq"], 0)
            # EQ +6 dB on band 5 (734.9 Hz)
            gains = [0.0] * 10
            gains[4] = 6.0
            w.apply_state(self._state(eq={"on": True, "num_bands": 10,
                                          "freqs": DEFAULT_EQ_FREQS_10, "gains": gains}))
            d2 = self._probe(shm, 735)
            self.assertAlmostEqual(d2["gain_db"], 5.6, delta=1.2)
            # bypass = passthrough
            w.apply_state(self._state(bypass=True))
            d3 = self._probe(shm, 1000)
            self.assertAlmostEqual(d3["gain_db"], 0.0, delta=0.2)
            # music preset changes output (100 Hz)
            p = {x.name: x for x in presets_mod.load_builtin_presets()}["Music"]
            f, g, on = presets_mod.preset_to_appl_eq(p)
            w.apply_state(self._state(effects=p.effects,
                                      eq={"on": on, "num_bands": 10, "freqs": f, "gains": g}))
            d4 = self._probe(shm, 100)
            self.assertEqual(d4["bad"], 0)
            self.assertGreater(d4["gain_db"], 2.0)
            w.close()


class TestController(unittest.TestCase):
    def test_controller_state_machine(self):
        with tempfile.TemporaryDirectory() as td:
            cfg_dir = Path(td) / "cfg"
            shm = Path(td) / "state.shm"
            old_env = dict(os.environ)
            os.environ["FXSOUND_CONFIG_DIR"] = str(cfg_dir)
            os.environ["FXSOUND_SHM"] = str(shm)
            try:
                ctl = Controller(config_directory=cfg_dir, shm_path=shm)
                self.assertEqual(ctl.settings["preset"], "General")
                self.assertTrue(ctl.select_preset("Music"))
                self.assertAlmostEqual(ctl.settings["effects"][4], 60 / 127, places=3)
                self.assertFalse(ctl.settings["modified"])
                ctl.set_effect(4, 0.9)
                self.assertTrue(ctl.settings["modified"])
                ctl.set_eq_gain(0, 6.0)
                self.assertAlmostEqual(ctl.settings["eq"]["gains"][0], 6.0)
                ctl.set_power(False)
                self.assertFalse(ctl.settings["power"])
                path = ctl.save_user_preset("Unit Test Preset")
                self.assertTrue(path.exists())
                names = [p.name for p in ctl.all_presets()["user"]]
                self.assertIn("Unit Test Preset", names)
                self.assertTrue(ctl.select_preset("Unit Test Preset"))
                self.assertEqual(ctl.settings["preset"], "Unit Test Preset")
                self.assertTrue(ctl.delete_user_preset("Unit Test Preset"))
                # persisted settings
                s2 = json.loads((cfg_dir / "settings.json").read_text())
                self.assertEqual(s2["preset"], "Unit Test Preset")
                ctl.close()
            finally:
                os.environ.clear(); os.environ.update(old_env)


@unittest.skipUnless(shutil.which("pw-dump") and shutil.which("pw-play"),
                     "PipeWire tools not available")
class TestLivePipeWire(unittest.TestCase):
    def test_live_engine_routing(self):
        with tempfile.TemporaryDirectory() as td:
            cfg_dir = Path(td) / "cfg"
            shm = Path(td) / "state.shm"
            wav = Path(td) / "tone.wav"
            with wave.open(str(wav), "wb") as wf:
                wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(48000)
                frames = bytearray()
                for i in range(48000):
                    s = int(0.2 * 32767 * math.sin(2 * math.pi * 1000 * i / 48000))
                    frames += struct.pack("<hh", s, s)
                wf.writeframes(bytes(frames))
            old_env = dict(os.environ)
            os.environ.update({
                "FXSOUND_CONFIG_DIR": str(cfg_dir),
                "FXSOUND_SHM": str(shm),
                "FXSOUND_PLUGIN": str(PLUGIN),
                "FXSOUND_ENGINE_MODE": "direct",
                "XDG_RUNTIME_DIR": os.environ.get("XDG_RUNTIME_DIR", "/run/user/1000"),
            })
            ctl = None
            try:
                if engine_status()["running"]:
                    self.skipTest("an FxSound engine is already running on this session")
                ctl = Controller(config_directory=cfg_dir, shm_path=shm)
                if not ctl.ensure_engine():
                    self.skipTest("could not start engine (PipeWire session?)")
                self.assertTrue(ctl.status()["running"])
                # Poll feedback while the tone plays: the smart filter can
                # suspend as soon as pw-play exits, and a trailing silent block
                # may otherwise be the last published peak.
                proc = subprocess.Popen(["pw-play", str(wav)], stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, text=True)
                peak = 0.0
                frames = 0
                deadline = time.time() + 4.0
                try:
                    while time.time() < deadline:
                        time.sleep(0.1)
                        fb = ctl.feedback()
                        if fb:
                            peak = max(peak, fb["peak_left"], fb["peak_right"])
                            frames = max(frames, fb["frames"])
                            if peak > 0.05:
                                break
                finally:
                    try:
                        out, _ = proc.communicate(timeout=30)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        out, _ = proc.communicate()
                self.assertEqual(proc.returncode, 0, (out or "")[:300])
                self.assertGreater(frames, 0)
                self.assertGreater(peak, 0.05)
                self.assertEqual(ctl.select_preset("Music"), True)
                self.assertTrue(ctl.stop_engine())
                self.assertFalse(ctl.status()["running"])
            finally:
                if ctl is not None:
                    try: ctl.stop_engine()
                    except Exception: pass
                    ctl.close()
                os.environ.clear(); os.environ.update(old_env)


if __name__ == "__main__":
    _ensure_built()
    unittest.main(verbosity=2)
