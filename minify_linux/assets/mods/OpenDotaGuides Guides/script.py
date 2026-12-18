"""Install the latest OpenDotaGuides item builds into Dota 2's itembuilds folder."""

import os
import shutil
from urllib.parse import quote

import requests
from core import base, fs, log, output, steam

LATEST_URL = "https://github.com/Egezenn/OpenDotaGuides/releases/latest/download/itembuilds.zip"


def main(release_tag=None):
    mod_dir = os.path.dirname(os.path.abspath(__file__))
    mod_name = os.path.basename(mod_dir)
    itembuilds_dir = os.path.join(steam.LIBRARY, "steamapps", "common", "dota 2 beta", "game", "dota", "itembuilds")
    if not os.path.isdir(itembuilds_dir):
        output.add_text(f"itembuilds folder not found: {itembuilds_dir}", msg_type="error", indent=True)
        return False
    zip_path = os.path.join(mod_dir, "OpenDotaGuides.zip")
    temp_dir = os.path.join(mod_dir, "_temp_extract")
    fs.remove_path(zip_path, temp_dir)
    url = (
        f"https://github.com/Egezenn/OpenDotaGuides/releases/download/{quote(release_tag, safe='')}/itembuilds.zip"
        if release_tag
        else LATEST_URL
    )
    try:
        response = requests.get(url, timeout=30)
    except Exception as exc:
        log.write_warning(f"Connection error while fetching guides: {exc}")
        output.add_text("&connection_error", msg_type="error", indent=True)
        return False
    if response.status_code != 200:
        log.write_warning(f"Failed to fetch guides (HTTP {response.status_code})")
        output.add_text("&connection_error", msg_type="error", indent=True)
        return False
    with open(zip_path, "wb") as handle:
        handle.write(response.content)
    fs.backup_directory(itembuilds_dir, os.path.join(base.base_dir, "backup", mod_name))
    try:
        shutil.unpack_archive(zip_path, temp_dir, format="zip")
    except Exception as exc:
        log.write_warning(f"Could not extract guides archive: {exc}")
        fs.remove_path(zip_path, temp_dir)
        return False
    for root, _, files in os.walk(temp_dir):
        for fname in files:
            src = os.path.join(root, fname)
            rel = os.path.relpath(src, temp_dir)
            dest = os.path.join(itembuilds_dir, rel)
            fs.create_dirs(os.path.dirname(dest))
            shutil.copy2(src, dest)
    fs.remove_path(temp_dir, zip_path)
    return True


if __name__ == "__main__":
    main()
