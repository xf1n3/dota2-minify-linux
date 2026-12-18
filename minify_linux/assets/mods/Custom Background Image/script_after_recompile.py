"""Clean temporary files left by the background image compilation."""

import os

import conditions
from core import base, constants, fs


def main():
    img_available = any(
        os.path.exists(os.path.join(base.config_dir, f"background{ext}"))
        for ext in (".png", ".jpg", ".jpeg", ".webp")
    )
    if conditions.workshop_installed and img_available:
        fs.remove_path(
            os.path.join(constants.minify_dota_compile_output_path, "panorama", "images", "backgrounds", "imgref.vxml_c"),
            os.path.join(base.config_dir, "_background.png"),
        )


if __name__ == "__main__":
    main()
