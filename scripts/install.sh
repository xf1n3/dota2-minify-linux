#!/usr/bin/env bash
# User-local installer for dota2-minify-linux on Arch Linux.
# Installs a private virtualenv under ~/.local/share/dota2-minify-linux-app,
# a launcher in ~/.local/bin and a desktop entry. Your data (mods, config,
# cache) stays in ~/.local/share/dota2-minify-linux.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
INSTALL_DIR="$DATA_HOME/dota2-minify-linux-app"
APP_DIR="$INSTALL_DIR/app"
VENV_DIR="$INSTALL_DIR/venv"
BIN_DIR="$HOME/.local/bin"
DESKTOP_DIR="$DATA_HOME/applications"
ICON_DIR="$DATA_HOME/icons/hicolor/512x512/apps"

say() { printf '\033[1;35m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33mwarning:\033[0m %s\n' "$*" >&2; }
die() { printf '\033[1;31merror:\033[0m %s\n' "$*" >&2; exit 1; }

[[ "$(uname -s)" == "Linux" ]] || warn "this installer is meant for Arch Linux"
command -v python3 >/dev/null 2>&1 || die "python3 is required. Install it with: sudo pacman -S python"

if command -v pacman >/dev/null 2>&1; then
  missing=()
  for pkg in python python-defusedxml python-psutil python-requests python-typer python-vdf \
             python-pywebview python-gobject python-cairo webkit2gtk-4.1 gtk3 ripgrep xdg-utils python-hatchling; do
    if ! pacman -Qq "$pkg" >/dev/null 2>&1; then
      missing+=("$pkg")
    fi
  done
  if ((${#missing[@]})); then
    warn "missing Arch packages: ${missing[*]}"
    echo "    install them first (recommended, works offline):"
    echo "    sudo pacman -S --needed ${missing[*]}"
    echo "    continuing; pip will try to download missing Python packages from PyPI..."
  fi
fi

say "copying the app to $APP_DIR"
mkdir -p "$INSTALL_DIR" "$BIN_DIR" "$DESKTOP_DIR" "$ICON_DIR"
rm -rf "$APP_DIR"
mkdir -p "$APP_DIR"
tar -C "$REPO" \
  --exclude=.git --exclude=.venv --exclude=node_modules --exclude=replica --exclude=dist \
  --exclude=__pycache__ --exclude=.pytest_cache --exclude=.ruff_cache \
  -cf - . | tar -C "$APP_DIR" -xf -

say "creating the virtualenv (system site packages enabled)"
rm -rf "$VENV_DIR"
python3 -m venv --system-site-packages "$VENV_DIR"
VENV_PY="$VENV_DIR/bin/python"

if "$VENV_PY" -c "import defusedxml, psutil, requests, typer, vdf, hatchling, webview" >/dev/null 2>&1; then
  say "installing package (offline, dependencies provided by pacman)"
  if "$VENV_PY" -m pip --version >/dev/null 2>&1; then
    "$VENV_PY" -m pip install --quiet --no-deps --no-build-isolation "$APP_DIR"
  elif command -v uv >/dev/null 2>&1; then
    uv pip install --python "$VENV_PY" --quiet --no-deps --no-build-isolation "$APP_DIR"
  else
    die "pip is not available in the virtualenv. Install python-pip (or uv) and rerun."
  fi
else
  say "installing package with pip (will fetch missing dependencies from PyPI)"
  "$VENV_PY" -m pip install --quiet --upgrade pip >/dev/null 2>&1 || true
  "$VENV_PY" -m pip install --quiet "$APP_DIR"
fi
if ! "$VENV_PY" -c "import webview" >/dev/null 2>&1; then
  say "installing pywebview for the native window"
  if "$VENV_PY" -m pip --version >/dev/null 2>&1; then
    "$VENV_PY" -m pip install --quiet pywebview || warn "could not install pywebview; the app will use the browser window fallback"
  elif command -v uv >/dev/null 2>&1; then
    uv pip install --python "$VENV_PY" --quiet pywebview || warn "could not install pywebview; the app will use the browser window fallback"
  fi
fi

say "installing the launcher and desktop entry"
cat > "$BIN_DIR/dota2-minify-linux" <<WRAPPER
#!/usr/bin/env bash
exec "$VENV_PY" -m minify_linux "\$@"
WRAPPER
chmod +x "$BIN_DIR/dota2-minify-linux"
install -Dm644 "$APP_DIR/packaging/dota2-minify-linux.png" "$ICON_DIR/dota2-minify-linux.png"
cat > "$DESKTOP_DIR/dota2-minify-linux.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=dota2-minify-linux
Comment=Dota 2 mod patcher & toolkit for Arch Linux
Exec=$BIN_DIR/dota2-minify-linux
Icon=$ICON_DIR/dota2-minify-linux.png
Terminal=false
Categories=Game;Utility;
Keywords=dota2;mods;vpk;patcher;minify;linux;
StartupNotify=true
DESKTOP
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true

# optional packages hint
for opt in wine ffmpeg magick zenity chromium; do
  command -v "$opt" >/dev/null 2>&1 || warn "optional tool '$opt' not found (see README for what it enables)"
done

say "done. Run: dota2-minify-linux"
case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) warn "$BIN_DIR is not in your PATH. Add this to ~/.bashrc / ~/.zshrc:"
     echo '    export PATH="$HOME/.local/bin:$PATH"' ;;
esac
say "data (mods, config, cache, logs) lives in $DATA_HOME/dota2-minify-linux"
say "run 'dota2-minify-linux doctor' to check Steam, Dota 2 and tools"
