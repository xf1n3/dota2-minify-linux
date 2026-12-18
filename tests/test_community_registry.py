import hashlib
import io
import json
import os
import zipfile
from pathlib import Path
from unittest.mock import Mock

import pytest
import requests

from core import base, config
from plugins.community import api as community_api


def _zip_bytes(files, symlink_name=None):
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as zipped:
        for name, contents in files.items():
            zipped.writestr(name, contents)
    if symlink_name:
        archive_bytes = archive.getvalue()
        archive2 = io.BytesIO()
        with zipfile.ZipFile(archive2, "w") as zipped:
            zipped.writestr("placeholder", "x")
            info = zipfile.ZipInfo(symlink_name)
            info.external_attr = (0o120777 << 16)
            zipped.writestr(info, "/etc/passwd")
        return archive2.getvalue()
    return archive.getvalue()


def _sha512(data: bytes) -> str:
    return hashlib.sha512(data).hexdigest()


@pytest.fixture
def env(tmp_path, monkeypatch, isolated_base):
    state = {}

    def read_states():
        return json.loads(json.dumps(state))

    def write_states(key_or_dict, value=None):
        if isinstance(key_or_dict, dict):
            state.update(json.loads(json.dumps(key_or_dict)))
        else:
            state[key_or_dict] = json.loads(json.dumps(value))

    def get_state(name, key, default=None):
        data = state.get(name, {})
        return data.get(key, default) if isinstance(data, dict) else default

    def set_state(name, key, value):
        data = state.get(name)
        if not isinstance(data, dict):
            data = {}
        data[key] = value
        state[name] = data

    monkeypatch.setattr(community_api.utils, "read_states", read_states)
    monkeypatch.setattr(community_api.utils, "write_states", write_states)
    monkeypatch.setattr(community_api.utils, "get_state", get_state)
    monkeypatch.setattr(community_api.utils, "set_state", set_state)
    mod_calls = []
    monkeypatch.setattr(community_api.mods_shared, "set_state", lambda mod, val: mod_calls.append((mod, val)))
    monkeypatch.setattr(community_api.mods_shared, "scan_mods", lambda: mod_calls.append("scan"))
    refreshed = []
    monkeypatch.setattr(community_api, "_refresh_plugin_runtime", lambda plugin_id: refreshed.append(plugin_id))
    return {"root": Path(base.base_dir), "state": state, "mod_calls": mod_calls, "refreshed": refreshed}


def _registry_item(name, item_type, payload=None, tag="v2", versions=None, name_prefix="", extra_files=None, checksum=True):
    files = dict(extra_files or {})
    if item_type == "mod":
        files.setdefault("manifest.json", json.dumps({"name": name}))
        files.setdefault("files/example.txt", "mod")
    elif item_type == "plugin":
        files.setdefault("manifest.json", json.dumps({"id": f"{name.lower().replace(' ', '-')}-id", "name": name}))
        files.setdefault("ui/index.html", "<html></html>")
    files.update(payload or {})
    data = _zip_bytes(files)
    if name_prefix:
        data = _zip_bytes({f"{name_prefix}/{k}": v for k, v in files.items()})
    item = {
        "type": item_type,
        "name": name,
        "repo": f"https://github.com/test/{name.lower().replace(' ', '-')}",
        "preview": "https://example.test/preview.png",
        "notes": "https://example.test/notes.md",
        "manifest": "https://example.test/manifest.json",
        "asset-url": "https://example.test/{tag}/" + name.lower().replace(" ", "-") + ".zip",
    }
    if versions is not None:
        item["versions"] = versions
    else:
        item["releases"] = {tag: ["2.0.2"]}
    if checksum:
        item["sha512"] = {tag: _sha512(data)}
    return item, data


def _mock_registry(monkeypatch, registry, downloads=None, notes_text="English notes"):
    # reset the registry cache so the freshly mocked registry is fetched again
    try:
        os.remove(community_api._cache_path())
    except OSError:
        pass
    community_api.utils.set_state(community_api.STATE_REFRESH_KEY, "last_refresh", 0)
    response = Mock()
    response.raise_for_status.return_value = None
    response.text = notes_text
    current = {"registry": registry}

    def fake_get(url, **kwargs):
        if url == community_api.REGISTRY_URL:
            response.json.return_value = current["registry"]
            return response
        response.text = notes_text
        return response

    def fake_download(url, target_path, **kwargs):
        for key, payload in (downloads or {}).items():
            if key in url:
                with open(target_path, "wb") as fh:
                    fh.write(payload)
                return True
        return False

    monkeypatch.setattr(community_api.requests, "get", fake_get)
    monkeypatch.setattr(community_api.fs, "download_file", fake_download)
    return current


