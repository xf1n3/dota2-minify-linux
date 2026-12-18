import base64
import http.client
import json
import os
import shutil
import threading
import time
import zipfile
from pathlib import Path
from unittest.mock import MagicMock

import pytest

import conditions
import helper
from core import base, config, constants, mods_shared, utils
from ui import Api
from ui.services.config_service import ConfigService
from ui.services.patch_service import PatchService
import ui.app as ui_app


@pytest.fixture
def full_home(isolated_base):
    utils.sync_builtin_assets()
    return isolated_base


def test_localization_falls_back_to_english_for_missing_locale(monkeypatch):
    service = ConfigService()
    with monkeypatch.context() as m:
        m.setattr(config, "get", lambda key, default=None: None)
        loc = service.get_localization("")
    assert loc["close_dota_terminal"]
    with monkeypatch.context() as m:
        m.setattr(config, "get", lambda key, default=None: "missing")
        assert service.get_current_locale() == "en"


def test_get_mods_lists_builtin_mods_and_respects_workshop_lock(full_home, monkeypatch):
    monkeypatch.setattr(conditions, "workshop_installed", False)
    api = Api()
    mods = api.get_mods()
    names = {m["name"] for m in mods}
    assert len(mods) == 33
    assert "#base" not in names and "#DevTools" not in names and "#English Fix" not in names
    by_name = {m["name"]: m for m in mods}
    assert by_name["Custom Cursor"]["untickable"] is False
    assert by_name["User Styles"]["always"] is False
    # CSS/XML mods need Workshop Tools and are locked until the toolkit is available
    assert by_name["User Styles"]["untickable"] is True
    assert by_name["Transparent HUD"]["untickable"] is True
    assert by_name["Transparent HUD"]["enabled"] is False
    assert by_name["Auto Accept Match"]["untickable"] is True
    # mods without workshop dependency stay tickable
    assert by_name["Remove Sprays"]["untickable"] is False
    for mod in mods:
        assert mod["preview"] is None or mod["preview"].startswith("data:image/")
    # toggling works for tickable mods
    assert api.set_mods({"Remove Sprays": True}) is True
    mods = {m["name"]: m for m in api.get_mods()}
    assert mods["Remove Sprays"]["enabled"] is True
    assert api.set_mods({"Transparent HUD": True}) is True  # ignored because untickable
    mods = {m["name"]: m for m in api.get_mods()}
    assert mods["Transparent HUD"]["enabled"] is False
    # always mods are skipped by set_mods
    assert api.set_mods({"#base": False}) is True
    assert mods_shared.get_state("#base") is False


def test_mod_details_notes_preview_methods_and_locale(full_home, monkeypatch):
    monkeypatch.setattr(conditions, "workshop_installed", False)
    api = Api()
    en = api.get_mod_details("User Styles", "en")
    ru = api.get_mod_details("User Styles", "ru")
    assert en["name"] == "User Styles" and en["display_name"] == "User Styles"
    assert en["has_notes"] and en["has_preview"]
    assert en["preview"].startswith("data:image/png;base64,")
    assert "grab bag" in en["notes"] or "optional interface tweaks" in en["notes"]
    assert "Набор" in ru["notes"]
    method_names = [m["name"] for m in en["methods"]]
    assert "styling.css" in method_names and "manifest.json" in method_names
    styling = next(m for m in en["methods"] if m["name"] == "styling.css")
    assert styling["type"] == "css" and "remove_hero_portraits" in styling["content"] and "line" in styling["badge"]
    manifest = next(m for m in en["methods"] if m["name"] == "manifest.json")
    assert manifest["type"] == "json" and "\n" in manifest["content"]
    # a mod with scripts and a files tree
    auto = api.get_mod_details("Auto Accept Match", "en")
    types = {m["type"] for m in auto["methods"]}
    assert "tree" in types and "python" in types and "xml" in types
    tree = next(m for m in auto["methods"] if m["type"] == "tree")
    assert tree["tree"]["type"] == "directory" and tree["badge"].endswith("file")

    missing = api.get_mod_details("NonExistentMod123")
    assert missing["has_notes"] is False and missing["has_preview"] is False and missing["methods"] == []
    traversal = api.get_mod_details("../config")
    assert traversal["methods"] == [] and traversal["has_notes"] is False


