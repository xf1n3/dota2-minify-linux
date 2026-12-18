"""Crash logs, warnings and debug zip creation."""

import json
import os
import platform
import shutil
import subprocess
import time
import traceback
import zipfile

import psutil

from core import base, output, utils


def write_crashlog(header=None, exc_type=None, exc_value=None, exc_traceback=None, handled=True):
    path = base.log_crashlog if handled else base.log_unhandled
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with utils.open_utf8R(path, "w") as file:
        if handled:
            if header:
                file.write(f"{header}\n\n{traceback.format_exc()}")
            else:
                file.write(traceback.format_exc())
        else:
            file.write("".join(traceback.format_exception(exc_type, exc_value, exc_traceback)))

    if base.FROZEN and handled:
        try:
            create_debug_zip()
        except Exception:
            pass


def write_warning(header=None, *args, **kwargs):
    os.makedirs(os.path.dirname(base.log_warnings), exist_ok=True)
    if not os.path.exists(base.log_warnings):
        with utils.open_utf8R(base.log_warnings, "w"):
            pass

    exc = traceback.format_exc()
    if "NoneType: None" in exc and header is None:
        return

    with utils.open_utf8R(base.log_warnings, "a") as file:
        if "NoneType: None" not in exc:
            console_message = f"{header}\n\n{exc}" if header else exc
        else:
            console_message = f"{header}"
        file.write(f"{console_message}\n{'-' * 50}\n\n")

    if console_message:
        output.add_text(console_message, *args, msg_type="warning", **kwargs)


def unhandled_handler(handled=False):
    def handler(exc_type, exc_value, exc_traceback):
        return write_crashlog(
            handled=handled,
            exc_type=exc_type,
            exc_value=exc_value,
            exc_traceback=exc_traceback,
        )

    return handler


# --------------------------------------------------------------------------- #
# diagnostics for debug zips (Linux-first)
# --------------------------------------------------------------------------- #
def _human_bytes(value) -> str:
    try:
        value = float(value)
    except (TypeError, ValueError):
        return "unknown"
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if abs(value) < 1024 or unit == "TiB":
            return f"{int(value)} B" if unit == "B" else f"{value:.2f} {unit}"
        value /= 1024
    return "unknown"


def _os_release() -> str:
    try:
        with open("/etc/os-release", encoding="utf-8") as f:
            for line in f:
                if line.startswith("PRETTY_NAME="):
                    return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return f"{platform.system()} {platform.release()}"


def _cpu_model() -> str:
    try:
        with open("/proc/cpuinfo", encoding="utf-8", errors="replace") as f:
            for line in f:
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine() or "unknown"


def _gpu_models() -> list[str]:
    models = []
    try:
        result = subprocess.run(
            ["lspci"], capture_output=True, text=True, timeout=5, check=False
        )
        for line in result.stdout.splitlines():
            lowered = line.lower()
            if any(tag in lowered for tag in ("vga", "3d controller", "display controller")):
                models.append(line.split(": ", 1)[-1].strip())
    except Exception:
        pass
    return models


def _system_section() -> list[str]:
    return [
        "=== OS ===",
        f"distro: {_os_release()}",
        f"system: {platform.system() or 'unknown'}",
        f"release: {platform.release() or 'unknown'}",
        f"kernel: {platform.version() or 'unknown'}",
        f"machine: {platform.machine() or 'unknown'}",
        f"architecture: {platform.architecture()[0] or 'unknown'}",
        f"session: {os.environ.get('XDG_SESSION_TYPE', 'unknown')}",
        f"desktop: {os.environ.get('XDG_CURRENT_DESKTOP', 'unknown')}",
    ]


def _cpu_section() -> list[str]:
    return ["=== CPU ===", f"model: {_cpu_model()}", f"cores: {psutil.cpu_count(logical=True)}"]


def _gpu_section() -> list[str]:
    lines = ["=== GPU ==="]
    models = _gpu_models()
    if not models:
        lines.append("(none found)")
    for index, model in enumerate(models):
        lines.append(f"[{index}] {model}")
    return lines


def _ram_section() -> list[str]:
    lines = ["=== RAM ==="]
    try:
        lines.append(f"total: {_human_bytes(psutil.virtual_memory().total)}")
    except Exception:
        lines.append("total: unknown")
    return lines


def _tools_section() -> list[str]:
    import shutil as _shutil

    def _ver(cmd: list[str]) -> str:
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=5, check=False)
            return (res.stdout or res.stderr).strip().splitlines()[0] if (res.stdout or res.stderr).strip() else "?"
        except Exception:
            return "not found"

    return [
        "=== Tools ===",
        f"wine: {_ver(['wine', '--version'])}",
        f"wine binary: {_shutil.which('wine') or 'not found'}",
        f"ripgrep: {_ver(['rg', '--version'])}",
        f"image magick: {_shutil.which('magick') or 'not found'}",
        f"ffmpeg: {_shutil.which('ffmpeg') or 'not found'}",
        f"zenity: {_shutil.which('zenity') or 'not found'}",
        f"chromium: {_shutil.which('chromium') or _shutil.which('google-chrome') or 'not found'}",
        f"dota running: {any(p.info.get('name') in ('dota2', 'dota2.exe') for p in psutil.process_iter(attrs=['name']))}",
        f"steam root: {getattr(__import__('core.steam', fromlist=['ROOT']), 'ROOT', '') or 'not found'}",
        f"steam library: {getattr(__import__('core.steam', fromlist=['LIBRARY']), 'LIBRARY', '') or 'not found'}",
        f"headless: {base.HEADLESS}",
        f"frozen: {base.FROZEN}",
    ]


def build_diagnostics() -> str:
    lines = [f"app: {base.APP_NAME}", f"version: {base.VERSION}", ""]
    for section in (_system_section, _cpu_section, _gpu_section, _ram_section, _tools_section):
        try:
            lines.extend(section())
        except Exception as error:
            lines.append(f"(section failed: {error})")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def create_debug_zip():
    import ui

    from core import config, fs

    timestamp = time.strftime("%Y%m%d-%H%M%S")
    zip_filename = f"dota2-minify-linux_debug_{timestamp}.zip"
    zip_path = os.path.join(base.base_dir, zip_filename)

    files_to_include = [base.main_config_file_dir, base.mods_config_dir]
    if os.path.exists(base.logs_dir):
        for name in os.listdir(base.logs_dir):
            full = os.path.join(base.logs_dir, name)
            if os.path.isfile(full):
                files_to_include.append(full)
    if os.path.exists(base.states_file_dir):
        files_to_include.append(base.states_file_dir)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        zipf.writestr("diag.txt", build_diagnostics())
        for file_path in files_to_include:
            if os.path.exists(file_path):
                arcname = os.path.relpath(file_path, base.base_dir)
                zipf.write(file_path, arcname)

    show_alert = False
    if not base.HEADLESS:
        try:
            import webview

            show_alert = bool(webview.windows)
        except Exception:
            show_alert = False
    if show_alert:
        try:
            ui.alert("&heeeeeeeeeeeeeelp", zip_filename)
        except Exception:
            output.add_text("&heeeeeeeeeeeeeelp", zip_filename)
    else:
        output.add_text("&heeeeeeeeeeeeeelp", zip_filename)
    with utils.try_pass():
        fs.open_thing(base.base_dir)
    return zip_filename
