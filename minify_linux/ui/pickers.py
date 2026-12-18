"""Native file/folder pickers with pywebview, zenity, kdialog and tkinter fallbacks."""

import os
import re
import shutil
import subprocess

from core import utils


def _has_display() -> bool:
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) and os.environ.get("D2ML_NO_DIALOGS") != "1"


def _webview_window():
    try:
        import webview

        if webview.windows:
            return webview, webview.windows[0]
    except Exception:
        pass
    return None, None


def _zenity_filters(file_types) -> list[str]:
    filters = []
    for entry in file_types or ():
        patterns = []
        for match in re.findall(r"\(([^)]*)\)", str(entry)):
            for token in re.split(r"[;\s]+", match):
                token = token.strip()
                if token and token != "*.*":
                    patterns.append(token)
        if patterns:
            label = str(entry).split("(")[0].strip() or "Files"
            filters.append(f"{label} | {' '.join(patterns)}")
    filters.append("All files | *")
    return filters


def _zenity(args: list[str]) -> str | None:
    if not _has_display() or not shutil.which("zenity"):
        return None
    try:
        res = subprocess.run(["zenity", *args], capture_output=True, text=True, timeout=3600)
    except Exception:
        return None
    if res.returncode != 0:
        return None
    return res.stdout.strip("\n")


def _kdialog(args: list[str]) -> str | None:
    if not _has_display() or not shutil.which("kdialog"):
        return None
    try:
        res = subprocess.run(["kdialog", *args], capture_output=True, text=True, timeout=3600)
    except Exception:
        return None
    if res.returncode != 0:
        return None
    return res.stdout.strip("\n")


def _tk_root():
    if not _has_display():
        return None
    try:
        import tkinter as tk

        root = tk.Tk()
        root.withdraw()
        root.wm_attributes("-topmost", 1)
        return root
    except Exception:
        return None


def pick_file(title="Select File", file_types=(), initial_dir=None):
    """Open a dialog to select a single file."""
    initial_dir = initial_dir or os.getcwd()
    webview_mod, window = _webview_window()
    if window is not None:
        with utils.try_pass():
            result = window.create_file_dialog(
                dialog_type=webview_mod.FileDialog.OPEN,
                directory=initial_dir,
                allow_multiple=False,
                file_types=tuple(file_types or ()),
            )
            if result:
                return result[0] if isinstance(result, (list, tuple)) else result
    args = ["--file-selection", f"--title={title}", f"--filename={initial_dir.rstrip('/')}/"]
    for flt in _zenity_filters(file_types):
        args.append(f"--file-filter={flt}")
    result = _zenity(args)
    if result:
        return result
    result = _kdialog(["--getopenfilename", initial_dir, "*.png *.jpg *.jpeg *.webp *.ttf *.otf|Files", "--title", title])
    if result:
        return result
    root = _tk_root()
    if root is not None:
        try:
            from tkinter import filedialog

            path = filedialog.askopenfilename(title=title, initialdir=initial_dir)
            return path or None
        finally:
            root.destroy()
    return None


def pick_files(title="Select Files", file_types=(), initial_dir=None):
    """Open a dialog to select multiple files."""
    initial_dir = initial_dir or os.getcwd()
    webview_mod, window = _webview_window()
    if window is not None:
        with utils.try_pass():
            result = window.create_file_dialog(
                dialog_type=webview_mod.FileDialog.OPEN,
                directory=initial_dir,
                allow_multiple=True,
                file_types=tuple(file_types or ()),
            )
            if result:
                return list(result)
    args = [
        "--file-selection",
        "--multiple",
        "--separator=\n",
        f"--title={title}",
        f"--filename={initial_dir.rstrip('/')}/",
    ]
    for flt in _zenity_filters(file_types):
        args.append(f"--file-filter={flt}")
    result = _zenity(args)
    if result:
        return [line for line in result.splitlines() if line]
    root = _tk_root()
    if root is not None:
        try:
            from tkinter import filedialog

            files = filedialog.askopenfilenames(title=title, initialdir=initial_dir)
            return list(files) if files else []
        finally:
            root.destroy()
    return []


def pick_folder(title="Select Folder", initial_dir=None):
    """Open a dialog to select a directory."""
    initial_dir = initial_dir or os.getcwd()
    webview_mod, window = _webview_window()
    if window is not None:
        with utils.try_pass():
            result = window.create_file_dialog(
                dialog_type=webview_mod.FileDialog.FOLDER,
                directory=initial_dir,
            )
            if result:
                return result[0] if isinstance(result, (list, tuple)) else result
    result = _zenity(["--file-selection", "--directory", f"--title={title}", f"--filename={initial_dir.rstrip('/')}/"])
    if result:
        return result
    result = _kdialog(["--getexistingdirectory", initial_dir, "--title", title])
    if result:
        return result
    root = _tk_root()
    if root is not None:
        try:
            from tkinter import filedialog

            folder = filedialog.askdirectory(title=title, initialdir=initial_dir)
            return folder or None
        finally:
            root.destroy()
    return None


def pick_save_file(title="Save File", default_filename="", file_types=(), initial_dir=None):
    """Open a dialog to choose a save location."""
    initial_dir = initial_dir or os.getcwd()
    webview_mod, window = _webview_window()
    if window is not None:
        with utils.try_pass():
            result = window.create_file_dialog(
                dialog_type=webview_mod.FileDialog.SAVE,
                directory=initial_dir,
                save_filename=default_filename,
                file_types=tuple(file_types or ()),
            )
            if result:
                return result if isinstance(result, str) else result[0]
    target = os.path.join(initial_dir, default_filename) if default_filename else initial_dir
    result = _zenity(["--file-selection", "--save", "--confirm-overwrite", f"--title={title}", f"--filename={target}"])
    if result:
        return result
    root = _tk_root()
    if root is not None:
        try:
            from tkinter import filedialog

            path = filedialog.asksaveasfilename(title=title, initialfile=default_filename, initialdir=initial_dir)
            return path or None
        finally:
            root.destroy()
    return None