def test_registry_is_cached_and_reused(env, monkeypatch):
    registry = [{"type": "mod", "name": "Cached Mod"}]
    _mock_registry(monkeypatch, registry)
    assert community_api._get_registry() == registry
    cache_path = Path(base.cache_dir) / "plugins" / "community" / "registry.json"
    assert json.loads(cache_path.read_text(encoding="utf-8")) == registry
    assert env["state"][community_api.STATE_REFRESH_KEY]["last_refresh"] > 0

    def fail_get(*args, **kwargs):
        raise AssertionError("cached registry should be used")

    monkeypatch.setattr(community_api.requests, "get", fail_get)
    assert community_api._get_registry() == registry
    # even after the refresh interval, a network failure falls back to the cache
    env["state"][community_api.STATE_REFRESH_KEY]["last_refresh"] = 0
    monkeypatch.setattr(community_api.requests, "get", lambda *a, **k: (_ for _ in ()).throw(requests.ConnectionError("offline")))
    assert community_api._get_registry() == registry


def test_registry_network_error_without_cache_raises(env, monkeypatch):
    def fail_get(*args, **kwargs):
        raise requests.ConnectionError("offline")

    monkeypatch.setattr(community_api.requests, "get", fail_get)
    with pytest.raises(RuntimeError, match="Failed to fetch the community registry"):
        community_api._get_registry()


def test_reconcile_install_states_removes_missing_packages(env):
    root = env["root"]
    (root / "mods" / "Present Mod").mkdir(parents=True)
    present_theme = root / "themes" / "Present Theme.css"
    present_theme.write_text("body {}", encoding="utf-8")
    env["state"][community_api.STATES_KEY] = {
        "mod:Present Mod": {"type": "mod", "path": "mods/Present Mod"},
        "theme:Present Theme": {"type": "theme", "files": ["themes/Present Theme.css"]},
        "mod:Missing Mod": {"type": "mod", "path": "mods/Missing Mod"},
        "plugin:Missing Plugin": {"type": "plugin", "path": "plugins/Missing Plugin"},
        "weird": {"type": "other"},
    }
    community_api.reconcile_install_states()
    assert set(env["state"][community_api.STATES_KEY]) == {"mod:Present Mod", "theme:Present Theme"}


