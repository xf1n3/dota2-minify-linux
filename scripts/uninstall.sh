#!/usr/bin/env bash
# Removes the user-local installation created by scripts/install.sh.
# Pass --purge to also delete the app data (mods, config, cache, logs).
set -euo pipefail

DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
INSTALL_DIR="$DATA_HOME/dota2-minify-linux-app"
APP_DATA_DIR="$DATA_HOME/dota2-minify-linux"
BIN_DIR="$HOME/.local/bin"
DESKTOP_DIR="$DATA_HOME/applications"
ICON_DIR="$DATA_HOME/icons/hicolor/512x512/apps"

say() { printf '\033[1;35m==>\033[0m %s\n' "$*"; }

say "removing launcher, desktop entry and icon"
rm -f "$BIN_DIR/dota2-minify-linux" \
      "$DESKTOP_DIR/dota2-minify-linux.desktop" \
      "$ICON_DIR/dota2-minify-linux.png"

say "removing $INSTALL_DIR"
rm -rf "$INSTALL_DIR"

if [[ "${1:-}" == "--purge" ]]; then
  say "removing app data in $APP_DATA_DIR (config, mods, cache, logs)"
  rm -rf "$APP_DATA_DIR"
else
  say "kept your data in $APP_DATA_DIR (use --purge to delete it too)"
fi
