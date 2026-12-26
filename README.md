# FxSound for Linux (`linux-fx`)

A Linux/Ubuntu port of [FxSound](https://www.fxsound.com/) — the free, open-source
volume/bass booster and audio enhancer — built on **FxSound's own open-source DSP
engine** (`fxsound2/fxsound-app`, AGPL-3.0), wired into **PipeWire** as a
system-wide audio enhancer, with a PySide6 desktop UI that follows the FxSound
layout (power switch, 5 effect sliders, 10-band graphic EQ, factory presets,
spectrum display).

Target: **Ubuntu 26.04 LTS** (PipeWire 1.6, WirePlumber 0.5, Python 3.14,
PySide6 6.10). Works on any modern PipeWire desktop (GNOME, KDE, etc.).

![FxSound for Linux screenshot](docs/screenshot.png)

## Features

* **5 FxSound effects** with FxSound semantics (0–10 sliders): Fidelity,
  Ambience, Surround, Dynamic Boost, Bass.
* **10-band graphic EQ** (‑12 … +12 dB, per-preset band frequencies, on/off,
  reset, double-click a slider to zero it).
* **All 12 factory presets** (General, Music, Voice, Volume Boost, Gaming,
  Classic Processing, Light Processing, Bass Boost, Streaming Video, Movies,
  TV, Transcription) + **19 bonus presets**, parsed from the original `.fac`
  files. Save/import/export user presets (`.fac`), delete user presets.
* **Power button** = processing on / bit-exact bypass.
* **System tray icon** — closing the window hides to the tray and keeps the
  engine running; the panel icon carries a status dot (green enhanced, amber
  bypassed, red engine stopped) and its menu gives quick access: **Open
  FxSound**, power toggle, all presets, **Reset EQ**, engine start/restart/stop,
  a "Close button hides to tray" toggle, **Start automatically at login** and
  quit options. Launching the app again while hidden raises the existing window
  (single instance).
* **Live spectrum + L/R peak meter** fed back from the engine (~25 Hz).
* **System-wide**: every app (browser, VLC, games, …) is routed through the
  filter automatically by WirePlumber while the engine is running. No audio
  server restart, no default-sink fiddling, no per-app config.
* **CLI** (`fxsound-linux-ctl`) for scripting/power/preset/effect/EQ/engine.
* Runs as a normal per-user install (`~/.local`) with a systemd **user**
  service; engine starts on demand when the GUI/CLI needs it.

## How it works

```
Apps ──► default output (hardware sink)
   │        ▲
   │        │  WirePlumber smart-filter linking
   ▼        │
[ fxsound_capture ]  Audio/Sink node, filter.smart = true
   │
   ▼
libfxsound_ladspa.so   LADSPA plugin in libpipewire-module-filter-chain
   │  reads live parameters from shared memory (state.shm)
   ▼
FxSound DSP engine     (real DfxDsp / ptechDsp code from fxsound-app)
   │
   ▼
[ fxsound_capture_out ] passive output stream ──► hardware sink
```

* **DSP engine** — `vendor/fxsound-dsp/` is the DSP portion of FxSound
  (`dsp/` from `fxsound-app`, AGPL-3.0), compiled natively on Linux with a small
  compatibility layer in `compat/` (Windows header shims, MSVC `swprintf/scanf`
  semantics, in-memory registry, file helpers) and a 32-bit-`long` shim for the
  legacy Power Technology DSP code (`compat/preinclude_*.h`).
* **Engine wrapper** — `engine/fx_dsp.{h,cpp}` exposes a small C API
  (`fxdsp_create`, `fxdsp_process`, `fxdsp_set_effect`, `fxdsp_set_eq_band`, …)
  mirroring what FxSound's `DfxDspPrivate` + `FxController` do on Windows.
  Without any shared-memory state (e.g. after reboot, engine started by
  systemd before the GUI) the plugin is a bit-exact passthrough.
* **LADSPA plugin** — `engine/fx_ladspa.cpp` → `libfxsound_ladspa.so`, loaded by
  PipeWire's filter-chain module. Live parameters come from a 416-byte
  seqlock-protected shared-memory block (`engine/fx_shm.h` ↔
  `gui/fxsound_linux/shm.py`), so slider moves apply on the next audio block;
  the plugin publishes the 10-band spectrum, L/R peaks and processed-frame
  counter back through the same block.
* **Smart filter routing** — the engine is `pipewire -c
  ~/.config/fxsound-linux/filter-chain.conf` launched as the systemd user
  service `fxsound-engine.service` (or a detached process fallback). The
  filter-chain capture node carries `filter.smart = true`, so WirePlumber
  inserts it between every app stream and its chosen output device
  automatically (and relinks when the output device changes). Stopping the
  engine removes the filter and audio goes straight to hardware again.
* **GUI / CLI** — `gui/fxsound_linux/`: PySide6 window (`app.py`), controller
  (`engine_ctl.py`), settings (`config.py`), `.fac` presets (`presets.py`),
  shared-memory mirror (`shm.py`), CLI (`cli.py`).

## Requirements

* Ubuntu 26.04 (PipeWire + WirePlumber, GNOME or any DE)
* `python3` with **PySide6** (`sudo apt install python3-pyside6.qtwidgets`)
* build tools only if compiling the plugin yourself: `g++`, `make`

## Install (per-user)

```bash
./install.sh              # builds plugin, installs to ~/.local, writes config + systemd user unit
fxsound-linux             # launch the GUI (auto-starts the engine)
```

Installed files:

| Path | What |
| --- | --- |
| `~/.local/bin/fxsound-linux` | GUI launcher |
| `~/.local/bin/fxsound-linux-ctl` | CLI |
| `~/.local/lib/fxsound-linux/` | package + `libfxsound_ladspa.so` |
| `~/.local/share/applications/fxsound-linux.desktop` | desktop entry (appears in your app grid) |
| `~/.local/share/icons/hicolor/*/apps/fxsound-linux.png` | icon |
| `~/.local/share/metainfo/io.github.punkmaxxx.linuxfx.metainfo.xml` | AppStream metadata |
| `~/.config/fxsound-linux/settings.json` | settings (preset, effects, EQ, power) |
| `~/.config/fxsound-linux/filter-chain.conf` | generated PipeWire filter-chain config |
| `~/.config/fxsound-linux/presets/` | user `.fac` presets |
| `~/.config/systemd/user/fxsound-engine.service` | engine unit (started on demand) |

Uninstall: `./install.sh --uninstall` (keeps `settings.json` and user presets).
Options: `./install.sh --no-build`, `PREFIX=/some/prefix ./install.sh`.

The GUI closing leaves the engine running (like FxSound); use **File → Disable
FxSound & Quit** or **Engine → Stop engine** to disable system-wide processing.

### System-wide `.deb` package

```bash
./packaging/build_deb.sh              # -> dist/linux-fx_0.3.0_all.deb (also: make deb)
sudo apt install ./dist/linux-fx_0.3.0_all.deb   # or: ./packaging/build_deb.sh --install
```

The `.deb` installs the app read-only under `/opt/linux-fx`, wrappers
`/usr/bin/fxsound-linux` and `/usr/bin/fxsound-linux-ctl`, icons, desktop entry,
AppStream metadata (`/usr/share/metainfo/io.github.punkmaxxx.linuxfx.metainfo.xml`)
and docs; per-user settings still live in `~/.config/fxsound-linux`. Depends on
`python3`, `python3-pyside6.qtwidgets`, `pipewire-bin`, `wireplumber`.

### Ubuntu App Store kit

`packaging/store/` contains the prepared store listing assets: 512 px icon,
three 1920×1080 screenshots, short/full descriptions, listing fields
(`listing.yaml`), Snap recipe (`snapcraft.yaml` at the repo root) and submission
notes (`packaging/store/README.md`). The `.deb` also embeds the AppStream
metadata (validated with `appstreamcli validate`). The snap recipe was built
locally (`snapcraft pack --destructive-mode`, ~208 MB, classic confinement) and
smoke-tested — install, `--version`, CLI status, and offscreen/xvfb GUI launch —
but uploading to the Snap Store needs your Snapcraft/Ubuntu One login
(`snapcraft login`, `snapcraft register linux-fx`, upload/release) plus manual
review for classic confinement; see `packaging/store/README.md` for the exact
steps.

## GUI

Compact dark UI (Ubuntu Sans typography, ~1040×520 default): header bar with the
power toggle and status pill, effects and EQ+spectrum cards on the left, a
preset sidebar with a live filter box on the right.

* Power button (header, top left) — on: processing; off: bypass (audio still
  flows through bit-exact, negligible latency).
* FxSound-style sliders for Fidelity, Ambience, Surround, Dynamic Boost, Bass
  (0–10). Moving any slider marks the current preset with `*`.
* Graphic EQ: 10 vertical sliders with 0 dB centre ticks, `EQ on` toggle,
  `Reset`, double-click a slider to set it to 0 dB. The live spectrum strip
  (10 bars + L/R peak meters) is integrated at the top of the EQ card.
* Presets list on the right with a **Filter presets…** search box, groups
  BUILT-IN / BONUS PRESETS / USER PRESETS (click to apply), and a compact
  `Save…` / `Import…` / `Delete` button row (`Delete` is muted red). `File →
  Export current as .fac…` for exporting.
* Menu **Engine**: start/restart/stop engine, open config folder. **Help →
  About / Credits**.
* Shortcuts: `Ctrl+S` save preset, `Ctrl+W` hide to tray, `Ctrl+Q` quit.

### System tray

Closing the window (X) hides FxSound to the system tray instead of quitting, so
the tray icon stays visible as a reminder that the engine is still active, and
the tray menu is the quick way back into the app:

```
FxSound: Enhanced · system-wide
────────────────────────────────
Open FxSound
✓ Enhancement on (power)
Presets ▸            (Built-in / Bonus / User, current preset checked)
Reset EQ
────────────────────────────────
Start engine / Restart engine / Stop engine (disable system-wide)
────────────────────────────────
✓ Close button hides to tray
  Start automatically at login
────────────────────────────────
Quit (keep engine running)
Disable FxSound && Quit
```

![Tray icon states](docs/tray-icons.png)

Status dot: **green** = enhanced system-wide, **amber** = bypassed (engine still
running), **red** = engine stopped. The icon is drawn crisply at panel sizes
(22 px simplified three-bar glyph) and in full detail for larger trays; the
tooltip repeats the state. Closing to tray shows a one-time notification.
Double-click / trigger activation opens the window where the desktop supports
it; on GNOME the tray menu is the primary interaction (Ubuntu's
`ubuntu-appindicators` extension is enabled by default — on other GNOME installs
enable an AppIndicator/StatusNotifier extension; KDE, XFCE and Cinnamon support
StatusNotifierItem natively).

**Start automatically at login:** the tray menu's *Start automatically at
login* checkable item installs/removes a standard XDG autostart entry at
`~/.config/autostart/fxsound-linux.desktop` (overridable with
`FXSOUND_AUTOSTART_DIR`). The entry runs `fxsound-linux --minimized`, which
starts the engine and shows only the tray icon; open the window from the tray
or by launching FxSound again. Toggling it off deletes the autostart file. The
`.desktop` entry uses `StartupNotify=false` to avoid extra launch-feedback
spinners.

Display backend: on GNOME/Wayland sessions FxSound defaults to Qt's X11/XWayland
backend (`xcb`) to avoid the known Ubuntu 26.04 GNOME Shell 50 + Qt 6 Wayland
busy-cursor bug (see Troubleshooting below). Use `fxsound-linux --wayland` or
`FXSOUND_QPA_PLATFORM=wayland fxsound-linux` to opt into native Wayland, and
`--x11` to force XWayland. The launcher also forwards `XDG_ACTIVATION_TOKEN` to
the running instance when you re-launch from the app grid/dock, so GNOME ends
its launch spinner immediately.

Explicit quit paths: **File → Quit** or tray **Quit (keep engine running)**
close the GUI but leave the engine service running; **Disable FxSound && Quit**
stops the engine first. `fxsound-linux --no-tray` disables the tray for one run
(closing then quits, leaving the engine running); `--no-engine` skips
auto-starting the engine; `--minimized` starts hidden in the tray (used by the
login autostart entry). Launching `fxsound-linux` while the window is hidden
in the tray raises the existing window instead of starting a second copy.

## CLI

```bash
fxsound-linux-ctl status [--json]
fxsound-linux-ctl power on|off|toggle
fxsound-linux-ctl preset list
fxsound-linux-ctl preset set NAME
fxsound-linux-ctl preset save NAME
fxsound-linux-ctl preset delete NAME
fxsound-linux-ctl effect {fidelity|ambience|surround|dynamic-boost|bass} 0..10
fxsound-linux-ctl eq [BAND] --gain DB | --freq HZ      # BAND is 1..10
fxsound-linux-ctl eq-on | eq-off | eq-reset
fxsound-linux-ctl engine start|stop|restart|status
```

Reserved engine environment overrides (also used by tests): `FXSOUND_CONFIG_DIR`,
`FXSOUND_SHM`, `FXSOUND_PLUGIN`, `FXSOUND_FILTER_CONFIG`,
`FXSOUND_ENGINE_MODE=systemd|direct|auto`.

## Build & test from source

```bash
make -j$(nproc) all       # build/libfxsound_ladspa.so
make tests                # + build/engine_test, build/ladspa_probe
./build/engine_test       # synthetic-tone verification of the DSP engine
python3 tests/test_pipeline.py   # 7 tests: shm, presets, LADSPA probe metrics, controller, live PipeWire routing
QT_QPA_PLATFORM=offscreen python3 tests/test_gui.py   # 29 tests: GUI widget/state/shm, preset filter, tray menu, close-to-tray, autostart toggle, socket, platform choice, async engine ops
make deb                  # packaging/build_deb.sh -> dist/linux-fx_0.3.0_all.deb
```

`engine_test` checks: bypass bit-exact, neutral ≈ −0.3 dB, THD, EQ +6 dB → +5.7 dB,
Bass/Fidelity frequency response, Dynamic Boost lift/limit, master gain,
44.1 kHz switch. The pipeline test suite runs 7 tests including a live
`pw-play → plugin → feedback` routing check when PipeWire is running.

## Notes & limitations

* Dynamic Boost / volume leveling are adaptive by nature; the engine needs a
  few seconds of audio before its boost settles.
* Preset `.fac` files are FxSound's format; factory/bonus presets are copied
  from the upstream repo (AGPL-3.0).
* The engine is a private PipeWire daemon instance (`pipewire -c`), not a
  system service; it lives only while the user service/process runs.
* Mirrors/latency are PipeWire's filter-chain defaults.
* No Windows/macOS support (Windows already has FxSound).

## Troubleshooting: spinning / busy cursor on Ubuntu 26.04 (Wayland)

If a spinner/wait cursor lingers for ~15-30 seconds after opening, restoring
from the tray, or clicking around a Qt app on Ubuntu 26.04 / 26.04.1 (GNOME
Shell 50, Wayland), that is a **known Ubuntu/GNOME + Qt 6 integration bug**, not
slow audio processing:

* **Ubuntu LP #2171391** — "Qt6 apps show busy cursor for ~20-30 s when opening a
  window on GNOME 50 Wayland" (`qt6-wayland` 6.10.2-4; confirmed on 26.04 and
  reproduced on 26.04.1 with GNOME Shell 50.1 + a PySide6 app). Cause: the
  xdg-activation token request/startup-feedback handshake never completes, so
  GNOME keeps the busy cursor until its timeout. Reported workarounds in the
  bug: use X11/XWayland (`xcb`) backend, or make an existing
  `XDG_ACTIVATION_TOKEN` available when activating the window.
