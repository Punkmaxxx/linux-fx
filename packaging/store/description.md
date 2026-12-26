FxSound for Linux brings the free FxSound audio enhancer to Ubuntu and PipeWire.
It runs FxSound's own open-source DSP engine as a WirePlumber smart filter, so
every application — browsers, music players, games and video calls — is
processed automatically without per-app setup.

Features

• Five FxSound effects with the original 0–10 semantics: Fidelity, Ambience, Surround, Dynamic Boost and Bass
• 10-band graphic equalizer (−12 to +12 dB) with live spectrum display and L/R peak meters
• 12 factory presets and 19 bonus presets, plus user presets, preset search, and .fac import/export
• System-wide routing through a PipeWire smart filter — no audio server restart, no default-sink switching, no per-app configuration
• Compact desktop interface with instant power bypass
• System tray icon showing engine state (green enhanced, amber bypassed, red stopped) with quick presets, power, EQ reset, close-to-tray, engine start/stop, and a "Start automatically at login" toggle
• Command-line control tool (fxsound-linux-ctl) for scripting, status and diagnostics
• Local-first: no account, no telemetry, works offline

How it works

FxSound for Linux combines the real FxSound DSP engine (from the open-source
fxsound-app project) with a LADSPA plugin loaded by PipeWire's filter-chain
module. WirePlumber's smart-filter support inserts the filter between every
playback stream and the chosen output device automatically. Live parameters
travel through a small shared-memory block; the plugin returns spectrum and
peak feedback to the UI.

Requirements

• Ubuntu 26.04 LTS (or a modern PipeWire/WirePlumber desktop) with PySide6
• The .deb and per-user installer set up the engine service and presets automatically

Licensing and credits

FxSound for Linux is free software under the GNU Affero General Public License
v3.0 or later (AGPL-3.0-or-later). It includes FxSound's DSP engine, Copyright
FxSound LLC and Power Technology, used under the same license. This project is
an independent community port and is not affiliated with, sponsored by, or
endorsed by FxSound LLC.

Links

Homepage and source: https://github.com/Punkmaxxx/linux-fx
Issues: https://github.com/Punkmaxxx/linux-fx/issues
