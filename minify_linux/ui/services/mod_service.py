"""Mod grid, mod details (notes, preview, files) and mod state API."""

import base64
import json
import os
import threading
from typing import Any, Dict, List

import vpk
from core import base, config, localization, mods_shared, utils

_PREVIEW_NAMES = ("preview.jpg", "preview.jpeg", "preview.png", "preview.webp", "preview.gif", "preview.svg")


def _safe_mod_name(mod_name: str) -> bool:
    return bool(mod_name) and os.path.basename(mod_name) == mod_name and mod_name not in (".", "..") and not mod_name.startswith(("/", "\\"))


class ModService:
    _preview_cache: Dict[tuple, str] = {}
    _preview_lock = threading.Lock()

    @classmethod
    def get_mod_preview(cls, mod_path: str) -> str | None:
        if not os.path.isdir(mod_path):
            return None
        try:
            entries = {name.lower(): name for name in os.listdir(mod_path)}
        except OSError:
            return None
        for candidate in _PREVIEW_NAMES:
            if candidate not in entries:
                continue
            filename = entries[candidate]
            p_path = os.path.join(mod_path, filename)
            try:
                stat = os.stat(p_path)
            except OSError:
                continue
            if not os.path.isfile(p_path):
                continue
            cache_key = (p_path, stat.st_mtime_ns, stat.st_size)
            with cls._preview_lock:
                cached = cls._preview_cache.get(cache_key)
            if cached is not None:
                return cached
            ext = candidate.rsplit(".", 1)[-1]
            mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
            try:
                with open(p_path, "rb") as img_file:
                    encoded = base64.b64encode(img_file.read()).decode("utf-8")
            except OSError:
                continue
            data_url = f"data:{mime};base64,{encoded}"
            with cls._preview_lock:
                cls._preview_cache[cache_key] = data_url
            return data_url
        return None

    def get_mods(self, include_previews: bool = True) -> List[Dict[str, Any]]:
        mods_shared.scan_mods()
        import conditions
        from patch import manifest_utils

        conditions.is_compiler_found()
        if not conditions.workshop_installed:
            conditions.disable_workshop_mods()

        states = config.read_json_file(base.mods_config_dir)
        if not isinstance(states, dict):
            states = {}

        mods_data = []
        for mod in list(mods_shared.visually_available_mods):
            mod_path = os.path.join(base.mods_dir, mod)
            always = False
            untickable = False
            display_name = mod
            if os.path.isdir(mod_path):
                cfg = manifest_utils.get_mod(mod_path)
                always = bool(cfg.get("always", False))
                if isinstance(cfg, dict) and cfg.get("name"):
                    display_name = str(cfg["name"])
                if not conditions.workshop_installed and conditions.is_workshop_required_mod(mod_path, cfg):
                    untickable = True
            entry: Dict[str, Any] = {
                "name": mod,
                "display_name": display_name,
                "enabled": not untickable and (always or bool(states.get(mod, False))),
                "always": always,
                "untickable": untickable,
            }
            if include_previews:
                entry["preview"] = self.get_mod_preview(mod_path) if os.path.isdir(mod_path) else None
            mods_data.append(entry)
        return mods_data

    # ---- mod details -----------------------------------------------------
    @staticmethod
    def _build_directory_tree(dir_path: str) -> Dict[str, Any]:
        dir_name = os.path.basename(dir_path)

        def _scan(current_path: str, rel_path: str) -> Dict[str, Any]:
            children = []
            entries = sorted(
                os.listdir(current_path),
                key=lambda x: (not os.path.isdir(os.path.join(current_path, x)), x.lower()),
            )
            for entry in entries:
                if entry.startswith((".", "_")) or entry == "__pycache__":
                    continue
                full = os.path.join(current_path, entry)
                entry_rel = os.path.join(rel_path, entry).replace("\\", "/") if rel_path else entry
                if os.path.isdir(full):
                    children.append(_scan(full, entry_rel))
                else:
                    children.append(
                        {"name": entry, "type": "file", "path": entry_rel, "size": os.path.getsize(full)}
                    )
            return {
                "name": os.path.basename(current_path) if rel_path else dir_name,
                "type": "directory",
                "path": rel_path,
                "children": children,
            }

        return _scan(dir_path, "")

    @staticmethod
    def _count_tree_files(node: Dict[str, Any]) -> int:
        if node.get("type") == "file":
            return 1
        return sum(ModService._count_tree_files(child) for child in node.get("children", []))

    @staticmethod
    def _build_vpk_tree(mod_name: str, vpk_path: str) -> Dict[str, Any]:
        root: Dict[str, Any] = {"name": mod_name, "type": "directory", "path": "", "children": []}
        pak = vpk.open(vpk_path)
        for path_str in sorted(pak):
            parts = path_str.replace("\\", "/").strip("/").split("/")
            curr = root
            curr_path = ""
            for i, part in enumerate(parts):
                curr_path = f"{curr_path}/{part}" if curr_path else part
                is_file = i == len(parts) - 1
                found = None
                for child in curr["children"]:
                    if child["name"] == part and child["type"] == ("file" if is_file else "directory"):
                        found = child
                        break
                if not found:
                    found = {"name": part, "type": "file" if is_file else "directory", "path": curr_path}
                    if not is_file:
                        found["children"] = []
                    curr["children"].append(found)
                curr = found

        def _sort(node: Dict[str, Any]) -> None:
            if "children" in node:
                node["children"].sort(key=lambda x: (0 if x["type"] == "directory" else 1, x["name"].lower()))
                for c in node["children"]:
                    _sort(c)

        _sort(root)
        return root

    @staticmethod
    def _format_json(raw_text: str) -> str:
        trimmed = raw_text.strip()
        if "\n" in trimmed:
            return trimmed
        try:
            return json.dumps(json.loads(trimmed), indent=2)
        except Exception:
            return trimmed

    @staticmethod
    def _badge(count: int, unit: str) -> str:
        return f"{count} {unit}" if count == 1 else f"{count} {unit}s"

    def get_mod_methods(self, mod_name: str, mod_path: str) -> List[Dict[str, Any]]:
        methods: List[Dict[str, Any]] = []
        if mod_name.endswith(".vpk") and os.path.isfile(mod_path):
            try:
                vpk_tree = self._build_vpk_tree(mod_name, mod_path)
                count = self._count_tree_files(vpk_tree)
                methods.append(
                    {"name": mod_name, "type": "tree", "tree": vpk_tree, "badge": self._badge(count, "file")}
                )
            except Exception:
                pass
            return methods
        if not os.path.isdir(mod_path):
            return methods

        for folder_name in ("files", "files_uncompiled"):
            folder_path = os.path.join(mod_path, folder_name)
            if os.path.isdir(folder_path):
                tree = self._build_directory_tree(folder_path)
                count = self._count_tree_files(tree)
                methods.append(
                    {"name": folder_name, "type": "tree", "tree": tree, "badge": self._badge(count, "file")}
                )

        blacklist_path = os.path.join(mod_path, "blacklist.txt")
        if os.path.isfile(blacklist_path):
            with utils.open_utf8R(blacklist_path) as f:
                bl_content = f.read()
            lines = bl_content.splitlines()
            methods.append(
                {
                    "name": "blacklist.txt",
                    "type": "blacklist",
                    "content": bl_content,
                    "badge": self._badge(len(lines), "line"),
                }
            )

        for json_name in ("xml.json", "replacer.json"):
            j_path = os.path.join(mod_path, json_name)
            if os.path.isfile(j_path):
                with utils.open_utf8R(j_path) as f:
                    fmt = self._format_json(f.read())
                methods.append(
                    {"name": json_name, "type": "json", "content": fmt, "badge": self._badge(len(fmt.splitlines()), "line")}
                )

        styling_path = os.path.join(mod_path, "styling.css")
        if os.path.isfile(styling_path):
            with utils.open_utf8R(styling_path) as f:
                css_content = f.read()
            methods.append(
                {
                    "name": "styling.css",
                    "type": "css",
                    "content": css_content,
                    "badge": self._badge(len(css_content.splitlines()), "line"),
                }
            )

        script_priority = [
            "script_initial.py", "script.py", "script_after_decompile.py", "script_after_recompile.py",
            "script_after_patch.py", "script_prelaunch.py", "script_uninstall.py", "script_utility.py",
        ]
        try:
            dir_entries = os.listdir(mod_path)
        except OSError:
            dir_entries = []
        script_files = [
            f for f in dir_entries
            if f.startswith("script") and f.endswith(".py") and os.path.isfile(os.path.join(mod_path, f))
        ]
        script_files.sort(key=lambda x: (script_priority.index(x) if x in script_priority else 999, x.lower()))
        for s_file in script_files:
            with utils.open_utf8R(os.path.join(mod_path, s_file)) as f:
                py_content = f.read()
            methods.append(
                {
                    "name": s_file,
                    "type": "python",
                    "content": py_content,
                    "badge": self._badge(len(py_content.splitlines()), "line"),
                }
            )

        manifest_path = os.path.join(mod_path, "manifest.json")
        if os.path.isfile(manifest_path):
            with utils.open_utf8R(manifest_path) as f:
                fmt_manifest = self._format_json(f.read())
            methods.append(
                {
                    "name": "manifest.json",
                    "type": "json",
                    "content": fmt_manifest,
                    "badge": self._badge(len(fmt_manifest.splitlines()), "line"),
                }
            )

        known_files = {
            "notes.md", "preview.jpg", "preview.jpeg", "preview.png", "preview.webp", "preview.gif", "preview.svg",
            "blacklist.txt", "xml.json", "replacer.json", "styling.css", "manifest.json", "files",
            "files_uncompiled", "__pycache__",
        }
        for item in sorted(dir_entries, key=str.lower):
            if item.lower() in known_files or item.startswith(("script", ".", "_")):
                continue
            item_path = os.path.join(mod_path, item)
            if not os.path.isfile(item_path):
                continue
            ext = item.lower().rsplit(".", 1)[-1] if "." in item else ""
            type_str = "text"
            if ext == "json":
                type_str = "json"
            elif ext in ("xml", "vxml"):
                type_str = "xml"
            elif ext == "css":
                type_str = "css"
            elif ext == "py":
                type_str = "python"
            try:
                with utils.open_utf8R(item_path) as f:
                    other_content = f.read()
            except (UnicodeDecodeError, OSError):
                continue
            methods.append(
                {
                    "name": item,
                    "type": type_str,
                    "content": other_content,
                    "badge": self._badge(len(other_content.splitlines()), "line"),
                }
            )
        return methods

    def get_mod_details(self, mod_name: str, lang: str | None = None) -> Dict[str, Any]:
        if not lang:
            lang = config.get("locale") or "EN"
        if not _safe_mod_name(mod_name):
            return {
                "name": mod_name, "display_name": mod_name, "notes": None, "preview": None,
                "has_notes": False, "has_preview": False, "methods": [],
            }
        mod_path = os.path.join(base.mods_dir, mod_name)
        methods = self.get_mod_methods(mod_name, mod_path)
        display_name = mod_name
        if os.path.isdir(mod_path):
            from patch import manifest_utils

            cfg = manifest_utils.get_mod(mod_path)
            if isinstance(cfg, dict) and cfg.get("name"):
                display_name = str(cfg["name"])
        if not os.path.isdir(mod_path):
            return {
                "name": mod_name, "display_name": display_name, "notes": None, "preview": None,
                "has_notes": False, "has_preview": False, "methods": methods,
            }
        notes_path = os.path.join(mod_path, "notes.md")
        notes_content = None
        if os.path.exists(notes_path):
            with utils.open_utf8R(notes_path) as f:
                raw_notes = f.read()
            notes_content = localization.parse_notes_for_locale(raw_notes, lang)
        preview_data_url = self.get_mod_preview(mod_path)
        return {
            "name": mod_name,
            "display_name": display_name,
            "notes": notes_content,
            "preview": preview_data_url,
            "has_notes": bool(notes_content),
            "has_preview": bool(preview_data_url),
            "methods": methods,
        }

    def set_mods(self, data: Dict[str, bool]) -> bool:
        import conditions
        from patch import manifest_utils

        for mod_name, enabled in data.items():
            if not _safe_mod_name(mod_name):
                continue
            mod_path = os.path.join(base.mods_dir, mod_name)
            if os.path.isdir(mod_path):
                cfg = manifest_utils.get_mod(mod_path)
                if cfg.get("always", False):
                    continue
                if not conditions.workshop_installed and conditions.is_workshop_required_mod(mod_path, cfg):
                    continue
            mods_shared.set_state(mod_name, bool(enabled))
        return True
