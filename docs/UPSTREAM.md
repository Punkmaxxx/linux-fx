# Upstream source & modifications

The DSP engine in `vendor/fxsound-dsp/` is a copy of the `dsp/` directory of
[fxsound2/fxsound-app](https://github.com/fxsound2/fxsound-app) (commit
`576eb5d`, AGPL-3.0-or-later, Copyright (C) 2025 FxSound LLC), plus the
`MTH`/`pstr` helper modules from `audiopassthru/src/` and `Slout.cpp` from
`audiopassthru/src/SLOUT/`.

Factory presets (`gui/fxsound_linux/assets/presets/builtin/*.fac`) come from
`bin/x64/Factsoft/`, bonus presets from `bin/BonusPresets/`.

## Compatibility modifications (Linux port)

* `compat/` — Windows API/CRT shims (`windows.h`, `crtdbg.h`, `shlobj.h`,
  `mmsystem.h`, …), MSVC wide-printf semantics (`fx_swprintf` / `fx_swscanf`),
  in-memory registry (`regReadKey_Wide`, `regCreateKey_Wide`, …), `CSlout`
  implementation, hardware-driver stubs (never called by the software DSP),
  file-path helpers, and GUID helpers.
* `compat/preinclude_c.h`, `compat/preinclude_cpp.h` — force-included headers
  that pull in all system headers and then make `long` 32-bit (`#define long int`)
  for the DSP translation units. The legacy DSP aliases `float*` and `long*`
  over the same buffers and DSP memory; that only works when `sizeof(long)==4`
  as on 32-bit Windows.
* Vendor source edits (all mechanical, tracked in this repo):
  * `#include <windows.h>` / `<Windows.h>` etc. resolve to the compat shims.
  * `swprintf(` / `swscanf(` calls renamed to `fx_swprintf(` / `fx_swscanf(`.
  * `__int64` / `long long` → `int64_t`.
  * case-mismatched includes get symlinks in the include dirs
    (`File.h`/`file.h`, `dfxpDefs.h`/`dfxpdefs.h`, `c_play.h`/`C_Play.h`, …).
  * `slout.h`: wide-char out methods enabled on POSIX.
  * `MthUtil.cpp`: string helpers guard `#if defined(WIN32)` → `#if 1`.
  * `pstrWide.cpp`: converted from UTF-16LE to UTF-8.
  * `Comsftwr.c`: `long long` timing variable → `int64_t`; unused debug
    `long int` buffer → `int32_t`.
* `engine/fx_dsp.cpp` replaces Windows-only `DfxDspPrivate`/`FxController`
  glue: initializes `dfxpInit` with 10 EQ bands, applies effect knob+button
  values, EQ band frequency/boost, `GraphicEq` master gain / balance / filter Q
  / volume leveling, music mode (2) and processes 32-bit float stereo buffers.
* `engine/fx_ladspa.cpp` + `engine/fx_shm.h` — new Linux-only LADSPA processor
  and shared-memory parameter block.
* Files not compiled on Linux (Windows file/vals helpers and hardware paths):
  `DfxDsp*.cpp` (replaced by `engine/fx_dsp.cpp`), `ptutil/PWAV/Pwav.cpp` etc.
  (only `PwavConvert.cpp` is used), `ptutil/VALS/*` and `ptutil/PRELST/*` are
  vendored but unused; preset parsing is done in Python
  (`gui/fxsound_linux/presets.py`).

License of the upstream code: GNU Affero General Public License v3.0 or later.
