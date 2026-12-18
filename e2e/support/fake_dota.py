#!/usr/bin/env python3
"""Create a throwaway fake Steam + Dota 2 installation for Playwright tests."""

import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "minify_linux"))
import vpk  # noqa: E402


def main():
    home = Path(sys.argv[1])
    options = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
    home.mkdir(parents=True, exist_ok=True)
    fake_steam = home / "fake_steam"
    game = fake_steam / "steamapps" / "common" / "dota 2 beta" / "game"
    dota_dir = game / "dota"
    core_dir = game / "core"
    dota_dir.mkdir(parents=True, exist_ok=True)
    core_dir.mkdir(parents=True, exist_ok=True)

    exe = game / "bin" / "linuxsteamrt64" / "dota2"
    exe.parent.mkdir(parents=True, exist_ok=True)
    exe.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    (fake_steam / "config").mkdir(parents=True, exist_ok=True)
    (fake_steam / "userdata").mkdir(parents=True, exist_ok=True)
    (fake_steam / "config" / "libraryfolders.vdf").write_text(
        '"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"%s"\n\t}\n}\n' % str(fake_steam),
        encoding="utf-8",
    )

    game_src = home / "_gamepak_src"
    game_files = {
        "particles/sprays/a.vpcf_c": "SPRAYDATA",
        "particles/sprays/b.vpcf_c": "SPRAYDATA2",
        "sounds/misc/spraypaint.vsnd_c": "SPRAYSOUND",
        "sounds/ambient/soundscapes/bats01.vsnd_c": "BATS",
        "sounds/ui/old.vsnd_c": "OLD",
        "sounds/ui/new.vsnd_c": "NEWCONTENT",
        "panorama/scripts/keep.js": "keep",
    }
    for rel, content in game_files.items():
        target = game_src / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    vpk.new(str(game_src)).save(str(dota_dir / "pak01_dir.vpk"))
    shutil.rmtree(game_src)

    core_src = home / "_corepak_src"
    (core_src / "panorama" / "styles").mkdir(parents=True, exist_ok=True)
    (core_src / "panorama" / "styles" / "core.css").write_text("A {}", encoding="utf-8")
    vpk.new(str(core_src)).save(str(core_dir / "pak01_dir.vpk"))
    shutil.rmtree(core_src)

    (dota_dir / "steam.inf").write_text("ClientVersion=999\nServerVersion=999\n", encoding="utf-8")

    cfg = {
        "steam_root": str(fake_steam),
        "steam_library": str(fake_steam),
        "fix_options": False,
        "output_locale": options.get("output_locale", "russian"),
        "locale": options.get("locale", "en"),
        "theme": options.get("theme", "dark"),
    }
    (home / "config").mkdir(parents=True, exist_ok=True)
    (home / "config" / "minify_config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    states = {
        "ignore_workshop_download": options.get("ignoreWorkshopPrompt", True),
        "system_theme_init": True,
        "announcements_seen": ["*"],
        "ignored_update": "99.99.99",
    }
    states.update(options.get("states", {}))
    (home / "cache").mkdir(parents=True, exist_ok=True)
    (home / "cache" / "states.json").write_text(json.dumps(states, indent=2), encoding="utf-8")
    print("fake dota ready at", fake_steam)


if __name__ == "__main__":
    main()