def test_mod_details_for_vpk_mod(full_home, monkeypatch):
    monkeypatch.setattr(conditions, "workshop_installed", False)
    from patch import vpk_utils

    src = full_home / "vpksrc"
    (src / "sub").mkdir(parents=True)
    (src / "sub" / "file.txt").write_text("x", encoding="utf-8")
    vpk_path = Path(base.mods_dir) / "Tiny.vpk"
    vpk_utils.pack(str(src), str(vpk_path), chunk_size=None)
    details = Api().get_mod_details("Tiny.vpk", "en")
    assert details["display_name"] == "Tiny.vpk"
    assert len(details["methods"]) == 1 and details["methods"][0]["type"] == "tree"
    tree = details["methods"][0]["tree"]
    assert any(child["name"] == "sub" for child in tree["children"])


def test_settings_include_native_mod_and_plugin_sections(full_home, monkeypatch):
    monkeypatch.setattr(conditions, "workshop_installed", False)
    api = Api()
    data = api.get_settings()
    schema, values = data["schema"], data["values"]
    native = [i for i in schema if not i.get("mod") and not i.get("plugin")]
    assert len(native) == 10
    keys = {i["key"] for i in native}
    assert {"locale", "output_locale", "theme", "patch_on_launch", "fix_options", "steam_id", "apply_for_all", "opt_out_vpk_metadata", "non_chunked_vpk"} <= keys
    # plugin settings from d2pfx manifest
    plugin_items = [i for i in schema if i.get("plugin") == "d2pfx"]
    assert {i["key"] for i in plugin_items} == {"d2pfx_filter_nsfw", "d2pfx_filter_anime", "d2pfx_auto_refresh_catalogue"}
    assert values["d2pfx_filter_nsfw"] is True
    # mod settings only show for enabled mods
    assert not [i for i in schema if i.get("mod") == "User Styles"]
    mods_shared.set_state("User Styles", True)
    data = api.get_settings()
    mod_items = [i for i in data["schema"] if i.get("mod") == "User Styles"]
    assert len(mod_items) == 17
    assert mod_items[0]["value_key"] == "mod:User Styles:remove_hero_portraits"
    assert mod_items[0].get("mod_display_name", mod_items[0]["mod"]) == "User Styles"
    # manifests that declare a display name expose it for the section title
    named = Path(base.mods_dir) / "NamedMod"
    named.mkdir()
    (named / "manifest.json").write_text(json.dumps({"name": "Pretty Name", "settings": [{"key": "opt", "text": "Opt", "type": "checkbox", "default": False, "force": True}]}), encoding="utf-8")
    mods_shared.set_state("NamedMod", True)
    named_items = [i for i in api.get_settings()["schema"] if i.get("mod") == "NamedMod"]
    assert named_items[0]["mod_display_name"] == "Pretty Name"
    assert named_items[0]["force"] is True
    # set / reset a mod setting
    assert api.set_setting("remove_hero_portraits", True, "User Styles") is True
    assert config.get_mod("User Styles")["remove_hero_portraits"] is True
    assert api.get_settings()["values"]["mod:User Styles:remove_hero_portraits"] is True
    assert api.reset_mod_settings("User Styles") is True
    assert "User Styles" not in (config.get("modconf", {}) or {})
    # native setting write
    assert api.set_setting("patch_on_launch", True) is True
    assert config.get("patch_on_launch") is True
    # reset native settings restores defaults
    assert api.reset_native_settings() is True
    assert config.get("patch_on_launch") is False