* **Ubuntu LP #2148049 / mutter #4726** — generic launch busy-cursor defect;
  fixed in mutter `50.1-0ubuntu2.1` (already included in the installed
  `50.1-0ubuntu2.5` / Ubuntu 26.04.1 image; `50.1-0ubuntu2.6` is an optional
  update).
* **Fedora BZ #2458185**, **Ubuntu bug #2146345**, **FlClash #3215** ("busy
  cursor keeps spinning after restoring the window from the tray or the dock" on
  26.04.1 GNOME 50.1), and **Rusty Teams PR #789** (forward
  `XDG_ACTIVATION_TOKEN` from the second launch to the running instance) are
  the same GNOME 50 launch-feedback/token family of issues.

What FxSound for Linux does about it (v0.2.1+):

1. **XWayland by default on Wayland sessions** — `choose_qpa_platform()` picks
   `QT_QPA_PLATFORM=xcb` when `XDG_SESSION_TYPE=wayland`, `WAYLAND_DISPLAY` and
   `DISPLAY` (XWayland) are present. Opt out with `--wayland` or
   `FXSOUND_QPA_PLATFORM=wayland`.
2. **Activation-token forwarding** — a second launch from the app grid/dock
   sends its `XDG_ACTIVATION_TOKEN` over the single-instance socket and the
   running instance uses it before `showNormal()/activateWindow()`.
