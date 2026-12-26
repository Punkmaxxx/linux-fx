#!/usr/bin/env bash
# FxSound for Linux - per-user installer (AGPL-3.0-or-later)
#
#   ./install.sh                 install into ~/.local, build, configure systemd user unit
#   ./install.sh --no-build      skip `make`
#   ./install.sh --uninstall     remove installed files and stop the engine
#
# Requirements: bash, gcc/g++, make, python3 with PySide6 (python3-pyside6.qtwidgets),
# PipeWire + WirePlumber (Ubuntu 26.04 default).
set -euo pipefail

# never inherit dev/test overrides from the calling shell
unset FXSOUND_CONFIG_DIR FXSOUND_SHM FXSOUND_PLUGIN FXSOUND_FILTER_CONFIG FXSOUND_ENGINE_MODE

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PREFIX="${PREFIX:-$HOME/.local}"
PYTHON="${GROCERY_PYTHON:-/usr/bin/python3}"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/fxsound-linux"
SYSTEMD_USER_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
DO_BUILD=1
DO_UNINSTALL=0

for arg in "$@"; do
  case "$arg" in
    --no-build) DO_BUILD=0 ;;
    --uninstall) DO_UNINSTALL=1 ;;
    --prefix=*) PREFIX="${arg#*=}" ;;
    -h|--help)
      sed -n '2,10p' "$0"; exit 0 ;;
  esac
done

APP_DIR="$PREFIX/lib/fxsound-linux"
BIN_DIR="$PREFIX/bin"
ICON_BASE="$PREFIX/share/icons/hicolor"
DESKTOP_DIR="$PREFIX/share/applications"

if [ "$DO_UNINSTALL" = 1 ]; then
  echo "Stopping engine (if running)..."
  systemctl --user stop fxsound-engine.service 2>/dev/null || true
  systemctl --user disable fxsound-engine.service 2>/dev/null || true
  rm -f "$SYSTEMD_USER_DIR/fxsound-engine.service"
  rm -rf "$APP_DIR"
  rm -f "$BIN_DIR/fxsound-linux" "$BIN_DIR/fxsound-linux-ctl"
  rm -f "$DESKTOP_DIR/fxsound-linux.desktop"
  rm -f "$METADATA_DIR/io.github.punkmaxxx.linuxfx.metainfo.xml"
  rm -f "$ICON_BASE"/*/apps/fxsound-linux.png
  rm -f "$CONFIG_DIR/filter-chain.conf"
  systemctl --user daemon-reload 2>/dev/null || true
  if command -v update-desktop-database >/dev/null 2>&1; then update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true; fi
  echo "Uninstalled. (Your settings in $CONFIG_DIR/settings.json and user presets were kept.)"
  exit 0
fi

if [ "$DO_BUILD" = 1 ]; then
  echo "Building engine plugin..."
  (cd "$REPO_DIR" && make -j"$(nproc)" all)
fi

PLUGIN="$REPO_DIR/build/libfxsound_ladspa.so"
if [ ! -f "$PLUGIN" ]; then
  echo "error: $PLUGIN not found (run without --no-build or run 'make all' first)" >&2
  exit 1
fi

echo "Installing to $PREFIX ..."
mkdir -p "$APP_DIR" "$BIN_DIR" "$ICON_BASE" "$DESKTOP_DIR" "$CONFIG_DIR" "$SYSTEMD_USER_DIR"

rm -rf "$APP_DIR/fxsound_linux"
cp -r "$REPO_DIR/gui/fxsound_linux" "$APP_DIR/fxsound_linux"
find "$APP_DIR/fxsound_linux" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
install -m 755 "$PLUGIN" "$APP_DIR/libfxsound_ladspa.so"

for size in 512 256 128 64 48 32; do
  src="$REPO_DIR/gui/fxsound_linux/assets/fxsound-linux.png"
  if [ "$size" != 256 ]; then src="$REPO_DIR/gui/fxsound_linux/assets/fxsound-linux-$size.png"; fi
  if [ -f "$src" ]; then
    mkdir -p "$ICON_BASE/${size}x${size}/apps"
    install -m 644 "$src" "$ICON_BASE/${size}x${size}/apps/fxsound-linux.png"
  fi
done

# launchers
cat > "$BIN_DIR/fxsound-linux" <<EOF
#!/bin/sh
export PYTHONPATH="$APP_DIR\${PYTHONPATH:+:\$PYTHONPATH}"
export FXSOUND_PLUGIN="\${FXSOUND_PLUGIN:-$APP_DIR/libfxsound_ladspa.so}"
exec "$PYTHON" -m fxsound_linux "\$@"
EOF
chmod 755 "$BIN_DIR/fxsound-linux"

cat > "$BIN_DIR/fxsound-linux-ctl" <<EOF
#!/bin/sh
export PYTHONPATH="$APP_DIR\${PYTHONPATH:+:\$PYTHONPATH}"
export FXSOUND_PLUGIN="\${FXSOUND_PLUGIN:-$APP_DIR/libfxsound_ladspa.so}"
exec "$PYTHON" -m fxsound_linux.cli "\$@"
EOF
chmod 755 "$BIN_DIR/fxsound-linux-ctl"

# AppStream metadata (recognised by App Center / software catalogues)
METADATA_DIR="$PREFIX/share/metainfo"
mkdir -p "$METADATA_DIR"
install -m 644 "$REPO_DIR/packaging/io.github.punkmaxxx.linuxfx.metainfo.xml" \
  "$METADATA_DIR/io.github.punkmaxxx.linuxfx.metainfo.xml"

# desktop entry
cat > "$DESKTOP_DIR/fxsound-linux.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=FxSound for Linux
GenericName=Audio Enhancer
Comment=System-wide equalizer, bass and clarity enhancement using FxSound's DSP on PipeWire
Exec=$BIN_DIR/fxsound-linux
Icon=fxsound-linux
Terminal=false
Categories=AudioVideo;Audio;Mixer;
Keywords=equalizer;eq;bass;audio;fxsound;pipewire;volume;
StartupNotify=false
StartupWMClass=fxsound-linux
EOF

# filter-chain config + systemd user unit (written with installed plugin path)
FXSOUND_PLUGIN="$APP_DIR/libfxsound_ladspa.so" PYTHONPATH="$APP_DIR" "$PYTHON" - <<'PYEOF'
from fxsound_linux.engine_ctl import write_filter_config, write_unit
conf = write_filter_config(force=True)
unit, _ = write_unit()
print("wrote", conf)
print("wrote", unit)
PYEOF

# remove the launcher-specific env var from the unit's perspective: unit itself runs pipewire directly
if command -v systemctl >/dev/null 2>&1; then
  systemctl --user daemon-reload 2>/dev/null || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true; fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then gtk-update-icon-cache -q -t "$ICON_BASE" 2>/dev/null || true; fi

echo
echo "Installed:"
echo "  GUI launcher : $BIN_DIR/fxsound-linux"
echo "  CLI          : $BIN_DIR/fxsound-linux-ctl"
echo "  Engine unit  : $SYSTEMD_USER_DIR/fxsound-engine.service (started on demand by the GUI)"
echo "  Config       : $CONFIG_DIR (settings.json, filter-chain.conf)"
echo
echo "Launch the app:  $BIN_DIR/fxsound-linux"
echo "Make sure $BIN_DIR is on your PATH (Ubuntu does this by default for ~/.local/bin)."