def test_parse_setting_item_types():
    parse = ConfigService.parse_setting_item
    assert parse("bad") is None
    item = parse({"key": "f", "type": "number", "default": 10})
    assert item["value_key"] == "f" and item["var_type"] == "int" and item["step"] == 1
    item = parse({"key": "f", "type": "slider", "default": 2.5, "min": 0, "max": 5, "mod": "x"})
    assert item["var_type"] == "float" and item["step"] == 0.1 and item["max"] == 5
    item = parse({"key": "k", "type": "checkbox", "default": True, "advanced": True, "force": True}, mod_folder="M")
    assert item["value_key"] == "mod:M:k" and item["advanced"] is True and item["force"] is True and item["default"] is True
    item = parse({"key": "c", "type": "combo", "items": ["a", "b"]})
    assert item["items"] == ["a", "b"]
    item = parse({"key": "col", "type": "color"})
    assert item["default"] == ""
    item = parse({"key": "lst", "type": "list"})
    assert item["default"] == []
    item = parse({"key": "btn", "type": "button"}, plugin_folder="p")
    assert item["plugin"] == "p"


def test_language_game_language_and_theme_services(full_home, monkeypatch, tmp_path):
    out_root = tmp_path / "langs"
    out_dirs = []
    for name in ("dota_dutch", "dota_turkish", "dota_russian"):
        d = out_root / name
        d.mkdir(parents=True)
        out_dirs.append(str(d))
    monkeypatch.setattr(constants, "minify_dota_possible_language_output_paths", out_dirs)
    helper.output_path = out_dirs[0]
    api = Api()
    assert api.set_game_language("turkish") is True
    assert config.get("output_locale") == "turkish"
    assert "dota_turkish" in helper.output_path
    assert config.get("output_path") == helper.output_path
    assert api.set_game_language("english") is True
    assert config.get("output_locale") == "english"
    assert "dota_dutch" in helper.output_path
    assert api.get_current_game_language() == "english"
    assert "english" in api.get_available_game_languages()
    assert "turkish" in api.get_available_game_languages()

    assert api.set_locale("ru") is True
    assert api.get_current_locale() == "ru"
    assert api.get_localization("ru")["button_patch"] == "ПАТЧИТЬ"
    assert "ru" in api.get_available_languages()

    themes = {t["value"] for t in api.get_available_themes()}
    assert {"light", "dark"} <= themes
    dark = api.get_theme_css("dark")
    assert "--bg-primary" in dark and "color-scheme: dark" in dark
    assert api.get_theme_css("../evil") == api.get_theme_css("light")
    assert ConfigService.extract_bg_color(dark) == "#0e1017"
    injected = ConfigService.inject_theme_into_content("<html><head></head><body></body></html>", dark, "body{}")
    assert '<style id="minify-base">body{}</style>' in injected and '<style id="minify-theme">' in injected
    assert "dark" in injected


def test_run_mod_function_and_misc_endpoints(full_home, monkeypatch):
    api = Api()
    assert api.run_mod_function("MissingMod", "anything") is False
    mod_folder = Path(base.mods_dir) / "UtilityMod"
    mod_folder.mkdir()
    (mod_folder / "script_utility.py").write_text("def demo():\n    return True\n", encoding="utf-8")
    called = {}
    monkeypatch.setattr(helper, "exec_script_function", lambda script, mod, fn: called.setdefault("args", (script, mod, fn)))
    assert api.run_mod_function("UtilityMod", "demo") is True
    assert called["args"][1:] == ("UtilityMod", "demo")
    assert api.get_version() == base.VERSION
    assert isinstance(api.is_frozen(), bool)
    assert api.is_debug_env() is False
    assert api.open_url("file:///etc/passwd") is False
    opened = []
    monkeypatch.setattr(ui_app.webbrowser, "open", lambda url: opened.append(url) or True)
    assert api.open_url("https://example.com") is True
    assert opened == ["https://example.com"]
    # state file round-trip
    assert api.get_state("my_key", 5) == 5
    assert api.set_state("my_key", {"a": 1}) is True
    assert api.get_state("my_key") == {"a": 1}
    # readme/license content
    content = api.get_readme_content()
    assert content["success"] is True and "dota2-minify-linux" in content["readme"] and "GNU GENERAL PUBLIC LICENSE" in content["license"]
    # debug zip (avoid launching xdg-open)
    monkeypatch.setattr(ui_app.fs, "open_thing", lambda *a, **k: None)
    result = api.create_debug_zip()
    assert result["success"] is True
    zip_path = Path(base.base_dir) / result["file"]
    assert zip_path.is_file()
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        assert "diag.txt" in names
        diag = zf.read("diag.txt").decode()
        assert "=== OS ===" in diag and "=== Tools ===" in diag and "=== RAM ===" in diag


