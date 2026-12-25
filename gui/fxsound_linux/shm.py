"""Shared-memory state between the FxSound Linux GUI and the PipeWire plugin.

Mirrors engine/fx_shm.h exactly (ctypes, plain C layout).  Writers use a
seqlock: bump seq to odd before writing fields, even after.
"""
from __future__ import annotations

import ctypes
import mmap
import os
import struct
import time
from pathlib import Path
from typing import Optional

FX_SHM_MAGIC = 0x4658534C
FX_SHM_VERSION = 1
FX_MAX_BANDS = 31
FX_NUM_EFFECTS = 5
FX_SPECTRUM_BANDS = 10

# Effect order matches DfxDsp::Effect / fx_dsp.h
EFFECT_FIDELITY = 0
EFFECT_AMBIENCE = 1
EFFECT_SURROUND = 2
EFFECT_DYNAMIC_BOOST = 3
EFFECT_BASS = 4
EFFECT_NAMES = ["Fidelity", "Ambience", "Surround", "Dynamic Boost", "Bass"]

# Default 10-band FxSound/ISO-ish centers (as created by the engine)
DEFAULT_EQ_FREQS_10 = [62.5, 115.7, 214.3, 396.9, 734.9,
                      1360.8, 2519.8, 4666.1, 8640.5, 16000.0]


class FxSharedState(ctypes.Structure):
    _fields_ = [
        ("magic", ctypes.c_uint32),
        ("version", ctypes.c_uint32),
        ("seq", ctypes.c_uint32),
        ("bypass", ctypes.c_int32),
        ("effects", ctypes.c_float * FX_NUM_EFFECTS),
        ("eq_on", ctypes.c_int32),
        ("num_bands", ctypes.c_int32),
        ("eq_freq", ctypes.c_float * FX_MAX_BANDS),
        ("eq_gain", ctypes.c_float * FX_MAX_BANDS),
        ("master_gain", ctypes.c_float),
        ("balance", ctypes.c_float),
        ("filter_q", ctypes.c_float),
        ("volume_leveling", ctypes.c_float),
        ("normalization", ctypes.c_float),
        ("music_mode", ctypes.c_int32),
        ("headphone", ctypes.c_int32),
        ("params_seq", ctypes.c_uint32),
        ("spectrum_seq", ctypes.c_uint32),
        ("spectrum", ctypes.c_float * FX_SPECTRUM_BANDS),
        ("peak_left", ctypes.c_float),
        ("peak_right", ctypes.c_float),
        ("processed_frames_low", ctypes.c_uint32),
        ("processed_frames_high", ctypes.c_uint32),
        ("reserved", ctypes.c_uint32 * 8),
    ]


assert ctypes.sizeof(FxSharedState) == 416, ctypes.sizeof(FxSharedState)


def runtime_dir() -> Path:
    env = os.environ.get("FXSOUND_SHM")
    if env:
        return Path(env).parent
    xdg = os.environ.get("XDG_RUNTIME_DIR")
    if xdg:
        return Path(xdg) / "fxsound-linux"
    import getpass
    return Path("/tmp") / f"fxsound-linux-{os.getuid()}"


def shm_path() -> Path:
    env = os.environ.get("FXSOUND_SHM")
    if env:
        return Path(env)
    return runtime_dir() / "state.shm"


