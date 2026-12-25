"""FxSound preset (.fac) parsing for FxSound Linux.

The .fac format is the VALS text format used by FxSound / DFX.  Each "name: value"
style line actually reads "<value>: <label>", and the preset name is the bare
line right after the "Version" line.  Mapping to the engine mirrors
DfxDspPreset::getStateInfoFromVals + FxController::setPreset in fxsound-app:

  Main 0 -> Fidelity, Main 1 -> Surround, Main 3 -> Ambience,
  Main 4 -> Dynamic Boost, Main 5 -> Bass   (MIDI 0..127 -> 0.0..1.0 linear)
  Integer[0..4] = per-effect on flags (kept for completeness)
  Integer[5] = headphone, Integer[6] = music mode
  EQ bands  : CF (Hz) + Boost/Cut (dB), On/Off Flag = EQ enabled
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

from .shm import (EFFECT_AMBIENCE, EFFECT_BASS, EFFECT_DYNAMIC_BOOST,
                  EFFECT_FIDELITY, EFFECT_SURROUND, FX_MAX_BANDS,
                  DEFAULT_EQ_FREQS_10)

_LINE_RE = re.compile(r"^\s*([-+]?[0-9]*\.?[0-9]+)\s*:\s*(.+?)\s*$")

# Main index for each engine effect
_MAIN_INDEX = {
    EFFECT_FIDELITY: 0,
    EFFECT_SURROUND: 1,
    EFFECT_AMBIENCE: 3,
    EFFECT_DYNAMIC_BOOST: 4,
    EFFECT_BASS: 5,
}


@dataclass
class Preset:
    name: str
    version: float = 9.0
    main: list = field(default_factory=lambda: [0] * 6)
    app_ints: list = field(default_factory=lambda: [0] * 7)
    eq_on: bool = True
    eq_bands: list = field(default_factory=list)  # [(cf_hz, gain_db), ...]
    source: str = "builtin"
    filename: str = ""

    # --- conversions used by GUI/engine ---
    @property
    def effects(self) -> list:
        """5 effect values in 0..1 in engine order (Fidelity, Ambience,
        Surround, DynamicBoost, Bass), mirroring FxController::setPreset."""
        out = [0.0] * 5
        for eff, mi in _MAIN_INDEX.items():
            midi = self.main[mi] if mi < len(self.main) else 0
            out[eff] = max(0.0, min(1.0, midi / 127.0))
        return out

    @property
    def headphone(self) -> int:
        return self.app_ints[5] if len(self.app_ints) > 5 else 0

    @property
    def music_mode(self) -> int:
        return 2  # FxSound as of DFX 13 always forces MUSIC2


def parse_fac_text(text: str, source: str = "builtin", filename: str = "") -> Optional[Preset]:
    lines = [l.strip("\r\n") for l in text.replace("\ufeff", "").split("\n")]
    p = Preset(name="", source=source, filename=filename)
    main: dict = {}
    ints: dict = {}
    bands: dict = {}
    cur_band = None
    pending_name = False
    eq_count = None
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if pending_name:
            p.name = s.strip()
            pending_name = False
            continue
        m = _LINE_RE.match(s)
        if not m:
            bm = re.match(r"^Band\s+(\d+)$", s)
            if bm:
                cur_band = int(bm.group(1))
                bands.setdefault(cur_band, {"CF": 62.5, "Boost/Cut": 0.0})
            continue
        val = float(m.group(1))
        label = m.group(2).strip()
        if label == "Version":
            p.version = val
            pending_name = True
        elif label.startswith("Main "):
            main[int(label[5:])] = int(round(val))
        elif label.startswith("Integer["):
            idx = int(label[8:-1])
            ints[idx] = int(round(val))
        elif label == "Double Params Flag":
            pass
        elif label == "Element Number":
            cur_band = None
        elif label == "Number of EQ Bands":
            eq_count = int(round(val))
        elif label == "On/Off Flag":
            p.eq_on = bool(round(val))
        elif label == "CF":
            if cur_band is not None:
                bands[cur_band]["CF"] = val
        elif label == "Boost/Cut":
            if cur_band is not None:
                bands[cur_band]["Boost/Cut"] = val
        # other labels ignored
    p.main = [main.get(i, 0) for i in range(6)]
    p.app_ints = [ints.get(i, 0) for i in range(7)]
    ordered = [bands[k] for k in sorted(bands)]
    if eq_count is not None:
        ordered = ordered[:eq_count]
    p.eq_bands = [(b["CF"], b["Boost/Cut"]) for b in ordered]
    if not p.name:
        p.name = Path(filename).stem if filename else "Unnamed"
    return p


def parse_fac_file(path: Path, source: str = "builtin") -> Optional[Preset]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    return parse_fac_text(text, source=source, filename=path.name)


def serialize_fac(p: Preset) -> str:
    """Write a VALS .fac file compatible with FxSound."""
    lines = ["CLASS1 : Effect Type", f"{int(p.version)}: Version", p.name,
             "0: Double Params Flag", "1: Total number of elements"]
    for i in range(6):
        lines.append(f"{int(p.main[i] if i < len(p.main) else 0)}: Main {i}")
    lines += ["0: Element Number"]
    for i in range(7):
        lines.append(f"   0: Param {i}")
    lines += ["7: Number of Application Dependent Integers",
              "0: Number of Application Dependent Reals",
              "0: Number of Application Dependent Strings"]
    for i in range(7):
        lines.append(f"{int(p.app_ints[i] if i < len(p.app_ints) else 0)}: Integer[{i}]")
    lines += [f"{len(p.eq_bands)}: Number of EQ Bands",
              f"{1 if p.eq_on else 0}: On/Off Flag"]
    for n, (cf, gain) in enumerate(p.eq_bands, 1):
        lines += [f"Band {n}", f"   {cf:g}: CF", f"   {gain:g}: Boost/Cut"]
    return "\n".join(lines)


def assets_dir() -> Path:
    return Path(__file__).resolve().parent / "assets" / "presets"


def load_builtin_presets() -> list:
    """Factory presets in FxSound's default order (1.fac .. 12.fac)."""
    out = []
    folder = assets_dir() / "builtin"
    if folder.is_dir():
        def sortkey(p: Path):
            try:
                return int(p.stem)
            except ValueError:
                return 999
        for f in sorted(folder.glob("*.fac"), key=sortkey):
            pr = parse_fac_file(f, source="builtin")
            if pr:
                out.append(pr)
    return out


