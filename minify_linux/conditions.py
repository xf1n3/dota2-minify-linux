"""Environment checks: Dota running, compiler availability, tool downloads."""

import os
import shutil
import stat
import sys

import psutil

from core import base, constants, fs, log, mods_shared, output

workshop_installed = False
workshop_required_methods = ["styling.css", "xml.json", "files_uncompiled", "remap.json"]


def is_dota_running(text_tag, text_type):
    target = "dota2.exe" if base.is_win else "dota2"
    running = False
    try:
        running = any(p.info.get("name") == target for p in psutil.process_iter(attrs=["name"]))
    except Exception:
        running = False
    if running:
        output.add_text(text_tag, msg_type=text_type)
    return running


def is_compiler_found():
    """Detect whether workshop tools (resourcecompiler) are available."""
    global workshop_installed
    try:
        constants.recalc_rescomp_dirs()
    except Exception:
        pass
    workshop_installed = os.path.exists(constants.dota_resource_compiler_path)
    return workshop_installed


def _chmod_executable(path: str) -> None:
    try:
        if (base.is_linux or base.is_mac) and os.path.exists(path) and not os.access(path, os.X_OK):
            current = os.stat(path).st_mode
            os.chmod(path, current | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        pass


def resolve_dependencies():
    """Download ripgrep (and Source2Viewer-CLI when workshop tools exist) if missing."""
    if workshop_installed and not base.is_win and shutil.which("wine") is None:
        output.add_text("&error_wine_not_found_terminal", msg_type="error")
        return

    try:
        if workshop_installed:
            s2v_on_path = shutil.which(constants.s2v_executable)
            if s2v_on_path:
                constants.s2v_executable = s2v_on_path
            else:
                constants.s2v_executable = os.path.basename(constants.s2v_executable)
            if not os.path.exists(constants.s2v_executable):
                tag = output.add_text("&downloading_cli_terminal")
                zip_path = constants.s2v_latest.split("/")[-1]
                if fs.download_file(constants.s2v_latest, zip_path, tag, retries=3):
                    output.add_text("&downloaded_cli_terminal", zip_path)
                    if fs.extract_archive(zip_path, "."):
                        fs.remove_path(zip_path)
                        output.add_text("&extracted_cli_terminal", zip_path)
                        constants.s2v_executable = os.path.basename(constants.s2v_executable)
                        _chmod_executable(constants.s2v_executable)
                else:
                    raise RuntimeError(f"Failed to download {constants.s2v_latest}")

        rg_on_path = shutil.which(constants.rg_executable)
        if rg_on_path:
            constants.rg_executable = rg_on_path
            constants.rg_exec_path = rg_on_path
        else:
            constants.rg_executable = os.path.basename(constants.rg_executable)
            if not os.path.exists(constants.rg_executable):
                tag = output.add_text("&downloading_ripgrep_terminal")
                archive_path = constants.rg_latest.split("/")[-1]
                archive_name = archive_path[:-4] if archive_path.endswith(".zip") else archive_path[:-7]
                if fs.download_file(constants.rg_latest, archive_path, tag, retries=3):
                    output.add_text("&downloaded_cli_terminal", archive_path)
                    rg_binary_name = os.path.basename(constants.rg_executable)
                    success = fs.extract_archive(archive_path, ".", f"{archive_name}/{rg_binary_name}")
                    if success:
                        fs.move_path(os.path.join(archive_name, rg_binary_name), rg_binary_name)
                        fs.remove_path(archive_path, archive_name)
                        output.add_text("&extracted_cli_terminal", archive_path)
                        constants.rg_executable = rg_binary_name
                        _chmod_executable(constants.rg_executable)
                else:
                    raise RuntimeError(f"Failed to download {constants.rg_latest}")
            constants.rg_exec_path = os.path.join(".", constants.rg_executable)

        constants.s2v_exec_path = (
            constants.s2v_executable
            if os.path.isabs(constants.s2v_executable)
            else os.path.join(".", constants.s2v_executable)
        )
        constants.rg_exec_path = (
            constants.rg_executable
            if os.path.isabs(constants.rg_executable)
            else os.path.join(os.path.abspath(constants.rg_executable))
        )
        # re-check through the normal path
        check_binaries()
    except Exception:
        log.write_crashlog()
        output.add_text("&failed_download", 3, msg_type="error")
        output.add_text("&connection_error", msg_type="error")
        output.add_text(f"ripgrep: {constants.rg_latest}", msg_type="warning")
        if workshop_installed:
            output.add_text(f"Source2Viewer: {constants.s2v_latest}", msg_type="warning")
        return


def check_binaries():
    """Return True when all required external binaries are available."""
    if workshop_installed:
        s2v_on_path = shutil.which(constants.s2v_executable)
        if not os.path.exists(constants.s2v_executable) and not s2v_on_path:
            return False
        if s2v_on_path and not os.path.isabs(constants.s2v_executable):
            constants.s2v_executable = s2v_on_path
            constants.s2v_exec_path = s2v_on_path
        elif os.path.isabs(constants.s2v_executable):
            constants.s2v_exec_path = constants.s2v_executable
        else:
            constants.s2v_exec_path = os.path.join(os.path.abspath(constants.s2v_executable))

    rg_on_path = shutil.which(constants.rg_executable)
    if not os.path.exists(constants.rg_executable) and not rg_on_path:
        return False
    if rg_on_path:
        if not os.path.isabs(constants.rg_executable):
            constants.rg_executable = rg_on_path
        constants.rg_exec_path = rg_on_path
    elif os.path.isabs(constants.rg_executable):
        constants.rg_exec_path = constants.rg_executable
    else:
        constants.rg_exec_path = os.path.abspath(constants.rg_executable)
    return True


def is_workshop_required_mod(mod_path: str, manifest: dict | None = None) -> bool:
    if manifest is None:
        from patch import manifest_utils

        manifest = manifest_utils.get_mod(mod_path)
    if manifest.get("skip_workshop_check"):
        return False
    for method_path in workshop_required_methods:
        if os.path.exists(os.path.join(mod_path, method_path)):
            return True
    return False


def disable_workshop_mods():
    if not workshop_installed:
        from patch import manifest_utils

        for folder in list(constants.mods_with_order):
            mod_path = os.path.join(base.mods_dir, folder)
            manifest = manifest_utils.get_mod(mod_path)
            if is_workshop_required_mod(mod_path, manifest):
                mods_shared.set_state(folder, False)