def test_legacy_mods_endpoints(full_home):
    api = Api()
    old1 = full_home / "mods_old_1"
    old2 = full_home / "mods_old_2"
    (old1 / "Stale").mkdir(parents=True)
    (old1 / "Stale" / "a.txt").write_text("stale", encoding="utf-8")
    (old2 / "Imported").mkdir(parents=True)
    (old2 / "Imported" / "b.txt").write_text("new", encoding="utf-8")
    (old2 / "User Styles").mkdir()
    existing = set(api.get_legacy_mods())
    assert "mods_old_2/Imported" in existing
    assert "mods_old_2/User Styles" not in existing  # already exists in mods dir
    result = api.import_legacy_mods(True)
    assert result["migrated"] == ["Imported"]
    assert "User Styles" in result["discarded"]
    assert (Path(base.mods_dir) / "Imported" / "b.txt").is_file()
    assert not old1.exists() and not old2.exists()
    assert api.get_legacy_mods() == []


def test_workshop_tools_check_extract_and_download(full_home, monkeypatch, tmp_path):
    api = Api()
    override = tmp_path / "rescomproot"
    extracted_exe = override / "game" / "bin" / "win64" / "resourcecompiler.exe"
    monkeypatch.setattr(base, "is_linux", True)
    monkeypatch.setattr(base, "rescomp_override_dir", str(override))
    monkeypatch.setattr(constants, "rescomp_override", False)
    monkeypatch.setattr(conditions, "is_compiler_found", lambda: True)
    monkeypatch.setattr(conditions, "workshop_installed", True)
    assert api.check_workshop_tools_needed() is True
    monkeypatch.setattr(constants, "rescomp_override", True)
    assert api.check_workshop_tools_needed() is False

    # extraction with fake tool paths
    src_bin = tmp_path / "src_tools" / "bin"
    (src_bin / "win64").mkdir(parents=True)
    (src_bin / "win64" / "resourcecompiler.exe").write_bytes(b"MZ")
    gameinfo = tmp_path / "src_tools" / "gameinfo.gi"
    gameinfo.write_text("gameinfo", encoding="utf-8")
    monkeypatch.setattr(constants, "dota_tools_paths", [str(src_bin), str(gameinfo)])
    monkeypatch.setattr(
        constants,
        "dota_tools_extraction_paths",
        [str(override / "game" / "bin"), str(override / "game" / "dota" / "gameinfo.gi")],
    )

    def fake_recalc():
        constants.dota_resource_compiler_path = str(extracted_exe)

    monkeypatch.setattr(constants, "recalc_rescomp_dirs", fake_recalc)
    monkeypatch.setattr(conditions, "workshop_installed", False)
    assert api.extract_workshop_tools() is True
    assert extracted_exe.read_bytes() == b"MZ"
    assert (override / "game" / "dota" / "gameinfo.gi").read_text(encoding="utf-8") == "gameinfo"
    assert conditions.workshop_installed is True

    # download flow with mocked network
    zip_path_src = tmp_path / "toolkit.zip"
    with zipfile.ZipFile(zip_path_src, "w") as zf:
        zf.writestr("resourcecompiler/game/bin/win64/resourcecompiler.exe", "MZbin")
        zf.writestr("resourcecompiler/content/readme.txt", "hi")

    class FakeResp:
        status_code = 200

        def json(self):
            return {"assets": [{"name": "resourcecompiler.zip", "browser_download_url": "https://example.test/toolkit.zip"}]}

    monkeypatch.setattr(ui_app.requests, "get", lambda *a, **k: FakeResp())

    def fake_download(url, target_path, **kwargs):
        shutil.copy(zip_path_src, target_path)
        return True

    monkeypatch.setattr(ui_app.fs, "download_file", fake_download)
    download_root = tmp_path / "downloaded"
    downloaded_exe = download_root / "game" / "bin" / "win64" / "resourcecompiler.exe"
    monkeypatch.setattr(base, "rescomp_override_dir", str(download_root))
    monkeypatch.setattr(base, "cache_dir", str(tmp_path / "cache"))
    monkeypatch.setattr(constants, "recalc_rescomp_dirs", lambda: setattr(constants, "dota_resource_compiler_path", str(downloaded_exe)))
    monkeypatch.setattr(conditions, "workshop_installed", False)
    assert api.download_workshop_tools() is True
    assert downloaded_exe.read_text(encoding="utf-8") == "MZbin"
    assert (download_root / "content" / "readme.txt").read_text(encoding="utf-8") == "hi"
    assert conditions.workshop_installed is True


