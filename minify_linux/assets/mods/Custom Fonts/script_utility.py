"""Button handler: pick a custom .ttf/.otf font file."""

import os
import shutil

import ui
from core import base, fs, utils


def select_font():
    file_path = ui.pick_file("Choose custom font file", ("Font files (*.ttf;*.otf)", "All files (*.*)"))
    if not file_path:
        return
    ext = os.path.splitext(file_path)[1].lower()
    if ext not in (".ttf", ".otf"):
        ui.alert(
            f"Unsupported format: pick a TrueType or OpenType font (.ttf, .otf). Detected: {ext}",
            msg_type="error",
        )
        return
    fs.create_dirs(base.config_dir)
    for old_ext in (".ttf", ".otf"):
        old = os.path.join(base.config_dir, f"font{old_ext}")
        if os.path.exists(old):
            with utils.try_pass():
                fs.remove_path(old)
    dest = os.path.join(base.config_dir, f"font{ext}")
    shutil.copy2(file_path, dest)
    ui.alert(f"Font copied to {os.path.basename(dest)}. Apply the patch to use it.", msg_type="success")
