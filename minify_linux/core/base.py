"""Constants and paths that almost never change during a session."""

import getpass
import os
import platform
import sys

APP_NAME = "dota2-minify-linux"
VERSION = "2.0.2"
TITLE = f"{APP_NAME} {VERSION}"

OS = platform.system()
MACHINE = platform.machine().lower()
ARCHITECTURE = platform.architecture()[0]

is_win = OS == "Windows"
is_linux = OS == "Linux"
is_mac = OS == "Darwin"

#: True when the package is not running from a source checkout (wheel / AUR install).
_repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FROZEN = bool(getattr(sys, "frozen", False)) or not os.path.isfile(os.path.join(_repo_root, "pyproject.toml"))
INSTALLED = FROZEN
HEADLESS = True

OWNER = "xf1n3"
REPO = "dota2-minify-linux"
UPSTREAM_OWNER = "Egezenn"
UPSTREAM_REPO = "dota2-minify"

if is_linux:
    # Arch + Wayland: force X11 GTK backend and disable the DMA-BUF renderer
    # unless the user already chose something explicit.
    if os.environ.get("WAYLAND_DISPLAY") or os.environ.get("XDG_SESSION_TYPE") == "wayland":
        os.environ.setdefault("GDK_BACKEND", "x11")
        os.environ.setdefault("WEBKIT_DISABLE_DMABUF_RENDERER", "1")

    DOTA_EXECUTABLE_PATH = os.path.join(
        "steamapps", "common", "dota 2 beta", "game", "bin", "linuxsteamrt64", "dota2"
    )
    DOTA_EXECUTABLE_PATH_FALLBACK = DOTA_EXECUTABLE_PATH
    _user = getpass.getuser()
    STEAM_DEFAULT_INSTALLATION_PATHS = [
        os.path.join(os.path.expanduser("~"), ".local", "share", "Steam"),
        os.path.join(os.path.expanduser("~"), ".steam", "steam"),
        os.path.join(os.path.expanduser("~"), ".var", "app", "com.valvesoftware.Steam", ".local", "share", "Steam"),
        os.path.join("/", "home", _user, ".local", "share", "Steam"),
    ]
    STEAM_DEFAULT_INSTALLATION_PATH = STEAM_DEFAULT_INSTALLATION_PATHS[0]
    DOTA_TOOLS_EXECUTABLE_PATH = os.path.join(
        "steamapps", "common", "dota 2 beta", "game", "bin", "win64", "dota2cfg.exe"
    )
elif is_mac:
    DOTA_EXECUTABLE_PATH = os.path.join(
        "steamapps", "common", "dota 2 beta", "game", "bin", "osx64", "dota2.app", "Contents", "MacOS", "dota2"
    )
    DOTA_EXECUTABLE_PATH_FALLBACK = DOTA_EXECUTABLE_PATH
    STEAM_DEFAULT_INSTALLATION_PATH = os.path.join(
        os.path.expanduser("~"), "Library", "Application Support", "Steam"
    )
    STEAM_DEFAULT_INSTALLATION_PATHS = [STEAM_DEFAULT_INSTALLATION_PATH]
    DOTA_TOOLS_EXECUTABLE_PATH = os.path.join(
        "steamapps", "common", "dota 2 beta", "game", "bin", "win64", "dota2cfg.exe"
    )
else:
    DOTA_EXECUTABLE_PATH = os.path.join("steamapps", "common", "dota 2 beta", "game", "bin", "win64", "dota2.exe")
    DOTA_EXECUTABLE_PATH_FALLBACK = os.path.join(
        "steamapps", "common", "dota 2 beta", "game", "bin", "linuxsteamrt64", "dota2"
    )
    STEAM_DEFAULT_INSTALLATION_PATH = os.path.join("C:\\", "Program Files (x86)", "Steam")
    STEAM_DEFAULT_INSTALLATION_PATHS = [STEAM_DEFAULT_INSTALLATION_PATH]
    DOTA_TOOLS_EXECUTABLE_PATH = os.path.join(
        "steamapps", "common", "dota 2 beta", "game", "bin", "win64", "dota2cfg.exe"
    )

STEAM_DOTA_ID = "570"


def _resolve_data_home() -> str:
    override = os.environ.get("D2ML_HOME")
    if override:
        return os.path.abspath(os.path.expanduser(override))
    xdg_data = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(xdg_data, APP_NAME)


# --- bundled, read-only application assets ---------------------------------
package_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
assets_dir = os.path.join(package_dir, "assets")
web_dir = os.path.join(assets_dir, "web")
dist_index = os.path.join(web_dir, "index.html")
locales_dir = os.path.join(assets_dir, "locales")
bin_dir = os.path.join(assets_dir, "bin")
bundle_bin_dir = bin_dir
blank_files_dir = os.path.join(bin_dir, "blank-files")
img_dir = os.path.join(bin_dir, "images")
favicon_file = os.path.join(img_dir, "favicon.ico")
favicon_png = os.path.join(img_dir, "favicon.png")
logo_file = os.path.join(img_dir, "logo.png")
icon_file = os.path.join(img_dir, "icon.png")
settings_file_dir = os.path.join(bin_dir, "settings.json")
sounds_dir = os.path.join(bin_dir, "sounds")
builtin_mods_dir = os.path.join(assets_dir, "mods")
builtin_themes_dir = os.path.join(assets_dir, "themes")
builtin_plugins_dir = os.path.join(package_dir, "plugins")

# --- writable data home (~/.local/share/dota2-minify-linux) ----------------
base_dir = _resolve_data_home()
config_dir = os.path.join(base_dir, "config")
cache_dir = os.path.join(base_dir, "cache")
logs_dir = os.path.join(base_dir, "logs")
mods_dir = os.path.join(base_dir, "mods")
plugins_dir = os.path.join(base_dir, "plugins")
themes_dir = os.path.join(base_dir, "themes")
backup_dir = os.path.join(base_dir, "backup")

# legacy relative names kept for mod scripts that expect them after chdir(base_dir)
build_dir = "vpk_build"
replace_dir = "vpk_replace"
merge_dir = "vpk_merge"

# --- logs -------------------------------------------------------------------
log_crashlog = os.path.join(logs_dir, "crashlog.txt")
log_warnings = os.path.join(logs_dir, "warnings.txt")
log_unhandled = os.path.join(logs_dir, "unhandled.txt")
log_s2v = os.path.join(logs_dir, "Source2Viewer-CLI.txt")
log_rescomp = os.path.join(logs_dir, "resourcecompiler.txt")

# --- cache ------------------------------------------------------------------
dota_steam_inf_cache = os.path.join(cache_dir, "steam.inf")
states_file_dir = os.path.join(cache_dir, "states.json")
gamepakcontents_file_dir = os.path.join(cache_dir, "gamepakcontents.txt")

# --- config -----------------------------------------------------------------
rescomp_override_dir = os.path.join(config_dir, "rescomproot")
main_config_file_dir = os.path.join(config_dir, "minify_config.json")
mods_config_dir = os.path.join(config_dir, "mods.json")

# --- links ------------------------------------------------------------------
discord = "https://github.com/xf1n3/dota2-minify-linux/discussions"
telegram = "https://github.com/xf1n3/dota2-minify-linux/issues"
github = f"https://github.com/{OWNER}/{REPO}"
github_latest = github + "/releases/latest"
github_io = github
docs_url = github + "#readme"
upstream = f"https://github.com/{UPSTREAM_OWNER}/{UPSTREAM_REPO}"