@pytest.mark.parametrize(
    ("item_type", "item_name", "expected_path", "extra_record"),
    [
        ("mod", "Example Mod", "mods/Example Mod", {}),
        ("plugin", "Example Plugin", "plugins/Example Plugin", {"plugin_id": "example-plugin-id"}),
    ],
)
def test_folder_package_install_update_and_uninstall(env, monkeypatch, item_type, item_name, expected_path, extra_record):
    payload_v2 = _zip_bytes(
        {
            "manifest.json": json.dumps({"name": item_name, "id": "example-plugin-id"}) if item_type == "plugin" else json.dumps({"name": item_name}),
            **({"ui/index.html": "<html>v2</html>"} if item_type == "plugin" else {"files/example.txt": "v2"}),
        }
    )
    payload_v3 = _zip_bytes(
        {
            "manifest.json": json.dumps({"name": item_name, "id": "example-plugin-id"}) if item_type == "plugin" else json.dumps({"name": item_name}),
            **({"ui/index.html": "<html>v3</html>"} if item_type == "plugin" else {"files/example.txt": "v3"}),
        }
    )
    item, _ = _registry_item(item_name, item_type, {}, tag="v2")
    item["releases"] = {"v2": ["2.0.2"], "v3": ["2.0.2"]}
    item["sha512"] = {"v2": _sha512(payload_v2), "v3": _sha512(payload_v3)}
    downloads = {"v2": payload_v2, "v3": payload_v3}
    _mock_registry(monkeypatch, [item], downloads={"/v2/": payload_v2, "/v3/": payload_v3})
    key = f"{item_type}:{item_name}"

    result = community_api.install_item({"id": key})
    assert result["success"] is True
    record = result["installed"]
    assert record["tag"] == "v3" or record["tag"] == "v2"  # latest compatible (v3 wins numerically)
    assert record["type"] == item_type and record["name"] == item_name and record["path"] == expected_path
    for k, v in extra_record.items():
        assert record[k] == v
    target = Path(base.base_dir) / expected_path
    assert target.is_dir()
    assert env["state"][community_api.STATES_KEY][key] == record
    if item_type == "mod":
        assert ("Example Mod", True) in env["mod_calls"]
        assert (target / "files" / "example.txt").read_text() == "v3"
    else:
        assert env["refreshed"] == ["example-plugin-id"]
        assert (target / "ui" / "index.html").read_text() == "<html>v3</html>"

    with pytest.raises(ValueError, match="already installed"):
        community_api.install_item({"id": key})
    with pytest.raises(ValueError, match="already up to date"):
        community_api.update_item({"id": key})

    # downgrade case: installed v2, registry newest v3 -> update works
    record["tag"] = "v2"
    env["state"][community_api.STATES_KEY][key]["tag"] = "v2"
    # replace content with v2 first via a fresh install simulation
    community_api._delete_record_files(env["state"][community_api.STATES_KEY][key], item_type)
    env["state"][community_api.STATES_KEY][key]["tag"] = "v2"
    (target).mkdir(parents=True)
    (target / "manifest.json").write_text("{}", encoding="utf-8")
    result = community_api.update_item({"id": key})
    assert result["success"] is True and result["installed"]["tag"] == "v3"
    assert (target / "ui" / "index.html").read_text() == "<html>v3</html>" if item_type == "plugin" else (target / "files" / "example.txt").read_text() == "v3"

    result = community_api.uninstall_item({"id": key})
    assert result["success"] is True
    assert not target.exists()
    assert key not in env["state"][community_api.STATES_KEY]
    if item_type == "mod":
        assert ("Example Mod", False) in env["mod_calls"]
    else:
        assert env["refreshed"][-1] == "example-plugin-id"
    with pytest.raises(ValueError, match="not installed"):
        community_api.uninstall_item({"id": key})


def test_download_failure_and_checksum_mismatch(env, monkeypatch):
    item, payload = _registry_item("Broken Mod", "mod")
    item["sha512"] = {"v2": "0" * 128}
    _mock_registry(monkeypatch, [item], downloads={"/v2/": payload})
    with pytest.raises(ValueError, match="checksum"):
        community_api.install_item({"id": "mod:Broken Mod"})
    assert not (Path(base.mods_dir) / "Broken Mod").exists()
    assert "mod:Broken Mod" not in env["state"].get(community_api.STATES_KEY, {})

    item2, payload2 = _registry_item("No Download", "mod")
    _mock_registry(monkeypatch, [item2], downloads={})
    with pytest.raises(RuntimeError, match="Failed to download"):
        community_api.install_item({"id": "mod:No Download"})
    assert "mod:No Download" not in env["state"].get(community_api.STATES_KEY, {})


def test_zip_security_rejects_traversal_and_symlinks(env, monkeypatch):
    traversal_zip = _zip_bytes({"manifest.json": "{}", "../evil.txt": "bad"})
    item, _ = _registry_item("Evil Mod", "mod", checksum=False)
    item["sha512"] = {"v2": _sha512(traversal_zip)}
    _mock_registry(monkeypatch, [item], downloads={"/v2/": traversal_zip})
    with pytest.raises(ValueError, match="Unsafe path"):
        community_api.install_item({"id": "mod:Evil Mod"})
    assert not (env["root"] / "evil.txt").exists()
    assert not (env["root"] / "mods" / "evil.txt").exists()

    symlink_zip = _zip_bytes({}, symlink_name="link")
    item2, _ = _registry_item("Link Mod", "mod", checksum=False)
    item2["sha512"] = {"v2": _sha512(symlink_zip)}
    _mock_registry(monkeypatch, [item2], downloads={"/v2/": symlink_zip})
    with pytest.raises(ValueError, match="Symbolic links"):
        community_api.install_item({"id": "mod:Link Mod"})


