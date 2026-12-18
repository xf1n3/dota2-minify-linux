"""Convert the selected background video to WebM (VP9) and add it to the pak."""

import os
import shutil
import subprocess

import conditions
from core import base, constants, fs, output


def main():
    source_file = None
    source_ext = None
    for ext in (".mp4", ".webm"):
        candidate = os.path.join(base.config_dir, f"background{ext}")
        if not os.path.exists(candidate):
            continue
        actual_ext = fs.get_file_type(candidate)
        if actual_ext not in (".mp4", ".webm"):
            output.add_text("Unsupported background video format:\n   {}", candidate, msg_type="error", indent=True)
            return
        new_path = os.path.join(base.config_dir, f"background{actual_ext}")
        if actual_ext != ext:
            output.add_text("Background extension mismatch:\n   {} -> {}", candidate, new_path, msg_type="warning", indent=True)
            fs.move_path(candidate, new_path)
            return
        source_file, source_ext = candidate, actual_ext
        break

    if not source_file or not conditions.workshop_installed:
        return

    target_file = os.path.join(base.config_dir, "_background.webm") if source_ext != ".webm" else source_file
    if source_ext != ".webm":
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            output.add_text(
                "Conversion tool missing:\n   FFmpeg is needed to convert .mp4 -> .webm",
                msg_type="error",
                indent=True,
            )
            return
        fs.remove_path(target_file)
        subprocess.run(
            [
                ffmpeg, "-y", "-i", source_file,
                "-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p",
                "-deadline", "realtime", "-cpu-used", "4", "-threads", "0", "-an",
                target_file,
            ],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    if target_file.endswith(".webm") and os.path.exists(target_file):
        videos_dir = os.path.join(constants.minify_dota_compile_output_path, "panorama", "videos")
        fs.create_dirs(videos_dir)
        shutil.copy(target_file, os.path.join(videos_dir, "background.webm"))
        if target_file != source_file:
            fs.remove_path(target_file)


if __name__ == "__main__":
    main()
