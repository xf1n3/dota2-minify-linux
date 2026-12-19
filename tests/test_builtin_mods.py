import io
import json
import os
import shutil
import struct
import tarfile
from pathlib import Path

import helper
from core import base, config, utils

EXPECTED_MODS = {
    "#base", "#DevTools", "#English Fix", "Auto Accept Match", "Custom Background Image",
    "Custom Background Video", "Custom Cursor", "Custom Fonts", "Custom Hero Grids", "Dark Terrain", "Minify Base Attacks",
    "Minify Spells & Items", "Misc Optimization", "Mute Ambient Sounds", "Mute Default Announcer",
    "Mute Default Kill Spree Sounds", "Mute Taunt Sounds", "Mute Voice Line Sounds", "OpenDotaGuides Guides",
    "Remove Foliage", "Remove Hero Renders", "Remove Main Menu Background", "Remove Pings", "Remove River",
    "Remove Showcases", "Remove Sprays", "Remove Weather Effects", "Repopulate Unit Query HUD",
    "Reposition & Rescale HUD", "Revamp Hero Grid Layout", "Revert Ping Sounds", "Show NetWorth",
    "Stat Site Buttons", "Transparent HUD", "Tree Mod", "User Styles",
}
ASSET_MODS = {"Dark Terrain", "Tree Mod", "Remove River", "Revert Ping Sounds", "Show NetWorth", "Repopulate Unit Query HUD"}


def test_all_builtin_mods_exist_with_expected_files():
    mods_dir = Path(base.builtin_mods_dir)
    folders = {p.name for p in mods_dir.iterdir() if p.is_dir()}
    assert folders == EXPECTED_MODS
    for name in sorted(EXPECTED_MODS):
        folder = mods_dir / name
        notes = (folder / "notes.md").read_text(encoding="utf-8")
        assert "<!-- lang:en -->" in notes and "<!-- lang:ru -->" in notes, name
        preview = folder / "preview.png"
        assert preview.is_file(), name
        header = preview.read_bytes()[:24]
        assert header[:8] == b"\x89PNG\r\n\x1a\n", name
        assert struct.unpack(">II", header[16:24]) == (640, 360), name
        if (folder / "manifest.json").is_file():
            manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
            assert isinstance(manifest, dict), name
            keys = set()
            for item in manifest.get("settings", []):
                assert item.get("key") and item.get("type") and item.get("text"), f"{name}: {item}"
                assert item["key"] not in keys
                keys.add(item["key"])
                assert item["type"] in ("checkbox", "inputbox", "text", "combo", "number", "slider", "color", "list", "button")
        if name in ASSET_MODS:
            pack = json.loads((folder / "asset_pack.json").read_text(encoding="utf-8"))
            assert pack["mod"] == name and pack["target"] == "files"
            assert (folder / "script.py").is_file()
            assert not (folder / "files").exists()
        else:
            assert not (folder / "asset_pack.json").exists(), name


def test_blacklists_xml_and_json_are_well_formed():
    extensions = set(helper.get_blank_file_extensions())
    assert {".vcss_c", ".vjs_c", ".vmat_c", ".vmdl_c", ".vpcf_c", ".vsnd_c", ".vtex_c", ".vxml_c", ".txt"} <= extensions
    mods_dir = Path(base.builtin_mods_dir)
    allowed_actions = {"add_script", "add_style_include", "set_attribute", "add_child", "move_into", "insert_after", "insert_before"}
    for name in sorted(EXPECTED_MODS):
        folder = mods_dir / name
        bl = folder / "blacklist.txt"
        if bl.is_file():
            for idx, raw in enumerate(bl.read_text(encoding="utf-8").splitlines(), 1):
                line = raw.strip()
                if not line or line.startswith(("#", "--", ">>", "**", "*-")):
                    continue
                assert line.endswith(tuple(extensions)), f"{name}/blacklist.txt:{idx}: {line}"
        for json_name in ("xml.json", "replacer.json", "remap.json"):
            path = folder / json_name
            if not path.is_file():
                continue
            data = json.loads(path.read_text(encoding="utf-8"))
            assert isinstance(data, dict), f"{name}/{json_name}"
        if (folder / "xml.json").is_file():
            xml_data = json.loads((folder / "xml.json").read_text(encoding="utf-8"))
            for target_path, rules in xml_data.items():
                assert isinstance(target_path, str) and isinstance(rules, list), name
                for rule in rules:
                    assert rule.get("action") in allowed_actions, f"{name}: {rule}"
        css = folder / "styling.css"
        if css.is_file():
            content = css.read_text(encoding="utf-8")
            assert "/* g:" in content or "/* c:" in content, name
            assert content.count("/* if:") == content.count("/* endif */"), f"unbalanced if/endif in {name}"


