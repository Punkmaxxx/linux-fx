# HANDOFF — linux-fx (FxSound for Linux)

## Current state (2026-12-24)

Finished and verified end-to-end on this machine (Ubuntu 26.04, PipeWire 1.6.2,
WirePlumber 0.5, Python 3.14, PySide6 6.10.2):

* **DSP engine** (`vendor/fxsound-dsp/` + `compat/` + `engine/fx_dsp.cpp`):
  FxSound DSP compiled natively; `build/engine_test` all checks pass (bypass
  bit-exact, neutral ≈ −0.3 dB, THD, EQ +6 dB → +5.7 dB, Bass +12 dB @ 80 Hz,
  Fidelity +7.7 dB @ 6 kHz, Dynamic Boost lift/limit with adaptive warm-up,
  master gain, 44.1 kHz switch).
* **LADSPA plugin** (`build/libfxsound_ladspa.so`): loaded by
  `libpipewire-module-filter-chain`; reads live state from shared memory,
  publishes 10-band spectrum/peaks/frames back; passthrough when no state.
* **Smart-filter routing**: filter-chain capture node has `filter.smart = true`
  + `media.class = Audio/Sink` (node `fxsound_capture`); playback stream node
  `fxsound_capture_out` (`node.passive = true`). WirePlumber then inserts the
  filter automatically between app streams and the default output and relinks
  when the output device changes; verified live with `pw-play` (frames count
  increases, peaks present) and after stopping the engine audio goes straight
  to hardware. **No default-sink switching is needed** (the earlier plan to
  `wpctl set-default fxsound_capture` is obsolete — filter-chain nodes have
  `object.register=false` / `node.link-group`, WirePlumber ignores them as
  default targets, and setting the default to it crashed before the smart
  filter mechanism was found).
* **Shared memory**: `engine/fx_shm.h` ↔ `gui/fxsound_linux/shm.py` (416 B,
  seqlock; magic/version now written by Python `write()`).
* **Presets**: `.fac` parse/serialize; 12 builtin + 19 bonus presets; user
  presets in `~/.config/fxsound-linux/presets/`; import/export via GUI.
* **GUI** (`gui/fxsound_linux/app.py`, PySide6): FxSound-style window; power
  button, 5 effect sliders, spectrum widget, 10-band EQ (double-click zero,
  Reset, EQ on/off), preset list with groups + save/import/delete, menus
  (Export .fac, engine start/stop/restart, config folder, About), status pill
  ("Enhanced · system-wide" / "Bypassed" / "Engine stopped"), auto-starts the
  engine 60 ms after showing. Verified offscreen with real systemd service:
  status pill correct, live pw-play frames/peaks updated, engine stopped clean.
* **CLI** (`gui/fxsound_linux/cli.py`): `status [--json]`, `power`, `preset
  list|set|save|delete`, `effect`, `eq`, `eq-on/off/reset`, `engine
  start|stop|restart|status`; tested against installed package.
* **Service control** (`gui/fxsound_linux/engine_ctl.py`): generates
  `~/.config/fxsound-linux/filter-chain.conf` and
  `~/.config/systemd/user/fxsound-engine.service` (ExecStart `/usr/bin/pipewire
  -c <conf>`), `systemctl --user` start/stop/status; direct detached-process
  fallback when systemd unavailable or when test env overrides are set
  (`FXSOUND_SHM`, `FXSOUND_FILTER_CONFIG`, `FXSOUND_ENGINE_MODE=direct`).
