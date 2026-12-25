# FxSound for Linux (`linux-fx`)

A Linux/Ubuntu port of [FxSound](https://www.fxsound.com/) — the free, open-source
volume/bass booster and audio enhancer — built on **FxSound's own open-source DSP
engine** (`fxsound2/fxsound-app`, AGPL-3.0), wired into **PipeWire** as a
system-wide virtual output device, with a PySide6 desktop UI that follows the
FxSound layout (power switch, 5 effect sliders, 10-band graphic EQ, factory
presets).

Target: **Ubuntu 26.04 LTS** (PipeWire 1.6, WirePlumber 0.5, Python 3.14,
PySide6 6.10). Works on any modern PipeWire desktop (GNOME, KDE, etc.).

## How it works

```
Apps ──► [ FxSound Output ]  (PipeWire Audio/Sink "fxsound_capture")
              │
              ▼
     libfxsound_ladspa.so   LADSPA plugin loaded by libpipewire-module-filter-chain
              │  reads live parameters from shared memory (state.shm)
              ▼
      FxSound DSP engine    (real DfxDsp / ptechDsp code from fxsound-app)
              │
              ▼
     default hardware sink  (speakers / headphones)
```

* **DSP engine** — `vendor/fxsound-dsp/` is the DSP portion of FxSound
  (`dsp/` from `fxsound-app`, AGPL-3.0), compiled natively on Linux with a small
  compatibility layer in `compat/` (Windows header shims, MSVC `swprintf/scanf`
  semantics, in-memory registry, file helpers) and a 32-bit-`long` shim for the
  legacy Power Technology DSP code (`compat/preinclude_*.h`).
* **Engine wrapper** — `engine/fx_dsp.{h,cpp}` exposes a small C API
  (`fxdsp_create`, `fxdsp_process`, `fxdsp_set_effect`, `fxdsp_set_eq_band`, …)
  mirroring what FxSound's `DfxDspPrivate` + `FxController` do on Windows.
* **LADSPA plugin** — `engine/fx_ladspa.cpp` → `libfxsound_ladspa.so`, loaded by
  PipeWire's filter-chain to create the "FxSound Output" sink. All parameters
  arrive over a lock-free shared-memory block (`engine/fx_shm.h`), so every
  slider takes effect on the next audio block. It also publishes a 10-band
  spectrum + peak meter back to the UI.
* **GUI / CLI** — `gui/fxsound_linux/` (PySide6): presets parsed from the
  original `.fac` files (all 12 factory presets + 19 bonus presets included),
  effects, EQ, power. Writes settings to `state.shm` and manages the service.
* **Audio routing** — the engine runs as a user service
  (`pipewire -c ~/.config/fxsound-linux/filter-chain.conf`); the GUI switches
  the default PipeWire sink to `fxsound_capture` when enabled and restores the
  previous sink when disabled.

Status (see `HANDOFF.md` for the up-to-date test log): DSP engine, LADSPA
plugin, PipeWire integration and presets are working and verified with
synthetic-tone tests; GUI + installer are under construction.

## Build

```bash
make -j$(nproc) all       # builds build/libfxsound_ladspa.so
make tests                # builds build/engine_test, build/ladspa_probe, plugin
./build/engine_test       # synthetic tone verification of the DSP engine
```

Requirements: `gcc`/`g++`, `make` (no external libraries beyond libc/libm/libdl).

## Tests

```bash
./build/engine_test                 # frequency-response / THD / preset checks
python3 tests/test_pipeline.py      # shm + LADSPA probe + preset round trip
```

## Install (per-user)

```bash
./install.sh            # copies to ~/.local, configures systemd user service
fxsound-linux           # GUI   (or: python3 -m fxsound_linux)
```

See `HANDOFF.md` and `docs/` for details.

## Credits & license

* **FxSound** application and DSP source: <https://github.com/fxsound2/fxsound-app>
  Copyright (C) 2025 FxSound LLC, AGPL-3.0-or-later. The `vendor/fxsound-dsp/`
  tree and factory `.fac` presets come from that repository.
* The DSP contains code by Power Technology (DFX/DfxDsp engine).
* This port: AGPL-3.0-or-later, see `LICENSE`.

This project is not affiliated with or endorsed by FxSound LLC.
