import io
import json
import os
import zipfile
from pathlib import Path
from unittest.mock import Mock

import pytest
import vpk

import conditions
from core import base, config, constants, mods_shared, utils
from patch import vpk_utils
from plugins.d2pfx import api as d2api
from plugins.d2pfx import build_hook


def _zip_bytes(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return buf.getvalue()


class FakeDMFactory:
    def __init__(self, cache_dir):
        self.files = {}
        self.cache_dir = str(cache_dir)

    def install(self, monkeypatch):
        files = self.files
        cache_dir = self.cache_dir

        class FakeDM:
            def __init__(self):
                self.cache_dir = cache_dir
                self.metadata = {}
                self.constants = {}

            def load(self):
                return True

            def get_download_urls(self, cat_id, file_or_url):
                if file_or_url.startswith("http"):
                    return [file_or_url]
                return [f"mem://{file_or_url}"]

            def get_file_url(self, cat_id, filename):
                return f"mem://{filename}"

            def get_preview_url(self, cat_id, filename):
                return f"mem://prev/{cat_id}/{filename}"

            def to_hf_fallback(self, url):
                return None

            def download_urls(self, urls, dest, progress_tag=None, name=None, emit_progress=True):
                url = urls[0]
                if url in files:
                    Path(dest).parent.mkdir(parents=True, exist_ok=True)
                    Path(dest).write_bytes(files[url])
                    return True
                return False

            def download_file(self, url, dest, progress_tag=None, name=None, emit_progress=True, fallback_url=None):
                if url in files:
                    Path(dest).parent.mkdir(parents=True, exist_ok=True)
                    Path(dest).write_bytes(files[url])
                    return True
                return False

            def refresh(self):
                self.metadata = {}
                return True

        monkeypatch.setattr(d2api, "DataManager", FakeDM)
        return FakeDM


@pytest.fixture
def d2(tmp_path, monkeypatch, isolated_base):
    factory = FakeDMFactory(tmp_path / "d2cache")
    factory.install(monkeypatch)
    monkeypatch.setattr(build_hook, "DataManager", d2api.DataManager, raising=False)
    return factory


def _mod_params(name="Cool Wards", label="Blue", file="cool.vpk", cat_id="wards", date=1700000000, **extra):
    mod = {
        "name": name,
        "label": label,
        "author": "tester",
        "links": [{"type": "author", "name": "tester"}],
        "tags": {"adult": False, "anime": False},
        "file": file,
        "preview": "cool.webp",
        "meta": {"date": date},
    }
    mod.update(extra)
    return {"mod": mod, "cat_id": cat_id}


def test_install_update_toggle_and_uninstall_mod(d2, isolated_base):
    d2.files["mem://cool.vpk"] = b"VPKDATA1"
    d2.files["mem://prev/wards/cool.webp"] = b"WEBPBYTES"
    result = d2api.handle_api("install_mod", _mod_params())
    assert result["success"] is True
    folder = "D2PFX WARDS - Cool Wards Blue"
    assert result["folder"] == folder
    mod_dir = Path(base.mods_dir) / folder
    assert (mod_dir / "cool.vpk").read_bytes() == b"VPKDATA1"
    assert (mod_dir / "preview.webp").read_bytes() == b"WEBPBYTES"
    manifest = json.loads((mod_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["browser"] == "d2pfx"
    assert manifest["name"] == "Cool Wards" and manifest["category"] == "wards" and manifest["label"] == "Blue"
    assert manifest["author"] == "tester" and manifest["source_date"] == 1700000000
    assert manifest["tags"] == [] and manifest["version"] == "0.5"
    notes = (mod_dir / "notes.md").read_text(encoding="utf-8")
    assert "Installed via D2PFX Browser 0.5" in notes and "Category: wards" in notes and "Author: tester" in notes
    assert mods_shared.get_state(folder) is True
    states = utils.read_states()
    assert states["d2pfx_installs"]["wards::Cool Wards::Blue"]["folder"] == folder

    installed = d2api.handle_api("get_installed_mods")
    assert len(installed) == 1
    entry = installed[0]
    assert entry["name"] == "Cool Wards" and entry["category"] == "wards" and entry["label"] == "Blue"
    assert entry["folder"] == folder and entry["enabled"] is True and entry["source_date"] == 1700000000

    # toggling state through the API
    res = d2api.handle_api("set_mod_state", {"mod_name": "Cool Wards", "cat_id": "wards", "label": "Blue", "enabled": False})
    assert res == {"success": True, "folder": folder, "enabled": False}
    assert mods_shared.get_state(folder) is False
    assert d2api.handle_api("get_installed_mods")[0]["enabled"] is False

    # update replaces the folder contents atomically
    d2.files["mem://cool.vpk"] = b"VPKDATA2"
    res = d2api.handle_api("update_mod", _mod_params(date=1700000500))
    assert res["success"] is True and res["folder"] == folder
    assert (mod_dir / "cool.vpk").read_bytes() == b"VPKDATA2"
    manifest = json.loads((mod_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["source_date"] == 1700000500
    leftovers = [p.name for p in Path(base.mods_dir).iterdir() if p.name.startswith(".d2pfx-")]
    assert leftovers == []
    # updating a folder that no longer exists fails cleanly
    res = d2api.handle_api("update_mod", _mod_params(name="Missing Mod", label=None))
    assert res["success"] is False and "not found" in res["error"]

    res = d2api.handle_api("uninstall_mod", {"mod_name": "Cool Wards", "cat_id": "wards", "label": "Blue"})
    assert res == {"success": True}
    assert not mod_dir.exists()
    assert "wards::Cool Wards::Blue" not in utils.read_states().get("d2pfx_installs", {})
    assert folder not in config.read_json_file(base.mods_config_dir)
    assert d2api.handle_api("get_installed_mods") == []
    res = d2api.handle_api("uninstall_mod", {"mod_name": "Cool Wards", "cat_id": "wards", "label": "Blue"})
    assert res["success"] is False and "not found" in res["error"]


def test_install_zip_links_order_and_failures(d2, isolated_base):
    # zip package
    d2.files["mem://pack.zip"] = _zip_bytes({"model.vpk": b"vpkmodel", "sub/a.txt": "hello"})
    res = d2api.handle_api("install_mod", _mod_params(name="Zip Pack", label=None, file="pack.zip", cat_id="wards", preview=None))
    assert res["success"] is True
    folder = Path(base.mods_dir) / res["folder"]
    assert (folder / "model.vpk").read_bytes() == b"vpkmodel"
    assert (folder / "sub" / "a.txt").read_text() == "hello"
    assert not (folder / "pack.zip").exists()

    # rename categories get order 2
    d2.files["mem://river.vpk"] = b"riverdata"
    res = d2api.handle_api("install_mod", _mod_params(name="Clear River", label=None, file="river.vpk", cat_id="river", preview=None))
    assert res["success"] is True
    manifest = json.loads((Path(base.mods_dir) / res["folder"] / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["order"] == 2 and manifest["category"] == "river"

    # fallback to links when "file" is missing; https vpk link and zip link
    params = _mod_params(name="Linked Vpk", label=None, file=None, cat_id="wards", preview=None)
    params["mod"]["links"] = [{"type": "author", "name": "tester"}, {"url": "https://example.test/linked.vpk"}]
    d2.files["https://example.test/linked.vpk"] = b"linkeddata"
    res = d2api.handle_api("install_mod", params)
    assert res["success"] is True
    assert (Path(base.mods_dir) / res["folder"] / "linked.vpk").read_bytes() == b"linkeddata"

    params = _mod_params(name="Linked Zip", label=None, file=None, cat_id="wards", preview=None)
    params["mod"]["links"] = [{"url": "https://example.test/linked.zip"}]
    d2.files["https://example.test/linked.zip"] = _zip_bytes({"inside.txt": "inzip"})
    res = d2api.handle_api("install_mod", params)
    assert res["success"] is True
    assert (Path(base.mods_dir) / res["folder"] / "inside.txt").read_text() == "inzip"

    # no compatible file
    params = _mod_params(name="No File", label=None, file=None, cat_id="wards", preview=None)
    params["mod"]["links"] = [{"url": "https://example.test/not-a-mod.txt"}]
    res = d2api.handle_api("install_mod", params)
    assert res["success"] is False and "No compatible mod file" in res["error"]

    # failed download cleans up target folder
    res = d2api.handle_api("install_mod", _mod_params(name="Broken", label=None, file="missing.vpk", cat_id="wards", preview=None))
    assert res["success"] is False and "Failed to download" in res["error"]
    assert not (Path(base.mods_dir) / "D2PFX WARDS - Broken").exists()


def test_prune_metadata_cache(d2, isolated_base):
    cache_dir = Path(d2.cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    (cache_dir / "mods.json").write_text("{}", encoding="utf-8")
    (cache_dir / "constants.json").write_text("{}", encoding="utf-8")
    assert d2api.handle_api("prune_metadata_cache") == {"success": True}
    assert not (cache_dir / "mods.json").exists() and not (cache_dir / "constants.json").exists()


# --------------------------------------------------------------------------- #
# catalogue filters / search / sort with a stub DataManager
# --------------------------------------------------------------------------- #
CATALOGUE_MODS = [
    {"name": "Alpha", "label": "Red", "preview": "a.webp", "meta": {"date": 100}, "tags": {"adult": True}, "author": "Alice", "links": []},
    {"name": "Beta", "label": "", "preview": "https://cdn.test/b.webp", "meta": {"date": 300}, "tags": {"anime": True}, "author": "Bob", "links": []},
    {"name": "Gamma", "label": "", "preview": None, "meta": {"date": 200}, "tags": {"css": True}, "author": "Carol", "links": []},
    {
        "name": "Crimson",
        "label": "Blue Style",
        "preview": "c.webp",
        "meta": {"date": 200},
        "tags": {},
        "author": "Alice",
        "links": [{"type": "author", "name": "Alice"}],
        "styles": [{"label": "Blue", "preview": "c1.webp"}, {"label": "Green", "preview": "c2.webp"}],
    },
    {"name": "Delta", "label": "", "preview": None, "meta": {"date": 400}, "tags": ["adult", "anime"], "author": "Dave", "links": []},
]


class StubDM:
    def __init__(self):
        self.metadata = {}
        self.constants = {}

    def load(self):
        return True

    def get_categories(self):
        return ["wards", "river"]

    def get_category_name(self, cid):
        return cid.title()

    def get_category_description(self, cid):
        return f"{cid} desc"

    def get_mods(self, cat_id):
        return [dict(m) for m in CATALOGUE_MODS]

    def get_preview_url(self, cat_id, filename):
        return f"prev://{cat_id}/{filename}"


def test_get_categories_and_mods_filters_search_sort(monkeypatch, isolated_base):
    monkeypatch.setattr(d2api, "DataManager", StubDM)
    cats = d2api.handle_api("get_categories")
    assert cats == [
        {"id": "wards", "name": "Wards", "description": "wards desc"},
        {"id": "river", "name": "River", "description": "river desc"},
    ]

    # default: adult and css hidden, anime kept; styles expanded
    mods = d2api.handle_api("get_mods", {"cat_id": "wards"})
    names = [m["name"] for m in mods]
    assert "Alpha" not in names and "Gamma" not in names and "Delta" not in names
    assert "Beta" in names and "Crimson" in names
    assert names.count("Crimson") == 2  # styles list expands into separate entries
    crimson = [m for m in mods if m["name"] == "Crimson"]
    assert {m["label"] for m in crimson} == {"Blue", "Green"}
    assert crimson[0]["preview_url"].startswith("prev://wards/")
    beta = next(m for m in mods if m["name"] == "Beta")
    assert beta["preview_url"] == "https://cdn.test/b.webp"

    # turning off the NSFW filter reveals adult mods; anime filter hides anime
    config.set("d2pfx_filter_nsfw", False)
    names = [m["name"] for m in d2api.handle_api("get_mods", {"cat_id": "wards"})]
    assert "Alpha" in names and "Gamma" not in names
    config.set("d2pfx_filter_anime", True)
    names = [m["name"] for m in d2api.handle_api("get_mods", {"cat_id": "wards"})]
    assert "Beta" not in names and "Delta" not in names and "Alpha" in names and "Crimson" in names
    config.set("d2pfx_filter_anime", False)

    # search tokens
    names = [m["name"] for m in d2api.handle_api("get_mods", {"cat_id": "wards", "search": "by:alice"})]
    assert set(names) == {"Alpha", "Crimson"}
    names = [m["name"] for m in d2api.handle_api("get_mods", {"cat_id": "wards", "search": "tag:anime"})]
    assert "Beta" in names and "Delta" in names and "Alpha" not in names
    labels = [m["label"] for m in d2api.handle_api("get_mods", {"cat_id": "wards", "search": "blue"})]
    assert "Blue" in labels or "Blue Style" in labels
    names = [m["name"] for m in d2api.handle_api("get_mods", {"cat_id": "wards", "search": "alpha"})]
    assert names == ["Alpha"]

    # sorting
    names = [m["name"] for m in d2api.handle_api("get_mods", {"cat_id": "wards", "sort_mode": "a-z"})]
    assert names == sorted(names, key=str.lower)
    names = [m["name"] for m in d2api.handle_api("get_mods", {"cat_id": "wards", "sort_mode": "z-a"})]
    assert names == sorted(names, key=str.lower, reverse=True)
    dates_old = [(m.get("meta") or {}).get("date", 0) for m in d2api.handle_api("get_mods", {"cat_id": "wards", "sort_mode": "old"})]
    assert dates_old == sorted(dates_old)
    dates_new = [(m.get("meta") or {}).get("date", 0) for m in d2api.handle_api("get_mods", {"cat_id": "wards", "sort_mode": "new"})]
    assert dates_new == sorted(dates_new, reverse=True)
    # sort token inside the search string works too
    names = [m["name"] for m in d2api.handle_api("get_mods", {"cat_id": "wards", "search": "sort:z-a"})]
    assert names == sorted(names, key=str.lower, reverse=True)
    # DataManager.load() False -> empty lists
    class EmptyDM(StubDM):
        def load(self):
            return False

    monkeypatch.setattr(d2api, "DataManager", EmptyDM)
    with pytest.raises(RuntimeError, match="could not be loaded"):
        d2api.handle_api("get_categories")
    with pytest.raises(RuntimeError, match="could not be loaded"):
        d2api.handle_api("get_mods", {"cat_id": "wards"})


# --------------------------------------------------------------------------- #
# build hooks
# --------------------------------------------------------------------------- #
def _make_vpk(path, files):
    src = Path(str(path) + "_src")
    for rel, content in files.items():
        target = src / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    vpk_utils.pack(str(src), str(path), chunk_size=None)
    import shutil

    shutil.rmtree(src)


def test_build_hook_scan_merge_maps_and_cursors(tmp_path, monkeypatch, isolated_base):
    mods_dir = Path(base.mods_dir)
    # a normal priority VPK mod
    normal = mods_dir / "NormalMod"
    normal.mkdir()
    _make_vpk(normal / "normal.vpk", {"custom/overlap.txt": "normal", "custom/normal_only.txt": "n"})
    (normal / "manifest.json").write_text(json.dumps({"browser": "d2pfx", "name": "NormalMod", "category": "wards"}), encoding="utf-8")
    # a high priority category VPK mod
    priority = mods_dir / "PriorityMod"
    priority.mkdir()
    _make_vpk(priority / "priority.vpk", {"custom/overlap.txt": "high"})
    (priority / "manifest.json").write_text(json.dumps({"browser": "d2pfx", "name": "PriorityMod", "category": "river"}), encoding="utf-8")
    # a terrain map mod
    terrain = mods_dir / "MapMod"
    (terrain / "maps").mkdir(parents=True)
    _make_vpk(terrain / "maps" / "map.vpk", {"maps/dota_map.txt": "map"})
    (terrain / "manifest.json").write_text(json.dumps({"browser": "d2pfx", "name": "MapMod", "category": "terrains"}), encoding="utf-8")
    # cursor mod
    cursor = mods_dir / "CursorMod"
    (cursor / "cursor").mkdir(parents=True)
    (cursor / "cursor" / "arrow.cur").write_bytes(b"NEWCURSOR")
    (cursor / "manifest.json").write_text(json.dumps({"browser": "d2pfx", "name": "CursorMod", "category": "cursors"}), encoding="utf-8")
    # a non-d2pfx mod ignored by hooks
    (mods_dir / "Plain").mkdir()
    (mods_dir / "Plain" / "manifest.json").write_text("{}", encoding="utf-8")

    config.write_json_file(base.mods_config_dir, {"NormalMod": True, "PriorityMod": True, "MapMod": True, "CursorMod": True, "Plain": True})
    mods_shared.scan_mods()
    mod_list = ["NormalMod", "PriorityMod", "MapMod", "CursorMod", "Plain"]

    normalized, high, map_paths, cursors = build_hook.scan_d2pfx_mods(mod_list)
    assert list(normalized) == ["NormalMod"] and list(high) == ["PriorityMod"]
    assert len(map_paths) == 1 and len(cursors) == 1

    compile_out = tmp_path / "compile_out"
    compile_out.mkdir()
    merge_dir = tmp_path / "vpk_merge"
    out_dir = tmp_path / "output_lang"
    out_dir.mkdir()
    monkeypatch.setattr(constants, "minify_dota_compile_output_path", str(compile_out))
    monkeypatch.setattr(base, "merge_dir", str(merge_dir))
    monkeypatch.setattr(base, "build_dir", str(tmp_path / "vpk_build"))
    monkeypatch.setattr(base, "replace_dir", str(tmp_path / "vpk_replace"))
    prefix = tmp_path / "vpk_merge"
    monkeypatch.setattr(helper_mod(), "output_path", str(out_dir))

    # fake dota game root for cursors
    game_root = tmp_path / "dota_game"
    (game_root / "dota" / "resource" / "cursor").mkdir(parents=True)
    fake_pak = game_root / "dota" / "pak01_dir.vpk"
    fake_pak.write_bytes(b"x")
    (game_root / "dota" / "resource" / "cursor" / "arrow.cur").write_bytes(b"OLDCURSOR")
    monkeypatch.setattr(constants, "dota_game_pak_path", str(fake_pak))

    build_hook.run_pre_build(mod_list)
    # normal layer wrote both files
    assert (compile_out / "custom" / "overlap.txt").read_text() == "normal"
    assert (compile_out / "custom" / "normal_only.txt").read_text() == "n"
    # map pak created with metadata marker
    map_pak = out_dir / "maps" / "dota.vpk"
    assert map_pak.is_file() and vpk_utils.is_minify_pak(str(map_pak))
    assert "maps/dota_map.txt" in set(vpk.open(str(map_pak)))
    # cursor installed and original backed up
    assert (game_root / "dota" / "resource" / "cursor" / "arrow.cur").read_bytes() == b"NEWCURSOR"
    backup_file = Path(base.base_dir) / "backup" / "d2pfx_cursors" / "dota" / "resource" / "cursor" / "arrow.cur"
    assert backup_file.read_bytes() == b"OLDCURSOR"

    # post build: high priority overrides overlap
    build_hook.run_post_build(mod_list)
    assert (compile_out / "custom" / "overlap.txt").read_text() == "high"
    assert (compile_out / "custom" / "normal_only.txt").read_text() == "n"

    # uninstall hook restores the original cursor and removes the backup
    build_hook.restore_d2pfx_cursors()
    assert (game_root / "dota" / "resource" / "cursor" / "arrow.cur").read_bytes() == b"OLDCURSOR"
    assert not (Path(base.base_dir) / "backup" / "d2pfx_cursors").exists()

    # pre_build without map/cursor mods removes stale map pak and restores cursors
    build_hook.run_pre_build(["NormalMod"])
    assert not map_pak.exists() and not (out_dir / "maps").exists()


def helper_mod():
    import helper

    return helper