def load_bonus_presets() -> list:
    out = []
    folder = assets_dir() / "bonus"
    if folder.is_dir():
        for f in sorted(folder.glob("*.fac"), key=lambda x: x.name.lower()):
            pr = parse_fac_file(f, source="bonus")
            if pr:
                out.append(pr)
    return out


def load_user_presets(user_dir: Optional[Path] = None) -> list:
    if user_dir is None:
        user_dir = user_presets_dir()
    out = []
    if user_dir.is_dir():
        for f in sorted(user_dir.glob("*.fac"), key=lambda x: x.name.lower()):
            pr = parse_fac_file(f, source="user")
            if pr:
                out.append(pr)
    return out


def user_presets_dir() -> Path:
    xdg = None
    import os
    xdg = os.environ.get("FXSOUND_CONFIG_DIR")
    if xdg:
        return Path(xdg) / "presets"
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "fxsound-linux" / "presets"


def save_user_preset(p: Preset, path: Optional[Path] = None) -> Path:
    """Save a preset to the user preset folder (or an explicit path)."""
    if path is None:
        folder = user_presets_dir()
        folder.mkdir(parents=True, exist_ok=True)
        safe = "".join(c if c.isalnum() or c in " -_()" else "_" for c in p.name).strip() or "Preset"
        path = folder / f"{safe}.fac"
    else:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
    p.source = "user"
    p.filename = path.name
    path.write_text(serialize_fac(p), encoding="utf-8")
    return path


def preset_to_appl_eq(p: Preset):
    """Return (freqs, gains, eq_on) ready for a 10-band engine.

    Mirrors DfxDspEq.cpp: if the preset has the same band count use its
    frequencies and gains; otherwise keep engine default frequencies and
    interpolate gains by relative position.
    """
    default_freqs = list(DEFAULT_EQ_FREQS_10)
    n = len(default_freqs)
    if not p.eq_bands:
        return default_freqs, [0.0] * n, True
    src_n = len(p.eq_bands)
    gains = [b[1] for b in p.eq_bands]
    if src_n == n:
        freqs = [b[0] for b in p.eq_bands]
        return freqs, gains, p.eq_on
    # interpolate / select gains by relative position (same as DfxDspEq.cpp)
    out = []
    for i in range(n):
        if src_n < n:
            pos = i * (src_n - 1.0) / (n - 1.0)
            lo, hi = int(pos), min(int(pos) + 1, src_n - 1)
            frac = pos - lo
            out.append(gains[lo] * (1 - frac) + gains[hi] * frac)
        else:
            idx = int(i * (src_n - 1.0) / (n - 1.0) + 0.5)
            out.append(gains[min(idx, src_n - 1)])
    return default_freqs, out, p.eq_on


def preset_from_state(name: str, effects, eq_freqs, eq_gains, eq_on=True) -> Preset:
    """Create a Preset (for saving user presets) from 0..1 effect values and EQ."""
    p = Preset(name=name, source="user")
    midi = [int(round(max(0.0, min(1.0, v)) * 127)) for v in effects]
    p.main = [0] * 6
    for eff, mi in _MAIN_INDEX.items():
        p.main[mi] = midi[eff] if eff < len(midi) else 0
    p.app_ints = [1 if (eff < len(effects) and effects[eff] > 0) else 0
                  for eff in (EFFECT_FIDELITY, EFFECT_SURROUND, EFFECT_AMBIENCE,
                              EFFECT_DYNAMIC_BOOST, EFFECT_BASS)] + [0, 2]
    p.eq_on = bool(eq_on)
    p.eq_bands = [(float(f), float(g)) for f, g in zip(eq_freqs, eq_gains)]
    return p