def test_invalid_package_names_and_unmanaged_folder(env, monkeypatch):
    for bad in ("CON", "bad/name", "bad:name", "", ".", "trailing. "):
        with pytest.raises(ValueError):
            community_api._safe_package_name(bad)
    item, payload = _registry_item("Existing Mod", "mod")
    _mock_registry(monkeypatch, [item], downloads={"/v2/": payload})
    existing = Path(base.mods_dir) / "Existing Mod"
    existing.mkdir(parents=True)
    with pytest.raises(FileExistsError):
        community_api.install_item({"id": "mod:Existing Mod"})


def test_plugin_validation_errors(env, monkeypatch):
    # missing ui/index.html
    bad_zip = _zip_bytes({"manifest.json": json.dumps({"id": "p1"})})
    item, _ = _registry_item("Bad Plugin", "plugin", checksum=False)
    item["sha512"] = {"v2": _sha512(bad_zip)}
    _mock_registry(monkeypatch, [item], downloads={"/v2/": bad_zip})
    with pytest.raises(ValueError, match="ui/index.html"):
        community_api.install_item({"id": "plugin:Bad Plugin"})
    # missing manifest id
    no_id_zip = _zip_bytes({"manifest.json": "{}", "ui/index.html": "<html></html>"})
    item2, _ = _registry_item("No Id Plugin", "plugin", checksum=False)
    item2["sha512"] = {"v2": _sha512(no_id_zip)}
    _mock_registry(monkeypatch, [item2], downloads={"/v2/": no_id_zip})
    with pytest.raises(ValueError, match="non-empty id"):
        community_api.install_item({"id": "plugin:No Id Plugin"})
    # duplicate id with an already installed plugin folder
    dup_dir = Path(base.plugins_dir) / "ExistingPlugin"
    dup_dir.mkdir(parents=True)
    (dup_dir / "manifest.json").write_text(json.dumps({"id": "taken-id"}), encoding="utf-8")
    dup_zip = _zip_bytes({"manifest.json": json.dumps({"id": "taken-id"}), "ui/index.html": "<html></html>"})
    item3, _ = _registry_item("Dup Plugin", "plugin", checksum=False)
    item3["sha512"] = {"v2": _sha512(dup_zip)}
    _mock_registry(monkeypatch, [item3], downloads={"/v2/": dup_zip})
    with pytest.raises(ValueError, match="already uses the id"):
        community_api.install_item({"id": "plugin:Dup Plugin"})


def test_theme_install_uninstall_collision_and_validation(env, monkeypatch):
    root = env["root"]
    item, payload = _registry_item("Example Theme", "theme", {"theme.css": "body{}", "assets/extra.txt": "x"})
    _mock_registry(monkeypatch, [item], downloads={"/v2/": payload})
    result = community_api.install_item({"id": "theme:Example Theme"})
    assert result["success"] is True
    record = result["installed"]
    assert set(record["files"]) == {"themes/Example Theme.css", "themes/assets/extra.txt"}
    assert (root / "themes" / "Example Theme.css").read_text() == "body{}"
    assert (root / "themes" / "assets" / "extra.txt").read_text() == "x"
    config.set("theme", "Example Theme")
    community_api.uninstall_item({"id": "theme:Example Theme"})
    assert not (root / "themes" / "Example Theme.css").exists()
    assert not (root / "themes" / "assets").exists()
    assert config.read_json_file(base.main_config_file_dir).get("theme") == "light"

    # refuses to overwrite an unmanaged theme file
    (root / "themes" / "Taken.css").write_text("existing", encoding="utf-8")
    item2, payload2 = _registry_item("Taken", "theme", {"whatever.css": "new"})
    _mock_registry(monkeypatch, [item2], downloads={"/v2/": payload2})
    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        community_api.install_item({"id": "theme:Taken"})
    assert (root / "themes" / "Taken.css").read_text() == "existing"

    # theme without a stylesheet
    no_css = _zip_bytes({"readme.txt": "no css here"})
    item3, _ = _registry_item("No Css", "theme", checksum=False)
    item3["sha512"] = {"v2": _sha512(no_css)}
    _mock_registry(monkeypatch, [item3], downloads={"/v2/": no_css})
    with pytest.raises(ValueError, match="does not contain a CSS"):
        community_api.install_item({"id": "theme:No Css"})

    # nested main stylesheet is rejected
    nested = _zip_bytes({"readme.txt": "x", "css/main.css": "body{}"})
    item4, _ = _registry_item("Nested", "theme", checksum=False)
    item4["sha512"] = {"v2": _sha512(nested)}
    _mock_registry(monkeypatch, [item4], downloads={"/v2/": nested})
    with pytest.raises(ValueError, match="package root"):
        community_api.install_item({"id": "theme:Nested"})


