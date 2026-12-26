#!/usr/bin/env python3
"""Backport the Ubuntu AppIndicator tray-menu busy-cursor fix (LP #2193723).

Ubuntu 26.04 ships gnome-shell-ubuntu-extensions 50.26.04.8ubuntu, whose
ubuntu-appindicators extension passes the tray app's desktop info when creating
an xdg-activation token on every menu click. Mutter then treats menu actions
that don't open a window (Quit, preset select, power toggle…) as a pending app
launch and shows the busy cursor for the full ~15 s timeout.

Upstream commit f16ab1d ("appIndicator: Don't pass app info for activation token
on GNOME 49+", released in extension v66 / Ubuntu 26.10+) fixes it by passing
null app info on GNOME 49+. This script backports that 4-line change to the
system extension and keeps a .bak copy for easy reverting.

Run with root, e.g.:
    sudo python3 scripts/fix-appindicator-busy-cursor.py
    sudo python3 scripts/fix-appindicator-busy-cursor.py --revert
then reload the extension (or log out/in):
    gnome-extensions disable ubuntu-appindicators@ubuntu.com
    gnome-extensions enable  ubuntu-appindicators@ubuntu.com
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

EXT_DIR = Path("/usr/share/gnome-shell/extensions/ubuntu-appindicators@ubuntu.com")
TARGET = EXT_DIR / "appIndicator.js"
UTIL = EXT_DIR / "util.js"

OLD = """    _getActivationToken(timestamp) {
        const launchContext = global.create_app_launch_context(timestamp, -1);
        return [launchContext, launchContext.get_startup_notify_id(
            this._appInfo ?? this._fakeAppInfo, [])];
    }"""

NEW = """    _getActivationToken(timestamp) {
        const launchContext = global.create_app_launch_context(timestamp, -1);
        // Prevent busy cursor, null appInfo is supported by mutter 49 and onwards
        // (Ubuntu 26.04 backport of gnome-shell-extension-appindicator f16ab1d, LP #2193723)
        const appInfo = Util.versionCheck(49)
            ? null : this._appInfo ?? this._fakeAppInfo;
        return [launchContext, launchContext.get_startup_notify_id(appInfo, [])];
    }"""


def revert() -> int:
    bak = TARGET.with_suffix(TARGET.suffix + ".bak")
    if not bak.exists():
        print(f"No backup found at {bak}; nothing to revert.", file=sys.stderr)
        return 1
    shutil.copy2(bak, TARGET)
    print(f"Restored {TARGET} from {bak}")
    return 0


def apply() -> int:
    if not TARGET.exists():
        print(f"Extension file not found: {TARGET}", file=sys.stderr)
        return 1
    if UTIL.exists() and "versionCheck" not in UTIL.read_text(encoding="utf-8", errors="ignore"):
        print("WARNING: util.js has no versionCheck(); extension version differs — check the patch.",
              file=sys.stderr)
    text = TARGET.read_text(encoding="utf-8")
    if "const appInfo = Util.versionCheck(49)" in text:
        print(f"Already patched: {TARGET}")
        return 0
    if OLD not in text:
        print("Patch pattern not found — the extension source changed; aborting (nothing modified).",
              file=sys.stderr)
        return 1
    bak = TARGET.with_suffix(TARGET.suffix + ".bak")
    if not bak.exists():
        shutil.copy2(TARGET, bak)
        print(f"Backup: {bak}")
    TARGET.write_text(text.replace(OLD, NEW, 1), encoding="utf-8")
    print(f"Patched: {TARGET}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--revert", action="store_true", help="restore appIndicator.js from the .bak copy")
    args = ap.parse_args()
    return revert() if args.revert else apply()


if __name__ == "__main__":
    sys.exit(main())
