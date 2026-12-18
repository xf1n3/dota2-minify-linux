"""Restore loose localization files replaced by #English Fix."""

import os
import shutil

from core import base, constants, fs, output


def main():
    backup_dir = os.path.join(base.base_dir, "backup", "#English Fix")
    if not os.path.isdir(backup_dir):
        output.add_text("No #English Fix backup was found on disk.", msg_type="warning", indent=True)
        return
    game_root = os.path.dirname(os.path.dirname(constants.dota_game_pak_path))
    restored = 0
    for dirpath, _, filenames in os.walk(backup_dir):
        for fname in filenames:
            backup_file = os.path.join(dirpath, fname)
            rel_path = os.path.relpath(backup_file, backup_dir).replace("\\", "/")
            dest = os.path.join(game_root, rel_path)
            fs.create_dirs(os.path.dirname(dest))
            shutil.copy2(backup_file, dest)
            restored += 1
    fs.remove_path(backup_dir)
    output.add_text(f"Restored {restored} localization files from backup.", msg_type="success", indent=True)


if __name__ == "__main__":
    main()
