"""Update OpenDotaGuides builds on launch when a newer release exists."""

import os

import requests
from core import utils

RELEASE_API_URL = "https://api.github.com/repos/Egezenn/OpenDotaGuides/releases/latest"


def main():
    mod_dir = os.path.dirname(os.path.abspath(__file__))
    mod_name = os.path.basename(mod_dir)
    from script import main as fetch_guides

    try:
        response = requests.get(RELEASE_API_URL, timeout=15)
        if response.status_code != 200:
            raise ValueError(f"HTTP {response.status_code}")
        tag = response.json().get("tag_name")
        if not isinstance(tag, str) or not tag:
            raise ValueError("missing tag_name")
    except Exception as exc:
        from core import log, output

        log.write_warning(f"Failed to check OpenDotaGuides release: {exc}")
        output.add_text("&connection_error", msg_type="error", indent=True)
        return False
    if tag != utils.get_state(mod_name, "last_tag"):
        if fetch_guides(tag):
            utils.set_state(mod_name, "last_tag", tag)
        return True
    return False


if __name__ == "__main__":
    main()