* **Packaging**: `packaging/build_deb.sh` (VERSION 0.3.0; `gui/fxsound_linux/__init__.py`
  carries the matching `__version__` used by `--version`) builds
  `dist/linux-fx_0.3.0_all.deb` (~237 KB): payload under `/opt/linux-fx`
  (package + plugin), wrappers `/usr/bin/fxsound-linux` /
  `/usr/bin/fxsound-linux-ctl` (`PYTHONPATH=/opt/linux-fx/app`,
  `FXSOUND_PLUGIN=/opt/linux-fx/libfxsound_ladspa.so`), icons, desktop entry
  (`desktop-file-validate` OK), docs/copyright; `Depends: python3,
  python3-pyside6.qtwidgets, pipewire-bin, wireplumber`; built + extracted +
  ran CLI/engine/plugin-probe from the extracted tree OK. `make deb` wrapper;
  `docs/screenshot.png` is the README screenshot (offscreen capture with live
  engine). `packaging/.build/` and `dist/` git-ignored.
  - **v0.2.0 release** (tray icon + close-to-tray + modern compact UI): version
    0.2.0 in packaging/VERSION + `__version__`; `dist/linux-fx_0.2.0_all.deb`.
  - **v0.2.1** (Ubuntu 26.04 busy-cursor mitigation + async engine control):
    `packaging/VERSION` = 0.2.1, `gui/fxsound_linux/__init__.py`
    `__version__ = "0.2.1"` (used by `--version` and
    `QApplication.applicationVersion()`), rebuilt `dist/linux-fx_0.2.1_all.deb`
    rebuilt with sha256
    `40cdafc0e9f6386f3115dce8110eec4b6f8ffca392960325a5d60463d585d4be`
    (control `Version: 0.2.1`, Installed-Size 828, ~196 KB); local `~/.local`
    install refreshed; old 0.2.0 outputs removed. Extracted-tree re-check:
    `--version` → `fxsound-linux 0.2.1`, app.py contains choose_qpa_platform /
    ThreadPoolExecutor / xdg_activation_token (6 matches), desktop file
    validates; engine_test ALL PASSED, GUI 27/27, pipeline OK (live case skipped
    because the user's engine service was already active; left running).
  - **v0.2.2** (busy-cursor follow-up): `packaging/VERSION` = 0.2.2,
    `__version__ = "0.2.2"`, `StartupNotify=false` in both desktop templates
    (`install.sh` + `packaging/build_deb.sh`) and the installed user desktop
    file; rebuilt `dist/linux-fx_0.2.2_all.deb` sha256
    `6594effa7448ffa37797f89164a6f42e8f5e69f11ff274f3adc6a4f2a33fd439`
    (control Version 0.2.2; extracted desktop validates with StartupNotify=false;
    `--version` → 0.2.2); local `~/.local` refreshed; old 0.2.1 outputs removed.
    Tests: GUI 27/27, engine_test ALL PASSED, pipeline OK (live skipped: user
    engine active, left untouched).
  - **v0.3.0** (start at login + Ubuntu App Store kit):
    `packaging/VERSION` = 0.3.0; rebuilt `dist/linux-fx_0.3.0_all.deb` sha256
    `ed8ffb3fe3a9125747ace5f53cc0d846353b33b658807ae7c4af84f02f554ae6`
    (control Version 0.3.0; extracted appstreamcli/desktop validation OK;
    `--version` → 0.3.0); local `~/.local` refreshed; old 0.2.2 outputs removed.
    `gui/fxsound_linux/autostart.py`
    (XDG autostart entry at `~/.config/autostart/fxsound-linux.desktop`,
    `FXSOUND_AUTOSTART_DIR` override, `Exec=... --minimized`, `StartupNotify=false`,
    `X-GNOME-Autostart-enabled=true`, `X-GNOME-Autostart-Delay=2`, respects
    `Hidden=true`/`X-GNOME-Autostart-enabled=false`, toggle deletes file) and
    checkable tray item **Start automatically at login** synced in
    `_refresh_tray_menu`; new `--minimized` flag starts hidden in the tray
    (falls back to visible window when no tray). Live xvfb+real DBus smoke:
    `--minimized` registers a new StatusNotifierItem and creates no mapped
    window; a second launch raises the existing window (`IsViewable`);
    autostart toggle tests cover file contents, refresh sync, and toggle-off.
    GUI tests now **29/29** (added `test_tray_autostart_setting`,
    `test_autostart_enabled_respects_hidden_flags`). Version 0.3.0.
  - **Store kit / AppStream** (v0.3.0): `scripts/gen_icon.py` now also emits
    `fxsound-linux-512.png`; `install.sh` + `packaging/build_deb.sh` install the
    512 px icon and `packaging/io.github.punkmaxxx.linuxfx.metainfo.xml` to
    `/usr/share/metainfo` (`appstreamcli validate` OK; deb extracted validated).
    `packaging/store/`: `icon-512.png`, `screenshots/01-main.png`, `02-presets.png`,
    `03-tray.png` (all 1920×1080 via `scripts/gen_store_screenshots.py`, vision
    reviewed; spectrum/meters populated, search-filter shot, captured tray menu
    incl. new autostart item), `description.md`, `listing.yaml`, `README.md`
    (listing fields, upload steps, classic-confinement rationale, status).
    Root `snapcraft.yaml` + `packaging/snap/` wrappers/desktop/icon/metainfo:
    snapcraft 9.3.0 installed via pkexec; built classic snap with
    `snapcraft pack --destructive-mode` using clean standard-archive APT_CONFIG
    + local pro-check shim because Ubuntu Pro attached made it pull ESM packages
    (401); output `dist/linux-fx_0.3.0_amd64.snap` (208,056,320 B, sha256
    `65b211c5f965f38aafea5533bd120ddfbf0f90ee92a700b55ca40560543ee917`, git-ignored).
    Local smoke test via `pkexec snap install --classic --dangerous`: `--version`
    → 0.3.0, `fxsound-linux-ctl status` worked (host engine visible), offscreen
    `--version` and xvfb GUI run (4 s, no tracebacks); then `pkexec snap remove
    linux-fx` (clean). **Snap Store upload NOT done**: `snapcraft whoami` → no
    credentials; name `linux-fx` not registered; classic needs manual review.
    AppStream metadata built into `.deb`; store publication was blocked on user
    Snapcraft login at that point. `packaging/store/README.md` documents commands.
  - **Snap Store upload (2026-12-26 after user logged in)**: `snapcraft whoami`
    → email punkmaxx@gmail.com / user punkmaxx, permissions include
    package_register/push/release; `snapcraft names` shows `linux-fx`
    registered 2026-12-26T03:41:19Z (public); `snapcraft upload
    dist/linux-fx_0.3.0_amd64.snap` uploaded **rev 1** (amd64 0.3.0,
    03:44:51Z) but status is **will need manual review**:
    `(NEEDS REVIEW) confinement 'classic' not allowed` (forum request in
    `store-requests/classic-confinement` required). `snapcraft release linux-fx
    1 stable` fails `resource-not-ready`; snapcraft.io/linux-fx currently 404.
    Listing metadata uploaded/populated via store API using snapcraft's Python
    client: PUT `/dev/api/snaps/<id>/metadata` (full description 2,197 chars from
    `description.md`, title, summary, AGPL-3.0-or-later, contact, website,
    keywords equalizer/eq/bass/audio/pipewire/volume/fxsound);
    `snapcraft upload-metadata --force` OK; binary metadata PUT with icon
    (hash 657fda8f... 512px) + 3 screenshots (01-main/02-presets/03-tray,
    hashes a9f82a38…/93a9f20b…/fb057662…); verified GET shows all 4 items (note:
    a POST of screenshots dropped the icon, so re-PUT with icon + all screenshots
    fixed it). `packaging/store/classic-confinement-request.md` contains the
    ready-to-post forum request (technical rationale: host PipeWire
    filter-chain LADSPA plugin, WirePlumber smart filter, host systemd --user
    service running host pipewire, session DBus/tray/autostart). Remaining:
    user posts forum request (login required); after approval run `snapcraft
    release linux-fx 1 stable`.
* **Busy-cursor research round 2 (2026-12-25 evening, v0.2.2)**: checked
  updated Ubuntu package state on this machine: `libmutter-18-0`/`mutter-common`
  now `50.1-0ubuntu2.6` (generic launch busy-cursor fix LP #2148049 was already
  in `50.1-0ubuntu2.1`; 2.6's own change is multi-GPU scanout, LP #2169221);
  `gnome-shell` 50.1-0ubuntu1.5; `qt6-wayland` 6.10.2-4 (still no fixed
  package); `gnome-shell-ubuntu-extensions` 50.26.04.8ubuntu. New finding:
  **LP #2193723** (reported 2026-12-22): selecting any item in any tray menu
  (AppIndicator extension) makes GNOME show the busy cursor for the full ~15 s
  startup-notification timeout, because `appIndicator.js _getActivationToken`
  passes `this._appInfo ?? this._fakeAppInfo` to `get_startup_notify_id`;
  upstream fix commit `f16ab1d` passes `null` on GNOME 49+ (anonymous startup
  sequence, no busy cursor; included in extension v66 / Ubuntu 26.10+, but not
  in 26.04's build). Tried a user-dir override copy in
  `~/.local/share/gnome-shell/extensions/ubuntu-appindicators@ubuntu.com`
  (patched with `Util.versionCheck(49)`); `gnome-extensions info` kept
  reporting the system `/usr/share/...` path after disable/enable, so the
  override was removed; the system file needs sudo (password required) —
  backport commands are in README Troubleshooting. Ask Ubuntu 1569179
  workaround: copy an app's `.desktop` to `~/.local/share/applications/` with
  `StartupNotify=false` + `update-desktop-database` + relogin; our own desktop
  templates now ship `StartupNotify=false`. Applied user-level cursor-theme
  workaround `Adwaita-NoSpin` at `~/.local/share/icons/Adwaita-NoSpin`: copied
  Adwaita cursors, replaced `wait`, `watch`, `progress`, `left_ptr_watch`,
  `half-busy` with `left_ptr` (verified via libXcursor: all resolve to the same
  24x24 pixels as `left_ptr`, while `text` stays the I-beam), set
  `gsettings org.gnome.desktop.interface cursor-theme Adwaita-NoSpin` (revert:
  `... cursor-theme Adwaita`). Optional session-wide Qt workaround:
  `~/.config/environment.d/90-qt-xwayland.conf` with `QT_QPA_PLATFORM=xcb`
  (makes all Qt apps use XWayland; not applied globally here).
  - **Applied on the local machine (2026-12-25 evening) after user approval via
    `pkexec`:** added `scripts/fix-appindicator-busy-cursor.py` (backport +
    `--revert`, writes `appIndicator.js.bak`); patched
    `/usr/share/gnome-shell/extensions/ubuntu-appindicators@ubuntu.com/appIndicator.js`
    (`Util.versionCheck(49) ? null : ...`, backup size 57751 → patched 57991),
    reloaded extension with `gnome-extensions disable/enable`; `gnome-extensions
    info` → State ACTIVE, Path /usr/share; no JS errors in recent user journal;
    tray StatusNotifierWatcher items still present; FxSound engine left running.
    Cursor theme `Adwaita-NoSpin` kept active (still needed for Qt6-Wayland apps
    until LP #2171391 is fixed); app `.desktop` has `StartupNotify=false`.
* **Ubuntu 26.04 busy-cursor investigation (v0.2.1)**: user reported a long
  "processing" cursor when using the app. Measured app-side: preset select/UI
  refresh ≈ 10 ms, `engine_status()` ≈ 22 ms (`pw-dump` 10 ms + systemctl 0 ms),
  `_tick` 0.07 ms, power toggle 38 ms, `load_builtin/bonus_presets` ≈ 1.5 ms — so
  the 15–30 s spinner is NOT audio/UI work. Found known system bug: Ubuntu
  LP #2171391 (qt6-wayland 6.10.2-4, Confirmed, unassigned as of 2026-12-09):
  Qt 6 / PySide6 native-Wayland apps trigger GNOME Shell 50's launch-feedback
  spinning cursor for ~20-30 s when a window requests activation; reproduced
  on 26.04.1 GNOME Shell 50.1 with PySide6; workarounds per bug: X11/XWayland
  backend (`xcb`) or having an existing `XDG_ACTIVATION_TOKEN` when activating.
  Related: LP #2148049 / mutter #4726 generic launch busy cursor (fixed in
  mutter 50.1-0ubuntu2.1; machine has 50.1-0ubuntu2.5, 50.1-0ubuntu2.6 pending
  update), Fedora BZ #2458185, Ubuntu bug #2146345, FlClash #3215 (busy cursor
  after restoring from tray/dock on 26.04.1 GNOME 50.1),
  rust-teams PR #789 (forward `XDG_ACTIVATION_TOKEN` from second launch to
  running instance). Ubuntu 26.04.1 release notes list mutter cursor fixes but
  the Qt6-Wayland token issue remains open; `qt6-wayland` has no fixed package
  available (`apt-cache policy` Candidate 6.10.2-4), mutter 50.1-0ubuntu2.6
  is an optional pending upgrade.
  - App mitigations: (1) `choose_qpa_platform(env)` in app.py — when
    `QT_QPA_PLATFORM` is unset and `FXSOUND_QPA_PLATFORM` is auto (default),
    force `xcb` if `XDG_SESSION_TYPE=wayland`, `WAYLAND_DISPLAY` and `DISPLAY`
    are set (GNOME session env has DISPLAY=:0/XWayland on this machine); new
    `--wayland` / `--x11` flags and `FXSOUND_QPA_PLATFORM=wayland|xcb`;
    verified `QApplication` xcb connects on real XWayland (`DISPLAY=:0`,
    XAUTHORITY, 1920x1080) and `xvfb-run` smoke with XDG_SESSION_TYPE=wayland
    logs `fxdebug: QT_QPA_PLATFORM='xcb'`, runs 6 s, no tracebacks.
    (2) Single-instance socket now carries JSON `{"show": true,
    "xdg_activation_token": "..."}`; `InstanceServer` parses it and passes the
    token to `_show_from_tray(token)`, which sets `XDG_ACTIVATION_TOKEN` before
    showNormal/raise_/activateWindow (legacy plain `show` message still works,
    token None). (3) Engine ops never block UI: `ThreadPoolExecutor(max_workers=1)`
    in MainWindow; `_kick_status_probe()` submits `engine_status` (every ~2 s
    from `_tick`), `_poll_async()` collects finished futures every 40 ms;
    `_engine_start/_stop/_restart` submit `ctl.ensure_engine/stop_engine/
    restart_engine` in background, pill shows "Starting/Restarting engine…",
    errors shown from `_on_engine_action_done` only if not silent; `_on_power_toggle`
    and `_tray_toggle_power` use cached `_last_running` instead of synchronous
    `engine_status`; `_shutdown_executor()` on accepted close/quit.
  - GUI tests now 27/27: added `test_choose_qpa_platform`,
    `test_show_from_tray_forwards_activation_token`,
    `test_engine_status_probe_does_not_block_ui`,
    `test_engine_start_runs_in_background`, and the instance socket test now
    checks legacy + JSON token forwarding. README has a Troubleshooting section
    with the launchpad/Fedora/FlClash references and the workaround flags.
* **Installer** (`install.sh`): builds, installs to `~/.local` (or PREFIX),
  launchers `fxsound-linux` / `fxsound-linux-ctl`, package +
  `libfxsound_ladspa.so` under `~/.local/lib/fxsound-linux`, icons (256/128/64/
  48/32), desktop entry, config + systemd unit; `--uninstall` removes files but
  keeps settings/presets. Verified installed GUI/CLI/systemd flow live.
* **System tray icon + single instance** (`gui/fxsound_linux/app.py`):
  - `QSystemTrayIcon` is created only when `QSystemTrayIcon.isSystemTrayAvailable()`
    (True on GNOME with `ubuntu-appindicators` / StatusNotifierWatcher; False on
    Qt's offscreen platform, so tests set `FXSOUND_NO_TRAY=1`; the tray menu is
    still built so it can be tested headlessly).
  - Tray icon states on/bypass/off → green/amber/red dot; sizes <= 26 px use a
    simplified 3-bar glyph (crisp at 22 px panel size), 32/48/64 use the rounded
    badge artwork; tooltip = "Enhanced (system-wide)" / "Bypassed (engine still
    running)" / "Engine stopped"; icon is repainted only when state changes.
    Preview image: `docs/tray-icons.png` (README).
  - Tray menu (`_build_tray_menu` / `_refresh_tray_menu`, presets submenu cached
    by signature): status line, Open FxSound, Enhancement on (power), Presets ▸
    (Built-in / Bonus Presets / User Presets, current checked, `*` when
    modified), Reset EQ, Start / Restart / Stop engine, "Close button hides to
    tray" (persisted as `close_to_tray` in settings.json, default true), Quit
    (keep engine running), Disable FxSound && Quit. Window and tray states stay
    in sync via `_set_status`, `_refresh_presets`, `_mark_modified`,
    `_on_power_toggle`, `_set_status` → `_update_tray_icon`.
  - `closeEvent`: with a tray and `close_to_tray` true, ignores the close, hides
    the window and shows a one-time tray notification per session; explicit
    quit paths (`_quit_keep_engine`, `_disable_and_quit`) set `_force_quit` and
    accept the close. Without a tray (or with `--no-tray`) closing quits as
    before (engine keeps running). `app.setQuitOnLastWindowClosed(False)` when a
    tray exists so hiding the window doesn't end the app.
  - Single instance: stdlib AF_UNIX server (`InstanceServer` + `QSocketNotifier`)
    at `$XDG_RUNTIME_DIR/fxsound-linux/gui.sock`; a second launch connects, sends
    "show\n", prints "already running — showing its window" and exits 0; the
    running instance calls `_show_from_tray()` (showNormal/raise/activateWindow).
    Disabled for `--config-dir`, `--shm`, `--no-tray` (parallel tests/configs).
    Stale socket from SIGKILL is unlinked at next bind; cleaned on aboutToQuit.
    PySide6.QtNetwork is NOT installed in this environment → raw `socket` +
    `QSocketNotifier`.
  - `--no-tray` sets `FXSOUND_NO_TRAY=1`; `FXSOUND_DEBUG=1` prints instance
    socket / show-from-tray debug lines.
  - Live verification under `xvfb-run` + the real session bus (helper
    `build/tray_live_test.py`, local/ignored): tray registers as
    `:1.x@/StatusNotifierItem` with Id "FxSound for Linux", ToolTip state text,
    IconPixmap (5 sizes) and a DBusMenu at `/MenuBar` (GetLayout signature is
    `iias` = parent, depth, property names — not `ii`; call via busctl `GetLayout
    iias 0 10 0`) containing Open FxSound / power / Presets (General, Music, Bass
    Boost… all 31) / Reset EQ / Start/Restart/Stop engine / Close button hides to
    tray / Quit / Disable FxSound; sending WM_DELETE_WINDOW hides the main window
    (IsUnMapped), process stays alive, engine stays active, tray item stays
    registered; relaunching raises the hidden window (IsViewable) and the second
    process exits 0. Note under Xvfb there are two windows titled "FxSound for
    Linux": a 1x1 helper (0x...9, always unmapped) and the real 1120x700 window
    — pick the one containing "1120x700" when checking map state.
