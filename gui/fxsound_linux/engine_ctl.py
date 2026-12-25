"""Engine service control + high-level Controller for FxSound for Linux.

The engine runs as a private PipeWire daemon (`pipewire -c filter-chain.conf`)
that loads build/libfxsound_ladspa.so via libpipewire-module-filter-chain and
exposes it as a WirePlumber "smart filter" (filter.smart = true), so every app
stream targeting the default sink is routed through FxSound automatically.
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import time
from pathlib import Path
from typing import Optional

from . import config as cfg
from .config import default_state, load_settings, normalize_state, save_settings
from .presets import (load_builtin_presets, load_bonus_presets, load_user_presets,
                      preset_to_appl_eq, preset_from_state, save_user_preset,
                      user_presets_dir, Preset)
from .shm import (SharedStateWriter, StateReader, DEFAULT_EQ_FREQS_10,
                  FX_NUM_EFFECTS, FX_MAX_BANDS)

APP_ID = "fxsound-linux"
SERVICE_NAME = "fxsound-engine.service"
NODE_NAME = "fxsound_capture"
PIPEWIRE = "/usr/bin/pipewire"


# --------------------------------------------------------------------------
# paths
# --------------------------------------------------------------------------
def plugin_path() -> Path:
    env = os.environ.get("FXSOUND_PLUGIN")
    if env:
        return Path(env)
    here = Path(__file__).resolve()
    # dev layout: repo/gui/fxsound_linux/engine_ctl.py -> repo/build/libfxsound_ladspa.so
    cand = [here.parents[2] / "build" / "libfxsound_ladspa.so",
            Path.home() / ".local" / "lib" / "fxsound-linux" / "libfxsound_ladspa.so"]
    for c in cand:
        if c.exists():
            return c
    return cand[1]


def filter_config_path() -> Path:
    env = os.environ.get("FXSOUND_FILTER_CONFIG")
    if env:
        return Path(env)
    return cfg.config_dir() / "filter-chain.conf"


def systemd_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "systemd" / "user"


def unit_path() -> Path:
    return systemd_dir() / SERVICE_NAME


def pid_path() -> Path:
    return Path(os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/fxsound-linux-{os.getuid()}") / "fxsound-linux" / "engine.pid"


def log_path() -> Path:
    return pid_path().with_suffix(".log")


# --------------------------------------------------------------------------
# service management
# --------------------------------------------------------------------------
def service_mode() -> str:
    """'systemd' when a user systemd session is usable, else 'direct'."""
    env = os.environ.get("FXSOUND_ENGINE_MODE", "auto")
    if env == "direct":
        return "direct"
    if env == "systemd":
        return "systemd"
    if os.environ.get("FXSOUND_SHM") or os.environ.get("FXSOUND_FILTER_CONFIG"):
        # custom paths cannot be conveyed to systemd easily -> direct
        if env == "auto":
            return "direct"
    if not shutil.which("systemctl") or not Path("/run/systemd/system").exists():
        return "direct"
    try:
        r = subprocess.run(["systemctl", "--user", "show-environment"], capture_output=True, timeout=3)
        if r.returncode == 0:
            return "systemd"
    except (OSError, subprocess.SubprocessError):
        pass
    return "direct"


def write_filter_config(force: bool = False) -> Path:
    path = filter_config_path()
    plugin = plugin_path()
    text = f'''# FxSound for Linux - PipeWire filter chain (generated; AGPL-3.0-or-later)
# Loaded by the fxsound-engine user service: pipewire -c <this file>
context.properties = {{
    log.level = 1
}}

context.spa-libs = {{
    audio.convert.* = audioconvert/libspa-audioconvert
    support.*       = support/libspa-support
}}

context.modules = [
    {{ name = libpipewire-module-rt
       args = {{ }}
       flags = [ ifexists nofail ] }}
    {{ name = libpipewire-module-protocol-native }}
    {{ name = libpipewire-module-client-node }}
    {{ name = libpipewire-module-adapter }}
    {{ name = libpipewire-module-filter-chain
       args = {{
           node.description = "FxSound Output"
           media.name       = "FxSound Output"
           filter.graph = {{
               nodes = [
                   {{
                       type  = ladspa
                       name  = fxsound
                       plugin = "{plugin}"
                       label = "fxsound_linux"
                   }}
               ]
           }}
           audio.channels = 2
           audio.position = [ FL FR ]
           capture.props = {{
               node.name        = "{NODE_NAME}"
               media.class      = Audio/Sink
               node.description = "FxSound Output"
               filter.smart     = true
               priority.session = 1100
           }}
           playback.props = {{
               node.name   = "{NODE_NAME}_out"
               node.passive = true
           }}
       }}
    }}
]
'''
    if force or not path.exists() or path.read_text(encoding="utf-8") != text:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return path


def write_unit() -> tuple:
    path = unit_path()
    conf = filter_config_path()
    text = f'''[Unit]
Description=FxSound for Linux audio engine
Documentation=https://github.com/Punkmaxxx/linux-fx
After=pipewire.service wireplumber.service
Wants=pipewire.service wireplumber.service

[Service]
Type=simple
ExecStart={PIPEWIRE} -c "{conf}"
Restart=on-failure
RestartSec=1

[Install]
WantedBy=default.target
'''
    changed = (not path.exists()) or path.read_text(encoding="utf-8") != text
    if changed:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return path, changed


def install_service_files() -> None:
    write_filter_config(force=True)
    path, changed = write_unit()
    if service_mode() == "systemd" and changed:
        subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True, timeout=10)


def find_engine_node() -> Optional[dict]:
    """Return {'capture_id': id, 'output_id': id} if the smart filter is present."""
    try:
        r = subprocess.run(["pw-dump"], capture_output=True, text=True, timeout=4)
        if r.returncode != 0:
            return None
        data = json.loads(r.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    cap = None
    out = None
    for o in data:
        if o.get("type") != "PipeWire:Interface:Node":
            continue
        p = o.get("info", {}).get("props", {})
        n = p.get("node.name")
        if n == NODE_NAME:
            cap = o.get("id")
        elif n == f"{NODE_NAME}_out":
            out = o.get("id")
    if cap is not None:
        return {"capture_id": cap, "output_id": out}
    return None


def engine_status() -> dict:
    mode = service_mode()
    active = False
    if mode == "systemd":
        try:
            r = subprocess.run(["systemctl", "--user", "is-active", SERVICE_NAME],
                               capture_output=True, text=True, timeout=4)
            active = r.stdout.strip() == "active"
        except (OSError, subprocess.SubprocessError):
            active = False
    else:
        active = _direct_pid_alive()
    node = find_engine_node()
    return {"mode": mode, "service_active": active, "node": node,
            "running": node is not None}


def _read_pid() -> Optional[int]:
    try:
        return int(pid_path().read_text().strip())
    except (OSError, ValueError):
        return None


def _direct_pid_alive() -> bool:
    pid = _read_pid()
    if not pid:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def start_engine(wait: float = 5.0) -> bool:
    if not plugin_path().exists():
        raise FileNotFoundError(f"LADSPA plugin not found: {plugin_path()} (run make first)")
    conf = write_filter_config()
    mode = service_mode()
    if mode == "systemd":
        path, changed = write_unit()
        if changed:
            subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True, timeout=10)
        subprocess.run(["systemctl", "--user", "start", SERVICE_NAME],
                       capture_output=True, text=True, timeout=15)
    else:
        if _direct_pid_alive():
            pass
        else:
            pid_path().parent.mkdir(parents=True, exist_ok=True)
            logf = open(log_path(), "ab")
            proc = subprocess.Popen([PIPEWIRE, "-c", str(conf)],
                                    stdout=logf, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, start_new_session=True)
            pid_path().write_text(str(proc.pid))
    deadline = time.time() + wait
    while time.time() < deadline:
        if find_engine_node():
            return True
        time.sleep(0.15)
    return False


def stop_engine(wait: float = 4.0) -> bool:
    mode = service_mode()
    if mode == "systemd":
        subprocess.run(["systemctl", "--user", "stop", SERVICE_NAME],
                       capture_output=True, timeout=10)
    else:
        pid = _read_pid()
        if pid:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
            deadline = time.time() + wait
            while time.time() < deadline and _direct_pid_alive():
                time.sleep(0.1)
            if _direct_pid_alive():
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
        try:
            pid_path().unlink()
        except OSError:
            pass
    deadline = time.time() + wait
    while time.time() < deadline:
        if not find_engine_node():
            return True
        time.sleep(0.1)
    return not find_engine_node()


def restart_engine() -> bool:
    stop_engine()
    return start_engine()


# --------------------------------------------------------------------------
# Controller: state + presets + shared memory
# --------------------------------------------------------------------------
class Controller:
    def __init__(self, config_directory: Optional[Path] = None, shm_path: Optional[Path] = None,
                 start_engine_now: bool = False):
        self.config_dir = Path(config_directory) if config_directory else cfg.config_dir()
        self.settings_path = self.config_dir / "settings.json"
        if config_directory is not None:
            # keep user presets with this config dir
            os.environ.setdefault("FXSOUND_CONFIG_DIR", str(self.config_dir))
        self.settings = load_settings(self.settings_path)
        self.writer = SharedStateWriter(shm_path)
        self.reader = StateReader(shm_path)
        self._engine_checked = False
        self.sync_to_shm()
        if start_engine_now:
            self.ensure_engine()

    # ---- persistence / shm ----
    def save(self):
        save_settings(self.settings, self.settings_path)

    def sync_to_shm(self):
        shm_state = dict(self.settings)
        shm_state["bypass"] = not bool(self.settings.get("power", True))
        self.writer.apply_state(shm_state)

    def _changed(self, modified: bool = True):
        if modified:
            self.settings["modified"] = True
        self.save()
        self.sync_to_shm()

    # ---- presets ----
    def all_presets(self) -> dict:
        return {"builtin": load_builtin_presets(), "bonus": load_bonus_presets(),
                "user": load_user_presets(self.config_dir / "presets")}

    def find_preset(self, name: str) -> Optional[Preset]:
        for group in self.all_presets().values():
            for p in group:
                if p.name == name:
                    return p
        return None

    def select_preset(self, name: str) -> bool:
        p = self.find_preset(name)
        if not p:
            return False
        freqs, gains, eq_on = preset_to_appl_eq(p)
        # apply the same fields FxController::setPreset does
        self.settings["preset"] = p.name
        self.settings["modified"] = False
        self.settings["effects"] = [max(0.0, min(1.0, float(v))) for v in p.effects]
        self.settings["eq"] = {
            "on": bool(eq_on),
            "num_bands": len(freqs),
            "freqs": [float(f) for f in freqs[:FX_MAX_BANDS]],
            "gains": [float(g) for g in gains[:FX_MAX_BANDS]],
        }
        self.settings["music_mode"] = p.music_mode
        self.settings["headphone"] = p.headphone
        self._changed(modified=False)
        return True

    def save_user_preset(self, name: str) -> Path:
        fx = self.settings["effects"]
        eq = self.settings["eq"]
        p = preset_from_state(name, fx, eq["freqs"], eq["gains"], eq.get("on", True))
        path = save_user_preset(p, self.config_dir / "presets" / (
            "".join(c if c.isalnum() or c in " -_()" else "_" for c in name).strip() + ".fac"))
        self.settings["preset"] = name
        self.settings["modified"] = False
        self._changed(modified=False)
        return path

    def delete_user_preset(self, name: str) -> bool:
        folder = self.config_dir / "presets"
        if not folder.is_dir():
            return False
        for f in folder.glob("*.fac"):
            try:
                from .presets import parse_fac_file
                p = parse_fac_file(f, source="user")
                if p and p.name == name:
                    f.unlink()
                    return True
            except OSError:
                continue
        return False

    # ---- power / effects / EQ ----
    def set_power(self, on: bool):
        self.settings["power"] = bool(on)
        self._changed(modified=False)

    def set_bypass(self, bypass: bool):
        self.set_power(not bypass)

    def set_effect(self, index: int, value01: float):
        if not (0 <= index < FX_NUM_EFFECTS):
            return
        self.settings["effects"][index] = max(0.0, min(1.0, float(value01)))
        self._changed()

    def set_eq_gain(self, band: int, gain_db: float):
        eq = self.settings["eq"]
        if 0 <= band < len(eq["gains"]):
            eq["gains"][band] = max(-12.0, min(12.0, float(gain_db)))
            self._changed()

    def set_eq_freq(self, band: int, freq_hz: float):
        eq = self.settings["eq"]
        if 0 <= band < len(eq["freqs"]):
            eq["freqs"][band] = max(20.0, min(20000.0, float(freq_hz)))
            self._changed()

    def set_eq_on(self, on: bool):
        self.settings["eq"]["on"] = bool(on)
        self._changed()

    def reset_eq(self):
        eq = self.settings["eq"]
        eq["gains"] = [0.0] * len(eq["gains"])
        self._changed()

    def set_extra(self, **kwargs):
        for k in ("master_gain", "balance", "filter_q", "volume_leveling",
                  "normalization", "music_mode", "headphone"):
            if k in kwargs and kwargs[k] is not None:
                self.settings[k] = kwargs[k]
        self.settings = normalize_state(self.settings)
        self._changed(modified=False)

    # ---- engine service ----
    def ensure_engine(self) -> bool:
        st = engine_status()
        if st["running"]:
            return True
        try:
            return start_engine()
        except Exception:
            return False

    def stop_engine(self) -> bool:
        return stop_engine()

    def restart_engine(self) -> bool:
        return restart_engine()

    def status(self) -> dict:
        return engine_status()

    def feedback(self) -> Optional[dict]:
        return self.reader.read_feedback()

    def close(self):
        self.writer.close()
        self.reader._mm = None
        if self.reader._file:
            try:
                self.reader._file.close()
            except OSError:
                pass
