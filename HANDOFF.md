# HANDOFF — linux-fx (FxSound for Linux)

## Current state (2026-12-24)

Working and verified:

* FxSound DSP engine compiled natively on Linux (`make all tests`, 100 vendor
  translation units + `compat/` shims + `engine/fx_dsp.cpp`).
* `build/engine_test`: bypass is bit-exact; neutral 1 kHz ≈ −0.3 dB, THD −66 dB;
  EQ +6 dB → +5.7 dB at target band; Bass +12 dB @ 80 Hz; Fidelity +7.7 dB @
  6 kHz; Dynamic Boost +11.3 dB on quiet signal / limits loud (has a ~6 s
  adaptive level estimator); master gain −6 dB; 44.1 kHz switch.
* LADSPA plugin (`build/libfxsound_ladspa.so`) loaded by PipeWire
  `libpipewire-module-filter-chain` (`build/fx-test.conf` creates the
  `fxsound_capture` sink + `fxsound_output`). Verified with
  `tests/ladspa_probe.cpp`: same measurements through dlopen/instantiate/run,
  spectrum + peak feedback to shared memory works.
* Shared-memory state (`engine/fx_shm.h` ↔ `gui/fxsound_linux/shm.py`, 416 B,
  seqlock), writes from Python are picked up live by the plugin.
* Presets: `.fac` parser + serializer, 12 builtin + 19 bonus presets from
  fxsound-app; `preset_to_appl_eq` mirrors FxSound interpolation behavior.

In progress / next:

1. PySide6 GUI (`gui/fxsound_linux/app.py`) — FxSound-style window.
2. Engine service control + default-sink switching (`engine_ctl.py`,
   systemd user unit, filter-chain config generation).
3. Live PipeWire routing test (`pw-play` → `fxsound_capture` → plugin → real
   sink) and feedback-loop check when `fxsound_capture` is the default sink.
4. Installer (`install.sh`), desktop entry, icon, `.deb` packaging helper.
5. `tests/test_pipeline.py` runner.

## Notes / pitfalls found while porting

* Legacy DSP assumes 32-bit `long` (aliases `long*`/`float*` over buffers and
  state). All vendor TUs are compiled with `-include compat/preinclude_c*.h`
  which defines `long` → `int` after all system/C++ headers are loaded. Mixing
  32-bit-`long` and 64-bit-`long` object files crashes (struct layout mismatch
  in `comSftwrHdlType`).
* `dfxpUniversalModifySamples` takes `short*` but with `bps=32` treats the
  buffer as float32 stereo interleaved; it copies in→out then processes in place.
* Dynamic Boost (`DfxDsp` effect 3 / Maximizer) adapts its gain boost to recent
  input level; allow ~6 s of signal before measuring steady-state gain.
* Spectrum engine requires exactly `DFXP_SPECTRUM_NUM_BANDS` (=10) values;
  passing 16 prints a NOT_OKAY diagnostic (and pollutes logs).
* Plugin `run()` gets fresh port pointers each call; never write past
  `SampleCount` in the connected port buffers.
* PipeWire filter-chain: `pipewire -c <conf>` needs an absolute config path.
* PipeWire state shm path: `$FXSOUND_SHM`, else
  `$XDG_RUNTIME_DIR/fxsound-linux/state.shm`, else `/tmp/fxsound-linux-<uid>/state.shm`
  (same logic in plugin and Python).
