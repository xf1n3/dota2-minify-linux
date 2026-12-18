"""Dynamic localization handling for the app, plugins and mod notes."""

import os

import jsonc

from core import base, config, utils

locale = ""
localization_dict = {}
localizations = []


def _load_dict(locales_dir: str, lang: str = "en") -> dict:
    if not locales_dir or not os.path.isdir(locales_dir):
        return {}
    result = {}
    en_file = os.path.join(locales_dir, "en.json")
    if os.path.isfile(en_file):
        try:
            with utils.open_utf8(en_file) as f:
                data = jsonc.load(f)
            if isinstance(data, dict):
                result.update({k: v for k, v in data.items() if isinstance(v, str)})
        except Exception:
            pass
    lang = (lang or "en").lower()
    if lang != "en":
        target_file = os.path.join(locales_dir, f"{lang}.json")
        if os.path.isfile(target_file):
            try:
                with utils.open_utf8(target_file) as f:
                    data = jsonc.load(f)
                if isinstance(data, dict):
                    result.update({k: v for k, v in data.items() if isinstance(v, str)})
            except Exception:
                pass
    return result


def _plugin_locale_dirs():
    seen = []
    for root in (base.plugins_dir, base.builtin_plugins_dir):
        if root and os.path.isdir(root) and root not in seen:
            seen.append(root)
    return seen


def _merge_plugin_localizations(target_dict: dict, lang: str = "en"):
    for root in _plugin_locale_dirs():
        for plugin_folder in sorted(os.listdir(root)):
            if plugin_folder.startswith((".", "_", "__")):
                continue
            p_locales = os.path.join(root, plugin_folder, "locales")
            if os.path.isdir(p_locales):
                for key, value in _load_dict(p_locales, lang).items():
                    target_dict.setdefault(key, value)


def load_headless():
    global localization_dict, locale
    raw_locale = config.get("locale", "en")
    locale = (raw_locale if isinstance(raw_locale, str) else "en").lower()
    localization_dict = _load_dict(base.locales_dir, locale)
    _merge_plugin_localizations(localization_dict, locale)
    return localization_dict


def get_available() -> list[str]:
    global localizations
    langs = set()
    if getattr(base, "locales_dir", None) and os.path.isdir(base.locales_dir):
        for fname in os.listdir(base.locales_dir):
            if fname.endswith(".json"):
                langs.add(fname[:-5].lower())
    for root in _plugin_locale_dirs():
        for plugin_folder in sorted(os.listdir(root)):
            p_loc = os.path.join(root, plugin_folder, "locales")
            if os.path.isdir(p_loc):
                for fname in os.listdir(p_loc):
                    if fname.endswith(".json"):
                        langs.add(fname[:-5].lower())
    sorted_langs = sorted(lang for lang in langs if lang != "en")
    localizations = (["en"] + sorted_langs) if "en" in langs else sorted_langs
    return localizations


def get_for_locale(lang: str = "en") -> dict:
    lang = (lang or "en").lower()
    result = _load_dict(base.locales_dir, lang)
    _merge_plugin_localizations(result, lang)
    return result


def get_for_plugin(plugin_id: str, lang: str = "en") -> dict:
    for root in (base.plugins_dir, base.builtin_plugins_dir):
        p_locales = os.path.join(root, plugin_id, "locales")
        if os.path.isdir(p_locales):
            return _load_dict(p_locales, (lang or "en").lower())
    return {}


def get_plugin_locale_merged(plugin_folder: str, lang: str = "en") -> dict:
    """Load core strings for ``lang`` (with English fallback) plus the plugin's own strings."""
    result = _load_dict(base.locales_dir, lang)
    result.update(get_for_plugin(plugin_folder, lang))
    return result


def parse_notes_for_locale(notes_text: str, lang: str = "en") -> str:
    """Return only the requested language section from ``<!-- lang:xx -->`` notes."""
    if not notes_text:
        return ""
    if "<!-- lang:" not in notes_text.lower():
        return notes_text.strip()

    sections: dict[str, str] = {}
    current_lang: str | None = None
    lines: list[str] = []

    marker = "<!-- lang:"
    for line in notes_text.splitlines():
        trimmed = line.strip()
        if trimmed.lower().startswith(marker) and trimmed.endswith("-->"):
            if current_lang:
                sections[current_lang] = "\n".join(lines).strip()
            current_lang = trimmed[len(marker) : -len("-->")].strip().lower()
            lines = []
        else:
            lines.append(line)
    if current_lang:
        sections[current_lang] = "\n".join(lines).strip()

    target_lang = (lang or "en").lower()
    if target_lang in sections:
        return sections[target_lang]
    if "en" in sections:
        return sections["en"]
    if sections:
        return next(iter(sections.values()))
    return notes_text.strip()