* **UI modernization (compact redesign)** — `app.py` STYLE + `_build_ui`:
  deeper palette (`#0f1319` window, `#151b23` cards, 12 px radii, 1 px borders),
  Ubuntu Sans / Ubuntu Sans Mono typography (tabular value labels), translucent
  state-coloured status pill, 40 px power button inside a compact gradient
  header bar (subtitle shortened to "System-wide audio enhancer · PipeWire"),
  default window 1040x520 (min 900x500, previously 1120x700/960x640; layout minimum hint 792x494). Layout:
  two-column effects grid (Fidelity/Ambience/Surround left; Dynamic Boost/Bass
  right, 22 px sliders, 30 px value column, 16 px gutter); EQ card header with
  pill-style `EQ on` + compact Reset; `SpectrumWidget` flattened into a fixed
  44 px strip inside the EQ card (10 rounded track+fill bars with peak caps,
  brighter L/R meter block on the right, meter area reserved at the widget's
  right edge so bars use the remaining width); new `EqSlider(QSlider)` subclass
  draws a subtle 0 dB centre tick BEFORE `super().paintEvent` (so it never
  looks like a minus glyph on the handle); vertical EQ sliders fixed 132 px (raised from 92 px after review — more travel per dB);
  preset sidebar 228 px with a `Filter presets…` QLineEdit (`_on_preset_filter_changed`
  → `_refresh_presets` filters each group and hides empty groups), compact
  single-row Save…/Import…/Delete buttons (`Delete` objectName `danger`, muted
  red), per-pixel list scrolling, thin 6 px scrollbar QSS, selected row accent
  background. Footer hint shortened / brighter. `docs/screenshot.png` refreshed
  from offscreen capture (Music preset + synthetic spectrum + Enhanced state).
  Tests still reference the same widget attributes (`power_btn`, `status_pill`,
  `fx_sliders`, `fx_value_labels`, `eq_sliders`, `eq_gain_labels`,
  `eq_freq_labels`, `eq_check`, `eq_reset_btn`, `preset_list`, `spectrum`,
  `del_btn`) and `EqSlider` remains a `QSlider` for double-click-to-zero.
