"""Assorted helpers shared across the app and mod scripts."""

import builtins
import contextlib
import functools
import hashlib
import json
import os
import re
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import IO, Any

from core import base, fs

_real_open = builtins.open


# --------------------------------------------------------------------------- #
# state file (cache/states.json)
# --------------------------------------------------------------------------- #
def read_states() -> dict:
    if os.path.exists(base.states_file_dir):
        try:
            with open_utf8R(base.states_file_dir) as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def write_states(states_or_key: dict | str, value: Any = None) -> None:
    states = read_states()
    if isinstance(states_or_key, dict):
        states.update(states_or_key)
    elif isinstance(states_or_key, str):
        states[states_or_key] = value
    fs.create_dirs(base.cache_dir)
    with open_utf8R(base.states_file_dir, "w") as f:
        json.dump(states, f, indent=2)


def get_state(mod_name: str, key: str, default=None):
    states = read_states()
    mod_data = states.get(mod_name, {})
    if not isinstance(mod_data, dict):
        mod_data = {}
    if key not in mod_data and default is not None:
        mod_data[key] = default
        write_states(mod_name, mod_data)
    return mod_data.get(key, default)


def set_state(mod_name: str, key: str, value) -> None:
    states = read_states()
    mod_data = states.get(mod_name)
    if not isinstance(mod_data, dict):
        mod_data = {}
    mod_data[key] = value
    write_states(mod_name, mod_data)


