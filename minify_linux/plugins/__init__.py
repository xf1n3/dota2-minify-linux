"""Plugin discovery and lifecycle hooks.

Built-in plugins (community, d2pfx) live inside the package. Third-party plugins
are installed into the writable data home's ``plugins/<folder>`` directory and
are loaded dynamically from their ``__main__.py``.
"""

import importlib
import importlib.util
import os
import sys
import types

from core import base, config, output, registry


def _manifest(p_path: str) -> dict:
    manifest = config.read_json_file(os.path.join(p_path, "manifest.json"))
    return manifest if isinstance(manifest, dict) else {}


def _register_builtin_plugins() -> set[str]:
    ids: set[str] = set()
    builtin_dir = base.builtin_plugins_dir
    if not os.path.isdir(builtin_dir):
        return ids
    for entry in sorted(os.listdir(builtin_dir)):
        if entry.startswith((".", "_")):
            continue
        p_path = os.path.join(builtin_dir, entry)
        manifest_path = os.path.join(p_path, "manifest.json")
        py_file = os.path.join(p_path, "__main__.py")
        if not os.path.isdir(p_path) or not os.path.isfile(manifest_path) or not os.path.isfile(py_file):
            continue
        manifest = _manifest(p_path)
        plugin_id = manifest.get("id")
        if not isinstance(plugin_id, str) or not plugin_id:
            continue
        ids.add(plugin_id)
        try:
            module = importlib.import_module(f"plugins.{entry}.__main__")
            if module not in registry.get_plugins():
                registry.register_plugin(module)
        except Exception as e:
            output.add_text(f"Error initializing plugin '{entry}': {e}", msg_type="warning")
    return ids


def initialize():
    """Discover and initialize built-in and user plugins from disk."""
    from core import mods_shared

    registry.PluginRegistry.clear()
    for path_entry in (base.base_dir, base.plugins_dir):
        if path_entry and path_entry not in sys.path:
            sys.path.insert(0, path_entry)

    builtin_ids = _register_builtin_plugins()

    # purge previously loaded user plugin modules so updates are picked up
    builtin_dir = os.path.abspath(base.builtin_plugins_dir)
    for module_name in list(sys.modules):
        if not module_name.startswith("plugins."):
            continue
        parts = module_name.split(".")
        if len(parts) < 2 or parts[1] in builtin_ids:
            continue
        sys.modules.pop(module_name, None)

    plugins_dir = base.plugins_dir
    if os.path.isdir(plugins_dir):
        for entry in sorted(os.listdir(plugins_dir)):
            if mods_shared.is_ignored_folder(entry):
                continue
            p_path = os.path.join(plugins_dir, entry)
            manifest_path = os.path.join(p_path, "manifest.json")
            py_file = os.path.join(p_path, "__main__.py")
            if not os.path.isdir(p_path) or not os.path.isfile(manifest_path) or not os.path.isfile(py_file):
                continue
            try:
                manifest = _manifest(p_path)
                plugin_id = manifest.get("id")
                if not isinstance(plugin_id, str) or not plugin_id:
                    continue
                if plugin_id in builtin_ids:
                    output.add_text(f"Duplicate plugin id '{plugin_id}' in '{entry}'.", msg_type="warning")
                    continue
                builtin_ids.add(plugin_id)
                package_name = f"plugins.{plugin_id}"
                package = types.ModuleType(package_name)
                package.__path__ = [os.path.abspath(p_path)]
                package.__package__ = package_name
                package.__file__ = os.path.join(os.path.abspath(p_path), "__init__.py")
                sys.modules[package_name] = package
                mod_name = f"{package_name}.__main__"
                spec = importlib.util.spec_from_file_location(
                    mod_name, py_file, submodule_search_locations=[os.path.abspath(p_path)]
                )
                if spec and spec.loader:
                    module = importlib.util.module_from_spec(spec)
                    sys.modules[mod_name] = module
                    try:
                        spec.loader.exec_module(module)
                    except Exception:
                        sys.modules.pop(mod_name, None)
                        raise
                    if module not in registry.get_plugins():
                        registry.register_plugin(module)
            except Exception as e:
                output.add_text(f"Error initializing plugin '{entry}': {e}", msg_type="warning")

    for plugin in list(registry.get_plugins()):
        if hasattr(plugin, "on_initialize"):
            try:
                plugin.on_initialize()
            except Exception as e:
                output.add_text(f"Error running plugin initialization hook: {e}", msg_type="warning")