* **GUI tests** (`tests/test_gui.py`, 23 tests offscreen): sliders ↔ settings ↔
  shm, preset selection, EQ reset/toggle, user preset save/delete, spectrum
  feedback, status pill, tray menu/presets/power/reset, tray status/icon/tooltip
  state, close-to-tray (fake tray + QCloseEvent), no-tray close, hide/show from
  tray, tray icon art (dot colors), single-instance AF_UNIX socket round trip,
  preset search filter (matching, no-match, cleared).
  Caught and fixed a real bug: `Controller.sync_to_shm`
  must translate `power` → `bypass` (`bypass = not power`); before the fix the
  GUI power button updated settings.json but never bypassed the plugin.
* **Tests**: `python3 tests/test_pipeline.py` → 7 tests (one live PipeWire
  routing test, skipped if an engine is already running; direct-mode engine is
  stopped cleanly at test end):
  7 tests (shm layout/roundtrip, preset parsing/save, LADSPA probe metrics via
  dlopen, Controller state machine, live PipeWire routing). `./build/engine_test`
  all pass. Build via `make -j all tests`.
* **Icon generator**: `scripts/gen_icon.py` (offscreen Qt) writes
  `gui/fxsound_linux/assets/fxsound-linux{,-128,-64,-48,-32}.png`.