def test_plugin_tabs_content_and_api(full_home, monkeypatch):
    monkeypatch.setattr(conditions, "workshop_installed", False)
    api = Api()
    tabs = api.get_plugin_tabs()
    ids = {t["id"] for t in tabs}
    assert {"community", "d2pfx"} <= ids
    for tab in tabs:
        assert tab["name"] and tab["entry_point"].startswith("file://")
    html = api.get_plugin_content("d2pfx")
    assert '<style id="minify-base">' in html and '<style id="minify-theme">' in html
    assert "CYCLE_TAB" in html and "d2pfx_title" in html
    assert api.get_plugin_content("nope") == ""
    loc = api.get_plugin_localization("community", "ru")
    assert loc["community_title"] == "Сообщество"
    assert "button_patch" in loc
    assert api.call_plugin_api("d2pfx", "get_installed_mods") == []
    with pytest.raises(Exception):
        api.call_plugin_api("community", "unknown_action")
    with pytest.raises(FileNotFoundError):
        api.call_plugin_api("missing-plugin", "x")


def test_patch_service_logs_downloads_and_runs_in_thread(monkeypatch):
    import patch as patch_mod
    from patch import unins
    from core import output as out_mod

    release = threading.Event()
    started = threading.Event()

    def fake_patcher():
        started.set()
        out_mod.add_text("custom log line", msg_type="success")
        out_mod.emit_download_progress("task-1", "file.bin", 50, 100, "downloading")
        release.wait(3)
        out_mod.add_text("done", msg_type="info")

    monkeypatch.setattr(patch_mod, "patcher", fake_patcher)
    service = PatchService()
    try:
        assert service.start_patch() == {"status": "started"}
        assert started.wait(2)
        second = service.start_patch()
        assert second == {"status": "already_running"}
        release.set()
        deadline = time.time() + 3
        while service.is_patching() and time.time() < deadline:
            time.sleep(0.02)
        assert service.is_patching() is False
        logs = service.get_logs()
        assert any(entry["text"] == "custom log line" and entry["type"] == "success" for entry in logs)
        assert any(entry["text"] == "done" for entry in logs)
        time.sleep(0.05)
        downloads = service.get_downloads()
        assert downloads and downloads[0]["id"] == "task-1"
        assert service.clear_logs() is True
        assert service.get_logs() == []
    finally:
        service.close()

    # uninstall path
    ran = []

    def fake_uninstall():
        ran.append("uninstall")

    monkeypatch.setattr(unins, "uninstall", fake_uninstall)
    service = PatchService()
    try:
        assert service.start_uninstall(False)["status"] == "started"
        deadline = time.time() + 3
        while (service.is_patching() or not ran) and time.time() < deadline:
            time.sleep(0.02)
        assert ran == ["uninstall"]
    finally:
        service.close()


