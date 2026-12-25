"""Settings, paths and state for FxSound for Linux."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path

from .presets import load_builtin_presets, load_bonus_presets, load_user_presets, preset_to_appl_eq
from .shm import DEFAULT_EQ_FREQS_10, FX_NUM_EFFECTS

DEFAULT_PRESET = "General"


def config_dir() -> Path:
    env = os.environ.get("FXSOUND_CONFIG_DIR")
    if env:
        return Path(env)
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "fxsound-linux"


def settings_path() -> Path:
    return config_dir() / "settings.json"


def default_state() -> dict:
    """Initial state based on the built-in 'General' preset."""
    presets = {p.name: p for p in load_builtin_presets()}
    p = presets.get(DEFAULT_PRESET) or (next(iter(presets.values())) if presets else None)
    if p is not None:
        freqs, gains, eq_on = preset_to_appl_eq(p)
        effects = p.effects
        name = p.name
    else:
        freqs, gains, eq_on = list(DEFAULT_EQ_FREQS_10), [0.0] * 10, True
        effects = [0.0] * FX_NUM_EFFECTS
        name = ""
    return {
        "version": 1,
        "power": True,              # True = processing on (bypass off)
        "close_to_tray": True,      # window close button hides to the tray
        "preset": name,
        "modified": False,
        "effects": [round(float(v), 4) for v in effects],
        "eq": {
            "on": bool(eq_on),
            "num_bands": len(freqs),
            "freqs": [round(float(f), 3) for f in freqs],
            "gains": [round(float(g), 3) for g in gains],
        },
        "master_gain": 0.0,
        "balance": 0.0,
        "filter_q": 1.0,
        "volume_leveling": 0.0,
        "normalization": 0.0,
        "music_mode": 2,
        "headphone": 0,
    }


def normalize_state(state: dict) -> dict:
    """Fill in missing keys from defaults and clamp values."""
    base = default_state()
    out = copy.deepcopy(base)
    if not isinstance(state, dict):
        return out
    for k in ("power", "close_to_tray", "preset", "modified", "master_gain", "balance", "filter_q",
              "volume_leveling", "normalization", "music_mode", "headphone"):
        if k in state:
            out[k] = state[k]
    fx = state.get("effects")
    if isinstance(fx, (list, tuple)):
        vals = [float(v) for v in fx[:FX_NUM_EFFECTS]]
        vals += [0.0] * (FX_NUM_EFFECTS - len(vals))
        out["effects"] = [max(0.0, min(1.0, v)) for v in vals]
    eq = state.get("eq")
    if isinstance(eq, dict):
        n = int(eq.get("num_bands") or len(eq.get("freqs") or []) or 10)
        n = max(1, min(len(eq.get("freqs") or DEFAULT_EQ_FREQS_10), n))
        freqs = list(eq.get("freqs") or DEFAULT_EQ_FREQS_10)[:n]
        gains = list(eq.get("gains") or [0.0] * n)[:n]
        while len(freqs) < n:
            freqs.append(DEFAULT_EQ_FREQS_10[-1])
        while len(gains) < n:
            gains.append(0.0)
        out["eq"] = {
            "on": bool(eq.get("on", True)),
            "num_bands": len(freqs),
            "freqs": [max(20.0, min(20000.0, float(f))) for f in freqs],
            "gains": [max(-12.0, min(12.0, float(g))) for g in gains],
        }
    out["power"] = bool(out["power"])
    out["close_to_tray"] = bool(out.get("close_to_tray", True))
    out["master_gain"] = max(-20.0, min(20.0, float(out["master_gain"])))
    out["balance"] = max(-20.0, min(20.0, float(out["balance"])))
    out["filter_q"] = max(1.0, min(3.0, float(out["filter_q"])))
    out["volume_leveling"] = max(0.0, min(4.0, float(out["volume_leveling"])))
    out["music_mode"] = int(out["music_mode"])
    out["headphone"] = 1 if out["headphone"] else 0
    return out


def load_settings(path: Path | None = None) -> dict:
    path = Path(path) if path else settings_path()
    if path.exists():
        try:
            return normalize_state(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    return default_state()


def save_settings(state: dict, path: Path | None = None) -> None:
    path = Path(path) if path else settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(normalize_state(state), indent=2), encoding="utf-8")
    tmp.replace(path)


def list_all_presets() -> dict:
    return {
        "builtin": load_builtin_presets(),
        "bonus": load_bonus_presets(),
        "user": load_user_presets(),
    }


def find_preset(name: str):
    for group in list_all_presets().values():
        for p in group:
            if p.name == name:
                return p
    return None