* **Docs**: README rewritten for final architecture/usage. Repo
  `github.com/Punkmaxxx/linux-fx` public, branch main.

## Remaining / nice-to-have

* Optional tray icon / autostart toggle; optional "restore previous default
  sink" logic is unnecessary now (smart filter).
* Screenshot refresh for README (build/gui-*.png are local test shots).
* `install.sh` assumes `~/.local/bin` on PATH for desktop entry Exec; desktop
  entry uses the absolute installed path so it works regardless.
* Do not leave a test engine running: `fxsound-linux-ctl engine stop`.

## Notes / pitfalls found while porting

* Legacy DSP assumes 32-bit `long` (aliases `long*`/`float*` over buffers and
  state). All vendor TUs are compiled with `-include compat/preinclude_c*.h`
  which defines `long` → `int` after all system/C++ headers are loaded. Mixing
  32-bit-`long` and 64-bit-`long` object files crashes (struct layout mismatch
  in `comSftwrHdlType`).
* `dfxpUniversalModifySamples` takes `short*` but with `bps=32` treats the
  buffer as float32 stereo interleaved; it copies in→out then processes in place.
* Dynamic Boost (`DfxDsp` effect 3 / Maximizer) adapts its gain boost to recent
  input level; allow ~8 s of signal before measuring steady-state gain.
