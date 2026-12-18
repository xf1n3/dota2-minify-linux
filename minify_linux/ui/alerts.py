"""User-facing alert helper supporting pywebview, zenity and tkinter."""

import json
import os
import shutil
import subprocess

from core import localization, output, utils


def alert(text_or_id, *args, msg_type="info", title=None, **kwargs):
    text = text_or_id
    if isinstance(text_or_id, str) and text_or_id.startswith("&"):
        text = localization.localization_dict.get(text_or_id.replace("&", "", 1), text_or_id)
    if args and isinstance(text, str):
        try:
            text = text.format(*args)
        except (IndexError, KeyError, ValueError):
            pass
    title = title or ("Error" if msg_type == "error" else "Warning" if msg_type == "warning" else "Notice")
    output.add_text(text_or_id, *args, msg_type=msg_type, **kwargs)

    with utils.try_pass():
        import webview

        if webview.windows:
            window = webview.windows[0]
            formatted = f"[{title}] {text}"
            window.evaluate_js(f"alert({json.dumps(formatted)});")
            return

    if os.environ.get("D2ML_NO_DIALOGS") != "1" and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        if shutil.which("zenity"):
            flag = "--error" if msg_type == "error" else "--warning" if msg_type == "warning" else "--info"
            try:
                subprocess.run(["zenity", flag, f"--title={title}", f"--text={text}"], timeout=3600, check=False)
                return
            except Exception:
                pass
        root = None
        with utils.try_pass():
            import tkinter as tk
            from tkinter import messagebox

            root = tk.Tk()
            root.withdraw()
            root.wm_attributes("-topmost", 1)
            if msg_type == "error":
                messagebox.showerror(title, text)
            elif msg_type == "warning":
                messagebox.showwarning(title, text)
            else:
                messagebox.showinfo(title, text)
        if root is not None:
            with utils.try_pass():
                root.destroy()