def test_single_root_folder_zip_is_flattened(env, monkeypatch):
    item, payload = _registry_item("Flattened Mod", "mod", name_prefix="Flattened Mod-1.0")
    _mock_registry(monkeypatch, [item], downloads={"/v2/": payload})
    result = community_api.install_item({"id": "mod:Flattened Mod"})
    assert result["success"] is True
    assert (Path(base.mods_dir) / "Flattened Mod" / "manifest.json").is_file()
    assert (Path(base.mods_dir) / "Flattened Mod" / "files" / "example.txt").is_file()


def test_catalogue_enrichment_details_and_release_validation(env, monkeypatch):
    good_item, _ = _registry_item("Good Mod", "mod")
    good_item["preview"] = "https://example.test/good.png"
    old_item = {"type": "mod", "name": "Old Mod", "versions": ["1.0"], "asset-url": "https://example.test/{tag}/old.zip"}
    bad_item = {"type": "mod", "name": "Bad Asset", "releases": {"v1": ["2.0.2"]}, "asset-url": "http://insecure/{tag}/x.zip"}
    no_compat = {"type": "mod", "name": "No Compat", "releases": {"v1": ["1.0"]}, "asset-url": "https://example.test/{tag}/x.zip"}
    plugin_item, _ = _registry_item("Good Plugin", "plugin")
    registry = [good_item, old_item, bad_item, no_compat, plugin_item, {"type": "unknown", "name": "Ignore Me"}, {"name": "missing type"}]
    _mock_registry(monkeypatch, registry, notes_text="<!-- lang:en -->\n\nHello notes\n\n<!-- lang:ru -->\n\nПривет\n")
    catalogue = community_api.get_catalogue()
    by_id = {entry["id"]: entry for entry in catalogue}
    assert "mod:Old Mod" not in by_id
    assert "mod:No Compat" not in by_id
    assert "mod:Ignore Me" not in by_id
    good = by_id["mod:Good Mod"]
    assert good["available"] is True and good["latest_tag"] == "v2" and good["compatible_versions"] == ["2.0.2"]
    assert good["installed"] is False and good["update_available"] is False and good["error"] is None
    bad = by_id["mod:Bad Asset"]
    assert bad["available"] is False and bad["error"] and "invalid asset URL" in bad["error"]
    assert by_id["plugin:Good Plugin"]["type"] == "plugin"

    # installed incompatible package stays visible and is flagged
    env["state"][community_api.STATES_KEY] = {
        "mod:Old Mod": {"type": "mod", "name": "Old Mod", "tag": "v2", "path": "mods/Old Mod"}
    }
    catalogue = {entry["id"]: entry for entry in community_api.get_catalogue()}
    old = catalogue["mod:Old Mod"]
    assert old["installed"] is True and old["installed_compatible"] is False and old["available"] is False

    details = community_api.get_item_details({"id": "mod:Good Mod"})
    assert details["notes"] == "Hello notes"
    assert details["manifest_url"] == good_item["manifest"]
    with pytest.raises(ValueError, match="no longer exists"):
        community_api.get_item_details({"id": "mod:Missing"})

    # release helpers
    with pytest.raises(ValueError, match="No release supports"):
        community_api._latest_release({**good_item, "releases": {"v9": ["1.0"]}})
    with pytest.raises(ValueError, match="SHA-512"):
        community_api._latest_release({**good_item, "sha512": {"v2": "nothex"}})
    with pytest.raises(ValueError, match="asset URL template"):
        community_api._latest_release({**good_item, "asset-url": "https://example.test/no-placeholder.zip"})
    assert community_api._version_list("1, 2 ,3") == ["1", "2", "3"]
    assert community_api._version_list(["a", " b "]) == ["a", "b"]
    assert community_api._version_list(None) == []

    with pytest.raises(ValueError, match="Unknown community registry action"):
        community_api.handle_api("nope")
    assert isinstance(community_api.handle_api("get_catalogue"), list)
