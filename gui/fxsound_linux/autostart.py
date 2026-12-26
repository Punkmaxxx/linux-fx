"""XDG autostart integration: launch FxSound hidden in the tray at login."""
from __future__ import annotations

import os
import shlex
import shutil
import sys
from pathlib import Path

AUTOSTART_FILE = "fxsound-linux.desktop"


def autostart_dir() -> Path:
    """Directory for user autostart entries (override with FXSOUND_AUTOSTART_DIR)."""
    env = os.environ.get("FXSOUND_AUTOSTART_DIR")
    if env:
        return Path(env)
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "autostart"


def autostart_path() -> Path:
    return autostart_dir() / AUTOSTART_FILE


def _launcher_command() -> str:
    """Command written to Exec= (absolute launcher when installed)."""
    override = os.environ.get("FXSOUND_AUTOSTART_EXEC")
    exe = None
    if override:
        exe = override
    else:
        for cand in (Path.home() / ".local/bin/fxsound-linux", Path("/usr/bin/fxsound-linux")):
            if cand.exists():
                exe = str(cand)
                break
        if exe is None:
            exe = shutil.which("fxsound-linux")
    if exe:
        if any(c in exe for c in ' \t"\'\\'):
            return f'"{exe.replace(chr(92), chr(92) * 2).replace(chr(34), chr(92) + chr(34))}" --minimized'
        return f"{exe} --minimized"
    # Development fallback (module invoked via PYTHONPATH/gui).
    return f"{shlex.quote(sys.executable)} -m fxsound_linux --minimized"


def desktop_contents() -> str:
    return f"""[Desktop Entry]
Type=Application
Name=FxSound for Linux
Comment=Start FxSound for Linux hidden in the system tray
Exec={_launcher_command()}
Icon=fxsound-linux
Terminal=false
StartupNotify=false
Categories=AudioVideo;Audio;
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=2
"""


def autostart_enabled() -> bool:
    p = autostart_path()
    if not p.exists():
        return False
    try:
        text = p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False
    if "Hidden=true" in text or "X-GNOME-Autostart-enabled=false" in text:
        return False
    return True


def enable_autostart() -> Path:
    p = autostart_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(desktop_contents(), encoding="utf-8")
    tmp.replace(p)
    return p


def disable_autostart() -> None:
    try:
        autostart_path().unlink()
    except FileNotFoundError:
        pass