def ignore_if_headless(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        if base.HEADLESS:
            return None
        return func(*args, **kwargs)

    return wrapper


@contextlib.contextmanager
def try_pass():
    try:
        yield
    except Exception:
        pass


def open_utf8(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> IO[Any]:
    if "b" not in mode:
        kwargs.setdefault("encoding", "utf-8")
    return _real_open(file, mode, *args, **kwargs)


def open_utf8R(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> IO[Any]:
    if "b" not in mode:
        kwargs.setdefault("encoding", "utf-8")
        kwargs.setdefault("errors", "replace")
    return _real_open(file, mode, *args, **kwargs)


# --------------------------------------------------------------------------- #
# colour helpers
# --------------------------------------------------------------------------- #
def hex_to_rgba(hex_str):
    try:
        hex_str = hex_str.lstrip("#")
        if len(hex_str) == 6:
            hex_str += "FF"
        elif len(hex_str) != 8:
            return [255, 255, 255, 255]
        return [int(hex_str[i : i + 2], 16) for i in (0, 2, 4, 6)]
    except (ValueError, IndexError, AttributeError):
        return [255, 255, 255, 255]


def rgba_to_hex(rgba):
    try:
        return "#{:02x}{:02x}{:02x}{:02x}".format(
            int(max(0, min(255, rgba[0]))),
            int(max(0, min(255, rgba[1]))),
            int(max(0, min(255, rgba[2]))),
            int(max(0, min(255, rgba[3]))),
        )
    except (TypeError, IndexError, ValueError):
        return "#ffffffff"


def parse_color(val):
    if isinstance(val, list):
        return val
    return hex_to_rgba(val if val and isinstance(val, str) else "#ffffffff")


# --------------------------------------------------------------------------- #
# system / fonts
# --------------------------------------------------------------------------- #
def setup_system():
    import sys

    import conditions
    import helper
    from core import localization, log, migrations

    sys.excepthook = log.unhandled_handler()
    localization.load_headless()
    conditions.is_dota_running("&error_please_close_dota_terminal", "error")
    if not conditions.is_compiler_found() and not base.HEADLESS:
        from core import output

        output.add_text("&error_no_workshop_tools_found_terminal", msg_type="warning")
    conditions.disable_workshop_mods()

    if base.HEADLESS:
        conditions.resolve_dependencies()

    try:
        import plugins

        plugins.initialize()
    except (ImportError, ModuleNotFoundError):
        pass

    try:
        migrations.Migrations()
    except Exception:
        log.write_warning("Migration step failed")

    helper.bulk_exec_script("initial", False)


def sanitize_win_path(name):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).rstrip(" .") or uuid.uuid4().hex[:8]


def _find_font_linux(font_name: str) -> str | None:
    try:
        res = subprocess.run(["fc-match", "-f", "%{file}", font_name], capture_output=True, text=True, check=True)
        path = res.stdout.strip()
        if path and os.path.exists(path):
            return path
    except Exception:
        pass
    return None


def _normalize_filename(filename: str) -> str:
    stem = os.path.splitext(filename)[0]
    return stem.lower().replace(" ", "").replace("-", "").replace("_", "")


def find_system_font(font_name: str) -> str | None:
    normalized = font_name.lower().replace(" ", "").replace("-", "").replace("_", "")
    if not normalized:
        return None

    if base.is_win:
        windir = os.environ.get("windir", "C:\\Windows")
        font_dirs = [os.path.join(windir, "Fonts")]
    elif base.is_linux:
        result = _find_font_linux(font_name)
        if result:
            return result
        font_dirs = [
            "/usr/share/fonts",
            "/usr/local/share/fonts",
            os.path.expanduser("~/.fonts"),
            os.path.expanduser("~/.local/share/fonts"),
        ]
    elif base.is_mac:
        font_dirs = ["/System/Library/Fonts", "/Library/Fonts", os.path.expanduser("~/Library/Fonts")]
    else:
        return None

    for d in font_dirs:
        if not os.path.exists(d):
            continue
        for root, _, files in os.walk(d):
            for f in files:
                if f.lower().endswith((".ttf", ".otf")) and normalized in _normalize_filename(f):
                    return os.path.join(root, f)
    return None


def path_to_uri(file_path: str | Path) -> str:
    """Convert a local file path to a file:// URI."""
    return Path(file_path).resolve().as_uri()


# --------------------------------------------------------------------------- #
# built-in data sync
# --------------------------------------------------------------------------- #
def _copy_missing_tree(src_root: str, dst_root: str) -> None:
    """Copy files from src_root to dst_root only when the destination is missing."""
    if not os.path.isdir(src_root):
        return
    for current, dirs, files in os.walk(src_root):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git")]
        rel = os.path.relpath(current, src_root)
        target_dir = dst_root if rel == "." else os.path.join(dst_root, rel)
        os.makedirs(target_dir, exist_ok=True)
        for name in files:
            if name.endswith((".pyc", ".pyo")):
                continue
            dst_file = os.path.join(target_dir, name)
            if not os.path.exists(dst_file):
                shutil.copy2(os.path.join(current, name), dst_file)


def _copy_overwrite_tree(src_root: str, dst_root: str, patterns: tuple[str, ...]) -> None:
    """Copy files matching simple directory names / suffixes; always overwrite."""
    if not os.path.isdir(src_root):
        return
    for current, dirs, files in os.walk(src_root):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git")]
        rel = os.path.relpath(current, src_root)
        target_dir = dst_root if rel == "." else os.path.join(dst_root, rel)
        os.makedirs(target_dir, exist_ok=True)
        for name in files:
            rel_path = os.path.join(rel, name).replace("\\", "/")
            if patterns and not any(rel_path == p or rel_path.startswith(p.rstrip("/") + "/") for p in patterns):
                continue
            dst_file = os.path.join(target_dir, name)
            os.makedirs(os.path.dirname(dst_file), exist_ok=True)
            shutil.copy2(os.path.join(current, name), dst_file)


# Built-in mod files that were fixed in later releases. Existing installs keep
# user edits, so upgrade a file only when it still matches a previously shipped
# version byte-for-byte.
_BUILTIN_MOD_UPGRADES = {
    "Minify Base Attacks/blacklist.txt": {
        "9806b04327bab5531753a6c20c2e4221525fa52e54373a00c6ebc4fd664d0b89",
    },
    "Minify Base Attacks/notes.md": {
        "91727afd6f867afaae6eda45f7f189ed22f3b1365358f49835e9444b3edd9e77",
    },
    "Minify Spells & Items/blacklist.txt": {
        "9dc2d1ff97c84b474aa0862235dcd4045e3001069d6c3ab3aecc484a69ed33ea",
    },
    "Minify Spells & Items/notes.md": {
        "b7c2c3fab1afaf3db9f38a81a1f7fd2032de446b4a3a14c2271727bf39164718",
    },
    "Remove Foliage/blacklist.txt": {
        "bbf46eb8c27ec00cd77d1df216a7b3658ea44dee984402e3e0b534099831bf56",
    },
    "Remove Foliage/notes.md": {
        "c1399b94ed0a6d203a3d5fb7f92cbc5f1d5fd4d02ceb7bffe959087fae123db5",
    },
}


def _upgrade_builtin_mod_files() -> None:
    for relative_path, old_hashes in _BUILTIN_MOD_UPGRADES.items():
        source = os.path.join(base.builtin_mods_dir, relative_path)
        destination = os.path.join(base.mods_dir, relative_path)
        if not os.path.isfile(source) or not os.path.isfile(destination):
            continue
        try:
            with open(destination, "rb") as handle:
                digest = hashlib.sha256(handle.read()).hexdigest()
        except OSError:
            continue
        if digest in old_hashes:
            shutil.copy2(source, destination)


def sync_builtin_assets() -> None:
    """Seed the writable data home with bundled mods, themes and plugin assets.

    - Mods: only missing files are copied, so user edits and generated assets survive upgrades.
    - Themes (light.css, dark.css): overwritten with the bundled versions.
    - Built-in plugins: manifest/locales/ui are refreshed from the package.
    """
    fs.create_dirs(
        base.config_dir,
        base.cache_dir,
        base.logs_dir,
        base.mods_dir,
        base.plugins_dir,
        base.themes_dir,
        base.backup_dir,
    )
    _copy_missing_tree(base.builtin_mods_dir, base.mods_dir)
    _upgrade_builtin_mod_files()
    _copy_missing_tree(base.builtin_themes_dir, base.themes_dir)

    for folder in sorted(os.listdir(base.builtin_themes_dir)) if os.path.isdir(base.builtin_themes_dir) else []:
        src = os.path.join(base.builtin_themes_dir, folder)
        if os.path.isfile(src) and folder.lower().endswith(".css"):
            shutil.copy2(src, os.path.join(base.themes_dir, folder))

    if os.path.isdir(base.builtin_plugins_dir):
        for entry in sorted(os.listdir(base.builtin_plugins_dir)):
            if entry.startswith((".", "_", "__")):
                continue
            src_plugin = os.path.join(base.builtin_plugins_dir, entry)
            manifest = os.path.join(src_plugin, "manifest.json")
            if not os.path.isdir(src_plugin) or not os.path.isfile(manifest):
                continue
            dst_plugin = os.path.join(base.plugins_dir, entry)
            fs.create_dirs(dst_plugin)
            for item in ("manifest.json", "locales", "ui"):
                item_src = os.path.join(src_plugin, item)
                if os.path.isdir(item_src):
                    _copy_overwrite_tree(item_src, os.path.join(dst_plugin, item), ())
                elif os.path.isfile(item_src):
                    os.makedirs(os.path.dirname(os.path.join(dst_plugin, item)), exist_ok=True)
                    shutil.copy2(item_src, os.path.join(dst_plugin, item))


def prepare_home(sync: bool = True) -> None:
    """Create the data directories, switch cwd to them and seed built-ins."""
    fs.create_dirs(
        base.base_dir,
        base.config_dir,
        base.cache_dir,
        base.logs_dir,
        base.mods_dir,
        base.plugins_dir,
        base.themes_dir,
        base.backup_dir,
    )
    os.chdir(base.base_dir)
    if sync:
        sync_builtin_assets()