* Spectrum engine requires exactly `DFXP_SPECTRUM_NUM_BANDS` (=10) values;
  passing 16 prints a NOT_OKAY diagnostic (and pollutes logs).
* **LADSPA_Descriptor ABI**: PipeWire's bundled `ladspa.h` includes
  `void *ImplementationData;` after `PortRangeHints`, before `instantiate`.
  Omitting it shifts every function pointer (SPA calls `connect_port` as
  `instantiate` and `run` receives the descriptor pointer → SIGSEGV in
  `ladspa_run` inside the pipewire process). Both `engine/fx_ladspa.cpp` and
  `tests/ladspa_probe.cpp` now have the slot.
* PipeWire filter-chain: `pipewire -c <conf>` needs an absolute config path.
* PipeWire's `object.register = false` + `node.link-group` on filter-chain
  nodes are why WirePlumber ignores them as default sink/stream targets; use
  WirePlumber smart filters (`filter.smart = true` in `capture.props`) instead.
  Do not put `filter.smart` on `playback.props`/add `filter.smart.name` in
  capture.props — that crashed pipewire at startup during experiments (v2).
* PipeWire state shm path: `$FXSOUND_SHM`, else
  `$XDG_RUNTIME_DIR/fxsound-linux/state.shm`, else `/tmp/fxsound-linux-<uid>/state.shm`
  (same logic in plugin and Python).
* `SharedStateWriter.write()` must write magic/version every time (fields
  written slice from bypass onward don't include bytes 0–8; without this the
  file had magic 0 and the plugin treated state as absent → passthrough).
* `execute_code` kernel caches imported modules and env vars across calls;
  for shm tests run a fresh `/usr/bin/python3` in terminal, and always
  `unset FXSOUND_*` before install/real runs (install.sh also unsets them).
* Qt button-slot pitfall (from other projects): don't connect `clicked` to
  slots with optional positional args; our lambdas capture index explicitly.
* Systemd user unit is installed but **not enabled** at login; GUI starts it on
  demand. `~/.local/state/wireplumber/default-nodes` may contain a stale
  `default.configured.audio.sink.0=fxsound_capture` from earlier experiments —
  harmless (Speaker remains primary runtime default); clean it via wireplumber
  if desired.
