#!/usr/bin/env python3
"""Inspect a generated VPK for Playwright assertions and print JSON."""

import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "minify_linux"))
import vpk  # noqa: E402


def main():
    pak_path = sys.argv[1]
    blank_dir = Path(sys.argv[2])
    pak = vpk.open(pak_path)
    files = {name: pak[name].read() for name in pak}
    names = set(files)
    result = {
        "names": sorted(names),
        "metadata": {"minify_version.txt", "minify_mods.json"} <= names,
        "blank_vpcf_ok": files.get("particles/sprays/a.vpcf_c") == (blank_dir / "blank.vpcf_c").read_bytes(),
        "blank_vsnd_ok": files.get("sounds/misc/spraypaint.vsnd_c") == (blank_dir / "blank.vsnd_c").read_bytes(),
        "unchanged_files_untouched": "panorama/scripts/keep.js" not in names,
    }
    print(json.dumps(result))


if __name__ == "__main__":
    main()
