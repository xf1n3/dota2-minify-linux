"""Compile the selected background image (config/background.*) into the pak."""

import os
import shutil
import subprocess

import conditions
import helper
from core import base, config, constants, fs, output


def main():
    mod_name = os.path.basename(os.path.dirname(os.path.abspath(__file__)))
    source_file = None
    source_ext = None
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        candidate = os.path.join(base.config_dir, f"background{ext}")
        if not os.path.exists(candidate):
            continue
        actual_ext = fs.get_file_type(candidate)
        if actual_ext == ".jpeg":
            actual_ext = ".jpg"
        if not actual_ext or actual_ext not in (".png", ".jpg", ".webp"):
            output.add_text("Unsupported background image format:\n   {}", candidate, msg_type="error", indent=True)
            return
        new_path = os.path.join(base.config_dir, f"background{actual_ext}")
        if os.path.abspath(candidate) != os.path.abspath(new_path):
            output.add_text("Background extension mismatch:\n   {} -> {}", candidate, new_path, msg_type="warning", indent=True)
            fs.move_path(candidate, new_path)
            return
        source_file, source_ext = candidate, actual_ext
        break

    if not source_file or not conditions.workshop_installed:
        return

    target_png = os.path.join(base.config_dir, "_background.png")
    if source_ext != ".png":
        magick = shutil.which("magick")
        if not magick:
            output.add_text(
                "Conversion tool missing:\n   ImageMagick is needed to convert {} -> .png",
                source_ext,
                msg_type="error",
                indent=True,
            )
            return
        subprocess.run([magick, source_file, target_png], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        target_png = source_file

    if not os.path.exists(target_png):
        return

    compile_location = os.path.join(
        constants.minify_dota_compile_input_path, "panorama", "images", "backgrounds"
    )
    fs.create_dirs(compile_location)
    shutil.copy(target_png, os.path.join(compile_location, "background.png"))
    xml_ref = helper.create_img_ref_xml(["panorama/images/backgrounds/background.png"])
    with open(os.path.join(compile_location, "imgref.xml"), "w", encoding="utf-8") as xml_file:
        xml_file.write(xml_ref)

    mod_settings = config.get_mod(mod_name)
    mod_settings["bg_img_style"] = (
        'url("s2r://panorama/images/backgrounds/background_png.vtex"), '
        'url("s2r://panorama/images/loadingscreens/international_2026_ls_5/loadingscreen.vtex")'
    )
    config.set_mod(mod_name, mod_settings)


if __name__ == "__main__":
    main()