3. **No UI-thread blocking** — engine status polling, start, stop and restart
   run in a background worker; preset/HUD updates stay in the ~1-10 ms range
   (measured), so buttons never freeze the window (which can also stall the
   compositor's cursor handshake).

If you still see the spinner on native Wayland, it is the upstream
`qt6-wayland` bug: watch LP #2171391 for the fixed package, keep
gnome-shell/mutter updated, or run with XWayland (`--x11`, the default).

### Fixing the spinner for other apps / system-wide (status on Ubuntu 26.04.1)

On this machine's Ubuntu 26.04.1 (GNOME Shell 50.1, mutter `50.1-0ubuntu2.6`,
`qt6-wayland` `6.10.2-4`, `gnome-shell-ubuntu-extensions` `50.26.04.8ubuntu`):

| Issue | Tracker | Status | Fix / workaround |
| --- | --- | --- | --- |
| Qt 6 native-Wayland window activation keeps cursor busy ~20–30 s | LP **#2171391** (`qt6-wayland`) | Confirmed, unassigned, no fixed package | Use X11/XWayland (`QT_QPA_PLATFORM=xcb`) or an existing `XDG_ACTIVATION_TOKEN` |
| Tray-menu click keeps busy cursor ~15 s (any AppIndicator tray app) | LP **#2193723** (`gnome-shell-ubuntu-extensions`, reported 2026-12-22) | New, fixed upstream in extension v66 / commit `f16ab1d` (included in 26.10+), **not in 26.04 yet** | Per-app `StartupNotify=false`; or backport the 4-line `appIndicator.js` patch (below) |
| Generic launch busy cursor | LP **#2148049** / mutter **#4726** | Fixed in mutter `50.1-0ubuntu2.1`+ | `sudo apt update && sudo apt upgrade` (you have 2.6) |
| GNOME Shell slows down over uptime (leaked cursor surfaces, LP #2171024) | mutter cursor-surface leak | Fixed upstream; SRU pending at time of writing | Re-login clears it; watch LP #2171024 |

**1. Per-app launch flag (safe, reversible):** copy the offending app's
`.desktop` file to `~/.local/share/applications/`, set `StartupNotify=false`,
then `update-desktop-database ~/.local/share/applications` and log out/in. This
is the accepted Ask Ubuntu 1569179 workaround — it disables GNOME Shell's
launch-feedback spinner for that app. FxSound's own desktop entry now ships
`StartupNotify=false`. (The cursor theme hack below covers the visual spinner
even for apps whose `.desktop` you cannot edit.)

**2. Tray-menu AppIndicator fix (needs sudo once, ~2 min):** the installed
Ubuntu AppIndicators extension (`/usr/share/gnome-shell/extensions/ubuntu-appindicators@ubuntu.com/appIndicator.js`)
creates a startup notification tied to the app's desktop entry on every tray
menu click; if the action doesn't open a window (e.g. Quit, preset select,
power toggle), GNOME keeps the busy cursor until timeout. Upstream commit
`f16ab1d` passes a `null` appInfo on GNOME 49+ (anonymous startup sequence, no
busy cursor). This repo also ships the backport as
`scripts/fix-appindicator-busy-cursor.py` (makes a `.bak` backup; `--revert` to
restore): `pkexec /usr/bin/python3 scripts/fix-appindicator-busy-cursor.py`.
Or apply it manually:

