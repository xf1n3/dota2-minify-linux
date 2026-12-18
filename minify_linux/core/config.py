"""JSON(C) configuration helpers for the main config, mod config and mod states."""

import os
from typing import Any, Optional

import jsonc

from core import base, utils


def read_json_file(path: str):
    try:
        with utils.open_utf8R(path) as file:
            data = jsonc.load(file)
            return data if isinstance(data, (dict, list)) else {}
    except (FileNotFoundError, jsonc.JSONDecodeError, OSError, ValueError):
        return {}


def write_json_file(path: str, data: dict) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp_path = f"{path}.tmp"
    with utils.open_utf8(tmp_path, "w") as file:
        jsonc.dump(data, file, indent=2)
    os.replace(tmp_path, path)


def update_json_file(path: str, key: str, value: Any) -> Any:
    data = read_json_file(path)
    data[key] = value
    if path in (base.main_config_file_dir, base.mods_config_dir):
        data = dict(sorted(data.items()))
    write_json_file(path, data)
    return value


def _get_default_setting(key: str) -> Any:
    schema = read_json_file(base.settings_file_dir)
    if isinstance(schema, list):
        for item in schema:
            if isinstance(item, dict) and item.get("key") == key:
                return item.get("default")
    return None


def get(key: str, default_value: Any = None) -> Any:
    data = read_json_file(base.main_config_file_dir)
    if key in data:
        return data[key]
    if default_value is None:
        default_value = _get_default_setting(key)
    if default_value is not None:
        return update_json_file(base.main_config_file_dir, key, default_value)
    return None


def set(key: str, value: Any) -> Any:  # noqa: A001 - public API name kept for mod compatibility
    return update_json_file(base.main_config_file_dir, key, value)


def get_mod(mod_name: str, default: Optional[dict] = None) -> dict:
    if default is None:
        default = {}
    conf = get("modconf", {})
    if not isinstance(conf, dict):
        return default
    value = conf.get(mod_name, default)
    return value if isinstance(value, dict) else default


def set_mod(mod_name: str, config_data: dict) -> None:
    modconf = get("modconf", {})
    if not isinstance(modconf, dict):
        modconf = {}
    modconf[mod_name] = config_data
    set("modconf", modconf)


def get_locale() -> str:
    """Return the resolved output locale (english -> dutch fallback)."""
    from core import constants

    return constants.resolve_locale(get("output_locale", "english"))
