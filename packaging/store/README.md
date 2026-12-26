# FxSound for Linux — Ubuntu App Store / Snap Store listing kit

This directory contains the store-ready listing assets for **FxSound for Linux**
(`linux-fx`):

| File | Purpose |
| --- | --- |
| `icon-512.png` | 512×512 store icon (also shipped in the `.deb` at 32–512 px) |
| `screenshots/01-main.png` | 1920×1080 — main interface (Music preset, live spectrum/meters) |
| `screenshots/02-presets.png` | 1920×1080 — presets search & instant bypass (Bass Boost) |
| `screenshots/03-tray.png` | 1920×1080 — tray states, tray menu, "Start automatically at login" |
| `description.md` | Full store description (copy/paste into the listing) |
| `listing.yaml` | Store metadata fields in one place |
| `snapcraft.yaml` | Snap recipe draft for the classic-confinement package |

The `.deb` also ships AppStream metadata
(`packaging/io.github.punkmaxxx.linuxfx.metainfo.xml`, installed to
`/usr/share/metainfo/`), which App Center and software catalogues can read. The
screenshots and 512 px icon are referenced from that metadata (GitHub raw URLs)
and are validated with `appstreamcli validate`.

## Status: package built + smoke-tested; upload needs your store account

A classic snap was built locally with `snapcraft pack --destructive-mode` on
Ubuntu 26.04 and smoke-tested (`snap install --classic --dangerous`, `--version`
→ `fxsound-linux 0.3.0`, `fxsound-linux-ctl status`, offscreen and xvfb GUI
startup; test install then removed). The output is
`dist/linux-fx_0.3.0_amd64.snap` by default (~208 MB, sha256
`65b211c5f965f38aafea5533bd120ddfbf0f90ee92a700b55ca40560543ee917`), though
`dist/` is git-ignored.

Uploading to the **Snap Store** (what Ubuntu App Center searches) requires an
authenticated Ubuntu One / Snapcraft account. Nothing in this workspace is
logged in to the Snap Store (`snapcraft whoami` → “No credentials found”), so
the final registration, upload and release were **not** performed here. Once
you log in, publishing is a few commands from the repo root:

```bash
sudo snap install snapcraft --classic     # if not already installed
snapcraft login                           # opens login.ubuntu.com in your browser
snapcraft register linux-fx               # register the snap name (if not already yours)
snapcraft pack --destructive-mode         # builds dist or repo root linux-fx_0.3.0_amd64.snap
snapcraft upload --release=stable linux-fx_0.3.0_amd64.snap
```

Then fill in the listing in the Snap Store dashboard (or via the publisher API)
with the fields from `listing.yaml`:

* **Title:** FxSound for Linux
* **Summary:** System-wide audio equalizer, bass and clarity enhancer
* **Icon:** `packaging/store/icon-512.png`
* **Screenshots:** the three `packaging/store/screenshots/*.png` files
* **Description:** `packaging/store/description.md`
* **License:** AGPL-3.0-or-later
* **Links:** https://github.com/Punkmaxxx/linux-fx (website),
  https://github.com/Punkmaxxx/linux-fx/issues (issues)

### Important notes before uploading

1. **Confinement:** the app configures a system-wide PipeWire/WirePlumber smart
   filter and a user systemd service calling the host's `pipewire`. The draft
   recipe therefore uses `confinement: classic`; classic snaps require **manual
   Snap Store review** and approval (explain the system-wide audio routing need
   in the review request). A strict-confinement redesign would need to move the
   engine into the snap and use PipeWire/systemd interfaces, which is not done.
2. **Recipe status:** `snapcraft.yaml` stages Python 3 + PySide6 and the
   Qt/xcb libraries from Ubuntu 26.04 packages and compiles the LADSPA plugin
   with the repo Makefile. It builds in destructive mode and passed the smoke
   checks above, but engine start/stop (host `systemctl --user`/`pipewire`),
   tray and audio routing inside the classic snap still deserve a longer test
   after installing it before you promote the release. Build note: on a host
   with Ubuntu Pro attached, snapcraft may refuse destructive mode or try to
   pull ESM package versions it cannot authenticate; use standard Ubuntu
   archive package lists (or a managed LXD build) for the build.
3. **Alternate route (Ubuntu archive deb):** Ubuntu App Center also shows debs
   from the Ubuntu archive. Our `.deb` (with AppStream metadata) can be
   submitted via Debian packaging / a sponsor (REVU or Debian Mentors) but that
   is a separate review process, not self-service.

No Snap Store credentials, tokens, or account secrets are stored in this
repository or in this workspace.
