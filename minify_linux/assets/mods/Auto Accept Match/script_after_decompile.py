"""Add an 'Auto Accept Match' section to the Dota 2 settings popup."""

import os

import defusedxml.ElementTree as ET
from core import base, log


def main():
    mod_dir = os.path.dirname(os.path.abspath(__file__))
    menu_path = os.path.join(mod_dir, "menu.xml")
    settings_rel = os.path.join("panorama", "layout", "popups", "popup_settings_reborn.xml")
    settings_path = os.path.join(base.build_dir, settings_rel)
    if not os.path.exists(menu_path) or not os.path.exists(settings_path):
        return
    try:
        menu_el = ET.parse(menu_path).getroot()
        tree = ET.parse(settings_path)
        root = tree.getroot()
        body = root.find(".//PopupSettingsRebornSettingsBody")
        if body is None:
            log.write_warning("Auto Accept Match: settings body not found")
            return
        section = ET.Element(
            "Panel",
            {
                "class": "SettingsSectionContainer",
                "section": "#minify",
                "icon": "s2r://panorama/images/control_icons/24px/check.vsvg",
            },
        )
        title_box = ET.SubElement(
            section, "Panel", {"class": "SettingsSectionTitleContainer LeftRightFlow"}
        )
        ET.SubElement(
            title_box,
            "Image",
            {
                "class": "SettingsSectionTitleIcon",
                "texturewidth": "48px",
                "textureheight": "48px",
                "scaling": "stretch-to-fit-preserve-aspect",
                "src": "s2r://panorama/images/control_icons/24px/check.vsvg",
            },
        )
        ET.SubElement(title_box, "Label", {"class": "SettingsSectionTitle", "text": "Minify"})
        body.append(section)
        section.append(menu_el)
        tree.write(settings_path, encoding="utf-8")
    except Exception as exc:
        log.write_warning(f"Auto Accept Match: could not patch settings popup: {exc}")


if __name__ == "__main__":
    main()