def test_asset_pack_helper_fetches_and_extracts(tmp_path, monkeypatch, isolated_base):
    mod_dir = tmp_path / "Demo Mod"
    mod_dir.mkdir()
    (mod_dir / "asset_pack.json").write_text(json.dumps({"mod": "Demo Mod", "target": "files"}), encoding="utf-8")
    script = mod_dir / "script.py"
    script.write_text("def main():\n    return True\n", encoding="utf-8")

    archive_path = tmp_path / "pack.tar.gz"
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        def add(name, data):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        add("mods/Demo Mod/files/a.txt", b"asset-a")
        add("dota2-minify-main/Minify/mods/Demo Mod/files/sub/b.bin", b"asset-b")
        add("mods/Other Mod/files/c.txt", b"should-not-copy")
        add("mods/Demo Mod/files/../../evil.txt", b"traversal")
    archive_path.write_bytes(buf.getvalue())

    monkeypatch.setattr(helper, "ASSET_PACK_SOURCES", [("pack.tar.gz", "https://example.invalid/pack.tar.gz")])
    downloads = []
    calls = {"count": 0}

    def fake_download(url, target, **kwargs):
        calls["count"] += 1
        downloads.append(url)
        shutil.copy(archive_path, target)
        return True

    monkeypatch.setattr(helper.fs, "download_file", fake_download)
    assert helper.ensure_mod_asset_pack(str(script)) is True
    assert calls["count"] == 1
    assert (mod_dir / "files/a.txt").read_bytes() == b"asset-a"
    assert (mod_dir / "files/sub/b.bin").read_bytes() == b"asset-b"
    assert not (mod_dir / "files/c.txt").exists()
    assert not (tmp_path / "evil.txt").exists()
    assert (mod_dir / ".asset_pack_ready").is_file()
    # cached marker short-circuits any further downloads
    assert helper.ensure_mod_asset_pack(str(script)) is True
    assert calls["count"] == 1
    # a mod without asset_pack.json is a no-op success
    plain = tmp_path / "Plain"
    plain.mkdir()
    assert helper.ensure_mod_asset_pack(str(plain / "script.py")) is True


def test_asset_pack_helper_handles_download_failure(tmp_path, monkeypatch, isolated_base):
    mod_dir = tmp_path / "Demo Mod"
    mod_dir.mkdir()
    (mod_dir / "asset_pack.json").write_text(json.dumps({"mod": "Demo Mod"}), encoding="utf-8")
    script = mod_dir / "script.py"
    script.write_text("", encoding="utf-8")
    monkeypatch.setattr(helper, "ASSET_PACK_SOURCES", [("pack.tar.gz", "https://example.invalid/a"), ("b.tar.gz", "https://example.invalid/b")])
    monkeypatch.setattr(helper.fs, "download_file", lambda *a, **k: False)
    assert helper.ensure_mod_asset_pack(str(script)) is False


def test_sync_builtin_assets_is_idempotent_and_preserves_edits(isolated_base):
    utils.sync_builtin_assets()
    mods_dir = Path(base.mods_dir)
    assert {p.name for p in mods_dir.iterdir() if p.is_dir()} == EXPECTED_MODS
    assert (Path(base.themes_dir) / "dark.css").is_file()
    for plugin in ("community", "d2pfx"):
        assert (Path(base.plugins_dir) / plugin / "manifest.json").is_file()
        assert (Path(base.plugins_dir) / plugin / "ui" / "index.html").is_file()
        assert (Path(base.plugins_dir) / plugin / "locales" / "en.json").is_file()
    # user edit is preserved, missing bundled file is restored
    notes = mods_dir / "User Styles" / "notes.md"
    notes.write_text("my notes", encoding="utf-8")
    custom = mods_dir / "My Custom Mod"
    custom.mkdir()
    (custom / "manifest.json").write_text("{}", encoding="utf-8")
    (mods_dir / "Remove Sprays" / "notes.md").unlink()
    utils.sync_builtin_assets()
    assert notes.read_text(encoding="utf-8") == "my notes"
    assert (mods_dir / "Remove Sprays" / "notes.md").is_file()
    assert custom.is_dir()


