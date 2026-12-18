"""Import precompiled hero grids into the active Steam account."""

import os
from urllib.parse import quote

import requests
from core import base, config, log, output, steam

SUFFIX = " #dota2-minify-linux"
REMOTE_LATEST = "https://github.com/Egezenn/dota2-precompiled-grids/releases/latest/download/hero_grid_config.json"


def _cfg_dir():
    steam_id = config.get("steam_id", "")
    if not steam_id:
        return None
    dest = os.path.join(steam.ROOT, "userdata", str(steam_id), base.STEAM_DOTA_ID, "remote", "cfg")
    return dest if os.path.isdir(dest) else None


def main(release_tag=None):
    mod_dir = os.path.dirname(os.path.abspath(__file__))
    mod_name = os.path.basename(mod_dir)
    dest_dir = _cfg_dir()
    if not dest_dir:
        log.write_warning(
            f"Custom Hero Grids: no valid Steam user found. Set 'steam_id' in the config or via Settings."
        )
        return False

    local_path = os.path.join(mod_dir, "config", "hero_grid_config.json")
    grid_data = None
    if os.path.isfile(local_path):
        grid_data = config.read_json_file(local_path)
    else:
        url = (
            f"https://github.com/Egezenn/dota2-precompiled-grids/releases/download/{quote(release_tag, safe='')}/hero_grid_config.json"
            if release_tag
            else REMOTE_LATEST
        )
        try:
            response = requests.get(url, timeout=15)
            if response.status_code == 200:
                grid_data = response.json()
            else:
                log.write_warning(f"Could not fetch grids from {url} (HTTP {response.status_code})")
                output.add_text("&connection_error", msg_type="error", indent=True)
        except Exception as exc:
            log.write_warning(f"Failed to fetch remote grids: {exc}")
            output.add_text("&connection_error", msg_type="error", indent=True)

    if not grid_data or "configs" not in grid_data:
        log.write_warning("No hero grid data found to import.")
        return False

    target_path = os.path.join(dest_dir, "hero_grid_config.json")
    current = config.read_json_file(target_path)
    if not isinstance(current.get("configs"), list):
        current["configs"] = []
    current.setdefault("version", 3)
    current["configs"] = [
        cfg for cfg in current["configs"] if not str(cfg.get("config_name", "")).endswith(SUFFIX)
    ]
    for cfg in grid_data["configs"]:
        if not str(cfg.get("config_name", "")).endswith(SUFFIX):
            cfg["config_name"] = str(cfg.get("config_name", "Grid")) + SUFFIX
        current["configs"].append(cfg)
    config.write_json_file(target_path, current)
    return True


if __name__ == "__main__":
    main()
