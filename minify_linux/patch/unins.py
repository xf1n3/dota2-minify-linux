"""Uninstall support: remove Minify-created paks and run mod/plugin uninstall hooks."""

import os
import re

import helper
from core import constants, fs, output, registry, steam
from patch import vpk_utils


def _remove_created_paks():
    pak_pattern = r"^pak\d{2}_dir\.vpk$"
    for path in constants.minify_dota_possible_language_output_paths:
        if not os.path.isdir(path):
            continue
        maps_vpk_path = os.path.join(path, "maps", "dota.vpk")
        if os.path.exists(maps_vpk_path) and vpk_utils.is_minify_pak(maps_vpk_path):
            fs.remove_path(os.path.join(path, "maps"))
        for item in list(os.listdir(path)):
            pak_path = os.path.join(path, item)
            if os.path.isfile(pak_path) and re.fullmatch(pak_pattern, item):
                if vpk_utils.is_minify_pak(pak_path):
                    prefix = item.split("_")[0]
                    for sibling in list(os.listdir(path)):
                        if sibling.startswith(f"{prefix}_") and sibling.endswith(".vpk"):
                            fs.remove_path(os.path.join(path, sibling))


def uninstall():
    output.clean()
    # make sure the paths reflect the current steam library
    try:
        import conditions

        conditions.is_compiler_found()
    except Exception:
        pass
    _remove_created_paks()
    steam.remove_minify_lang()
    steam.restore_boot_language()

    for plugin in registry.get_plugins():
        if hasattr(plugin, "on_uninstall"):
            try:
                plugin.on_uninstall()
            except Exception:
                pass
    helper.bulk_exec_script("uninstall")
    output.add_text("&mods_removed_terminal")


def wipe():
    output.clean()
    uninstall()
    for path in constants.minify_dota_possible_language_output_paths:
        if os.path.isdir(path):
            fs.remove_path(path)
            output.add_text("&clean_lang_dirs", path)