def test_http_host_server_auth_and_dispatch(full_home, monkeypatch):
    monkeypatch.setattr(conditions, "workshop_installed", False)
    api = Api()
    server = ui_app._start_local_server(base.web_dir, api, port=0, token="secret-token")
    port = server.server_port
    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request("GET", "/index.html")
        res = conn.getresponse()
        html = res.read().decode()
        assert res.status == 200 and "secret-token" in html and "__D2ML_TOKEN__" in html
        conn.request("GET", "/favicon.ico")
        res = conn.getresponse()
        fav = res.read()
        assert res.status == 200 and len(fav) > 100

        def post(payload, headers=None):
            body = json.dumps(payload).encode()
            hdrs = {"Content-Type": "application/json", "Content-Length": str(len(body))}
            if headers:
                hdrs.update(headers)
            conn.request("POST", "/api", body=body, headers=hdrs)
            r = conn.getresponse()
            return r.status, json.loads(r.read().decode())

        status, data = post({"method": "get_version"})
        assert status == 403 and "error" in data
        status, data = post({"method": "get_version"}, {"X-D2ML-Token": "wrong"})
        assert status == 403
        status, data = post({"method": "get_version"}, {"X-D2ML-Token": "secret-token"})
        assert status == 200 and data["result"] == base.VERSION
        status, data = post({"method": "_resolve_plugin_entry", "args": ["."]}, {"X-D2ML-Token": "secret-token"})
        assert status == 500 and "Invalid API method" in data["error"]
        status, data = post({"method": "does_not_exist"}, {"X-D2ML-Token": "secret-token"})
        assert status == 500 and "Invalid API method" in data["error"]
        # plugin content gets file:// URLs rewritten for the browser host
        status, data = post({"method": "get_plugin_tabs"}, {"X-D2ML-Token": "secret-token"})
        assert status == 200
        entries = {t["id"]: t["entry_point"] for t in data["result"]}
        assert entries["community"].startswith("/plugins/")
        status, data = post({"method": "get_localization", "args": ["en"]}, {"X-D2ML-Token": "secret-token"})
        assert status == 200 and data["result"]["button_patch"] == "PATCH"
        conn.close()
    finally:
        ui_app._stop_local_server(server)
        api.close()


def test_host_file_url_rewrite_and_app_browser_detection(monkeypatch, tmp_path):
    themes = tmp_path / "themes"
    themes.mkdir()
    plugins = tmp_path / "plugins"
    plugins.mkdir()
    monkeypatch.setattr(base, "themes_dir", str(themes))
    monkeypatch.setattr(base, "plugins_dir", str(plugins))
    monkeypatch.setattr(base, "builtin_plugins_dir", str(tmp_path / "nope"))
    value = {
        "a": (themes / "dark.css").resolve().as_uri(),
        "b": [(plugins / "p" / "index.html").resolve().as_uri()],
        "c": "https://example.com",
    }
    out = ui_app._host_file_urls(value)
    assert out["a"].startswith("/themes/") and out["a"].endswith("dark.css")
    assert out["b"][0].startswith("/plugins/") and out["c"] == "https://example.com"
    monkeypatch.setattr(ui_app.shutil, "which", lambda name: "/usr/bin/chromium" if name == "chromium" else None)
    assert ui_app._find_app_browser() == "/usr/bin/chromium"


def test_pickers_and_alerts_with_mocked_webview(monkeypatch, capsys):
    import ui.alerts as alerts_mod
    import ui.pickers as pickers_mod

    fake_webview = MagicMock()
    fake_webview.FileDialog.OPEN = "open"
    fake_webview.FileDialog.FOLDER = "folder"
    fake_webview.FileDialog.SAVE = "save"
    fake_window = MagicMock()
    fake_window.create_file_dialog.return_value = ["/tmp/picked.png"]
    monkeypatch.setattr(pickers_mod, "_webview_window", lambda: (fake_webview, fake_window))
    assert pickers_mod.pick_file("Pick", ("Images (*.png)",)) == "/tmp/picked.png"
    assert fake_window.create_file_dialog.call_args.kwargs["dialog_type"] == "open"
    assert pickers_mod.pick_folder("Pick dir") == "/tmp/picked.png"
    assert fake_window.create_file_dialog.call_args.kwargs["dialog_type"] == "folder"
    assert pickers_mod.pick_save_file("Save", "out.png") == "/tmp/picked.png"
    assert fake_window.create_file_dialog.call_args.kwargs["dialog_type"] == "save"
    fake_window.create_file_dialog.return_value = ["/a.png", "/b.png"]
    assert pickers_mod.pick_files("Many") == ["/a.png", "/b.png"]
    # no display -> no native dialogs
    monkeypatch.setattr(pickers_mod, "_webview_window", lambda: (None, None))
    assert pickers_mod.pick_file("Pick") is None
    assert pickers_mod.pick_folder("Dir") is None
    assert pickers_mod.pick_files("Many") == []
    assert pickers_mod.pick_save_file("Save") is None
    # zenity filter mapping
    filters = pickers_mod._zenity_filters(("Image files (*.png;*.jpg)", "All files (*.*)"))
    assert any("*.png" in f and "*.jpg" in f for f in filters)

    # alerts format localized text and use webview alert when a window exists
    monkeypatch.setattr(alerts_mod, "localization", MagicMock(localization_dict={"k": "Hello {0}!"}))
    monkeypatch.setattr(alerts_mod, "output", MagicMock())
    fake_wv = MagicMock()
    fake_wv.windows = [fake_window]
    import sys
    import types

    monkeypatch.setitem(sys.modules, "webview", fake_wv)
    alerts_mod.alert("&k", "World", msg_type="info")
    fake_window.evaluate_js.assert_called_once_with('alert("[Notice] Hello World!");')


