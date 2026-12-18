"""Shared mod scanning logic used by the patcher, the UI and plugins."""

import os

from core import base, config

mods_alphabetical = []
mods_with_order = []
visually_unavailable_mods = []
visually_available_mods = []
mod_dependencies_list = []
mod_conflicts_list = []

#: Categories where picking two mods at once makes no sense.
CATEGORY_CONFLICTS = [
    "announcers",
    "backgrounds",
    "fonts",
    "huds",
    "mega-kill",
    "pings",
    "river",
    "terrains",
    "trees",
]


def is_ignored_folder(name: str) -> bool:
    """Hidden / internal folders (starting with . or _) are ignored."""
    return name.startswith((".", "_"))


def is_system_mod(name: str) -> bool:
    """Internal core mods start with # and are hidden from the UI grid."""
    return name.startswith("#")


def is_user_mod(name: str) -> bool:
    return not is_ignored_folder(name) and not is_system_mod(name)


def get_state(mod):
    states = config.read_json_file(base.mods_config_dir)
    return bool(states.get(mod, False))


def set_state(mod, value):
    value = bool(value)
    current = config.read_json_file(base.mods_config_dir)
    if isinstance(current, dict) and mod in current and bool(current.get(mod, False)) == value:
        return
    config.update_json_file(base.mods_config_dir, mod, value)


def enforce_locale_mod_states():
    """Enable #English Fix only for the English output locale."""
    from core import constants

    locale = config.get("output_locale", "english")
    all_locale_mods = set()
    for mods_list in constants.LOCALE_MOD_REQUIREMENTS.values():
        all_locale_mods.update(mods_list)
    required_for_current = set(constants.LOCALE_MOD_REQUIREMENTS.get(locale, []))
    for mod in all_locale_mods:
        set_state(mod, mod in required_for_current)


def _plugin_roots():
    roots = []
    for root in (base.plugins_dir, getattr(base, "builtin_plugins_dir", None)):
        if root and os.path.isdir(root) and root not in roots:
            roots.append(root)
    return roots


def get_conflicting_categories() -> set:
    categories = set(CATEGORY_CONFLICTS)
    try:
        for plugins_dir in _plugin_roots():
            for entry in os.listdir(plugins_dir):
                if is_ignored_folder(entry):
                    continue
                manifest = os.path.join(plugins_dir, entry, "manifest.json")
                if os.path.isfile(manifest):
                    p_cfg = config.read_json_file(manifest)
                    if isinstance(p_cfg, dict):
                        ext = p_cfg.get("category_conflicts") or p_cfg.get("conflicting_categories")
                        if ext and isinstance(ext, (list, set, tuple)):
                            for c in ext:
                                categories.add(str(c).lower())
    except Exception:
        pass
    return categories


def scan_mods():
    from patch import manifest_utils

    global \
        mods_alphabetical, \
        mods_with_order, \
        visually_unavailable_mods, \
        visually_available_mods, \
        mod_dependencies_list, \
        mod_conflicts_list

    _alphabetical = []
    _with_order = []
    _unavailable = []
    _available = []
    _dependencies = []
    _conflicts = []
    category_mods = {}
    active_conflicting_cats = get_conflicting_categories()

    if not os.path.isdir(base.mods_dir):
        mods_alphabetical[:] = []
        mods_with_order[:] = []
        visually_unavailable_mods[:] = []
        visually_available_mods[:] = []
        mod_dependencies_list[:] = []
        mod_conflicts_list[:] = []
        return

    for mod in sorted(os.listdir(base.mods_dir), key=str.casefold):
        mod_path = os.path.join(base.mods_dir, mod)
        if is_ignored_folder(mod) or not os.path.isdir(mod_path):
            if mod.endswith(".vpk") and os.path.isfile(mod_path) and not is_ignored_folder(mod):
                _alphabetical.append(mod)
                _available.append(mod)
                _with_order.append({mod: 1})
            continue

        _alphabetical.append(mod)
        blacklist_exist = os.path.exists(os.path.join(mod_path, "blacklist.txt"))
        cfg = manifest_utils.get_mod(mod_path)
        order = cfg.get("order", 1)
        dependencies = cfg.get("dependencies")
        conflicts = cfg.get("conflicts")
        category = cfg.get("category")
        visual = cfg.get("visual", True)
        (_available if visual else _unavailable).append(mod)
        if dependencies is not None:
            _dependencies.append({mod: dependencies})
        if conflicts is not None:
            _conflicts.append({mod: [conflicts] if isinstance(conflicts, str) else list(conflicts)})
        if category and str(category).lower() in active_conflicting_cats:
            category_mods.setdefault(str(category).lower(), []).append(mod)

        if blacklist_exist and not cfg:
            _with_order.append({mod: 2})
        else:
            _with_order.append({mod: order})

    for cat, mods_in_cat in category_mods.items():
        if len(mods_in_cat) > 1:
            for mod in mods_in_cat:
                conflicting_mods = [m for m in mods_in_cat if m != mod]
                found = False
                for item in _conflicts:
                    if mod in item:
                        for c in conflicting_mods:
                            if c not in item[mod]:
                                item[mod].append(c)
                        found = True
                        break
                if not found:
                    _conflicts.append({mod: list(conflicting_mods)})

    temp_sorted = sorted(_with_order, key=lambda d: list(d.values())[0])
    _with_order = [list(d.keys())[0] for d in temp_sorted]

    # in-place update so all references stay valid
    mods_alphabetical[:] = _alphabetical
    mods_with_order[:] = _with_order
    visually_unavailable_mods[:] = _unavailable
    visually_available_mods[:] = _available
    mod_dependencies_list[:] = _dependencies
    mod_conflicts_list[:] = _conflicts
