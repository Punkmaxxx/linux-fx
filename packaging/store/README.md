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

## Status: uploaded to Snap Store, listing populated — awaiting classic review

A classic snap was built locally with `snapcraft pack --destructive-mode` on
Ubuntu 26.04 and smoke-tested (`snap install --classic --dangerous`, `--version`
→ `fxsound-linux 0.3.0`, `fxsound-linux-ctl status`, offscreen and xvfb GUI
startup; test install then removed). Output:
`dist/linux-fx_0.3.0_amd64.snap` (~208 MB, sha256
`65b211c5f965f38aafea5533bd120ddfbf0f90ee92a700b55ca40560543ee917`, git-ignored).

**What is done in the Snap Store (account `punkmaxx`):**

- snap name `linux-fx` registered (public, 2026-12-26)
- revision **1** (version 0.3.0, amd64) uploaded
- listing metadata set via the store API: full description
  (`description.md`, 2,197 chars), summary, title, AGPL-3.0-or-later license,
  contact link, website, keywords (`equalizer, eq, bass, audio, pipewire,
  volume, fxsound`), 512 px icon, and the three 1920×1080 screenshots
  (`01-main.png`, `02-presets.png`, `03-tray.png`)
- `snapcraft upload-metadata --force` also ran successfully

**Blocked on classic-confinement approval:** revision 1 status is *will need
manual review* → `(NEEDS REVIEW) confinement 'classic' not allowed`. The Snap
Store requires a store-requests forum topic before a classic snap can be
approved/released:

1. Post the prepared text from `classic-confinement-request.md` in
   <https://forum.snapcraft.io/c/store-requests/classic-confinement/26>
   (requires a forum login; not posted automatically).
2. After the store reviewers approve classic confinement, release revision 1:

```bash
snapcraft release linux-fx 1 stable
```

Until then `snapcraft release linux-fx 1 stable` fails with
`resource-not-ready` and <https://snapcraft.io/linux-fx> returns 404. Once
released, Ubuntu App Center searches will find the app with the uploaded icon,
screenshots and description.

If rebuilding/uploading later:

```bash
snapcraft pack --destructive-mode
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