def test_wayland_launch_prefers_chromium_host_when_available(full_home, monkeypatch):
    import ui.app as ui_app

    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-1")
    monkeypatch.setattr(ui_app.base, "is_linux", True)
    monkeypatch.setattr(ui_app, "_find_app_browser", lambda: "/usr/bin/chromium")
    fallbacks = []
    monkeypatch.setattr(ui_app, "_open_in_browser", lambda no_window=False, port=0: fallbacks.append((no_window, port)))
    ui_app.launch(host=False, no_window=False, port=9124)
    assert fallbacks == [(False, 9124)]


def test_pywebview_launch_window_and_fallbacks(full_home, monkeypatch, tmp_path):
    import sys
    import types

    import ui.app as ui_app

    created = {}
    started = {}

    class Events:
        class Resized:
            def __init__(self):
                self.handlers = []

            def __iadd__(self, handler):
                self.handlers.append(handler)
                return self

        def __init__(self):
            self.resized = self.Resized()

    class FakeWindow:
        def __init__(self):
            self.events = Events()

    fake_window = FakeWindow()
    fake_webview = types.ModuleType("webview")
    fake_webview.settings = {}
    fake_webview.windows = []

    def create_window(**kwargs):
        created.update(kwargs)
        return fake_window

    def start(**kwargs):
        started.update(kwargs)
        if started.get("_raise"):
            raise RuntimeError("webview failed")

    fake_webview.create_window = create_window
    fake_webview.start = start
    fake_webview.FileDialog = MagicMock()
    monkeypatch.setitem(sys.modules, "webview", fake_webview)
    closed = []
    original_close = ui_app.Api.close

    def spy_close(self):
        closed.append(True)
        original_close(self)

    monkeypatch.setattr(ui_app.Api, "close", spy_close)
    states_before = utils.read_states().get("window_size", {})
    ui_app.launch(host=False)
    assert created["title"] == base.TITLE
    assert created["url"].startswith("file://")
    assert created["min_size"] == (700, 500)
    assert created["width"] >= 700 and created["height"] >= 500
    assert started["debug"] is False
    assert "icon" in started
    assert closed == [True]
    assert len(fake_window.events.resized.handlers) == 1
    # saving window size persists valid sizes and ignores tiny ones
    handler = fake_window.events.resized.handlers[0]
    handler(1100, 720)
    assert utils.read_states()["window_size"] == {"width": 1100, "height": 720}
    handler(100, 100)
    assert utils.read_states()["window_size"] == {"width": 1100, "height": 720}
    if states_before:
        utils.write_states("window_size", states_before)

    # start failure -> browser fallback with original flags
    fallbacks = []
    monkeypatch.setattr(ui_app, "_open_in_browser", lambda no_window=False, port=0: fallbacks.append((no_window, port)))
    fake_webview.start = lambda **kwargs: (_ for _ in ()).throw(RuntimeError("boom"))
    ui_app.launch(host=False, no_window=True, port=9123)
    assert fallbacks == [(True, 9123)]
    # explicit host mode delegates straight to the host server
    fallbacks.clear()
    ui_app.launch(host=True, no_window=False, port=0)
    assert fallbacks == [(False, 0)]
    # missing webview package also falls back
    fallbacks.clear()
    monkeypatch.setitem(sys.modules, "webview", None)
    ui_app.launch(host=False, no_window=True, port=4567)
    assert fallbacks == [(True, 4567)]
