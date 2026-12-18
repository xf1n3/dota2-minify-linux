"""Button handler: pick a custom main-menu background image."""

import os
import shutil

import ui
from core import base, fs, utils


def select_background():
    title = "Choose background image"
    file_types = ("Image files (*.png;*.jpg;*.jpeg;*.webp)", "All files (*.*)")
    file_path = ui.pick_file(title, file_types)
    if not file_path:
        return
    actual_ext = fs.get_file_type(file_path)
    if actual_ext == ".jpeg":
        actual_ext = ".jpg"
    allowed = [".png", ".jpg", ".webp"]
    if not actual_ext or actual_ext not in allowed:
        ui.alert(
            f"Unsupported image format (detected: {actual_ext}). Pick a PNG, JPG or WebP file.",
            msg_type="error",
        )
        return

    fs.create_dirs(base.config_dir)
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        old = os.path.join(base.config_dir, f"background{ext}")
        if os.path.exists(old):
            with utils.try_pass():
                fs.remove_path(old)
    dest = os.path.join(base.config_dir, f"background{actual_ext}")
    shutil.copy2(file_path, dest)
    ui.alert(f"Background image saved as {os.path.basename(dest)}. Apply the patch to see it.", msg_type="success")
    if actual_ext in (".jpg", ".webp") and shutil.which("magick") is None:
        ui.alert(
            "ImageMagick (magick) was not found. Install it with 'sudo pacman -S imagemagick' so JPG/WebP images can be converted during patching.",
            msg_type="warning",
        )
