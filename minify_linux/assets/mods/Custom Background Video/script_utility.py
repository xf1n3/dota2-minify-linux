"""Button handler: pick a custom main-menu background video."""

import os
import shutil

import ui
from core import base, fs, utils


def select_background():
    title = "Choose background video"
    file_path = ui.pick_file(title, ("Video files (*.mp4;*.webm)", "All files (*.*)"))
    if not file_path:
        return
    actual_ext = fs.get_file_type(file_path)
    if actual_ext not in (".mp4", ".webm"):
        ui.alert(
            f"Unsupported video format (detected: {actual_ext}). Pick an MP4 or WebM file.",
            msg_type="error",
        )
        return
    fs.create_dirs(base.config_dir)
    for ext in (".mp4", ".webm"):
        old = os.path.join(base.config_dir, f"background{ext}")
        if os.path.exists(old):
            with utils.try_pass():
                fs.remove_path(old)
    dest = os.path.join(base.config_dir, f"background{actual_ext}")
    shutil.copy2(file_path, dest)
    ui.alert(f"Background video saved as {os.path.basename(dest)}. Apply the patch to see it.", msg_type="success")
    if actual_ext != ".webm" and shutil.which("ffmpeg") is None:
        ui.alert(
            "FFmpeg was not found. Install it with 'sudo pacman -S ffmpeg' so MP4 videos can be converted to WebM (VP9) during patching.",
            msg_type="warning",
        )
