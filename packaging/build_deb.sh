#!/usr/bin/env bash
# FxSound for Linux - build a system-wide .deb package (AGPL-3.0-or-later)
#
#   packaging/build_deb.sh            -> dist/linux-fx_<version>_all.deb
#   packaging/build_deb.sh --install  also installs it with `sudo apt install ./dist/...`
#
# The per-user installer (./install.sh) remains the default for development;
# this .deb installs the same app to /opt/linux-fx with wrappers in /usr/bin.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

VERSION="$(tr -d '[:space:]' < packaging/VERSION)"
ARCH="all"
PKG="linux-fx"
BUILD_ROOT="$REPO_DIR/packaging/.build/${PKG}_${VERSION}_${ARCH}"
DIST="$REPO_DIR/dist"
OUT="${PKG}_${VERSION}_${ARCH}.deb"

DO_INSTALL=0
for arg in "$@"; do
  case "$arg" in
    --install) DO_INSTALL=1 ;;
    -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
  esac
done

if [ ! -f build/libfxsound_ladspa.so ] || [ ! -f gui/fxsound_linux/app.py ]; then
  echo "Building plugin..."
  make -j"$(nproc)" all
fi

echo "Building $OUT (version $VERSION) ..."
rm -rf "$BUILD_ROOT"
mkdir -p "$BUILD_ROOT/DEBIAN" \
         "$BUILD_ROOT/opt/linux-fx/app" \
         "$BUILD_ROOT/usr/bin" \
         "$BUILD_ROOT/usr/share/applications" \
         "$BUILD_ROOT/usr/share/doc/$PKG"

# --- application payload
cp -r gui/fxsound_linux "$BUILD_ROOT/opt/linux-fx/app/fxsound_linux"
find "$BUILD_ROOT/opt/linux-fx/app/fxsound_linux" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
install -m 755 build/libfxsound_ladspa.so "$BUILD_ROOT/opt/linux-fx/libfxsound_ladspa.so"

# --- icons
for size in 512 256 128 64 48 32; do
  src="gui/fxsound_linux/assets/fxsound-linux.png"
  if [ "$size" != 256 ]; then src="gui/fxsound_linux/assets/fxsound-linux-$size.png"; fi
  if [ -f "$src" ]; then
    mkdir -p "$BUILD_ROOT/usr/share/icons/hicolor/${size}x${size}/apps"
    install -m 644 "$src" "$BUILD_ROOT/usr/share/icons/hicolor/${size}x${size}/apps/fxsound-linux.png"
  fi
done

# --- launchers
cat > "$BUILD_ROOT/usr/bin/fxsound-linux" <<'EOF'
#!/bin/sh
export PYTHONPATH="/opt/linux-fx/app${PYTHONPATH:+:$PYTHONPATH}"
export FXSOUND_PLUGIN="${FXSOUND_PLUGIN:-/opt/linux-fx/libfxsound_ladspa.so}"
exec /usr/bin/python3 -m fxsound_linux "$@"
EOF
chmod 755 "$BUILD_ROOT/usr/bin/fxsound-linux"

cat > "$BUILD_ROOT/usr/bin/fxsound-linux-ctl" <<'EOF'
#!/bin/sh
export PYTHONPATH="/opt/linux-fx/app${PYTHONPATH:+:$PYTHONPATH}"
export FXSOUND_PLUGIN="${FXSOUND_PLUGIN:-/opt/linux-fx/libfxsound_ladspa.so}"
exec /usr/bin/python3 -m fxsound_linux.cli "$@"
EOF
chmod 755 "$BUILD_ROOT/usr/bin/fxsound-linux-ctl"

# --- desktop entry
cat > "$BUILD_ROOT/usr/share/applications/fxsound-linux.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=FxSound for Linux
GenericName=Audio Enhancer
Comment=System-wide equalizer, bass and clarity enhancement using FxSound's DSP on PipeWire
Exec=/usr/bin/fxsound-linux
Icon=fxsound-linux
Terminal=false
Categories=AudioVideo;Audio;Mixer;
Keywords=equalizer;eq;bass;audio;fxsound;pipewire;volume;
StartupNotify=false
StartupWMClass=fxsound-linux
EOF

# --- AppStream metadata
mkdir -p "$BUILD_ROOT/usr/share/metainfo"
install -m 644 packaging/io.github.punkmaxxx.linuxfx.metainfo.xml \
  "$BUILD_ROOT/usr/share/metainfo/io.github.punkmaxxx.linuxfx.metainfo.xml"

# --- docs
install -m 644 README.md "$BUILD_ROOT/usr/share/doc/$PKG/README.md"
install -m 644 LICENSE "$BUILD_ROOT/usr/share/doc/$PKG/LICENSE"
install -m 644 docs/UPSTREAM.md "$BUILD_ROOT/usr/share/doc/$PKG/UPSTREAM.md"
cat > "$BUILD_ROOT/usr/share/doc/$PKG/copyright" <<EOF
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: linux-fx
Source: https://github.com/Punkmaxxx/linux-fx

Files: *
Copyright: 2026 Punkmaxxx and contributors
License: AGPL-3.0-or-later

Files: opt/linux-fx/app/fxsound_linux/assets/presets/*
 opt/linux-fx/libfxsound_ladspa.so
Comment: FxSound DSP engine and preset files derived from
 https://github.com/fxsound2/fxsound-app, Copyright (C) 2025 FxSound LLC,
 licensed AGPL-3.0-or-later; includes code by Power Technology.
License: AGPL-3.0-or-later
 Full license text is in /usr/share/doc/$PKG/LICENSE.
EOF

# --- control
SIZE_KB="$(du -sk "$BUILD_ROOT" --exclude=DEBIAN | cut -f1)"
cat > "$BUILD_ROOT/DEBIAN/control" <<EOF
Package: $PKG
Version: $VERSION
Architecture: $ARCH
Maintainer: Punkmaxxx <punkmaxx@gmail.com>
Installed-Size: $SIZE_KB
Depends: python3, python3-pyside6.qtwidgets, pipewire-bin, wireplumber
Recommends: pipewire
Section: sound
Priority: optional
Homepage: https://github.com/Punkmaxxx/linux-fx
Description: FxSound for Linux - system-wide audio enhancer
 A Linux/PipeWire port of FxSound: equalizer, bass, clarity, surround
 and dynamic boost using FxSound's open-source DSP engine. The engine
 runs as a WirePlumber smart filter, so every application is enhanced
 system-wide without per-app configuration.
EOF

mkdir -p "$DIST"
dpkg-deb --build --root-owner-group "$BUILD_ROOT" "$DIST/$OUT" >/dev/null
echo "Built: $DIST/$OUT"
sha256sum "$DIST/$OUT"

if [ "$DO_INSTALL" = 1 ]; then
  sudo apt install -y "$DIST/$OUT"
fi
