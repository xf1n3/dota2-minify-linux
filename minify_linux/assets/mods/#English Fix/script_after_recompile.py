"""Copy English localization files into the language folder used for the English pak.

Dota 2 does not load a dota_english override folder, so English output lives in
dota_dutch (the same trick the upstream project uses). Files inside the game pak
are extracted as *_english.* and written as *_<locale>.* into our output pak.
Loose locale files on disk are backed up and replaced with their English
counterparts so the game UI stays English while the pak is active.
"""

import os
import shutil
import sys

import vpk
from core import base, config, constants, fs, output


def main():
    locale = config.get_locale()
    compile_dir = constants.minify_dota_compile_output_path
    game_root = os.path.dirname(os.path.dirname(constants.dota_game_pak_path))
    backup_dir = os.path.join(base.base_dir, "backup", "#English Fix")

    pak = vpk.open(constants.dota_game_pak_path)
    english_files = [
        p for p in pak if p.endswith("_english.txt") or p.endswith("_english.vtt")
    ]
    fs.create_dirs(compile_dir)
    for filepath in english_files:
        data = pak[filepath].read()
        renamed = filepath.replace("_english.txt", f"_{locale}.txt").replace("_english.vtt", f"_{locale}.vtt")
        dest = os.path.join(compile_dir, renamed)
        fs.create_dirs(os.path.dirname(dest))
        with open(dest, "wb") as f:
            f.write(data)

    # replace loose locale files on disk (core / addons) and keep a backup
    disk_files = []
    for sub in ("core", "dota_addons", "dota"):
        walk_root = os.path.join(game_root, sub)
        if not os.path.isdir(walk_root):
            continue
        for dirpath, _, filenames in os.walk(walk_root):
            for fname in filenames:
                if fname.endswith((f"_{locale}.txt", f"_{locale}.vtt")):
                    abs_path = os.path.join(dirpath, fname)
                    eng_name = fname.replace(f"_{locale}.txt", "_english.txt").replace(f"_{locale}.vtt", "_english.vtt")
                    if os.path.isfile(os.path.join(dirpath, eng_name)):
                        disk_files.append(os.path.relpath(abs_path, game_root).replace("\\", "/"))

    # run before the pak file list is used: make sure our own module folder is copied too
    mod_files = os.path.join(os.path.dirname(os.path.abspath(__file__)), "files")
    if os.path.isdir(mod_files):
        shutil.copytree(mod_files, compile_dir, dirs_exist_ok=True)

    for rel_path in disk_files:
        locale_file = os.path.join(game_root, rel_path)
        english_file = os.path.join(
            game_root,
            rel_path.replace(f"_{locale}.txt", "_english.txt").replace(f"_{locale}.vtt", "_english.vtt"),
        )
        bkup_dest = os.path.join(backup_dir, rel_path)
        fs.create_dirs(os.path.dirname(bkup_dest))
        with open(locale_file, "rb") as src, open(bkup_dest, "wb") as dst:
            dst.write(src.read())
        with open(english_file, "rb") as src, open(locale_file, "wb") as dst:
            dst.write(src.read())

    output.add_text(
        f"Prepared {len(english_files)} localization files from the pak and {len(disk_files)} loose files for {locale}.",
        msg_type="success",
        indent=True,
    )


if __name__ == "__main__":
    main()
