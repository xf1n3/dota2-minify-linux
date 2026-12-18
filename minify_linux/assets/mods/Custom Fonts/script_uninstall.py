"""Restore the original Dota 2 UI fonts."""

import os

from core import base, fs, steam


def main():
    fonts_dir = os.path.join(
        steam.LIBRARY, "steamapps", "common", "dota 2 beta", "game", "dota", "panorama", "fonts"
    )
    backup_dir = os.path.join(base.base_dir, "backup", "Custom Fonts")
    fs.restore_directory(fonts_dir, backup_dir)


if __name__ == "__main__":
    main()
