"""Button handler: pick a custom Xcursor theme folder for Dota 2."""

import os

import ui
from core import config


def select_cursor_theme():
    folder = ui.pick_folder("Choose Xcursor theme folder")
    if not folder:
        return
    cursor_dir = folder
    if not os.path.isfile(os.path.join(cursor_dir, "default")):
        nested = os.path.join(folder, "cursors")
        if os.path.isfile(os.path.join(nested, "default")):
            cursor_dir = nested
        else:
            ui.alert(
                "This folder does not look like an Xcursor theme: missing the 'default' cursor. "
                "Pick the theme root (for example /usr/share/icons/catppuccin-latte-dark-cursors) "
                "or its cursors folder.",
                msg_type="error",
            )
            return

    mod_name = os.path.basename(os.path.dirname(os.path.abspath(__file__)))
    settings = config.get_mod(mod_name, {})
    settings["cursor_theme"] = folder
    config.set_mod(mod_name, settings)
    ui.alert(f"Cursor theme saved: {cursor_dir}. Apply the patch to update cursor files.", msg_type="success")