```bash
sudo cp /usr/share/gnome-shell/extensions/ubuntu-appindicators@ubuntu.com/appIndicator.js \
        /usr/share/gnome-shell/extensions/ubuntu-appindicators@ubuntu.com/appIndicator.js.bak
sudo python3 - <<'PY'
p = "/usr/share/gnome-shell/extensions/ubuntu-appindicators@ubuntu.com/appIndicator.js"
s = open(p).read()
old = """    _getActivationToken(timestamp) {
        const launchContext = global.create_app_launch_context(timestamp, -1);
        return [launchContext, launchContext.get_startup_notify_id(
            this._appInfo ?? this._fakeAppInfo, [])];
    }"""
new = """    _getActivationToken(timestamp) {
        const launchContext = global.create_app_launch_context(timestamp, -1);
        // Ubuntu 26.04 backport of ubuntu/gnome-shell-extension-appindicator f16ab1d (LP #2193723)
        const appInfo = Util.versionCheck(49)
            ? null : this._appInfo ?? this._fakeAppInfo;
        return [launchContext, launchContext.get_startup_notify_id(appInfo, [])];
    }"""
assert old in s, "pattern not found (extension changed?)"
open(p, "w").write(s.replace(old, new))
print("patched appIndicator.js")
PY
gnome-extensions disable ubuntu-appindicators@ubuntu.com
gnome-extensions enable ubuntu-appindicators@ubuntu.com
```