def test_sync_builtin_assets_upgrades_unmodified_fixed_blacklists(isolated_base):
    utils.sync_builtin_assets()
    base_path = Path(base.mods_dir) / "Minify Base Attacks" / "blacklist.txt"
    bundled_path = Path(base.builtin_mods_dir) / "Minify Base Attacks" / "blacklist.txt"
    old_shipped = ">>particles/base_attacks\n**particles/units/heroes/hero_[^/]+/.*_base_attack.*\\.vpcf_c\n"
    base_path.write_text(old_shipped, encoding="utf-8")
    utils.sync_builtin_assets()
    assert base_path.read_text(encoding="utf-8") == bundled_path.read_text(encoding="utf-8")
    # user edits are preserved
    base_path.write_text("custom blacklist\n", encoding="utf-8")
    utils.sync_builtin_assets()
    assert base_path.read_text(encoding="utf-8") == "custom blacklist\n"
    foliage_path = Path(base.mods_dir) / "Remove Foliage" / "blacklist.txt"
    foliage_bundled = Path(base.builtin_mods_dir) / "Remove Foliage" / "blacklist.txt"
    bundled = foliage_bundled.read_text(encoding="utf-8")
    # Reconstruct the two previously shipped blacklists: the initial one also
    # blanked materials/nature; the previous one still blanked tree models/materials.
    old_foliage = bundled.replace(
        ">>materials/models/props_nature\n",
        ">>materials/models/props_tree\n>>materials/models/props_nature\n",
        1,
    ).replace(
        ">>models/props_nature\n",
        ">>models/props_tree\n>>models/props_nature\n",
        1,
    )
    foliage_path.write_text(old_foliage, encoding="utf-8")
    utils.sync_builtin_assets()
    assert ">>models/props_tree\n" not in foliage_path.read_text(encoding="utf-8")
    assert foliage_path.read_text(encoding="utf-8") == bundled
    foliage_path.write_text(">>materials/nature\n" + old_foliage, encoding="utf-8")
    utils.sync_builtin_assets()
    assert foliage_path.read_text(encoding="utf-8") == bundled


def test_shipped_asset_files():
    bin_dir = Path(base.bin_dir)
    blank = bin_dir / "blank-files"
    expected_exts = {".txt", ".vcss_c", ".vjs_c", ".vmat_c", ".vmdl_c", ".vpcf_c", ".vsnd_c", ".vtex_c", ".vxml_c"}
    assert {p.suffix if p.name != "blank.txt" else ".txt" for p in blank.iterdir()} >= expected_exts
    for filename in ("logo.png", "icon.png", "favicon.png", "favicon.ico"):
        assert (bin_dir / "images" / filename).is_file()
    settings = json.loads((bin_dir / "settings.json").read_text(encoding="utf-8"))
    keys = {item["key"] for item in settings}
    assert {"locale", "output_locale", "theme", "patch_on_launch", "fix_options", "steam_id", "apply_for_all", "opt_out_vpk_metadata", "non_chunked_vpk"} <= keys
    for theme in ("light.css", "dark.css"):
        css = (Path(base.builtin_themes_dir) / theme).read_text(encoding="utf-8")
        for var in ("--bg-primary", "--bg-secondary", "--text-primary", "--accent", "--accent-text", "--btn-bg", "--input-bg", "--card-bg", "--terminal-bg", "--modal-bg"):
            assert var in css, f"{theme} missing {var}"
    web = Path(base.web_dir)
    for filename in ("index.html", "styles.css", "app.js", "api.js", "icons.js", "markdown.js"):
        assert (web / filename).is_file(), filename
    assert (Path(base.locales_dir) / "en.json").is_file()


def test_transparent_hud_does_not_paint_full_width_bands():
    css = (Path(base.builtin_mods_dir) / "Transparent HUD" / "styling.css").read_text(encoding="utf-8")
    assert "DOTATopBar {\n  background-color:" not in css
    assert "#lower_hud,\n#minimap_container {\n  background-color:" not in css
    assert ".TopBarBackground {\n  background-color:" in css
    assert "#minimap_block {\n  background-color:" in css


def test_transparent_hud_migration_covers_previously_shipped_css():
    assert '4f100c4e285e76c0e0ce941f147413f33872d4bfbb205873e987e3dd780b817d' in utils._BUILTIN_MOD_UPGRADES["Transparent HUD/styling.css"]
