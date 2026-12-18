"""Keep imported hero grids up to date when Dota 2 launches."""

import os
from urllib.parse import quote

import requests
from core import utils

RELEASE_API_URL = "https://api.github.com/repos/Egezenn/dota2-precompiled-grids/releases/latest"


def main():
    mod_dir = os.path.dirname(os.path.abspath(__file__))
    mod_name = os.path.basename(mod_dir)
    from script import main as fetch_grids

    if os.path.exists(os.path.join(mod_dir, "config", "hero_grid_config.json")):
        fetch_grids()
        return True
    try:
        response = requests.get(RELEASE_API_URL, timeout=15)
        if response.status_code != 200:
            raise ValueError(f"HTTP {response.status_code}")
        tag = response.json().get("tag_name")
        if not isinstance(tag, str) or not tag:
            raise ValueError("missing tag_name")
    except Exception as exc:
        from core import log, output

        log.write_warning(f"Failed to check hero grid release: {exc}")
        output.add_text("&connection_error", msg_type="error", indent=True)
        return False
    if tag != utils.get_state(mod_name, "last_tag"):
        if fetch_grids(tag):
            utils.set_state(mod_name, "last_tag", tag)
        return True
    return False


if __name__ == "__main__":
    main()
