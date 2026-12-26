# Classic confinement request — paste into forum.snapcraft.io

Post a new topic in the **classic-confinement** category:
<https://forum.snapcraft.io/c/store-requests/classic-confinement/26>

Uploaded revision: `linux-fx` rev 1 (version 0.3.0, amd64), store status:
*will need manual review* → `(NEEDS REVIEW) confinement 'classic' not allowed`.

## Title

Classic confinement request for `linux-fx` (FxSound for Linux — system-wide PipeWire audio filter)

## Body

Hello,

I am requesting classic confinement for the snap **`linux-fx`** (FxSound for Linux,
version 0.3.0, revision 1 uploaded). It is an open-source (AGPL-3.0-or-later)
desktop audio enhancer for Ubuntu 26.04 that runs FxSound's open-source DSP as a
system-wide PipeWire filter with a PySide6 GUI, tray icon and CLI.

### Why classic confinement is required

1. **System-wide PipeWire / WirePlumber smart-filter integration.** The app
   installs a LADSPA plugin (`libfxsound_ladspa.so`) and a PipeWire
   filter-chain configuration (`~/.config/fxsound-linux/filter-chain.conf`),
   then has the **host** PipeWire daemon load that plugin via
   `libpipewire-module-filter-chain`. The filter capture node uses
   `filter.smart = true` so WirePlumber transparently routes every application's
   audio stream through the enhancement chain, and the plugin communicates live
   parameters and spectrum feedback through a shared-memory block
   (`/run/user/<uid>/fxsound-linux/state.shm`).

2. **Host systemd user service + host PipeWire process.** The audio engine is
   launched as a user service (`~/.config/systemd/user/fxsound-engine.service`)
   running the **host's** `/usr/bin/pipewire -c ~/.config/fxsound-linux/filter-chain.conf`.
   This requires talking to the user session's systemd manager and D-Bus and
   referencing host binaries/sockets. Strict confinement cannot create or manage
   the user systemd unit, cannot load a plugin from the snap into the host
   PipeWire daemon, and the `audio-playback` interface only grants playback/
   recording client streams — it does not allow creating a WirePlumber
   smart-filter sink or loading a filter-chain plugin into the host audio server.

3. **Session integration (tray, single-instance, autostart).** The app registers a
   StatusNotifierItem tray icon, uses the session D-Bus, and optionally writes a
   standard XDG autostart entry (`~/.config/autostart/fxsound-linux.desktop`) to
   start hidden in the tray at login. It also runs its own unix socket in
   `$XDG_RUNTIME_DIR` for single-instance activation.

The snap was built with `snapcraft pack --destructive-mode` (Ubuntu 26.04),
installed with `snap install --classic --dangerous` and smoke-tested:
`--version` prints `fxsound-linux 0.3.0`, `fxsound-linux-ctl status` reports the
engine, and the GUI launches offscreen and under Xvfb without errors. The
classic confinement is solely about reaching the host audio stack and user
systemd/D-Bus session as described; the app does not need classic mode for
unrelated reasons.

Alternative strict-confinement options were considered: the engine would have
to run inside the snap, but the plugin still has to be loaded by the user's
running PipeWire daemon and WirePlumber's smart-filter discovery must see the
capture node, which the available snapd audio interfaces do not support for
modifying the host's audio routing globally.

Links:
- Source: https://github.com/Punkmaxxx/linux-fx
- Release: https://github.com/Punkmaxxx/linux-fx/releases/tag/v0.3.0
- License: AGPL-3.0-or-later (includes FxSound DSP engine from
  https://github.com/fxsound2/fxsound-app; not affiliated with or endorsed by
  FxSound LLC)

Thank you for reviewing!
