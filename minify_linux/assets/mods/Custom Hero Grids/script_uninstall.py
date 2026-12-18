"""Remove imported hero grid entries from the active Steam account."""

import os

from core import base, config, log, output, steam

SUFFIX = " #dota2-minify-linux"


def main():
    mod_name = os.path.basename(os.path.dirname(os.path.abspath(__file__)))
    steam_id = config.get("steam_id", "")
    if not steam_id:
        log.write_warning(f"Custom Hero Grids: no valid Steam user configured for {mod_name}")
        return
    dest_dir = os.path.join(steam.ROOT, "userdata", str(steam_id), base.STEAM_DOTA_ID, "remote", "cfg")
    if not os.path.isdir(dest_dir):
        log.write_warning(f"Custom Hero Grids: hero grid folder not found for {mod_name}")
        return
    target_path = os.path.join(dest_dir, "hero_grid_config.json")
    current = config.read_json_file(target_path)
    if not isinstance(current.get("configs"), list):
        return
    before = len(current["configs"])
    current["configs"] = [c for c in current["configs"] if not str(c.get("config_name", "")).endswith(SUFFIX)]
    removed = before - len(current["configs"])
    if removed:
        config.write_json_file(target_path, current)
        output.add_text(f"Removed {removed} imported hero grid(s).", indent=True)
    else:
        output.add_text("No imported hero grids were found.", indent=True)


if __name__ == "__main__":
    main()
