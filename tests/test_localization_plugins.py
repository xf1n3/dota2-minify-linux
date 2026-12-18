import json
import os

import pytest

import minify_linux
from core import base, config, localization, output, plugin_sdk, registry


def test_parse_notes_for_locale():
    text = "<!-- lang:en -->\n\nEnglish notes\n\n<!-- lang:ru -->\n\nРусские заметки\n"
    assert localization.parse_notes_for_locale(text, "en") == "English notes"
    assert localization.parse_notes_for_locale(text, "ru") == "Русские заметки"
    # unknown locale falls back to English
    assert localization.parse_notes_for_locale(text, "de") == "English notes"
    # plain notes without markers are returned untouched
    assert localization.parse_notes_for_locale("  plain notes  ", "ru") == "plain notes"
    # when English section is missing, the first available section is used
    only_ru = "<!-- lang:tr -->\n\nTürkçe\n<!-- lang:ru -->\n\nРусский\n"
    assert localization.parse_notes_for_locale(only_ru, "es") == "Türkçe"
    assert localization.parse_notes_for_locale("", "en") == ""


def test_core_locales_are_complete_and_consistent():
    en = localization.get_for_locale("en")
    assert en["button_patch"] and en["close_dota_terminal"] and en["setting_locale"]
    assert len(en) > 150
    for lang in ("ru", "es", "tr", "uk"):
        data = localization.get_for_locale(lang)
        assert data["button_patch"]
    # Russian is a complete translation; the others provide a core subset and fall back to English
    ru = localization.get_for_locale("ru")
    assert set(en).issubset(set(ru)), f"ru is missing keys: {sorted(set(en) - set(ru))[:10]}"
    es_file = json.loads(open(os.path.join(base.locales_dir, "es.json"), encoding="utf-8").read())
    assert len(es_file) > 60
    assert localization.get_for_locale("ru")["button_patch"] == "ПАТЧИТЬ"
    assert "en" in localization.get_available()
    for lang in ("ru", "es", "tr", "uk"):
        assert lang in localization.get_available()
    # plugin locales are merged too
    merged = localization.get_for_locale("ru")
    assert merged["community_title"] == "Сообщество"
    assert merged["d2pfx_title"] == "Браузер D2PFX"


def test_plugin_localization_helpers():
    data = localization.get_for_plugin("community", "ru")
    assert data["community_title"] == "Сообщество"
    # missing translation in target locale falls back to the plugin's English file
    es = localization.get_for_plugin("community", "es")
    assert es["community_title"] == "Comunidad"
    assert es["community_button_retry"] == "Try again"
    merged = localization.get_plugin_locale_merged("d2pfx", "ru")
    assert merged["d2pfx_title"] == "Браузер D2PFX"
    assert merged["button_patch"] == "ПАТЧИТЬ"
    assert localization.get_for_plugin("does-not-exist", "en") == {}


def test_load_headless_uses_config_locale(monkeypatch):
    monkeypatch.setattr(config, "get", lambda key, default=None: "ru" if key == "locale" else default)
    localization.load_headless()
    assert localization.locale == "ru"
    assert localization.localization_dict["button_patch"] == "ПАТЧИТЬ"
    monkeypatch.setattr(config, "get", lambda key, default=None: "missing" if key == "locale" else default)
    localization.load_headless()
    assert localization.localization_dict["button_patch"] == "PATCH"
    localization.load_headless()


def test_output_formatting_localization_and_listeners(monkeypatch, capsys):
    seen = []
    received = []
    def listener(text, msg_type):
        received.append((text, msg_type))

    def dl_listener(data):
        seen.append(data)

    output.register_listener(listener)
    output.register_download_listener(dl_listener)
    try:
        localization.localization_dict["hello_key"] = "Hello {0} and {1}"
        output.add_text("&hello_key", "A", "B", msg_type="success")
        output.add_text("&missing_key")
        output.add_text("line1\nline2", indent=True)
        output.add_separator()
        output.clean()
        output.emit_download_progress("id1", "file", 10, 100, "downloading", error=None)
    finally:
        output.unregister_listener(listener)
        output.unregister_download_listener(dl_listener)
    out = capsys.readouterr().out
    assert "Hello A and B" in out
    assert "&missing_key" in out
    assert "line1" in out and "line2" in out
    assert ("Hello A and B", "success") in received
    assert ("", "separator") in received
    assert ("", "clear") in received
    assert seen[0]["id"] == "id1" and seen[0]["downloaded_bytes"] == 10 and seen[0]["status"] == "downloading"
    # duplicate registration is ignored and unregister works
    output.register_listener(listener)
    output.unregister_listener(listener)
    output.unregister_listener(listener)


def test_plugin_sdk_router():
    router = plugin_sdk.PluginRouter()

    @router.route("with_params")
    def with_params(params):
        return {"value": params.get("x", 0) * 2}

    @router.route
    def no_params():
        return "plain"

    assert router.dispatch("with_params", {"x": 4}) == {"value": 8}
    assert router.dispatch("with_params") == {"value": 0}
    assert router.dispatch("no_params") == "plain"
    assert router.dispatch("no_params", {"ignored": True}) == "plain"
    assert "Unknown action" in router.dispatch("missing")["error"]
    assert set(router.get_registered_actions()) == {"with_params", "no_params"}

    router2 = plugin_sdk.PluginRouter()

    @router2.route()
    def empty_parens(params=None):
        return "ok"

    assert router2.dispatch("empty_parens") == "ok"


def test_plugin_registry_basics():
    class Dummy:
        pass

    obj = Dummy()
    registry.PluginRegistry.clear()
    registry.register_plugin(obj)
    registry.register_plugin(obj)
    assert registry.get_plugins() == [obj]
    registry.PluginRegistry.clear()
    assert registry.get_plugins() == []


def test_plugins_initialize_registers_builtins(monkeypatch):
    import plugins
    import plugins.community.api as community_api
    import plugins.d2pfx.api as d2pfx_api

    monkeypatch.setattr(community_api, "reconcile_install_states", lambda: None)
    monkeypatch.setattr(d2pfx_api, "reconcile_install_states", lambda: None)
    registry.PluginRegistry.clear()
    plugins.initialize()
    ids = {getattr(m, "__name__", "") for m in registry.get_plugins()}
    assert any("community" in name for name in ids)
    assert any("d2pfx" in name for name in ids)
    # initializing twice does not duplicate entries
    plugins.initialize()
    assert len(registry.get_plugins()) >= 2
    assert len(registry.get_plugins()) == len(set(id(p) for p in registry.get_plugins()))
