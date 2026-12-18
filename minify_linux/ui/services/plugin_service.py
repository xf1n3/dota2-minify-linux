"""Plugin tabs, embedded HTML, localization and backend API dispatch."""

import importlib.util
import os
import sys
import threading
import types
from typing import Any, Dict, List, Optional

from core import base, config, localization, mods_shared, utils

PLUGIN_TAB_NAVIGATION_SCRIPT = """
<script>
  window.addEventListener("keydown", function (event) {
    if (event.ctrlKey && event.key === "Tab") {
      event.preventDefault();
      event.stopPropagation();
      window.parent.postMessage({ type: "CYCLE_TAB", forward: !event.shiftKey }, "*");
    }
  });
</script>
"""


class PluginService:
    def __init__(self) -> None:
        self._lock = threading.Lock()

    @staticmethod
    def _resolve_plugin_entry(p_path: str) -> Optional[str]:
        target = os.path.abspath(os.path.join(p_path, "ui", "index.html"))
        return target if os.path.isfile(target) else None

    @staticmethod
    def _plugin_roots():
        roots = []
        if os.path.isdir(base.plugins_dir):
            roots.append(base.plugins_dir)
        if os.path.isdir(base.builtin_plugins_dir) and base.builtin_plugins_dir not in roots:
            roots.append(base.builtin_plugins_dir)
        return roots

    @staticmethod
    def _manifest_for(p_path: str) -> dict:
        manifest = config.read_json_file(os.path.join(p_path, "manifest.json"))
        return manifest if isinstance(manifest, dict) else {}

    def _find_plugin_path(self, plugin_id: str, require_api: bool = False) -> Optional[str]:
        candidates: List[str] = []
        for root in self._plugin_roots():
            direct = os.path.join(root, plugin_id)
            if os.path.isdir(direct):
                manifest = self._manifest_for(direct)
                if manifest.get("id") == plugin_id or not manifest:
                    candidates.append(direct)
            for folder in sorted(os.listdir(root)):
                if mods_shared.is_ignored_folder(folder) or folder.startswith("__"):
                    continue
                p_path = os.path.join(root, folder)
                if not os.path.isdir(p_path):
                    continue
                manifest = self._manifest_for(p_path)
                if manifest.get("id") == plugin_id:
                    candidates.append(p_path)
        if not candidates:
            return None
        if require_api:
            for candidate in candidates:
                if os.path.isfile(os.path.join(candidate, "api.py")) or os.path.isfile(
                    os.path.join(candidate, "build_hook.py")
                ):
                    return candidate
        return candidates[0]

    def _ui_plugin_path(self, plugin_id: str) -> Optional[str]:
        """Prefer data-home assets (synced/installed) for manifest, UI and locales."""
        for root in self._plugin_roots():
            for folder in sorted(os.listdir(root)):
                if mods_shared.is_ignored_folder(folder) or folder.startswith("__"):
                    continue
                p_path = os.path.join(root, folder)
                manifest_path = os.path.join(p_path, "manifest.json")
                if not os.path.isdir(p_path) or not os.path.isfile(manifest_path):
                    continue
                manifest = self._manifest_for(p_path)
                if manifest.get("id") == plugin_id:
                    return p_path
        return None

    def get_tabs(self, resolve_func=None) -> List[Dict[str, Any]]:
        tabs = []
        resolve = resolve_func or self._resolve_plugin_entry
        seen = set()
        for root in self._plugin_roots():
            if not os.path.isdir(root):
                continue
            for p_name in sorted(os.listdir(root)):
                if mods_shared.is_ignored_folder(p_name) or p_name.startswith("__"):
                    continue
                p_path = os.path.join(root, p_name)
                manifest_path = os.path.join(p_path, "manifest.json")
                if not os.path.isfile(manifest_path):
                    continue
                manifest = self._manifest_for(p_path)
                plugin_id = manifest.get("id")
                if not plugin_id or "name" not in manifest or plugin_id in seen:
                    continue
                abs_entry = resolve(p_path)
                if abs_entry and os.path.isfile(abs_entry):
                    seen.add(plugin_id)
                    tabs.append(
                        {
                            "id": plugin_id,
                            "name": manifest["name"],
                            "entry_point": utils.path_to_uri(abs_entry),
                        }
                    )
        return tabs

    def get_content(self, plugin_id: str) -> str:
        p_path = self._ui_plugin_path(plugin_id)
        if not p_path:
            return ""
        abs_entry = self._resolve_plugin_entry(p_path)
        if not abs_entry:
            return ""
        with open(abs_entry, encoding="utf-8") as f:
            content = f.read()
        from ui.services.config_service import ConfigService

        cs = ConfigService()
        theme_css = cs.get_theme_css(config.get("theme", "light"))
        base_css = cs.get_base_css()
        content = cs.inject_theme_into_content(content, theme_css, base_css)
        head_close = content.rfind("</head>")
        if head_close != -1:
            return content[:head_close] + PLUGIN_TAB_NAVIGATION_SCRIPT + content[head_close:]
        return PLUGIN_TAB_NAVIGATION_SCRIPT + content

    def get_localization(self, plugin_id: str, lang: str = "en") -> Dict[str, str]:
        result = localization.get_for_locale("en")
        p_path = self._ui_plugin_path(plugin_id) or self._find_plugin_path(plugin_id)
        folder = os.path.basename(p_path) if p_path else plugin_id
        result.update(localization.get_for_plugin(folder, lang))
        return result

    def call_api(self, plugin_id: str, action: str, params: Dict[str, Any] = None) -> Any:
        p_path = self._find_plugin_path(plugin_id, require_api=True)
        if not p_path:
            raise FileNotFoundError(f"Plugin directory for '{plugin_id}' was not found.")
        api_file = os.path.join(p_path, "api.py")
        if not os.path.isfile(api_file):
            api_file = os.path.join(p_path, "build_hook.py")
        if not os.path.isfile(api_file):
            raise FileNotFoundError(f"No API file (api.py or build_hook.py) found for plugin '{plugin_id}'.")

        mod_name = f"plugins.{plugin_id}.{os.path.splitext(os.path.basename(api_file))[0]}"
        module = None
        with self._lock:
            package_name = f"plugins.{plugin_id}"
            package = sys.modules.get(package_name)
            if package is None or not hasattr(package, "__path__"):
                package = types.ModuleType(package_name)
                package.__path__ = [p_path]
                package.__package__ = package_name
                sys.modules[package_name] = package
            elif p_path not in getattr(package, "__path__", []):
                package.__path__ = [p_path]
            existing = sys.modules.get(mod_name)
            # reload when the api file on disk changed (e.g. plugin got updated)
            if existing is not None and getattr(existing, "__file__", None) == api_file:
                module = existing
            else:
                spec = importlib.util.spec_from_file_location(mod_name, api_file)
                if spec and spec.loader:
                    new_mod = importlib.util.module_from_spec(spec)
                    new_mod.__package__ = f"plugins.{plugin_id}"
                    try:
                        spec.loader.exec_module(new_mod)
                        sys.modules[mod_name] = new_mod
                        module = new_mod
                    except Exception:
                        sys.modules.pop(mod_name, None)
                        raise
        if module is None:
            raise ImportError(f"Failed to load plugin module '{mod_name}' from '{api_file}'.")
        if hasattr(module, "handle_api"):
            return module.handle_api(action, params or {})
        if hasattr(module, action):
            return getattr(module, action)(params or {})
        raise AttributeError(f"Action '{action}' not found in plugin module '{mod_name}'.")
