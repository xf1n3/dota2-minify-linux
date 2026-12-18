"""Declarative Panorama XML patching driven by mod ``xml.json`` files."""

import os
import re
import xml.etree.ElementTree as ET

import defusedxml.ElementTree as dET

from core import log

SELECTOR_PATTERN = (
    r"^([a-zA-Z0-9_-]+)?(?:#([a-zA-Z0-9_-]+))?((?:\.[a-zA-Z0-9_-]+)*)((?:\[[a-zA-Z0-9_-]+=['\"]?[^'\"\]]+['\"]?\])*)$"
)
ATTRIBUTE_PATTERN = r"\[([a-zA-Z0-9_-]+)=['\"]?([^'\"\]]+)['\"]?\]"
SELECTOR_RE = re.compile(SELECTOR_PATTERN)
ATTRIBUTE_RE = re.compile(ATTRIBUTE_PATTERN)


def _compile_selector(selector):
    if not selector:
        return None
    match = SELECTOR_RE.match(selector)
    if not match:
        return None
    tag_name, element_id, classes_str, attrs_str = match.groups()
    target_classes = classes_str.replace(".", " ").split()
    target_attrs = {}
    if attrs_str:
        for k, v in ATTRIBUTE_RE.findall(attrs_str):
            target_attrs[k] = v

    def matches(elem):
        if tag_name and elem.tag != tag_name:
            return False
        if element_id and elem.get("id") != element_id:
            return False
        if target_classes:
            elem_classes = (elem.get("class") or "").split()
            if not all(cls in elem_classes for cls in target_classes):
                return False
        if target_attrs and not all(elem.get(k) == v for k, v in target_attrs.items()):
            return False
        return True

    return matches


def find_by_selector(root, selector):
    matches = _compile_selector(selector)
    if matches is None:
        return None
    if matches(root):
        return root
    for elem in root.iter():
        if elem is not root and matches(elem):
            return elem
    return None


def find_with_parent_by_selector(root, selector):
    matches = _compile_selector(selector)
    if matches is None:
        return None, None
    if matches(root):
        return root, None
    for parent in root.iter():
        for child in parent:
            if matches(child):
                return child, parent
    return None, None


def ensure_unique_include(root, container_tag, src_value):
    container = root.find(container_tag)
    if container is None:
        container = ET.Element(container_tag)
        root.insert(0, container)
    for inc in container.findall("include"):
        if inc.get("src") == src_value:
            return
    include = ET.SubElement(container, "include")
    include.set("src", src_value)


def apply_modifications(xml_file, modifications):
    """Apply a list of xml.json rule dicts to an XML file in-place."""
    if not modifications:
        return
    if not os.path.exists(xml_file):
        log.write_warning(f"[Missing XML] '{xml_file}' not found; skipping modifications")
        return
    try:
        tree = dET.parse(xml_file)
        root = tree.getroot()
    except Exception:
        log.write_warning(f"[XML ParseError] Could not parse {xml_file}")
        return

    name = os.path.basename(xml_file)
    for mod in modifications:
        action = mod.get("action")

        if action in ("add_script", "add_style_include"):
            ensure_unique_include(
                root, "scripts" if action == "add_script" else "styles", mod.get("src", "")
            )

        elif action == "set_attribute":
            element = find_by_selector(root, mod.get("selector"))
            if element is not None:
                attr = mod.get("attribute")
                val = mod.get("value")
                if attr is not None and val is not None:
                    element.set(attr, val)

        elif action == "add_child":
            selector = mod.get("selector")
            parent_elem = find_by_selector(root, selector)
            xml_snippet = mod.get("xml", "")
            if parent_elem is not None and xml_snippet:
                try:
                    parent_elem.append(dET.fromstring(xml_snippet))
                except ET.ParseError:
                    log.write_warning("[XML ParseError] add_child")
            elif parent_elem is None:
                log.write_warning(f"[add_child] target '{selector}' not found in {name}")

        elif action == "move_into":
            selector = mod.get("selector")
            new_parent_selector = mod.get("new_parent_selector")
            elem, old_parent = find_with_parent_by_selector(root, selector)
            new_parent = find_by_selector(root, new_parent_selector)
            if elem is not None and new_parent is not None:
                if old_parent is not None:
                    old_parent.remove(elem)
                new_parent.append(elem)
            else:
                if elem is None:
                    log.write_warning(f"[move_into] target '{selector}' not found in {name}")
                if new_parent is None:
                    log.write_warning(f"[move_into] new_parent '{new_parent_selector}' not found in {name}")

        elif action in ("insert_after", "insert_before"):
            selector = mod.get("selector")
            xml_snippet = mod.get("xml", "")
            target, parent = find_with_parent_by_selector(root, selector)
            if target is not None and parent is not None and xml_snippet:
                try:
                    new_elem = ET.fromstring(xml_snippet)
                    idx = list(parent).index(target)
                    parent.insert(idx + 1 if action == "insert_after" else idx, new_elem)
                except ET.ParseError:
                    log.write_warning(f"[XML ParseError] {action}")
            elif target is None:
                log.write_warning(f"[{action}] target '{selector}' not found in {name}")
            elif parent is None:
                log.write_warning(f"[{action}] target '{selector}' has no parent (is root?) in {name}")

    if hasattr(ET, "indent"):
        ET.indent(tree, space="\t", level=0)
    try:
        tree.write(xml_file, encoding="utf-8", xml_declaration=False)
    except TypeError:
        tree.write(xml_file)


def process_mod_xml(mod_xml: dict, settings: dict) -> dict[str, list[dict]]:
    """Evaluate per-rule conditions and variable interpolation for xml.json rules."""
    from patch import manifest_utils

    result: dict[str, list[dict]] = {}
    if not isinstance(mod_xml, dict):
        return result
    for path, mods in mod_xml.items():
        if not path or not isinstance(mods, list):
            continue
        clean_path = manifest_utils.interpolate_variables(str(path), settings)
        processed_mods = []
        for mod in mods:
            if not isinstance(mod, dict):
                continue
            cond = mod.get("if") or mod.get("condition")
            if cond is not None and not manifest_utils.evaluate_condition(cond, settings):
                continue
            clean_mod = {}
            for k, v in mod.items():
                if k in ("if", "condition"):
                    continue
                clean_mod[k] = manifest_utils.interpolate_variables(v, settings) if isinstance(v, str) else v
            processed_mods.append(clean_mod)
        if processed_mods or not mods:
            result.setdefault(clean_path, []).extend(processed_mods)
    return result
