"""Restore the original Dota 2 item builds if OpenDotaGuides replaced them."""

import os

from core import base, fs, log, output, steam


def main():
    itembuilds_dir = os.path.join(steam.LIBRARY, "steamapps", "common", "dota 2 beta", "game", "dota", "itembuilds")
    backup_dir = os.path.join(base.base_dir, "backup", "OpenDotaGuides Guides")
    if not os.path.exists(backup_dir):
        return
    sample = os.path.join(itembuilds_dir, "default_antimage.txt")
    try:
        with open(sample, encoding="utf-8", errors="replace") as handle:
            lines = handle.readlines()
        if len(lines) >= 3 and "OpenDotaGuides" in lines[2]:
            fs.restore_directory(itembuilds_dir, backup_dir)
    except FileNotFoundError:
        log.write_warning("Could not restore default guides: itembuilds folder is empty. Verify game files in Steam.")


if __name__ == "__main__":
    main()
