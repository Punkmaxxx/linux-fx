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
* **Packaging**: `packaging/build_deb.sh` (VERSION 0.2.0; `gui/fxsound_linux/__init__.py`
  carries the matching `__version__` used by `--version`) builds
  `dist/linux-fx_0.2.0_all.deb` (~196 KB): payload under `/opt/linux-fx`
  (package + plugin), wrappers `/usr/bin/fxsound-linux` /
  `/usr/bin/fxsound-linux-ctl` (`PYTHONPATH=/opt/linux-fx/app`,
  `FXSOUND_PLUGIN=/opt/linux-fx/libfxsound_ladspa.so`), icons, desktop entry
  (`desktop-file-validate` OK), docs/copyright; `Depends: python3,
  python3-pyside6.qtwidgets, pipewire-bin, wireplumber`; built + extracted +
  ran CLI/engine/plugin-probe from the extracted tree OK. `make deb` wrapper;
  `docs/screenshot.png` is the README screenshot (offscreen capture with live
  engine). `packaging/.build/` and `dist/` git-ignored.
  - **v0.2.0 release** (tray icon + close-to-tray + modern compact UI):
    `packaging/VERSION` = 0.2.0, `gui/fxsound_linux/__init__.py`
    `__version__ = "0.2.0"` (used by `--version` and
    `QApplication.applicationVersion()`), rebuilt `dist/linux-fx_0.2.0_all.deb`
    sha256 `38f338f031b26abedd0b42ca1f49c1a512384dbf13269fd2c32fb17d275da7a4`
    (control `Version: 0.2.0`, Installed-Size 820; local `~/.local` install
    refreshed too); old 0.1.0 `.deb`/`.build` outputs removed. Extracted-tree
    re-check: `--version` → `fxsound-linux 0.2.0`, app.py has the 132 px EQ
    sliders + tray code, desktop file validates.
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
