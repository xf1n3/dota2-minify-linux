"""Restore the original Dota 2 cursor files that Custom Cursor backed up."""

import os
import shutil

from core import base, config, fs, steam


def main():
    mod_dir = os.path.dirname(os.path.abspath(__file__))
    mod_name = os.path.basename(mod_dir)
    backup_dir = os.path.join(base.base_dir, "backup", mod_name)
    if not os.path.isdir(backup_dir):
        return
    library = getattr(steam, "LIBRARY", "") or config.get("steam_library") or os.path.expanduser("~/.local/share/Steam")
    cursor_dir = os.path.join(str(library), "steamapps", "common", "dota 2 beta", "game", "dota", "resource", "cursor")
    fs.create_dirs(cursor_dir)
    restored = 0
    for name in os.listdir(backup_dir):
        source = os.path.join(backup_dir, name)
        if not os.path.isfile(source):
            continue
        shutil.copy2(source, os.path.join(cursor_dir, name))
        restored += 1
    fs.remove_path(backup_dir)
    if restored:
        print(f"Restored {restored} original cursor files.")


if __name__ == "__main__":
    main()