(Check `grep -n versionCheck /usr/share/gnome-shell/extensions/ubuntu-appindicators@ubuntu.com/util.js`
first; if it is missing the extension version differs. Log out/in if the
extension does not reload cleanly. Revert by restoring the `.bak` file.)

**3. Cursor-theme "no-spinner" cosmetic fix (no root, covers everything):**
make the system busy cursor look like the normal arrow by copying the Adwaita
cursor theme to a user theme and replacing `wait`, `watch`, `progress`,
`left_ptr_watch`, `half-busy` with the `left_ptr` cursor:

```bash
THEME="$HOME/.local/share/icons/Adwaita-NoSpin"
mkdir -p "$THEME" && cp -a /usr/share/icons/Adwaita/cursors "$THEME/cursors"
cp -a /usr/share/icons/Adwaita/index.theme /usr/share/icons/Adwaita/cursor.theme "$THEME/"
sed -i 's/^Name=Adwaita/Name=Adwaita NoSpin/' "$THEME/index.theme"
for n in wait watch progress left_ptr_watch half-busy; do
  cp --remove-destination /usr/share/icons/Adwaita/cursors/left_ptr "$THEME/cursors/$n"
done
gsettings set org.gnome.desktop.interface cursor-theme Adwaita-NoSpin
# revert:
# gsettings set org.gnome.desktop.interface cursor-theme Adwaita
```

This doesn't stop apps from *being* busy, it just draws the busy state as a
normal arrow instead of a spinner — text selection and normal cursors behave
normally. The text I-beam (`text`/`xterm`) cursors are untouched.

**4. All Qt apps via XWayland (optional, session-wide):** write
`~/.config/environment.d/90-qt-xwayland.conf` with
`QT_QPA_PLATFORM=xcb` and log out/in. FxSound already does this automatically
on GNOME/Wayland; other Qt6 apps (Flameshot, CopyQ, …) then dodge LP #2171391
too. Downside: all Qt apps use XWayland (fine at 100 % scaling).

## Credits & license

* **FxSound** application and DSP source: <https://github.com/fxsound2/fxsound-app>
  Copyright (C) 2025 FxSound LLC, AGPL-3.0-or-later. The `vendor/fxsound-dsp/`
  tree and factory `.fac` presets come from that repository.
* The DSP contains code by Power Technology (DFX/DfxDsp engine).
* This port: AGPL-3.0-or-later, see `LICENSE`.

This project is not affiliated with or endorsed by FxSound LLC.