class SharedStateWriter:
    """Creates/opens the state.shm file and writes parameter updates."""

    def __init__(self, path: Optional[Path] = None, create: bool = True):
        self.path = Path(path) if path else shm_path()
        self._file = None
        self._mm: Optional[mmap.mmap] = None
        self.ct = FxSharedState()
        self.ct.magic = FX_SHM_MAGIC
        self.ct.version = FX_SHM_VERSION
        self.ct.seq = 0
        self.ct.bypass = 0
        self.ct.eq_on = 1
        self.ct.num_bands = 10
        self.ct.filter_q = 1.0
        self.ct.music_mode = 2
        self._params_seq = 0
        if create:
            self.open()

    def open(self):
        size = ctypes.sizeof(FxSharedState)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.path.parent, 0o700)
        except OSError:
            pass
        self._file = open(self.path, "r+b") if self.path.exists() else open(self.path, "w+b")
        self._file.truncate(size)
        self._mm = mmap.mmap(self._file.fileno(), size)
        # initialize header (do not clobber feedback area if re-opening)
        if self._mm[:4] != struct.pack("<I", FX_SHM_MAGIC):
            self.write()

    def close(self):
        if self._mm is not None:
            self._mm.close()
            self._mm = None
        if self._file is not None:
            self._file.close()
            self._file = None

    def write(self):
        """Atomically publish the current state using the seqlock."""
        if self._mm is None:
            self.open()
        mm = self._mm
        size = ctypes.sizeof(FxSharedState)
        off_seq = FxSharedState.seq.offset
        off_start = FxSharedState.bypass.offset
        off_params_seq = FxSharedState.params_seq.offset
        off_end = FxSharedState.spectrum_seq.offset
        seq = struct.unpack_from("<I", mm, off_seq)[0]
        seq = (seq | 1) & 0xFFFFFFFF
        struct.pack_into("<I", mm, off_seq, seq)
        struct.pack_into("<II", mm, 0, FX_SHM_MAGIC, FX_SHM_VERSION)
        self._params_seq = (self._params_seq + 1) & 0xFFFFFFFF
        self.ct.params_seq = self._params_seq
        raw = ctypes.string_at(ctypes.addressof(self.ct), size)
        mm[off_start:off_end] = raw[off_start:off_end]
        struct.pack_into("<I", mm, off_seq, (seq + 1) & 0xFFFFFFFF)
        self.ct.seq = (seq + 1) & 0xFFFFFFFF

    def set_bypass(self, bypass: bool):
        self.ct.bypass = 1 if bypass else 0
        self.write()

    def set_effect(self, index: int, value: float):
        self.ct.effects[index] = max(0.0, min(1.0, float(value)))
        self.write()

    def set_eq(self, freqs, gains, eq_on=True, num_bands=None):
        n = len(freqs) if num_bands is None else num_bands
        self.ct.num_bands = n
        for i in range(min(n, FX_MAX_BANDS)):
            self.ct.eq_freq[i] = float(freqs[i])
            self.ct.eq_gain[i] = float(gains[i])
        self.ct.eq_on = 1 if eq_on else 0
        self.write()

    def set_extras(self, master_gain=0.0, balance=0.0, filter_q=1.0,
                   volume_leveling=0.0, normalization=0.0,
                   music_mode=2, headphone=0):
        self.ct.master_gain = master_gain
        self.ct.balance = balance
        self.ct.filter_q = filter_q
        self.ct.volume_leveling = volume_leveling
        self.ct.normalization = normalization
        self.ct.music_mode = music_mode
        self.ct.headphone = headphone
        self.write()

    def apply_state(self, state: dict):
        """Apply a full GUI state dict (as used by config.py) in one write."""
        fx = state.get("effects", [0.0] * FX_NUM_EFFECTS)
        self.ct.bypass = 1 if state.get("bypass", False) else 0
        for i in range(FX_NUM_EFFECTS):
            self.ct.effects[i] = max(0.0, min(1.0, float(fx[i] if i < len(fx) else 0.0)))
        eq = state.get("eq", {})
        freqs = eq.get("freqs") or DEFAULT_EQ_FREQS_10
        gains = eq.get("gains") or [0.0] * len(freqs)
        n = int(eq.get("num_bands", len(freqs)))
        self.ct.num_bands = n
        for i in range(min(n, FX_MAX_BANDS)):
            self.ct.eq_freq[i] = float(freqs[i]) if i < len(freqs) else DEFAULT_EQ_FREQS_10[-1]
            self.ct.eq_gain[i] = float(gains[i]) if i < len(gains) else 0.0
        self.ct.eq_on = 1 if eq.get("on", True) else 0
        self.ct.master_gain = float(state.get("master_gain", 0.0))
        self.ct.balance = float(state.get("balance", 0.0))
        self.ct.filter_q = float(state.get("filter_q", 1.0))
        self.ct.volume_leveling = float(state.get("volume_leveling", 0.0))
        self.ct.normalization = float(state.get("normalization", 0.0))
        self.ct.music_mode = int(state.get("music_mode", 2))
        self.ct.headphone = int(state.get("headphone", 0))
        self.write()


class StateReader:
    """Reads feedback fields (spectrum, peaks) from state.shm."""

    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path else shm_path()
        self._file = None
        self._mm: Optional[mmap.mmap] = None
        self._size = ctypes.sizeof(FxSharedState)

    def _open(self) -> bool:
        if self._mm is not None:
            return True
        if not self.path.exists():
            return False
        try:
            self._file = open(self.path, "rb")
            self._mm = mmap.mmap(self._file.fileno(), self._size, access=mmap.ACCESS_READ)
            return True
        except (OSError, ValueError):
            return False

    def read_feedback(self) -> Optional[dict]:
        if not self._open():
            return None
        try:
            mm = self._mm
            off_seq = FxSharedState.spectrum_seq.offset
            seq = struct.unpack_from("<I", mm, off_seq)[0]
            st = FxSharedState.from_buffer_copy(mm[:ctypes.sizeof(FxSharedState)])
            if st.spectrum_seq != seq:
                return None
            return {
                "spectrum_seq": st.spectrum_seq,
                "spectrum": list(st.spectrum)[:FX_SPECTRUM_BANDS],
                "peak_left": st.peak_left,
                "peak_right": st.peak_right,
                "frames": (int(st.processed_frames_high) << 32) | int(st.processed_frames_low),
            }
        except (OSError, ValueError, struct.error):
            return None
