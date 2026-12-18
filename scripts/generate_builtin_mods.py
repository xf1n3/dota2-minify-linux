#!/usr/bin/env python3
"""Generate the built-in mod folders shipped in minify_linux/assets/mods.

Every mod is written from scratch for dota2-minify-linux. Compiled-asset mods
(Dark Terrain, Tree Mod, Remove River, Revert Ping Sounds, Show NetWorth,
Repopulate Unit Query HUD) declare an asset_pack.json that fetches the binary
game assets on first use instead of vendoring them in this repository.
"""

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODS = ROOT / "minify_linux" / "assets" / "mods"
PREVIEWS_DIR = MODS  # preview.png lives in each mod folder
HERO_DIRS_FILE = ROOT / "scripts" / "data" / "hero_vo_dirs.txt"


def j(obj) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def note(en: str, ru: str) -> str:
    return f"<!-- lang:en -->\n\n{en.strip()}\n\n<!-- lang:ru -->\n\n{ru.strip()}\n"


MOD_NOTES_PATH = ROOT / "scripts" / "mod_notes.json"
try:
    MOD_NOTES = json.loads(MOD_NOTES_PATH.read_text(encoding="utf-8")) if MOD_NOTES_PATH.is_file() else {}
except (OSError, json.JSONDecodeError):
    MOD_NOTES = {}


def write_mod(name: str, files: dict[str, str], manifest: dict | None = None, notes: dict[str, str] | None = None):
    if name in MOD_NOTES:
        notes = {"en": MOD_NOTES[name].get("en", ""), "ru": MOD_NOTES[name].get("ru", "")}
    folder = MODS / name
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    if manifest is not None:
        (folder / "manifest.json").write_text(j(manifest), encoding="utf-8")
    if notes is not None:
        (folder / "notes.md").write_text(note(notes.get("en", ""), notes.get("ru", "")), encoding="utf-8")
    for rel, content in files.items():
        target = folder / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8")


def notes_md(en: str, ru: str) -> dict[str, str]:
    return {"en": en, "ru": ru}


# --------------------------------------------------------------------------- #
# preview images (original cards drawn with PIL, no game screenshots)
# --------------------------------------------------------------------------- #
def generate_previews():
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        print("PIL not available, skipping preview generation")
        return

    font_candidates = [
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/liberation/LiberationSans-Bold.ttf",
    ]
    font_path = next((p for p in font_candidates if Path(p).is_file()), None)

    def font(size):
        if font_path:
            return ImageFont.truetype(font_path, size)
        return ImageFont.load_default()

    palettes = {
        "performance": ((18, 22, 44), (96, 68, 220), (116, 226, 255)),
        "ui": ((18, 28, 42), (32, 132, 146), (255, 196, 96)),
        "audio": ((30, 18, 40), (150, 42, 128), (255, 168, 120)),
        "visual": ((24, 22, 20), (192, 104, 36), (255, 224, 160)),
        "utility": ((18, 30, 28), (36, 140, 104), (168, 255, 208)),
        "core": ((20, 20, 30), (74, 80, 120), (190, 200, 240)),
    }
    accents = {
        "Dark Terrain": (90, 96, 120), "Tree Mod": (46, 120, 80), "Remove River": (44, 110, 170),
        "Mute Ambient Sounds": (120, 60, 150), "Mute Voice Line Sounds": (140, 70, 110),
        "Transparent HUD": (40, 120, 170), "Reposition & Rescale HUD": (54, 110, 150),
        "Revamp Hero Grid Layout": (80, 80, 170), "Stat Site Buttons": (170, 80, 60),
        "OpenDotaGuides Guides": (60, 140, 120), "Show NetWorth": (180, 150, 50),
        "Repopulate Unit Query HUD": (100, 90, 170), "Custom Fonts": (150, 90, 60),
        "Custom Background Image": (100, 70, 170), "Custom Background Video": (70, 90, 180),
        "Misc Optimization": (70, 120, 90), "User Styles": (110, 80, 160),
        "Auto Accept Match": (50, 130, 100), "Custom Hero Grids": (70, 100, 150),
    }

    for folder in sorted(MODS.iterdir()):
        if not folder.is_dir():
            continue
        name = folder.name
        manifest = {}
        if (folder / "manifest.json").is_file():
            try:
                manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
            except Exception:
                manifest = {}
        category = manifest.get("category")
        if name in ("Dark Terrain", "Tree Mod"):
            kind = "visual"
        elif name in ("Mute Ambient Sounds", "Mute Default Announcer", "Mute Default Kill Spree Sounds",
                      "Mute Taunt Sounds", "Mute Voice Line Sounds", "Revert Ping Sounds"):
            kind = "audio"
        elif category in ("backgrounds", "announcers", "mega-kill", "pings", "river", "terrains", "trees"):
            kind = "visual"
        elif name.startswith("#"):
            kind = "core"
        elif any(word in name for word in ("HUD", "Styles", "Showcases", "Hero Renders", "Main Menu", "Grid", "Buttons", "Query")):
            kind = "ui"
        elif any(word in name for word in ("Minify", "Optimization", "Foliage", "Weather", "Sprays", "Pings", "Fonts")):
            kind = "performance"
        else:
            kind = "utility"
        c1, c2, accent = palettes[kind]
        accent = accents.get(name, accent)
        W, H = 640, 360
        img = Image.new("RGB", (W, H), c1)
        draw = ImageDraw.Draw(img)
        for y in range(H):
            t = y / (H - 1)
            r = int(c1[0] * (1 - t) + c2[0] * t)
            g = int(c1[1] * (1 - t) + c2[1] * t)
            b = int(c1[2] * (1 - t) + c2[2] * t)
            draw.line([(0, y), (W, y)], fill=(r, g, b))
        # geometric pattern
        for i in range(-H, W, 46):
            draw.line([(i, H), (i + H, 0)], fill=tuple(min(255, int(c * 1.12 + 12)) for c in c2), width=1)
        cx, cy = 96, 124
        draw.ellipse([cx - 46, cy - 46, cx + 46, cy + 46], outline=accent, width=5)
        draw.polygon([(cx, cy - 26), (cx + 26, cy + 20), (cx - 26, cy + 20)], outline=accent, width=4)
        draw.ellipse([cx - 8, cy - 2, cx + 8, cy + 14], fill=accent)
        # title (wrap)
        title_font = font(34)
        words = name.split(" ")
        lines, current = [], ""
        for word in words:
            test = f"{current} {word}".strip()
            if draw.textlength(test, font=title_font) > 470 and current:
                lines.append(current)
                current = word
            else:
                current = test
        if current:
            lines.append(current)
        y = 228
        for line in lines[:2]:
            draw.text((44, y), line, font=title_font, fill=(244, 246, 255))
            y += 42
        small = font(18)
        tag = kind.upper()
        if manifest.get("category"):
            tag = str(manifest["category"]).upper()
        draw.text((46, 52), tag, font=small, fill=accent)
        draw.rectangle([44, 318, 150, 322], fill=accent)
        img.save(folder / "preview.png", "PNG", optimize=True)


# --------------------------------------------------------------------------- #
# 1. system mods
# --------------------------------------------------------------------------- #
def gen_base():
    write_mod(
        "#base",
        {
            "styling.css": """/* g:panorama/styles/dashboard_page_credits */
#D2MLCredits {
  flow-children: down;
  horizontal-align: center;
  width: 920px;
  margin-bottom: 44px;
}

#D2MLCreditsTitle {
  color: #ffffff;
  font-size: 36px;
  letter-spacing: 2px;
  text-align: center;
  text-transform: uppercase;
  horizontal-align: center;
}

#D2MLCreditsLine,
#D2MLCreditsLine2 {
  color: #b8bfd8;
  font-size: 22px;
  text-align: center;
  horizontal-align: center;
}
""",
            "xml.json": j(
                {
                    "panorama/layout/dashboard_page_credits.xml": [
                        {
                            "action": "insert_after",
                            "selector": "#SpecialThanks",
                            "xml": "<Panel id=\"D2MLCredits\"><Label id=\"D2MLCreditsTitle\" text=\"dota2-minify-linux\" /><Label id=\"D2MLCreditsLine\" text=\"Dota 2 mod patcher &amp; toolkit for Arch Linux\" /><Label id=\"D2MLCreditsLine2\" text=\"Thanks to Egezenn, robbyz512, ZerdacK and every mod author\" /></Panel>",
                        }
                    ]
                }
            ),
        },
        manifest={"always": True, "visual": False, "skip_workshop_check": True},
        notes=notes_md(
            "System mod that is always active. Injects the dota2-minify-linux credits panel into the Dota 2 credits page.\n\n"
            "- Always on; it cannot be toggled in the grid.\n"
            "- Uses CSS/XML injection when Workshop Tools are available and is skipped otherwise.",
            "Системный мод, активный всегда. Добавляет панель благодарностей dota2-minify-linux на страницу титров Dota 2.\n\n"
            "- Всегда включён; его нельзя переключить в сетке.\n"
            "- Использует внедрение CSS/XML при наличии Workshop Tools и пропускается без них.",
        ),
    )


def gen_devtools():
    write_mod(
        "#DevTools",
        {
            "styling.css": """/* g:panorama/styles/dashboard */
#XmlInspectorButtonsContainer {
  align: left top;
  flow-children: right;
  margin: 12px;
  z-index: 99999;
}

.XmlInspectorButton {
  background-color: #ffffff12;
  border: 0px;
  height: 32px;
  margin: 0px;
  padding: 0px 6px;
  width: 52px;
}

.XmlInspectorButton:hover {
  background-color: #ffffff26;
}

.XmlInspectorButton Label {
  color: #cfd5ea;
  font-size: 11px;
  horizontal-align: center;
  letter-spacing: 1px;
  vertical-align: center;
}

#XmlInspectorPopup {
  width: 100%;
  height: 100%;
}

#XmlInspectorOverlay {
  background-color: #000000b8;
  height: 100%;
  width: 100%;
}

#XmlInspectorContainer {
  horizontal-align: center;
  vertical-align: center;
  width: 78%;
  height: 76%;
  background-color: #121624f2;
  border: 1px solid #4b5578;
  padding: 12px;
}

#XmlInspectorTitle {
  color: #ffffff;
  font-size: 22px;
  font-weight: bold;
  margin-bottom: 8px;
}

#XmlInspectorCloseBtn {
  horizontal-align: right;
  width: 34px;
  height: 34px;
  background-color: #2a3148;
  border: 1px solid #4b5578;
}

#XmlInspectorEntry {
  width: 100%;
  height: fill;
  color: #d9def2;
  font-family: monospace;
  font-size: 13px;
  background-color: #0b0e18;
}
""",
            "xml.json": j(
                {
                    "panorama/layout/dashboard.xml": [
                        {"action": "add_script", "src": "s2r://panorama/scripts/minify_devtools.vjs"},
                        {
                            "action": "add_child",
                            "selector": "DOTADashboard",
                            "xml": "<Panel id='XmlInspectorButtonsContainer'><Button id='XmlInspectorBtn' class='XmlInspectorButton' onactivate='ToggleXmlInspectorPopup()' onmouseover='UIShowTextTooltip( &apos; Panorama XML inspector &apos; )' onmouseout='UIHideTextTooltip()'><Label text='&lt;XML&gt;' /></Button></Panel>",
                        },
                        {
                            "action": "add_child",
                            "selector": "DOTADashboard",
                            "xml": "<Panel id='XmlInspectorPopup' hittest='false' visible='false'><Panel id='XmlInspectorOverlay' hittest='true' onactivate='ToggleXmlInspectorPopup()' /><Panel id='XmlInspectorContainer'><Label id='XmlInspectorTitle' text='Panorama Root' /><Button id='XmlInspectorCloseBtn' onactivate='ToggleXmlInspectorPopup()'><Label text='X' /></Button><TextEntry id='XmlInspectorEntry' multiline='1' readonly='1' text='' /></Panel></Panel>",
                        },
                    ]
                }
            ),
            "files_uncompiled/panorama/scripts/minify_devtools.js": """"use strict";

function XmlInspectorEscape(value) {
  return String(value).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function XmlInspectorDescribe(panel, depth) {
  if (!panel || depth > 14) return "";
  var pad = new Array(depth + 1).join("  ");
  var tag = panel.paneltype || "Panel";
  var attrs = "";
  if (panel.id) attrs += " id=\\"" + panel.id + "\\"";
  if (panel.actualclassnames) attrs += " class=\\"" + panel.actualclassnames + "\\"";
  ["text", "src", "scaling", "layoutfile", "visible", "hittest"].forEach(function (key) {
    var value = panel[key];
    if (value !== undefined && value !== null && String(value) !== "") {
      attrs += " " + key + "=\\"" + XmlInspectorEscape(value) + "\\"";
    }
  });
  var out = pad + "<" + tag + attrs + ">\\n";
  var childCount = panel.GetChildCount ? panel.GetChildCount() : 0;
  var limit = Math.min(childCount, 40);
  for (var i = 0; i < limit; i++) {
    try {
      out += XmlInspectorDescribe(panel.GetChild(i), depth + 1);
    } catch (e) {}
  }
  out += pad + "</" + tag + ">\\n";
  return out;
}

function ToggleXmlInspectorPopup() {
  var popup = $("#XmlInspectorPopup");
  if (!popup) return;
  var show = !popup.visible;
  popup.visible = show;
  if (show) {
    var entry = $("#XmlInspectorEntry");
    if (entry) {
      try {
        entry.text = XmlInspectorDescribe($.GetContextPanel(), 0).slice(0, 120000);
      } catch (e) {
        entry.text = "Inspector error: " + e;
      }
    }
  }
}
""",
        },
        manifest={"visual": False},
        notes=notes_md(
            "Internal developer helper that adds a small Panorama XML inspector to the main menu.\n\n"
            "- Hidden from the mod grid (visual: false).\n"
            "- Adds an `<XML>` button that dumps the dashboard panel tree into a read-only text box.\n"
            "- Requires Workshop Tools.",
            "Внутренний инструмент разработчика: добавляет небольшой XML-инспектор Panorama в главное меню.\n\n"
            "- Скрыт из сетки модов (visual: false).\n"
            "- Добавляет кнопку `<XML>`, которая выводит дерево панелей дашборда в текстовое поле.\n"
            "- Требует Workshop Tools.",
        ),
    )


def gen_english_fix():
    write_mod(
        "#English Fix",
        {
            "script_after_recompile.py": r'''"""Copy English localization files into the language folder used for the English pak.

Dota 2 does not load a dota_english override folder, so English output lives in
dota_dutch (the same trick the upstream project uses). Files inside the game pak
are extracted as *_english.* and written as *_<locale>.* into our output pak.
Loose locale files on disk are backed up and replaced with their English
counterparts so the game UI stays English while the pak is active.
"""

import os
import shutil
import sys

import vpk
from core import base, config, constants, fs, output


def main():
    locale = config.get_locale()
    compile_dir = constants.minify_dota_compile_output_path
    game_root = os.path.dirname(os.path.dirname(constants.dota_game_pak_path))
    backup_dir = os.path.join(base.base_dir, "backup", "#English Fix")

    pak = vpk.open(constants.dota_game_pak_path)
    english_files = [
        p for p in pak if p.endswith("_english.txt") or p.endswith("_english.vtt")
    ]
    fs.create_dirs(compile_dir)
    for filepath in english_files:
        data = pak[filepath].read()
        renamed = filepath.replace("_english.txt", f"_{locale}.txt").replace("_english.vtt", f"_{locale}.vtt")
        dest = os.path.join(compile_dir, renamed)
        fs.create_dirs(os.path.dirname(dest))
        with open(dest, "wb") as f:
            f.write(data)

    # replace loose locale files on disk (core / addons) and keep a backup
    disk_files = []
    for sub in ("core", "dota_addons", "dota"):
        walk_root = os.path.join(game_root, sub)
        if not os.path.isdir(walk_root):
            continue
        for dirpath, _, filenames in os.walk(walk_root):
            for fname in filenames:
                if fname.endswith((f"_{locale}.txt", f"_{locale}.vtt")):
                    abs_path = os.path.join(dirpath, fname)
                    eng_name = fname.replace(f"_{locale}.txt", "_english.txt").replace(f"_{locale}.vtt", "_english.vtt")
                    if os.path.isfile(os.path.join(dirpath, eng_name)):
                        disk_files.append(os.path.relpath(abs_path, game_root).replace("\\", "/"))

    # run before the pak file list is used: make sure our own module folder is copied too
    mod_files = os.path.join(os.path.dirname(os.path.abspath(__file__)), "files")
    if os.path.isdir(mod_files):
        shutil.copytree(mod_files, compile_dir, dirs_exist_ok=True)

    for rel_path in disk_files:
        locale_file = os.path.join(game_root, rel_path)
        english_file = os.path.join(
            game_root,
            rel_path.replace(f"_{locale}.txt", "_english.txt").replace(f"_{locale}.vtt", "_english.vtt"),
        )
        bkup_dest = os.path.join(backup_dir, rel_path)
        fs.create_dirs(os.path.dirname(bkup_dest))
        with open(locale_file, "rb") as src, open(bkup_dest, "wb") as dst:
            dst.write(src.read())
        with open(english_file, "rb") as src, open(locale_file, "wb") as dst:
            dst.write(src.read())

    output.add_text(
        f"Prepared {len(english_files)} localization files from the pak and {len(disk_files)} loose files for {locale}.",
        msg_type="success",
        indent=True,
    )


if __name__ == "__main__":
    main()
''',
            "script_uninstall.py": r'''"""Restore loose localization files replaced by #English Fix."""

import os
import shutil

from core import base, constants, fs, output


def main():
    backup_dir = os.path.join(base.base_dir, "backup", "#English Fix")
    if not os.path.isdir(backup_dir):
        output.add_text("No #English Fix backup was found on disk.", msg_type="warning", indent=True)
        return
    game_root = os.path.dirname(os.path.dirname(constants.dota_game_pak_path))
    restored = 0
    for dirpath, _, filenames in os.walk(backup_dir):
        for fname in filenames:
            backup_file = os.path.join(dirpath, fname)
            rel_path = os.path.relpath(backup_file, backup_dir).replace("\\", "/")
            dest = os.path.join(game_root, rel_path)
            fs.create_dirs(os.path.dirname(dest))
            shutil.copy2(backup_file, dest)
            restored += 1
    fs.remove_path(backup_dir)
    output.add_text(f"Restored {restored} localization files from backup.", msg_type="success", indent=True)


if __name__ == "__main__":
    main()
''',
        },
        manifest={"visual": False},
        notes=notes_md(
            "Internal locale helper that keeps the English UI working through Dota 2's `dota_dutch` override folder.\n\n"
            "- Enabled automatically when the game language is set to English.\n"
            "- Copies `*_english.*` localization files into the pak as `*_dutch.*` and backs up/replaces loose locale files on disk.\n"
            "- Uninstalling restores the loose localization files from `backup/#English Fix`.",
            "Внутренний помощник локализации, поддерживающий английский интерфейс через папку `dota_dutch`.\n\n"
            "- Включается автоматически, когда язык игры — английский.\n"
            "- Копирует файлы локализации `*_english.*` в пак как `*_dutch.*` и заменяет отдельные файлы на диске с резервной копией.\n"
            "- Удаление восстанавливает файлы локализации из `backup/#English Fix`.",
        ),
    )


# --------------------------------------------------------------------------- #
# 2. gameplay / UI mods with scripts
# --------------------------------------------------------------------------- #
def gen_auto_accept():
    write_mod(
        "Auto Accept Match",
        {
            "xml.json": j(
                {
                    "panorama/layout/popups/popup_accept_match.xml": [
                        {"action": "add_script", "src": "s2r://panorama/scripts/popups/popup_auto_accept_match.vjs"},
                        {
                            "action": "set_attribute",
                            "selector": "PopupAcceptMatch",
                            "attribute": "onload",
                            "value": "AcceptMatchPopup()",
                        },
                    ],
                    "panorama/layout/popups/popup_settings_reborn.xml": [],
                }
            ),
            "menu.xml": """<Panel id="AutoAcceptSection" class="SettingsSubsectionContainer" subsection="#auto_accept">
  <Label class="SettingsSectionSubtitle" text="Auto Accept Match" />
  <Panel class="SettingsSectionColumnContainer FilledBackground">
    <Panel class="SettingsSectionColumn">
      <Label class="SettingsSubLabel" text="Delay in seconds (40 = disabled, 0 = instant)" />
      <DOTASettingsSlider
            convar="dota_replay_manager_download_simultaneous_requests"
            min="0"
            max="40"
            increment="1"
            displayprecision="0" />
    </Panel>
  </Panel>
</Panel>
""",
            "files_uncompiled/panorama/scripts/popups/popup_auto_accept_match.js": """"use strict";

function AcceptMatchPopup() {
  var delay = 3;
  try {
    delay = Game.GetConvarInt("dota_replay_manager_download_simultaneous_requests");
  } catch (e) {
    delay = 3;
  }
  if (delay >= 40) {
    $.Msg("[AutoAccept] disabled (delay convar is 40)");
    return;
  }
  if (delay < 0) delay = 0;
  $.Msg("[AutoAccept] accepting the match in " + delay + "s");
  $.Schedule(delay, function () {
    $.DispatchEvent("DOTAPlayAcceptMatch");
  });
}
""",
            "script_after_decompile.py": r'''"""Add an 'Auto Accept Match' section to the Dota 2 settings popup."""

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
''',
        },
        notes=notes_md(
            "Automatically clicks Accept when a match is found.\n\n"
            "- The delay slider lives in **Settings -> Minify -> Auto Accept Match**.\n"
            "- `40` disables auto-accepting, `0` accepts instantly.\n"
            "- Requires Workshop Tools (it ships an uncompiled Panorama script and an XML patch).",
            "Автоматически нажимает «Принять», когда найдена игра.\n\n"
            "- Ползунок задержки находится в **Настройки -> Minify -> Auto Accept Match**.\n"
            "- `40` отключает автопринятие, `0` принимает мгновенно.\n"
            "- Требует Workshop Tools (мод добавляет скрипт Panorama и патч XML).",
        ),
    )


def gen_custom_background_image():
    write_mod(
        "Custom Background Image",
        {
            "manifest.json": j(
                {
                    "category": "backgrounds",
                    "settings": [
                        {
                            "key": "bg_img_style",
                            "text": "Background image CSS value",
                            "default": "url(\"s2r://panorama/images/backgrounds/background_png.vtex\"), url(\"s2r://panorama/images/loadingscreens/international_2026_ls_5/loadingscreen.vtex\")",
                            "type": "inputbox",
                        },
                        {"key": "select_background", "text": "Choose background image", "type": "button"},
                    ],
                }
            ),
            "styling.css": """/* g:panorama/styles/dashboard */
DOTADashboard,
#DashboardCore,
#DashboardOverlay,
#DashboardForeground {
  background-image: <&bg_img_style>;
  background-repeat: no-repeat;
  background-size: 100% 100%;
}

/* g:panorama/styles/showcase/showcase_background */
#BackgroundImage {
  visibility: collapse;
}

/* g:panorama/styles/hud/dota_hud_pregame */
.LowVisualQuality #PregameBGStatic {
  background-image: <&bg_img_style>;
  background-repeat: no-repeat;
  background-size: 100% 100%;
}

/* g:panorama/styles/hero_loadout_background_images */
#HeroLoadoutBackgroundImageContainer {
  visibility: collapse;
}
""",
            "script.py": r'''"""Compile the selected background image (config/background.*) into the pak."""

import os
import shutil
import subprocess

import conditions
import helper
from core import base, config, constants, fs, output


def main():
    mod_name = os.path.basename(os.path.dirname(os.path.abspath(__file__)))
    source_file = None
    source_ext = None
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        candidate = os.path.join(base.config_dir, f"background{ext}")
        if not os.path.exists(candidate):
            continue
        actual_ext = fs.get_file_type(candidate)
        if actual_ext == ".jpeg":
            actual_ext = ".jpg"
        if not actual_ext or actual_ext not in (".png", ".jpg", ".webp"):
            output.add_text("Unsupported background image format:\n   {}", candidate, msg_type="error", indent=True)
            return
        new_path = os.path.join(base.config_dir, f"background{actual_ext}")
        if os.path.abspath(candidate) != os.path.abspath(new_path):
            output.add_text("Background extension mismatch:\n   {} -> {}", candidate, new_path, msg_type="warning", indent=True)
            fs.move_path(candidate, new_path)
            return
        source_file, source_ext = candidate, actual_ext
        break

    if not source_file or not conditions.workshop_installed:
        return

    target_png = os.path.join(base.config_dir, "_background.png")
    if source_ext != ".png":
        magick = shutil.which("magick")
        if not magick:
            output.add_text(
                "Conversion tool missing:\n   ImageMagick is needed to convert {} -> .png",
                source_ext,
                msg_type="error",
                indent=True,
            )
            return
        subprocess.run([magick, source_file, target_png], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        target_png = source_file

    if not os.path.exists(target_png):
        return

    compile_location = os.path.join(
        constants.minify_dota_compile_input_path, "panorama", "images", "backgrounds"
    )
    fs.create_dirs(compile_location)
    shutil.copy(target_png, os.path.join(compile_location, "background.png"))
    xml_ref = helper.create_img_ref_xml(["panorama/images/backgrounds/background.png"])
    with open(os.path.join(compile_location, "imgref.xml"), "w", encoding="utf-8") as xml_file:
        xml_file.write(xml_ref)

    mod_settings = config.get_mod(mod_name)
    mod_settings["bg_img_style"] = (
        'url("s2r://panorama/images/backgrounds/background_png.vtex"), '
        'url("s2r://panorama/images/loadingscreens/international_2026_ls_5/loadingscreen.vtex")'
    )
    config.set_mod(mod_name, mod_settings)


if __name__ == "__main__":
    main()
''',
            "script_utility.py": r'''"""Button handler: pick a custom main-menu background image."""

import os
import shutil

import ui
from core import base, fs, utils


def select_background():
    title = "Choose background image"
    file_types = ("Image files (*.png;*.jpg;*.jpeg;*.webp)", "All files (*.*)")
    file_path = ui.pick_file(title, file_types)
    if not file_path:
        return
    actual_ext = fs.get_file_type(file_path)
    if actual_ext == ".jpeg":
        actual_ext = ".jpg"
    allowed = [".png", ".jpg", ".webp"]
    if not actual_ext or actual_ext not in allowed:
        ui.alert(
            f"Unsupported image format (detected: {actual_ext}). Pick a PNG, JPG or WebP file.",
            msg_type="error",
        )
        return

    fs.create_dirs(base.config_dir)
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        old = os.path.join(base.config_dir, f"background{ext}")
        if os.path.exists(old):
            with utils.try_pass():
                fs.remove_path(old)
    dest = os.path.join(base.config_dir, f"background{actual_ext}")
    shutil.copy2(file_path, dest)
    ui.alert(f"Background image saved as {os.path.basename(dest)}. Apply the patch to see it.", msg_type="success")
    if actual_ext in (".jpg", ".webp") and shutil.which("magick") is None:
        ui.alert(
            "ImageMagick (magick) was not found. Install it with 'sudo pacman -S imagemagick' so JPG/WebP images can be converted during patching.",
            msg_type="warning",
        )
''',
            "script_after_recompile.py": r'''"""Clean temporary files left by the background image compilation."""

import os

import conditions
from core import base, constants, fs


def main():
    img_available = any(
        os.path.exists(os.path.join(base.config_dir, f"background{ext}"))
        for ext in (".png", ".jpg", ".jpeg", ".webp")
    )
    if conditions.workshop_installed and img_available:
        fs.remove_path(
            os.path.join(constants.minify_dota_compile_output_path, "panorama", "images", "backgrounds", "imgref.vxml_c"),
            os.path.join(base.config_dir, "_background.png"),
        )


if __name__ == "__main__":
    main()
''',
        },
        notes=notes_md(
            "Replaces the main menu, dashboard, pregame and loadout backgrounds with your own image.\n\n"
            "- In **Settings -> Custom Background Image** press **Choose background image** and pick a PNG, JPG or WebP.\n"
            "- Non-PNG images are converted with ImageMagick (`magick`) during patching; JPG/WebP need the `imagemagick` package.\n"
            "- The image is compiled into `panorama/images/backgrounds/background.png`, so Workshop Tools are required.",
            "Заменяет фон главного меню, дашборда, прегейма и загрузки на вашу картинку.\n\n"
            "- В **Настройки -> Custom Background Image** нажмите **Choose background image** и выберите PNG, JPG или WebP.\n"
            "- Не-PNG изображения конвертируются через ImageMagick (`magick`) во время патчинга; для JPG/WebP нужен пакет `imagemagick`.\n"
            "- Картинка компилируется в `panorama/images/backgrounds/background.png`, поэтому нужны Workshop Tools.",
        ),
    )


def gen_custom_background_video():
    write_mod(
        "Custom Background Video",
        {
            "manifest.json": j(
                {
                    "category": "backgrounds",
                    "settings": [
                        {"key": "select_background", "text": "Choose background video", "type": "button"},
                        {"key": "stretch_width", "text": "Stretch video width", "type": "checkbox", "default": True},
                        {"key": "stretch_height", "text": "Stretch video height", "type": "checkbox", "default": True},
                    ],
                }
            ),
            "styling.css": """/* g:panorama/styles/dashboard */
DOTADashboard,
#DashboardCore,
#DashboardOverlay,
#DashboardForeground {
  background-image: none;
}

/* g:panorama/styles/showcase/showcase_background */
#BackgroundImage {
  visibility: collapse;
}

/* g:panorama/styles/dashboard_background_last_match */
#BackgroundMovie {
  /* if:stretch_width */
  width: 100%;
  /* endif */
  /* if:stretch_height */
  height: 100%;
  /* endif */
  vertical-align: center;
  horizontal-align: center;
  z-index: 1;
}

#DetailsContainer,
#MissingDataContainer,
#BGVignette,
.BackgroundFadeOverlay {
  visibility: collapse;
}

/* g:panorama/styles/dashboard_background_manager */
.DashboardBackground {
  visibility: visible;
}

/* g:panorama/styles/hero_loadout_background_images */
#HeroLoadoutBackgroundImageContainer {
  visibility: collapse;
}
""",
            "xml.json": j(
                {
                    "panorama/layout/dashboard_background_last_match.xml": [
                        {
                            "action": "insert_before",
                            "selector": "#BackgroundScene",
                            "xml": "<Movie id='BackgroundMovie' src='s2r://panorama/videos/background.webm' autoplay='onload' repeat='true' controls='none' hittest='false' />",
                        },
                        {"action": "set_attribute", "selector": "#BackgroundScene", "attribute": "map", "value": ""},
                    ],
                    "panorama/layout/dashboard.xml": [
                        {
                            "action": "set_attribute",
                            "selector": "#DashboardBackgroundManager",
                            "attribute": "override-background",
                            "value": "DOTADashboardBackgroundLastMatch",
                        }
                    ],
                    "panorama/layout/dashboard_background_manager.xml": [
                        {
                            "action": "set_attribute",
                            "selector": "DOTADashboardBackgroundManager",
                            "attribute": "override-background",
                            "value": "DOTADashboardBackgroundLastMatch",
                        }
                    ],
                }
            ),
            "script.py": r'''"""Convert the selected background video to WebM (VP9) and add it to the pak."""

import os
import shutil
import subprocess

import conditions
from core import base, constants, fs, output


def main():
    source_file = None
    source_ext = None
    for ext in (".mp4", ".webm"):
        candidate = os.path.join(base.config_dir, f"background{ext}")
        if not os.path.exists(candidate):
            continue
        actual_ext = fs.get_file_type(candidate)
        if actual_ext not in (".mp4", ".webm"):
            output.add_text("Unsupported background video format:\n   {}", candidate, msg_type="error", indent=True)
            return
        new_path = os.path.join(base.config_dir, f"background{actual_ext}")
        if actual_ext != ext:
            output.add_text("Background extension mismatch:\n   {} -> {}", candidate, new_path, msg_type="warning", indent=True)
            fs.move_path(candidate, new_path)
            return
        source_file, source_ext = candidate, actual_ext
        break

    if not source_file or not conditions.workshop_installed:
        return

    target_file = os.path.join(base.config_dir, "_background.webm") if source_ext != ".webm" else source_file
    if source_ext != ".webm":
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            output.add_text(
                "Conversion tool missing:\n   FFmpeg is needed to convert .mp4 -> .webm",
                msg_type="error",
                indent=True,
            )
            return
        fs.remove_path(target_file)
        subprocess.run(
            [
                ffmpeg, "-y", "-i", source_file,
                "-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p",
                "-deadline", "realtime", "-cpu-used", "4", "-threads", "0", "-an",
                target_file,
            ],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    if target_file.endswith(".webm") and os.path.exists(target_file):
        videos_dir = os.path.join(constants.minify_dota_compile_output_path, "panorama", "videos")
        fs.create_dirs(videos_dir)
        shutil.copy(target_file, os.path.join(videos_dir, "background.webm"))
        if target_file != source_file:
            fs.remove_path(target_file)


if __name__ == "__main__":
    main()
''',
            "script_utility.py": r'''"""Button handler: pick a custom main-menu background video."""

import os
import shutil

import ui
from core import base, fs, utils


def select_background():
    title = "Choose background video"
    file_path = ui.pick_file(title, ("Video files (*.mp4;*.webm)", "All files (*.*)"))
    if not file_path:
        return
    actual_ext = fs.get_file_type(file_path)
    if actual_ext not in (".mp4", ".webm"):
        ui.alert(
            f"Unsupported video format (detected: {actual_ext}). Pick an MP4 or WebM file.",
            msg_type="error",
        )
        return
    fs.create_dirs(base.config_dir)
    for ext in (".mp4", ".webm"):
        old = os.path.join(base.config_dir, f"background{ext}")
        if os.path.exists(old):
            with utils.try_pass():
                fs.remove_path(old)
    dest = os.path.join(base.config_dir, f"background{actual_ext}")
    shutil.copy2(file_path, dest)
    ui.alert(f"Background video saved as {os.path.basename(dest)}. Apply the patch to see it.", msg_type="success")
    if actual_ext != ".webm" and shutil.which("ffmpeg") is None:
        ui.alert(
            "FFmpeg was not found. Install it with 'sudo pacman -S ffmpeg' so MP4 videos can be converted to WebM (VP9) during patching.",
            msg_type="warning",
        )
''',
        },
        notes=notes_md(
            "Plays your own video as the animated dashboard background.\n\n"
            "- Press **Choose background video** in the mod settings and pick an MP4 or WebM.\n"
            "- MP4 files are transcoded to WebM (VP9) with FFmpeg during patching; install `ffmpeg` from the Arch repos.\n"
            "- **Stretch video width/height** controls whether the movie fills the screen.\n"
            "- Requires Workshop Tools because it injects a Movie element via XML.",
            "Проигрывает ваше видео как анимированный фон дашборда.\n\n"
            "- Нажмите **Choose background video** в настройках мода и выберите MP4 или WebM.\n"
            "- MP4 перекодируется в WebM (VP9) через FFmpeg во время патчинга; установите `ffmpeg` из репозиториев Arch.\n"
            "- **Stretch video width/height** растягивает видео на весь экран.\n"
            "- Требует Workshop Tools, так как мод добавляет элемент Movie через XML.",
        ),
    )


def gen_custom_fonts():
    write_mod(
        "Custom Fonts",
        {
            "manifest.json": j(
                {
                    "category": "fonts",
                    "settings": [
                        {"key": "font_string", "text": "System font name(s)", "default": "Calibri", "type": "inputbox"},
                        {"key": "select_font", "text": "Choose custom font file", "type": "button"},
                    ],
                }
            ),
            "script.py": r'''"""Replace Dota 2's Radiance/Reaver UI fonts with a font of your choice.

The original font files are moved to backup/Custom Fonts so uninstalling the mod
restores them. The chosen font's internal family names are rewritten so Dota's
font lookups keep working.
"""

import hashlib
import os
import struct

from core import base, config, fs, output, steam
from core.utils import find_system_font

REPLACE_MAP = {
    "radiance-black.otf": ("Radiance Black", "Radiance Black", "Radiance-Black"),
    "radiance-blackitalic.otf": ("Radiance Black", "Radiance Black Italic", "Radiance-BlackItalic"),
    "radiance-bold.otf": ("Radiance", "Radiance Bold", "Radiance-Bold"),
    "radiance-bolditalic.otf": ("Radiance", "Radiance Bold Italic", "Radiance-BoldItalic"),
    "radiance-light.otf": ("Radiance", "Radiance Light", "Radiance-Light"),
    "radiance-lightitalic.otf": ("Radiance", "Radiance Light Italic", "Radiance-LightItalic"),
    "radiance-regular.otf": ("Radiance", "Radiance Regular", "Radiance-Regular"),
    "radiance-regularitalic.otf": ("Radiance", "Radiance Regular Italic", "Radiance-RegularItalic"),
    "radiance-semibold.otf": ("Radiance Semibold", "Radiance Semibold", "Radiance-Semibold"),
    "radiance-semibolditalic.otf": ("Radiance Semibold", "Radiance Semibold Italic", "Radiance-SemiboldItalic"),
    "radiance-ultralight.otf": ("Radiance UltraLight", "Radiance UltraLight", "Radiance-UltraLight"),
    "radiance-ultralightitalic.otf": ("Radiance", "Radiance UltraLight Italic", "Radiance-UltraLightItalic"),
    "radiancem-black.otf": ("RadianceM Black", "RadianceM Black", "RadianceM-Black"),
    "radiancem-blackitalic.otf": ("RadianceM Black", "RadianceM Black Italic", "RadianceM-BlackItalic"),
    "radiancem-bold.otf": ("RadianceM", "RadianceM Bold", "RadianceM-Bold"),
    "radiancem-bolditalic.otf": ("RadianceM", "RadianceM Bold Italic", "RadianceM-BoldItalic"),
    "radiancem-italic.otf": ("RadianceM", "RadianceM Italic", "RadianceM-Italic"),
    "radiancem-light.otf": ("RadianceM", "RadianceM Light", "RadianceM-Light"),
    "radiancem-lightitalic.otf": ("RadianceM", "RadianceM Light Italic", "RadianceM-LightItalic"),
    "radiancem-regular.otf": ("RadianceM", "RadianceM Regular", "RadianceM-Regular"),
    "radiancem-regularitalic.otf": ("RadianceM", "RadianceM Regular Italic", "RadianceM-RegularItalic"),
    "radiancem-semibold.otf": ("RadianceM Semibold", "RadianceM Semibold", "RadianceM-Semibold"),
    "radiancem-semibolditalic.otf": ("RadianceM", "RadianceM Semibold Italic", "RadianceM-SemiboldItalic"),
    "radiancem-ultralight.otf": ("RadianceM UltraLight", "RadianceM UltraLight", "RadianceM-UltraLight"),
    "reaver-black.otf": ("Reaver Black", "Reaver Black", "Reaver-Black"),
    "reaver-bold.otf": ("Reaver", "Reaver Bold", "Reaver-Bold"),
    "reaver-light.otf": ("Reaver Light", "Reaver Light", "Reaver-Light"),
    "reaver-regular.otf": ("Reaver", "Reaver Regular", "Reaver-Regular"),
    "reaver-semibold.otf": ("Reaver SemiBold", "Reaver SemiBold", "Reaver-SemiBold"),
}


def _patch_sfnt_names(source: bytes, family: str, fullname: str, postscript: str) -> bytes:
    """Rewrite the sfnt 'name' table entries (platform 3) and clear OS/2 fsType."""
    data = bytearray(source)
    if len(data) < 12:
        return bytes(data)
    num_tables = struct.unpack_from(">H", data, 4)[0]
    table_dir = 12
    name_offset = name_length = os2_offset = None
    for i in range(num_tables):
        entry = table_dir + i * 16
        tag = data[entry : entry + 4]
        if tag == b"name":
            name_offset = struct.unpack_from(">I", data, entry + 8)[0]
            name_length = struct.unpack_from(">I", data, entry + 12)[0]
        elif tag == b"OS/2":
            os2_offset = struct.unpack_from(">I", data, entry + 8)[0]
    if os2_offset is not None and os2_offset + 10 <= len(data):
        struct.pack_into(">H", data, os2_offset + 8, 0)
    if name_offset is None or name_length is None or name_offset + 6 > len(data):
        return bytes(data)

    patches = {1: family, 4: fullname, 6: postscript}
    count = struct.unpack_from(">H", data, name_offset + 2)[0]
    strings_base = name_offset + struct.unpack_from(">H", data, name_offset + 4)[0]
    rec_start = name_offset + 6
    records = []
    for i in range(count):
        rec = rec_start + i * 12
        platform_id, enc_id, lang_id, name_id, length, offset = struct.unpack_from(">6H", data, rec)
        raw = bytes(data[strings_base + offset : strings_base + offset + length])
        if name_id in patches and platform_id == 3:
            raw = patches[name_id].encode("utf-16-be")
        elif name_id in patches and platform_id == 1:
            raw = patches[name_id].encode("mac_roman", errors="replace")
        records.append((platform_id, enc_id, lang_id, name_id, raw))

    str_buf = bytearray()
    rec_buf = bytearray()
    for platform_id, enc_id, lang_id, name_id, raw in records:
        rec_buf.extend(struct.pack(">6H", platform_id, enc_id, lang_id, name_id, len(raw), len(str_buf)))
        str_buf.extend(raw)
    new_table = struct.pack(">HHH", 0, len(records), 6 + len(records) * 12) + rec_buf + str_buf
    new_table += b"\x00" * ((4 - len(new_table) % 4) % 4)

    delta = len(new_table) - name_length
    data[name_offset : name_offset + name_length] = new_table
    for i in range(num_tables):
        entry = table_dir + i * 16
        old_offset = struct.unpack_from(">I", data, entry + 8)[0]
        if old_offset > name_offset:
            struct.pack_into(">I", data, entry + 8, old_offset + delta)
    return bytes(data)


def main():
    mod_dir = os.path.dirname(os.path.abspath(__file__))
    mod_name = os.path.basename(mod_dir)
    fonts_dir = os.path.join(
        steam.LIBRARY, "steamapps", "common", "dota 2 beta", "game", "dota", "panorama", "fonts"
    )
    if not os.path.isdir(fonts_dir):
        output.add_text(f"Fonts folder not found: {fonts_dir}", msg_type="error", indent=True)
        return
    backup_dir = os.path.join(base.base_dir, "backup", mod_name)

    found_font = None
    for ext in (".otf", ".ttf"):
        candidate = os.path.join(base.config_dir, f"font{ext}")
        if os.path.exists(candidate):
            found_font = candidate
    if not found_font:
        font_string = config.get_mod(mod_name).get("font_string", "Calibri")
        for name in str(font_string).split(","):
            name = name.strip().strip("'\"")
            if not name:
                continue
            found_font = find_system_font(name)
            if found_font:
                break
    if not found_font:
        output.add_text(
            "No font configured: type a system font name in settings or pick a .ttf/.otf file (config/font.*).",
            msg_type="error",
            indent=True,
        )
        return

    fs.backup_directory(fonts_dir, backup_dir)
    with open(found_font, "rb") as f:
        source_bytes = f.read()

    for filename, (family, fullname, postscript) in REPLACE_MAP.items():
        dest = os.path.join(fonts_dir, filename)
        patched = _patch_sfnt_names(source_bytes, family, fullname, postscript)
        wanted_hash = hashlib.sha256(patched).hexdigest()
        if os.path.exists(dest):
            with open(dest, "rb") as f:
                if hashlib.sha256(f.read()).hexdigest() == wanted_hash:
                    output.add_text(f"Already patched: {filename}", indent=True)
                    continue
        fs.remove_path(dest)
        with open(dest, "wb") as f:
            f.write(patched)
        output.add_text(f"Installed font: {filename}", indent=True)


if __name__ == "__main__":
    main()
''',
            "script_utility.py": r'''"""Button handler: pick a custom .ttf/.otf font file."""

import os
import shutil

import ui
from core import base, fs, utils


def select_font():
    file_path = ui.pick_file("Choose custom font file", ("Font files (*.ttf;*.otf)", "All files (*.*)"))
    if not file_path:
        return
    ext = os.path.splitext(file_path)[1].lower()
    if ext not in (".ttf", ".otf"):
        ui.alert(
            f"Unsupported format: pick a TrueType or OpenType font (.ttf, .otf). Detected: {ext}",
            msg_type="error",
        )
        return
    fs.create_dirs(base.config_dir)
    for old_ext in (".ttf", ".otf"):
        old = os.path.join(base.config_dir, f"font{old_ext}")
        if os.path.exists(old):
            with utils.try_pass():
                fs.remove_path(old)
    dest = os.path.join(base.config_dir, f"font{ext}")
    shutil.copy2(file_path, dest)
    ui.alert(f"Font copied to {os.path.basename(dest)}. Apply the patch to use it.", msg_type="success")
''',
            "script_uninstall.py": r'''"""Restore the original Dota 2 UI fonts."""

import os

from core import base, fs, steam


def main():
    fonts_dir = os.path.join(
        steam.LIBRARY, "steamapps", "common", "dota 2 beta", "game", "dota", "panorama", "fonts"
    )
    backup_dir = os.path.join(base.base_dir, "backup", "Custom Fonts")
    fs.restore_directory(fonts_dir, backup_dir)


if __name__ == "__main__":
    main()
''',
        },
        notes=notes_md(
            "Swaps Dota 2's UI fonts for a font you like.\n\n"
            "- Type a system font name (for example `Inter`, `JetBrains Mono` or a comma-separated fallback list) in settings, or press **Choose custom font file** to use a `.ttf`/`.otf`.\n"
            "- System font names are resolved with `fc-match`, so install the font first (e.g. `sudo pacman -S ttf-jetbrains-mono`).\n"
            "- The original font files are backed up in `backup/Custom Fonts`; uninstalling the mod restores them.\n"
            "- This mod writes the patched fonts directly into the game folder (no Workshop Tools needed).",
            "Меняет шрифты интерфейса Dota 2 на выбранный вами.\n\n"
            "- Введите название системного шрифта (например `Inter`, `JetBrains Mono` или список через запятую) в настройках или нажмите **Choose custom font file**, чтобы выбрать `.ttf`/`.otf`.\n"
            "- Системные шрифты ищутся через `fc-match`, поэтому сначала установите шрифт (например `sudo pacman -S ttf-jetbrains-mono`).\n"
            "- Оригинальные файлы шрифтов сохраняются в `backup/Custom Fonts`; удаление мода восстанавливает их.\n"
            "- Мод записывает шрифты прямо в папку игры (Workshop Tools не нужны).",
        ),
    )


def gen_custom_cursor():
    write_mod(
        "Custom Cursor",
        {
            "manifest.json": j(
                {
                    "category": "cursors",
                    "settings": [
                        {
                            "key": "cursor_scale",
                            "text": "&setting_cursor_scale",
                            "type": "slider",
                            "default": 1.5,
                            "min": 0.5,
                            "max": 3.0,
                            "step": 0.05,
                            "var_type": "float"
                        },
                        {
                            "key": "auto_cursor_scale",
                            "text": "&setting_cursor_auto_scale",
                            "type": "checkbox",
                            "default": False
                        },
                        {
                            "key": "cursor_theme",
                            "text": "&setting_cursor_theme",
                            "type": "inputbox",
                            "default": ""
                        },
                        {
                            "key": "select_cursor_theme",
                            "text": "&setting_cursor_select_theme",
                            "type": "button"
                        },
                        {
                            "key": "cursor_zoom",
                            "text": "&setting_cursor_zoom",
                            "type": "slider",
                            "default": 1.0,
                            "min": 0.5,
                            "max": 2.0,
                            "step": 0.05,
                            "var_type": "float"
                        }
                    ],
                }
            ),
            "script.py": r'''"""Configure Dota 2 cursor size/auto-scale and generate custom cursor BMPs from an Xcursor theme.

Cursor size is written to ``game/dota/cfg/autoexec.cfg`` as
``cl_auto_cursor_scale`` + ``cl_cursor_scale``. If an Xcursor theme is configured,
its default arrow is converted into the 32 BMP files Dota 2 reads from
``game/dota/resource/cursor`` (original files are backed up for uninstall).
"""

import os
import re
import shutil
import struct
import subprocess
import tempfile

from core import base, config, fs, output, steam

DEFAULT_CURSOR_SCALE = 1.5
DEFAULT_CURSOR_ZOOM = 1.0
CURSOR_MARKER = "// dota2-minify-linux cursor settings"
CONVAR_RE = re.compile(r"^\s*(cl_auto_cursor_scale|cl_cursor_scale)\b", re.IGNORECASE)

# vsz index -> pixel size (Valve ships 32/48/72/96)
SIZES = {0: 32, 1: 48, 2: 72, 3: 96}
DARK = (0x14, 0x14, 0x1A)
TINTS = {
    "plain": ((0xFF, 0xFF, 0xFF), DARK),
    "red": ((0xFF, 0x4D, 0x4D), DARK),
    "green": ((0x7E, 0xE7, 0x87), DARK),
}
# dota file name -> (xcursor state, tint)
MAPPING = {
    "cursor_default": ("default", "plain"),
    "cursor_default_enemy": ("default", "red"),
    "cursor_default_team": ("default", "green"),
    "cursor_attack_default": ("default", "red"),
    "cursor_attack_enemy": ("default", "red"),
    "cursor_attack_team": ("default", "green"),
    "cursor_attack_illegal": ("default", "red"),
    "cursor_move": ("default", "green"),
}


def _dota_dir() -> str:
    library = getattr(steam, "LIBRARY", "") or config.get("steam_library") or os.path.expanduser("~/.local/share/Steam")
    return os.path.join(str(library), "steamapps", "common", "dota 2 beta", "game", "dota")


def _clamp_float(value, default, low, high) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = default
    if number != number or number in (float("inf"), float("-inf")):
        number = default
    return round(max(low, min(high, number)), 2)


def format_number(value) -> str:
    text = f"{float(value):.2f}".rstrip("0").rstrip(".")
    return text or "0"


def update_autoexec(autoexec_path: str, cursor_scale: float, auto_cursor_scale: bool) -> None:
    """Replace cursor convars in autoexec.cfg while keeping every other line intact."""
    lines = []
    if os.path.isfile(autoexec_path):
        with open(autoexec_path, encoding="utf-8", errors="replace") as handle:
            for raw_line in handle.read().splitlines():
                stripped = raw_line.strip()
                if stripped == CURSOR_MARKER or CONVAR_RE.match(stripped):
                    continue
                lines.append(raw_line.rstrip())
    while lines and not lines[-1].strip():
        lines.pop()
    lines.extend(
        [
            CURSOR_MARKER,
            f"cl_auto_cursor_scale {1 if auto_cursor_scale else 0}",
            f"cl_cursor_scale {format_number(cursor_scale)}",
        ]
    )
    fs.create_dirs(os.path.dirname(autoexec_path))
    with open(autoexec_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def resolve_theme_path(value) -> str | None:
    """Resolve an Xcursor theme name, theme root or ``cursors`` folder to its cursors directory."""
    if not value:
        return None
    raw = str(value).strip().strip('"').strip("'")
    if not raw:
        return None
    raw = os.path.expanduser(raw)

    def valid_cursor_dir(path: str) -> bool:
        return os.path.isdir(path) and os.path.isfile(os.path.join(path, "default"))

    if os.path.isdir(raw):
        if valid_cursor_dir(raw):
            return raw
        nested = os.path.join(raw, "cursors")
        if valid_cursor_dir(nested):
            return nested
        return None
    if os.sep in raw or raw.startswith("."):
        return None

    name = raw.strip("/")
    roots = [
        os.path.expanduser("~/.local/share/icons"),
        os.path.expanduser("~/.icons"),
        "/usr/local/share/icons",
        "/usr/share/icons",
    ]
    for root in roots:
        for candidate in (os.path.join(root, name, "cursors"), os.path.join(root, name)):
            if valid_cursor_dir(candidate):
                return candidate
    return None


def _xcursor_pngs(xcursor_path: str, tmpdir: str, xcur2png: str, Image) -> dict:
    conf_path = os.path.join(tmpdir, "out.conf")
    subprocess.run(
        [xcur2png, "-q", "-c", conf_path, "-d", tmpdir, xcursor_path],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    pngs = {}
    for name in os.listdir(tmpdir):
        if not name.endswith(".png"):
            continue
        path = os.path.join(tmpdir, name)
        with Image.open(path) as image:
            pngs[image.size[0]] = path
    return pngs


def _pick_png(pngs: dict, size: int) -> str:
    return pngs[min(pngs, key=lambda current: abs(current - size))]


def _normalize_cursor(image, size: int, zoom: float, Image):
    cursor = image.convert("RGBA")
    if zoom != 1.0:
        cursor = cursor.resize((round(cursor.width * zoom), round(cursor.height * zoom)), Image.LANCZOS)
    bbox = cursor.getchannel("A").getbbox()
    dx, dy = (bbox[0], bbox[1]) if bbox else (0, 0)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(cursor, (-dx, -dy))
    return canvas


def _tint_cursor(image, colors, Image):
    fill, outline = colors
    source = image.load()
    result = Image.new("RGBA", image.size, (0, 0, 0, 0))
    target = result.load()
    width, height = image.size
    for y in range(height):
        for x in range(width):
            red, green, blue, alpha = source[x, y]
            if alpha == 0:
                continue
            lum = (0.299 * red + 0.587 * green + 0.114 * blue) / 255.0
            blend = min(1.0, lum ** 2.2)  # 0 = fill, 1 = outline
            target[x, y] = (
                round(fill[0] * (1 - blend) + outline[0] * blend),
                round(fill[1] * (1 - blend) + outline[1] * blend),
                round(fill[2] * (1 - blend) + outline[2] * blend),
                alpha,
            )
    return result


def _write_bmp(image, path: str) -> None:
    """Write a 32bpp BI_RGB BMP with the same 54-byte header/row layout Valve ships."""
    cursor = image.convert("RGBA")
    width, height = cursor.size
    pixels = cursor.load()
    rows = []
    for y in range(height - 1, -1, -1):
        row = bytearray()
        for x in range(width):
            red, green, blue, alpha = pixels[x, y]
            row += bytes((blue, green, red, alpha))
        rows.append(bytes(row))
    pixel_data = b"".join(rows)
    info = struct.pack("<IiiHHIIiiII", 40, width, height, 1, 32, 0, len(pixel_data), 2835, 2835, 0, 0)
    header = struct.pack("<2sIHHI", b"BM", 14 + len(info) + len(pixel_data), 0, 0, 14 + len(info))
    with open(path, "wb") as handle:
        handle.write(header + info + pixel_data)


def _render_cursor_bmps(theme_dir: str, out_dir: str, zoom: float) -> bool:
    try:
        from PIL import Image
    except ImportError:
        output.add_text(
            "Cursor theme generation skipped: Pillow (python-pillow) is not installed.",
            msg_type="warning",
            indent=True,
        )
        return False

    xcur2png = shutil.which("xcur2png")
    if not xcur2png:
        output.add_text(
            "Cursor theme generation skipped: install xcur2png to convert Xcursor themes.",
            msg_type="warning",
            indent=True,
        )
        return False

    fs.create_dirs(out_dir)
    try:
        with tempfile.TemporaryDirectory() as temp_root:
            cache = {}
            for state in sorted({value[0] for value in MAPPING.values()}):
                state_dir = os.path.join(temp_root, state)
                os.makedirs(state_dir)
                cache[state] = _xcursor_pngs(os.path.join(theme_dir, state), state_dir, xcur2png, Image)
                if not cache[state]:
                    output.add_text(f"Cursor theme state has no images: {state}", msg_type="warning", indent=True)
                    return False

            for name, (state, tint_name) in MAPPING.items():
                for vsz, size in SIZES.items():
                    with Image.open(_pick_png(cache[state], size)) as source_image:
                        art = _normalize_cursor(source_image, size, zoom, Image)
                    colored = _tint_cursor(art, TINTS[tint_name], Image)
                    _write_bmp(colored, os.path.join(out_dir, f"{name}_vsz{vsz}.bmp"))
    except Exception as exc:
        output.add_text(f"Could not generate cursor from theme: {exc}", msg_type="warning", indent=True)
        return False
    return True


def _files_equal(left: str, right: str) -> bool:
    try:
        if os.path.getsize(left) != os.path.getsize(right):
            return False
        with open(left, "rb") as a, open(right, "rb") as b:
            return a.read() == b.read()
    except OSError:
        return False


def main():
    mod_dir = os.path.dirname(os.path.abspath(__file__))
    mod_name = os.path.basename(mod_dir)
    settings = config.get_mod(mod_name, {})
    cursor_scale = _clamp_float(settings.get("cursor_scale", DEFAULT_CURSOR_SCALE), DEFAULT_CURSOR_SCALE, 0.1, 5.0)
    auto_cursor_scale = bool(settings.get("auto_cursor_scale", False))
    cursor_zoom = _clamp_float(settings.get("cursor_zoom", DEFAULT_CURSOR_ZOOM), DEFAULT_CURSOR_ZOOM, 0.25, 4.0)
    theme_value = settings.get("cursor_theme", "")

    dota_dir = _dota_dir()
    if not os.path.isdir(dota_dir):
        output.add_text(f"Dota 2 folder not found: {dota_dir}", msg_type="warning", indent=True)
        return

    update_autoexec(os.path.join(dota_dir, "cfg", "autoexec.cfg"), cursor_scale, auto_cursor_scale)
    output.add_text(
        f"Cursor size set: {format_number(cursor_scale)} (auto-scale: {'on' if auto_cursor_scale else 'off'})",
        indent=True,
    )

    if not str(theme_value or "").strip():
        return

    theme_dir = resolve_theme_path(theme_value)
    if not theme_dir:
        output.add_text(
            f"Cursor theme not found: {theme_value} (kept existing cursor files).",
            msg_type="warning",
            indent=True,
        )
        return

    cursor_dir = os.path.join(dota_dir, "resource", "cursor")
    if not os.path.isdir(cursor_dir):
        output.add_text(f"Cursor folder not found: {cursor_dir}", msg_type="warning", indent=True)
        return

    temp_root = tempfile.mkdtemp(prefix="d2ml-cursor-")
    try:
        build_dir = os.path.join(temp_root, "build")
        if not _render_cursor_bmps(theme_dir, build_dir, cursor_zoom):
            return
        backup_dir = os.path.join(base.base_dir, "backup", mod_name)
        updated = 0
        for filename in sorted(os.listdir(build_dir)):
            source = os.path.join(build_dir, filename)
            if not os.path.isfile(source):
                continue
            destination = os.path.join(cursor_dir, filename)
            backup = os.path.join(backup_dir, filename)
            if os.path.isfile(destination) and not os.path.exists(backup):
                fs.create_dirs(backup_dir)
                shutil.copy2(destination, backup)
            if os.path.isfile(destination) and _files_equal(source, destination):
                continue
            shutil.copy2(source, destination)
            updated += 1
        if updated:
            output.add_text(f"Installed custom cursor from theme ({updated} files updated)", msg_type="success", indent=True)
        else:
            output.add_text("Custom cursor files are already up to date.", indent=True)
    finally:
        fs.remove_path(temp_root)


if __name__ == "__main__":
    main()
''',
            "script_utility.py": r'''"""Button handler: pick a custom Xcursor theme folder for Dota 2."""

import os

import ui
from core import config


def select_cursor_theme():
    folder = ui.pick_folder("Choose Xcursor theme folder")
    if not folder:
        return
    cursor_dir = folder
    if not os.path.isfile(os.path.join(cursor_dir, "default")):
        nested = os.path.join(folder, "cursors")
        if os.path.isfile(os.path.join(nested, "default")):
            cursor_dir = nested
        else:
            ui.alert(
                "This folder does not look like an Xcursor theme: missing the 'default' cursor. "
                "Pick the theme root (for example /usr/share/icons/catppuccin-latte-dark-cursors) "
                "or its cursors folder.",
                msg_type="error",
            )
            return

    mod_name = os.path.basename(os.path.dirname(os.path.abspath(__file__)))
    settings = config.get_mod(mod_name, {})
    settings["cursor_theme"] = folder
    config.set_mod(mod_name, settings)
    ui.alert(f"Cursor theme saved: {cursor_dir}. Apply the patch to update cursor files.", msg_type="success")
''',
            "script_uninstall.py": r'''"""Restore the original Dota 2 cursor files that Custom Cursor backed up."""

import os
import shutil

from core import base, config, fs, steam


def main():
    mod_dir = os.path.dirname(os.path.abspath(__file__))
    mod_name = os.path.basename(mod_dir)
    backup_dir = os.path.join(base.base_dir, "backup", mod_name)
    if not os.path.isdir(backup_dir):
        return
    library = getattr(steam, "LIBRARY", "") or config.get("steam_library") or os.path.expanduser("~/.local/share/Steam")
    cursor_dir = os.path.join(str(library), "steamapps", "common", "dota 2 beta", "game", "dota", "resource", "cursor")
    fs.create_dirs(cursor_dir)
    restored = 0
    for name in os.listdir(backup_dir):
        source = os.path.join(backup_dir, name)
        if not os.path.isfile(source):
            continue
        shutil.copy2(source, os.path.join(cursor_dir, name))
        restored += 1
    fs.remove_path(backup_dir)
    if restored:
        print(f"Restored {restored} original cursor files.")


if __name__ == "__main__":
    main()
''',
        },
        notes=notes_md(
            "Changes the Dota 2 cursor size and optionally converts an Xcursor theme into Dota's cursor files.\n\n- **Cursor size** sets `cl_cursor_scale` and **Auto-scale cursor with resolution** controls `cl_auto_cursor_scale` in `game/dota/cfg/autoexec.cfg`; press **Apply patch** to update them.\n- **Xcursor theme name or folder** can be a theme name (for example `catppuccin-latte-dark-cursors`), a theme root or its `cursors` folder; press **Choose Xcursor theme folder** to pick one.\n- **Cursor art zoom** changes the internal size of the converted arrow for every cursor size.\n- Theme conversion needs `python-pillow` and `xcur2png`; original cursor files are backed up in `backup/Custom Cursor` and restored on uninstall.\n- Dota 2 must be restarted after patching for cursor size or theme changes to take effect.",
            'Меняет размер курсора Dota 2 и при желании конвертирует тему Xcursor в файлы курсоров Dota.\n\n- **Размер курсора** задаёт `cl_cursor_scale`, а **Автомасштаб курсора под разрешение** управляет `cl_auto_cursor_scale` в `game/dota/cfg/autoexec.cfg`; нажмите **Применить патч**, чтобы обновить их.\n- **Название или папка темы Xcursor** может быть названием темы (например `catppuccin-latte-dark-cursors`), корнем темы или папкой `cursors`; нажмите **Выбрать папку темы Xcursor**, чтобы указать её.\n- **Масштаб изображения курсора** меняет внутренний размер конвертируемой стрелки для всех размеров курсора.\n- Для конвертации темы нужны `python-pillow` и `xcur2png`; оригинальные файлы курсоров сохраняются в `backup/Custom Cursor` и восстанавливаются при удалении.\n- После патча Dota 2 нужно полностью перезапустить, чтобы изменились размер курсора или тема.',
        ),
    )


def gen_custom_hero_grids():
    write_mod(
        "Custom Hero Grids",
        {
            "manifest.json": j(
                {
                    "settings": [
                        {"key": "fetch_grids", "text": "Fetch latest remote grids", "type": "button"},
                    ]
                }
            ),
            "script.py": r'''"""Import precompiled hero grids into the active Steam account."""

import os
from urllib.parse import quote

import requests
from core import base, config, log, output, steam

SUFFIX = " #dota2-minify-linux"
REMOTE_LATEST = "https://github.com/Egezenn/dota2-precompiled-grids/releases/latest/download/hero_grid_config.json"


def _cfg_dir():
    steam_id = config.get("steam_id", "")
    if not steam_id:
        return None
    dest = os.path.join(steam.ROOT, "userdata", str(steam_id), base.STEAM_DOTA_ID, "remote", "cfg")
    return dest if os.path.isdir(dest) else None


def main(release_tag=None):
    mod_dir = os.path.dirname(os.path.abspath(__file__))
    dest_dir = _cfg_dir()
    if not dest_dir:
        log.write_warning(
            f"Custom Hero Grids: no valid Steam user found. Set 'steam_id' in the config or via Settings."
        )
        return False

    local_path = os.path.join(mod_dir, "config", "hero_grid_config.json")
    grid_data = None
    if os.path.isfile(local_path):
        grid_data = config.read_json_file(local_path)
    else:
        url = (
            f"https://github.com/Egezenn/dota2-precompiled-grids/releases/download/{quote(release_tag, safe='')}/hero_grid_config.json"
            if release_tag
            else REMOTE_LATEST
        )
        try:
            response = requests.get(url, timeout=15)
            if response.status_code == 200:
                grid_data = response.json()
            else:
                log.write_warning(f"Could not fetch grids from {url} (HTTP {response.status_code})")
                output.add_text("&connection_error", msg_type="error", indent=True)
        except Exception as exc:
            log.write_warning(f"Failed to fetch remote grids: {exc}")
            output.add_text("&connection_error", msg_type="error", indent=True)

    if not grid_data or "configs" not in grid_data:
        log.write_warning("No hero grid data found to import.")
        return False

    target_path = os.path.join(dest_dir, "hero_grid_config.json")
    current = config.read_json_file(target_path)
    if not isinstance(current.get("configs"), list):
        current["configs"] = []
    current.setdefault("version", 3)
    current["configs"] = [
        cfg for cfg in current["configs"] if not str(cfg.get("config_name", "")).endswith(SUFFIX)
    ]
    for cfg in grid_data["configs"]:
        if not str(cfg.get("config_name", "")).endswith(SUFFIX):
            cfg["config_name"] = str(cfg.get("config_name", "Grid")) + SUFFIX
        current["configs"].append(cfg)
    config.write_json_file(target_path, current)
    return True


if __name__ == "__main__":
    main()
''',
            "script_utility.py": "from script import main as _fetch\n\n\ndef fetch_grids():\n    return _fetch()\n",
            "script_prelaunch.py": r'''"""Keep imported hero grids up to date when Dota 2 launches."""

import os
from urllib.parse import quote

import requests
from core import utils

RELEASE_API_URL = "https://api.github.com/repos/Egezenn/dota2-precompiled-grids/releases/latest"


def main():
    mod_dir = os.path.dirname(os.path.abspath(__file__))
    mod_name = os.path.basename(mod_dir)
    from script import main as fetch_grids

    if os.path.exists(os.path.join(mod_dir, "config", "hero_grid_config.json")):
        fetch_grids()
        return True
    try:
        response = requests.get(RELEASE_API_URL, timeout=15)
        if response.status_code != 200:
            raise ValueError(f"HTTP {response.status_code}")
        tag = response.json().get("tag_name")
        if not isinstance(tag, str) or not tag:
            raise ValueError("missing tag_name")
    except Exception as exc:
        from core import log, output

        log.write_warning(f"Failed to check hero grid release: {exc}")
        output.add_text("&connection_error", msg_type="error", indent=True)
        return False
    if tag != utils.get_state(mod_name, "last_tag"):
        if fetch_grids(tag):
            utils.set_state(mod_name, "last_tag", tag)
        return True
    return False


if __name__ == "__main__":
    main()
''',
            "script_uninstall.py": r'''"""Remove imported hero grid entries from the active Steam account."""

import os

from core import base, config, log, output, steam

SUFFIX = " #dota2-minify-linux"


def main():
    mod_name = os.path.basename(os.path.dirname(os.path.abspath(__file__)))
    steam_id = config.get("steam_id", "")
    if not steam_id:
        log.write_warning(f"Custom Hero Grids: no valid Steam user configured for {mod_name}")
        return
    dest_dir = os.path.join(steam.ROOT, "userdata", str(steam_id), base.STEAM_DOTA_ID, "remote", "cfg")
    if not os.path.isdir(dest_dir):
        log.write_warning(f"Custom Hero Grids: hero grid folder not found for {mod_name}")
        return
    target_path = os.path.join(dest_dir, "hero_grid_config.json")
    current = config.read_json_file(target_path)
    if not isinstance(current.get("configs"), list):
        return
    before = len(current["configs"])
    current["configs"] = [c for c in current["configs"] if not str(c.get("config_name", "")).endswith(SUFFIX)]
    removed = before - len(current["configs"])
    if removed:
        config.write_json_file(target_path, current)
        output.add_text(f"Removed {removed} imported hero grid(s).", indent=True)
    else:
        output.add_text("No imported hero grids were found.", indent=True)


if __name__ == "__main__":
    main()
''',
        },
        notes=notes_md(
            "Adds ready-made hero grid layouts from the public Egezenn/dota2-precompiled-grids project to your Dota 2 account.\n\n"
            "- Press **Fetch latest remote grids** in settings to import them immediately.\n"
            "- Imported grids get the suffix ` #dota2-minify-linux` so they can be removed cleanly.\n"
            "- Requires a Steam account with Dota 2 data; the active account is chosen in the application settings.\n"
            "- When the mod is active, `prelaunch` checks for a newer grid release and updates your grids automatically.",
            "Добавляет готовые раскладки героев из публичного проекта Egezenn/dota2-precompiled-grids в ваш аккаунт Dota 2.\n\n"
            "- Нажмите **Fetch latest remote grids** в настройках, чтобы импортировать их сразу.\n"
            "- Импортированные раскладки получают суффикс ` #dota2-minify-linux`, чтобы их можно было аккуратно удалить.\n"
            "- Нужен Steam-аккаунт с данными Dota 2; активный аккаунт выбирается в настройках приложения.\n"
            "- Пока мод включён, `prelaunch` проверяет новый релиз раскладок и обновляет их автоматически.",
        ),
    )


def gen_opendota_guides():
    write_mod(
        "OpenDotaGuides Guides",
        {
            "manifest.json": j(
                {
                    "settings": [
                        {"key": "fetch_guides", "text": "Fetch latest guides", "type": "button"},
                    ],
                    "skip_workshop_check": True,
                }
            ),
            "styling.css": """/* g:panorama/styles/hud/dota_hud_item_build */
.PlusAssistantViolator {
  visibility: collapse;
}
""",
            "script.py": r'''"""Install the latest OpenDotaGuides item builds into Dota 2's itembuilds folder."""

import os
import shutil
from urllib.parse import quote

import requests
from core import base, fs, log, output, steam

LATEST_URL = "https://github.com/Egezenn/OpenDotaGuides/releases/latest/download/itembuilds.zip"


def main(release_tag=None):
    mod_dir = os.path.dirname(os.path.abspath(__file__))
    mod_name = os.path.basename(mod_dir)
    itembuilds_dir = os.path.join(steam.LIBRARY, "steamapps", "common", "dota 2 beta", "game", "dota", "itembuilds")
    if not os.path.isdir(itembuilds_dir):
        output.add_text(f"itembuilds folder not found: {itembuilds_dir}", msg_type="error", indent=True)
        return False
    zip_path = os.path.join(mod_dir, "OpenDotaGuides.zip")
    temp_dir = os.path.join(mod_dir, "_temp_extract")
    fs.remove_path(zip_path, temp_dir)
    url = (
        f"https://github.com/Egezenn/OpenDotaGuides/releases/download/{quote(release_tag, safe='')}/itembuilds.zip"
        if release_tag
        else LATEST_URL
    )
    try:
        response = requests.get(url, timeout=30)
    except Exception as exc:
        log.write_warning(f"Connection error while fetching guides: {exc}")
        output.add_text("&connection_error", msg_type="error", indent=True)
        return False
    if response.status_code != 200:
        log.write_warning(f"Failed to fetch guides (HTTP {response.status_code})")
        output.add_text("&connection_error", msg_type="error", indent=True)
        return False
    with open(zip_path, "wb") as handle:
        handle.write(response.content)
    fs.backup_directory(itembuilds_dir, os.path.join(base.base_dir, "backup", mod_name))
    try:
        shutil.unpack_archive(zip_path, temp_dir, format="zip")
    except Exception as exc:
        log.write_warning(f"Could not extract guides archive: {exc}")
        fs.remove_path(zip_path, temp_dir)
        return False
    for root, _, files in os.walk(temp_dir):
        for fname in files:
            src = os.path.join(root, fname)
            rel = os.path.relpath(src, temp_dir)
            dest = os.path.join(itembuilds_dir, rel)
            fs.create_dirs(os.path.dirname(dest))
            shutil.copy2(src, dest)
    fs.remove_path(temp_dir, zip_path)
    return True


if __name__ == "__main__":
    main()
''',
            "script_utility.py": "from script import main as _fetch\n\n\ndef fetch_guides():\n    return _fetch()\n",
            "script_prelaunch.py": r'''"""Update OpenDotaGuides builds on launch when a newer release exists."""

import os

import requests
from core import utils

RELEASE_API_URL = "https://api.github.com/repos/Egezenn/OpenDotaGuides/releases/latest"


def main():
    mod_dir = os.path.dirname(os.path.abspath(__file__))
    mod_name = os.path.basename(mod_dir)
    from script import main as fetch_guides

    try:
        response = requests.get(RELEASE_API_URL, timeout=15)
        if response.status_code != 200:
            raise ValueError(f"HTTP {response.status_code}")
        tag = response.json().get("tag_name")
        if not isinstance(tag, str) or not tag:
            raise ValueError("missing tag_name")
    except Exception as exc:
        from core import log, output

        log.write_warning(f"Failed to check OpenDotaGuides release: {exc}")
        output.add_text("&connection_error", msg_type="error", indent=True)
        return False
    if tag != utils.get_state(mod_name, "last_tag"):
        if fetch_guides(tag):
            utils.set_state(mod_name, "last_tag", tag)
        return True
    return False


if __name__ == "__main__":
    main()
''',
            "script_uninstall.py": r'''"""Restore the original Dota 2 item builds if OpenDotaGuides replaced them."""

import os

from core import base, fs, log, output, steam


def main():
    itembuilds_dir = os.path.join(steam.LIBRARY, "steamapps", "common", "dota 2 beta", "game", "dota", "itembuilds")
    backup_dir = os.path.join(base.base_dir, "backup", "OpenDotaGuides Guides")
    if not os.path.exists(backup_dir):
        return
    sample = os.path.join(itembuilds_dir, "default_antimage.txt")
    try:
        with open(sample, encoding="utf-8", errors="replace") as handle:
            lines = handle.readlines()
        if len(lines) >= 3 and "OpenDotaGuides" in lines[2]:
            fs.restore_directory(itembuilds_dir, backup_dir)
    except FileNotFoundError:
        log.write_warning("Could not restore default guides: itembuilds folder is empty. Verify game files in Steam.")


if __name__ == "__main__":
    main()
''',
        },
        notes=notes_md(
            "Installs community item builds from the public OpenDotaGuides project into Dota 2's itembuilds folder.\n\n"
            "- Press **Fetch latest guides** in settings to download them immediately.\n"
            "- Your original builds are backed up in `backup/OpenDotaGuides Guides` and restored on uninstall.\n"
            "- While active, `prelaunch` checks for a newer OpenDotaGuides release and updates the builds.\n"
            "- Internet access is required the first time; a failed download leaves your builds untouched.",
            "Устанавливает сборки предметов из публичного проекта OpenDotaGuides в папку itembuilds Dota 2.\n\n"
            "- Нажмите **Fetch latest guides** в настройках, чтобы скачать их сразу.\n"
            "- Оригинальные сборки сохраняются в `backup/OpenDotaGuides Guides` и восстанавливаются при удалении мода.\n"
            "- Пока мод включён, `prelaunch` проверяет новый релиз OpenDotaGuides и обновляет сборки.\n"
            "- В первый раз нужен интернет; при ошибке скачивания ваши сборки не меняются.",
        ),
    )


# --------------------------------------------------------------------------- #
# 3. built-in configuration mods (no compiled files)
# --------------------------------------------------------------------------- #
def gen_perf_and_sound_mods():
    write_mod(
        "Minify Base Attacks",
        {
            "manifest.json": j(
                {
                    "settings": [
                        {
                            "key": "hide_attack_projectiles",
                            "text": "Hide base attack projectiles (can make ranged attacks invisible)",
                            "type": "checkbox",
                            "default": False,
                        }
                    ]
                }
            ),
            "blacklist.txt": "\n".join(
                [
                    "#if:hide_attack_projectiles",
                    ">>particles/base_attacks",
                    "**particles/units/heroes/hero_[^/]+/.*_base_attack.*\\.vpcf_c",
                    "#endif",
                    "",
                ]
            ),
        },
        notes=notes_md(
            "Trims base attack effects while keeping projectiles visible by default.\n\n"
            "- **Hide base attack projectiles** is off by default so ranged hero attacks stay readable; turn it on only if you want them hidden.\n"
            "- When enabled, removes the `particles/base_attacks` folder and hero `*_base_attack*` particle files.\n"
            "- Works everywhere: no Workshop Tools needed.",
            "Уменьшает эффекты обычных атак, оставляя снаряды видимыми по умолчанию.\n\n"
            "- **Скрывать снаряды обычных атак** по умолчанию выключено, чтобы дальние атаки героев оставались видимыми; включайте, только если хотите их скрыть.\n"
            "- При включении убирает папку `particles/base_attacks` и файлы частиц героев `*_base_attack*`.\n"
            "- Работает везде: Workshop Tools не нужны.",
        ),
    )

    write_mod(
        "Minify Spells & Items",
        {
            "manifest.json": j(
                {
                    "settings": [
                        {
                            "key": "keep_teleport_effects",
                            "text": "Keep TP scroll / teleport effects visible",
                            "type": "checkbox",
                            "default": True,
                        }
                    ]
                }
            ),
            "blacklist.txt": "\n".join(
                [
                    ">>particles/items_fx",
                    ">>particles/items2_fx",
                    ">>particles/items3_fx",
                    ">>particles/items4_fx",
                    ">>particles/items5_fx",
                    "**particles/units/heroes/hero_[^/]+/.*_(ability|spell|cast|projectile|impact|explosion|trail|debuff|buff|aura|ambient|attack|item).*\\.vpcf_c",
                    "**particles/econ/items/.*\\.vpcf_c",
                    "#if:keep_teleport_effects",
                    "*-^particles/items2_fx/(neutralitem_)?teleport.*\\.vpcf_c$",
                    "#endif",
                    "",
                ]
            ),
        },
        notes=notes_md(
            "Trims ability and item particle effects for a cleaner, faster team fight.\n\n"
            "- Blanks item effect particle folders (`particles/items*_fx`) and hero ability/effect particles, while keeping TP scroll / teleport effects visible.\n"
            "- **Keep TP scroll / teleport effects visible** is on by default so you can always read teleports.\n"
            "- Econ item particles are hidden as well.\n"
            "- Works without Workshop Tools.",
            "Убирает частицы способностей и предметов для более чистых и быстрых драк.\n\n"
            "- Очищает папки частиц предметов (`particles/items*_fx`) и частицы способностей героев, но оставляет эффекты TP-свитков / телепортации видимыми.\n"
            "- **Оставлять эффекты TP / телепортации видимыми** включено по умолчанию, чтобы телепорты всегда читались.\n"
            "- Частицы предметов из экономики тоже скрываются.\n"
            "- Работает без Workshop Tools.",
        ),
    )

    write_mod(
        "Misc Optimization",
        {
            "manifest.json": j(
                {
                    "settings": [
                        {"key": "disable_courier_particles", "text": "Disable courier particles", "type": "checkbox", "default": True},
                        {"key": "disable_event_particles", "text": "Disable event particles", "type": "checkbox", "default": False},
                    ]
                }
            ),
            "blacklist.txt": "\n".join(
                [
                    "#if:disable_courier_particles",
                    ">>particles/econ/courier",
                    "#endif",
                    ">>particles/econ/items/effigies/status_fx_effigies",
                    ">>particles/world_environmental_fx",
                    ">>particles/world_outpost",
                    ">>particles/world_fountain_of_life",
                    ">>particles/radiant_fx",
                    ">>particles/dire_fx",
                    ">>particles/neutral_fx",
                    ">>particles/world_creature_fx",
                    ">>particles/base_static",
                    "#if:disable_event_particles",
                    ">>particles/events",
                    ">>particles/prime",
                    "#endif",
                    "",
                ]
            ),
        },
        notes=notes_md(
            "Disables ambient world particles that add little to gameplay.\n\n"
            "- **Disable courier particles** hides courier effects (on by default).\n"
            "- **Disable event particles** hides event and prime cosmetic effects (off by default).\n"
            "- Fountain, outpost, creature and base ambient particles are always trimmed.\n"
            "- Works without Workshop Tools.",
            "Отключает фоновые частицы мира, которые мало влияют на геймплей.\n\n"
            "- **Disable courier particles** скрывает эффекты курьеров (включено по умолчанию).\n"
            "- **Disable event particles** скрывает ивентовые и косметические эффекты (выключено по умолчанию).\n"
            "- Частицы фонтана, аутпостов, существ и базы убираются всегда.\n"
            "- Работает без Workshop Tools.",
        ),
    )

    write_mod(
        "Mute Ambient Sounds",
        {
            "blacklist.txt": "\n".join(
                [
                    "sounds/ambient/soundscapes/bats01.vsnd_c",
                    "sounds/ambient/soundscapes/bats02.vsnd_c",
                    "sounds/ambient/soundscapes/bats03.vsnd_c",
                    "sounds/ambient/soundscapes/bats04.vsnd_c",
                    "sounds/ambient/soundscapes/birds01.vsnd_c",
                    "sounds/ambient/soundscapes/birds02.vsnd_c",
                    "sounds/ambient/soundscapes/birds03.vsnd_c",
                    "sounds/ambient/soundscapes/default_day_lp.vsnd_c",
                    "sounds/ambient/soundscapes/default_night_lp.vsnd_c",
                    "sounds/ambient/soundscapes/dire_ancient_lp_01.vsnd_c",
                    "sounds/ambient/soundscapes/dire_pit_loop_01_l.vsnd_c",
                    "sounds/ambient/soundscapes/dire_spawn_loop_01.vsnd_c",
                    "sounds/ambient/soundscapes/radiant_ancient_lp_01.vsnd_c",
                    "sounds/ambient/soundscapes/radiant_spawn_loop_02.vsnd_c",
                    "sounds/ambient/soundscapes/river_light_lp_03.vsnd_c",
                    "sounds/ambient/soundscapes/river_med_lp_01.vsnd_c",
                    "sounds/ambient/soundscapes/waterfall_loop_01.vsnd_c",
                    "sounds/ambient/special/brood_web_loop.vsnd_c",
                    "",
                ]
            )
        },
        notes=notes_md(
            "Mutes looping ambient soundscapes (birds, bats, water, spawn loops).\n\n"
            "- Keeps game sounds and voice lines untouched; only ambience is silenced.\n"
            "- Helps hear footsteps and spell cues.",
            "Отключает зацикленные звуки окружения (птицы, мыши, вода, спавн-лупы).\n\n"
            "- Игровые звуки и озвучка не трогаются; отключается только эмбиент.\n"
            "- Помогает слышать шаги и звуки способностей.",
        ),
    )

    write_mod(
        "Mute Default Announcer",
        {"blacklist.txt": ">>sounds/vo/announcer\n"},
        manifest={"category": "announcers"},
        notes=notes_md(
            "Silences the default Dota 2 announcer.\n\n"
            "- Only mutes the `sounds/vo/announcer` folder, so custom announcer packs still work.\n"
            "- Conflicts with other mods in the announcers category.",
            "Отключает стандартного аннонсера Dota 2.\n\n"
            "- Отключает только папку `sounds/vo/announcer`, поэтому пользовательские паки аннонсеров работают.\n"
            "- Конфликтует с другими модами категории announcers.",
        ),
    )

    write_mod(
        "Mute Default Kill Spree Sounds",
        {"blacklist.txt": ">>sounds/vo/announcer_killing_spree\n"},
        manifest={"category": "mega-kill"},
        notes=notes_md(
            "Removes default kill streak announcer lines.\n\n"
            "- Only the `sounds/vo/announcer_killing_spree` folder is blanked.\n"
            "- Useful if you keep the default announcer but dislike kill streak hype.",
            "Убирает стандартные реплики аннонсера при сериях убийств.\n\n"
            "- Очищается только папка `sounds/vo/announcer_killing_spree`.\n"
            "- Полезно, если стандартный аннонсер оставлен, но крики на сериях мешают.",
        ),
    )

    write_mod(
        "Mute Taunt Sounds",
        {"blacklist.txt": "**taunt.*\\.vsnd_c\n"},
        notes=notes_md(
            "Silences taunt sounds.\n\n"
            "- Pattern rule: every `*.vsnd_c` with `taunt` in the name.\n"
            "- Great for a quieter lane.",
            "Отключает звуки насмешек (taunt).\n\n"
            "- Правило-шаблон: все `*.vsnd_c` с `taunt` в имени.\n"
            "- Помогает сделать линию тише.",
        ),
    )

    hero_dirs = []
    if HERO_DIRS_FILE.is_file():
        hero_dirs = [
            line.strip() if line.strip().startswith(">>") else ">>" + line.strip()
            for line in HERO_DIRS_FILE.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    voice_lines = [
        "# Non-gameplay voice chatter: laughs, taunts, kill/win/lose/rival lines, chat wheel sounds",
        "**sounds/misc/soundboard.*\\.vsnd_c",
        "**sounds/teamfancontent.*\\.vsnd_c",
        "**sounds/talentcontent.*\\.vsnd_c",
        "**sounds/vo/vengefulspirit/imperia_crownfall_boss.*\\.vsnd_c",
        "**sounds/vo/.*/.*(laugh|killspecial|_kill_|_kill[0-9]|_rival_|_win_|_lose_|thanks|_yes_|_no_|_deny_|_level_|_respawn_|failure|goodgame|nice_|sorry|mybad|_gg_|chatter|voiceline|chatwheel|taunt|revenge|_angry_|_happy_|battlebegins|_spawn_|_begin_|_gameplay_).*\\.vsnd_c",
        "sounds/misc/crowd_lv_01.vsnd_c",
        "sounds/misc/crowd_lv_02.vsnd_c",
        "#if:disable_all_hero_lines",
        *hero_dirs,
        "#endif",
        "#if:mute_midway_of_madness_bosses",
        "**sounds/vo/event_midway_of_madness_announcer_cogliacci/",
        "**sounds/vo/event_midway_of_madness_boss_aghanim/",
        "**sounds/vo/event_midway_of_madness_boss_cogliacci/",
        "#endif",
        "",
    ]
    write_mod(
        "Mute Voice Line Sounds",
        {
            "manifest.json": j(
                {
                    "settings": [
                        {"key": "disable_all_hero_lines", "text": "Disable all hero voice lines", "type": "checkbox", "default": False},
                        {"key": "mute_midway_of_madness_bosses", "text": "Mute Midway of Madness bosses", "type": "checkbox", "default": False},
                    ]
                }
            ),
            "blacklist.txt": "\n".join(voice_lines),
        },
        notes=notes_md(
            "Mutes hero chatter (laughs, taunts, kill/win/rival lines, chat wheel sounds) while keeping ability and combat callouts.\n\n"
            "- **Disable all hero lines** mutes every hero voice folder under `sounds/vo/`.\n"
            "- **Mute Midway of Madness bosses** silences that event's boss and announcer voice lines.\n"
            "- Uses compact regex rules, so new heroes are covered without updates.",
            "Отключает болтовню героев (смех, насмешки, реплики на убийство/победу/соперника, звуки колеса чата), оставляя звуки способностей и боя.\n\n"
            "- **Disable all hero lines** отключает все папки голосов героев в `sounds/vo/`.\n"
            "- **Mute Midway of Madness bosses** отключает голоса боссов и аннонсера этого ивента.\n"
            "- Используются компактные regex-правила, поэтому новые герои покрываются без обновлений.",
        ),
    )

    write_mod(
        "Remove Pings",
        {
            "manifest.json": j(
                {
                    "category": "pings",
                    "conflicts": ["Revert Ping Sounds"],
                    "settings": [
                        {"key": "disable_ping_particles", "text": "Disable ping particles", "type": "checkbox", "default": True}
                    ],
                }
            ),
            "blacklist.txt": "\n".join(
                [
                    "#if:disable_ping_particles",
                    "**particles/ui_mouseactions/.*ping.*\\.vpcf_c",
                    "#endif",
                    "**sounds/ui/.*ping.*\\.vsnd_c",
                    "",
                ]
            ),
        },
        notes=notes_md(
            "Removes ping particles and ping sounds so pings do not distract you.\n\n"
            "- **Disable ping particles** hides the ping effect on the map and world (on by default).\n"
            "- Ping sounds are always muted.\n"
            "- Conflicts with **Revert Ping Sounds**.",
            "Убирает частицы и звуки пингов, чтобы они не отвлекали.\n\n"
            "- **Disable ping particles** скрывает эффект пинга на карте и в мире (включено по умолчанию).\n"
            "- Звуки пингов отключаются всегда.\n"
            "- Конфликтует с **Revert Ping Sounds**.",
        ),
    )

    write_mod(
        "Remove Sprays",
        {"blacklist.txt": ">>particles/sprays\nsounds/misc/spraypaint.vsnd_c\n"},
        notes=notes_md(
            "Hides sprays and their sound.\n\n"
            "- Blanks the `particles/sprays` folder and `sounds/misc/spraypaint.vsnd_c`.",
            "Скрывает спреи и звук их использования.\n\n"
            "- Очищает папку `particles/sprays` и `sounds/misc/spraypaint.vsnd_c`.",
        ),
    )

    write_mod(
        "Remove Weather Effects",
        {
            "blacklist.txt": "\n".join(
                [
                    ">>particles/rain_fx",
                    "sounds/ambient/soundscapes/rain_thunder01.vsnd_c",
                    "sounds/ambient/soundscapes/rain_thunder02.vsnd_c",
                    "sounds/ambient/soundscapes/rain_thunder03.vsnd_c",
                    "sounds/ambient/soundscapes/rain_thunder04.vsnd_c",
                    "sounds/ambient/soundscapes/rain_thunder05.vsnd_c",
                    "",
                ]
            )
        },
        notes=notes_md(
            "Disables rain particles and rain thunder ambience.\n\n"
            "- Blanks `particles/rain_fx` and the five rain_thunder soundscapes.",
            "Отключает частицы дождя и гром в звуках окружения.\n\n"
            "- Очищает `particles/rain_fx` и пять звуков rain_thunder.",
        ),
    )


# --------------------------------------------------------------------------- #
# 4. visual / UI mods
# --------------------------------------------------------------------------- #
def gen_visual_mods():
    write_mod(
        "Remove Hero Renders",
        {
            "styling.css": """/* g:panorama/styles/dashboard_page_collection */
DOTACollectionPage,
DOTACollectionPageHeroes,
DOTACollectionPageGlobal,
DOTACollectionPageGlobalWorldItems,
DOTACollectionPageGlobalInterfaceItems,
DOTACollectionPageTreasury,
DOTACollectionPageShards,
DOTACollectionPageBrowse,
DOTACollectionPageBundles,
DOTACollectionPageFeatured {
  background-image: none;
}

/* g:panorama/styles/hero_loadout_background_images */
#HeroLoadoutBackgroundImageContainer {
  visibility: collapse;
}

/* g:panorama/styles/hero_slot_item_picker_loadout */
.IsFullSetPicker #FullSetSlotThumbnail {
  visibility: collapse;
}

DOTAHeroSlotItemPickerLoadout.IsActive {
  width: 100%;
}

/* g:panorama/styles/hud/dota_hud_pregame */
.SelectedHeroFacets .Shadow {
  visibility: collapse;
}

/* g:panorama/styles/ui_econ_set_preview */
DOTAUIEconSetPreview.Use3DPreview #Preview3DItems {
  visibility: collapse;
}
"""
        },
        notes=notes_md(
            "Hides heavy 3D hero and cosmetic renders in the menu and loadout screens.\n\n"
            "- Collapses collection backgrounds, loadout 3D previews and full-set thumbnails.\n"
            "- Reduces menu GPU load and stutter on older hardware.\n"
            "- Requires Workshop Tools (CSS injection).",
            "Скрывает тяжёлые 3D-рендеры героев и косметики в меню и экране экипировки.\n\n"
            "- Убирает фоны коллекций, 3D-превью экипировки и миниатюры полных наборов.\n"
            "- Снижает нагрузку на GPU и фризы в меню на старом железе.\n"
            "- Требует Workshop Tools (внедрение CSS).",
        ),
    )

    write_mod(
        "Remove Main Menu Background",
        {
            "styling.css": """/* g:panorama/styles/dashboard_background_manager */
DOTADashboardBackgroundManager:not(.Hidden) {
  visibility: collapse;
}
"""
        },
        manifest={"category": "backgrounds"},
        notes=notes_md(
            "Hides the main menu background scene (useful for performance or a clean dark menu).\n\n"
            "- Collapses `DOTADashboardBackgroundManager` when it is not intentionally hidden.\n"
            "- Conflicts with other background mods.\n"
            "- Requires Workshop Tools.",
            "Скрывает фон главного меню (полезно для производительности или чистого тёмного меню).\n\n"
            "- Сворачивает `DOTADashboardBackgroundManager`, когда он не скрыт намеренно.\n"
            "- Конфликтует с другими модами фона.\n"
            "- Требует Workshop Tools.",
        ),
    )

    write_mod(
        "Remove Showcases",
        {
            "manifest.json": j(
                {
                    "settings": [
                        {"key": "remove_player_detail_transition", "text": "Remove player detail transition", "type": "checkbox", "default": True},
                        {"key": "remove_player_mini_showcase", "text": "Remove player mini showcase", "type": "checkbox", "default": True},
                        {"key": "remove_player_showcase", "text": "Remove player showcase", "type": "checkbox", "default": True},
                    ]
                }
            ),
            "styling.css": """/* if:remove_player_detail_transition */
/* g:panorama/styles/context_menus/context_menu_player */
#MenuOptionsPanel {
  transition-duration: 0s;
}
/* endif */

/* if:remove_player_mini_showcase */
/* g:panorama/styles/friend_menu */
#EditShowcaseButton {
  visibility: collapse;
}

/* g:panorama/styles/showcase/mini_showcase */
.ShowcaseData {
  visibility: collapse;
}
/* endif */

/* if:remove_player_showcase */
/* g:panorama/styles/showcase/showcase_contents */
#ShowcaseBackground,
#ShowcaseForeground {
  visibility: collapse;
}
/* endif */
""",
        },
        notes=notes_md(
            "Removes profile showcases and related animations.\n\n"
            "- Toggles for the player detail transition, mini showcase and full showcase.\n"
            "- Requires Workshop Tools.",
            "Убирает витрины профиля и связанные анимации.\n\n"
            "- Отдельные переключатели для перехода деталей игрока, мини-витрины и полной витрины.\n"
            "- Требует Workshop Tools.",
        ),
    )

    write_mod(
        "Reposition & Rescale HUD",
        {
            "manifest.json": j(
                {
                    "settings": [
                        {"key": "top_bar_scale", "text": "Top bar scale", "default": "75%", "type": "inputbox"},
                        {"key": "time_of_day_scale", "text": "Time of day scale", "default": "125%", "type": "inputbox"},
                        {"key": "time_of_day_bg_scale", "text": "Time of day background scale", "default": "125%", "type": "inputbox"},
                        {"key": "lower_hud_minimap_scale", "text": "Lower HUD and minimap scale", "default": "90%", "type": "inputbox"},
                        {"key": "lower_hud_minimap_margin_left", "text": "Lower HUD and minimap left margin", "default": "10%", "type": "inputbox"},
                        {"key": "lower_hud_minimap_margin_right", "text": "Lower HUD and minimap right margin", "default": "10%", "type": "inputbox"},
                        {"key": "spectator_toast_scale", "text": "Spectator toast scale", "default": "75%", "type": "inputbox"},
                        {"key": "center_with_stats_scale", "text": "Center with stats scale", "default": "85%", "type": "inputbox"},
                    ]
                }
            ),
            "styling.css": """/* g:panorama/styles/chat */
DOTAChat#HudChat {
  y: -145px;
}

/* g:panorama/styles/hud/dota_hud_top_bar */
DOTATopBar {
  ui-scale: <&top_bar_scale>;
}

#TimeOfDay {
  ui-scale: <&time_of_day_scale>;
}

#TimeOfDayBG {
  ui-scale: <&time_of_day_bg_scale>;
}

/* g:panorama/styles/hud/hud_reborn */
#lower_hud,
#minimap_container {
  ui-scale: <&lower_hud_minimap_scale>;
  margin-left: <&lower_hud_minimap_margin_left>;
  margin-right: <&lower_hud_minimap_margin_right>;
}

#SpectatorToastManager {
  ui-scale: <&spectator_toast_scale>;
}

#center_with_stats {
  ui-scale: <&center_with_stats_scale>;
}
""",
        },
        notes=notes_md(
            "Moves and rescales HUD pieces using CSS `ui-scale` values.\n\n"
            "- Every value in settings accepts a CSS size such as `90%` or `100px`.\n"
            "- Chat, top bar, clock, minimap, lower HUD, spectator toasts and center stats can be tuned independently.\n"
            "- Requires Workshop Tools.",
            "Двигает и масштабирует элементы HUD через CSS-значения `ui-scale`.\n\n"
            "- Каждое значение в настройках принимает CSS-размер, например `90%` или `100px`.\n"
            "- Чат, верхнюю панель, часы, миникарту, нижний HUD, уведомления наблюдателя и центр можно настроить отдельно.\n"
            "- Требует Workshop Tools.",
        ),
    )

    write_mod(
        "Revamp Hero Grid Layout",
        {
            "manifest.json": j(
                {
                    "settings": [
                        {"key": "margin_between_heroes", "text": "Margin between heroes", "default": "4px", "type": "inputbox"},
                        {"key": "remove_rightside_overflow", "text": "Remove right-side overflow", "default": True, "type": "checkbox"},
                        {"key": "remove_similiar_heroes", "text": "Remove similar heroes", "default": True, "type": "checkbox"},
                    ]
                }
            ),
            "blacklist.txt": "**sounds/ui/ui_herocard_hover_\\d+\\.vsnd_c\n",
            "styling.css": """/* c:panorama/styles/tooltips/tooltip_base */
DOTATooltipHeroCard#HeroCardTooltip.TooltipVisible {
  visibility: collapse;
}

/* g:panorama/styles/dashboard_page_heroes */
#HeroGrid {
  margin-top: 50px;
  ui-scale: 145%;
}

DOTAHeroesPage#DOTAHeroesPage {
  margin-top: 60px;
}

/* g:panorama/styles/hero_grid_new */
.HeroCard #HeroImage {
  margin: 0px <&margin_between_heroes> <&margin_between_heroes> 0px;
}

.HeroCard {
  transition-duration: 0s;
}

#HeroBadgeStatus {
  visibility: collapse;
}

DOTAHeroGridNew#HeroGrid {
  height: 600px;
}

/* if:remove_rightside_overflow */
#GridCategories {
  overflow: clip scroll;
}
/* endif */

.RolesOverlayBranding {
  visibility: collapse;
}

#RolesOverlayRankTiers {
  background-color: #00000080;
}

.ConfigPreset_Roles.ConfigStatus_Loaded #RolesOverlay {
  transform: translateY(-490px);
}

#StickersCategory {
  visibility: collapse;
}

/* g:panorama/styles/hud/dota_hud_pregame */
#MainHeroPickScreenContents {
  margin: 0;
  animation-duration: 0s;
}

#TitlesContainer {
  visibility: collapse;
}

#HeroPickLeftColumn {
  ui-scale: 125%;
  margin-right: 377px;
}

#HeroGrid {
  margin-left: 10px;
}

DOTAHeroGridNew#HeroGrid {
  width: 100%;
}

/* g:panorama/styles/hud/hud_simple_hero_description */
/* if:remove_similiar_heroes */
.SimilarHeroes {
  visibility: collapse;
}
/* endif */
""",
        },
        notes=notes_md(
            "Bigger, cleaner hero grid for the hero pick screen and the hero loadout page.\n\n"
            "- **Margin between heroes** sets spacing between cards (any CSS length).\n"
            "- **Remove right-side overflow** clips the overflowing category panel.\n"
            "- **Remove similar heroes** hides the similar hero suggestions.\n"
            "- Also removes hero card tooltip/hover sounds.\n"
            "- Requires Workshop Tools.",
            "Увеличенная и более аккуратная сетка героев на экране выбора и в экипировке.\n\n"
            "- **Margin between heroes** задаёт отступ между карточками (любая CSS-длина).\n"
            "- **Remove right-side overflow** обрезает вылезающую панель категорий.\n"
            "- **Remove similar heroes** скрывает похожих героев.\n"
            "- Также убирает звуки наведения на карточки героев.\n"
            "- Требует Workshop Tools.",
        ),
    )

    write_mod(
        "Transparent HUD",
        {
            "manifest.json": j(
                {
                    "category": "huds",
                    "settings": [
                        {"key": "transparent_hud_color_40", "text": "HUD color (#00000040)", "default": "#00000040", "type": "color"},
                        {"key": "transparent_hud_color_80", "text": "HUD color (#00000080)", "default": "#00000080", "type": "color"},
                        {"key": "transparent_hud_color_a0", "text": "HUD color (#000000a0)", "default": "#000000a0", "type": "color"},
                        {"key": "transparent_hud_color_d8", "text": "HUD color (#000000d8)", "default": "#000000d8", "type": "color"},
                    ],
                }
            ),
            "styling.css": """/* g:panorama/styles/hud/dota_hud_ability_panel */
.Reborn #AbilityBevel,
#InvokerSpellCardButton,
.AbilityInsetShadowLeft,
.AbilityInsetShadowRight,
.TertiaryAbilityContainer,
#RightSideHeroBlur,
#unitbadge,
#unitname,
#arcana_container,
#WKArcana {
  visibility: collapse;
}

.Reborn .BackpackSlot #ButtonWell {
  box-shadow: inset #000 0px 0px 0px;
}

/* g:panorama/styles/hud/dota_hud_common_items */
.CommonItemsTitle,
.TeamItemsEmpty .TeamItemOnly #EmptyLabelContainer {
  visibility: collapse;
}

/* g:panorama/styles/hud/dota_hud_hero_statue */
DOTAHeroStatue.Visible {
  visibility: collapse;
}

/* g:panorama/styles/hud/dota_hud_inventory */
#HUDSkinInventoryBG {
  visibility: collapse;
}

.Reborn #inventory_items {
  background-image: none;
}

.Reborn #InventoryBG {
  background-image: none;
  border-bottom: 0px;
}

.Reborn #inventory_backpack_list {
  background-color: <&transparent_hud_color_40>;
}

/* g:panorama/styles/hud/hud_reborn */
.AbilityInsetShadowLeft,
#left_flare,
#right_flare {
  visibility: collapse;
}

.UnitDead #center_bg,
#center_bg,
#GlyphScanContainer,
#minimap_block,
#RoshanTimer,
#shop_launcher_bg,
#PortraitBacker {
  background-image: none;
}

#center_bg,
#stats_container_bg {
  background-color: <&transparent_hud_color_80>;
}

#lower_hud,
#minimap_container {
  background-color: <&transparent_hud_color_40>;
}

#inventory_items,
#inventory_list_container,
#shop_launcher_bg {
  background-color: <&transparent_hud_color_80>;
}

#stragiint {
  background-color: none;
}

/* g:panorama/styles/hud/dota_hud_top_bar */
.TopBarBackground,
#TimeOfDayBG {
  background-image: none;
}

DOTATopBar {
  background-color: <&transparent_hud_color_d8>;
}

/* g:panorama/styles/hud/dota_hud_shop */
.ItemContextMenuInstructionsContainer {
  visibility: collapse;
}

#GuideFlyoutContainer,
#GuidesButton,
#HeightLimiterContainer,
.ShowFilters #FilterContainer,
#NewPlayerShopConsumables,
#TeamItems {
  background-image: none;
}

DOTAQuickBuy {
  background-color: <&transparent_hud_color_40>;
  border-radius: 16px 0px 0px 0px;
}

/* g:panorama/styles/hud/dota_hud_stash */
.Reborn #stash_bg {
  background-image: none;
  background-color: <&transparent_hud_color_40>;
}

/* g:panorama/styles/hud/dota_hud_quick_stats */
#QuickStatsContainer,
#StatsContainer {
  background-color: <&transparent_hud_color_a0>;
}

/* g:panorama/styles/hud/dota_hud_scoreboard */
#ScoreboardContainer,
.ScoreboardPlayerRow {
  background-color: <&transparent_hud_color_d8>;
}

/* g:panorama/styles/hud/dota_hud_health_mana */
.Reborn #HealthManaContainer {
  margin-bottom: 0px;
}

/* g:panorama/styles/hud/dota_hud_quick_buy */
.Reborn .ShopInRange #ShopButton,
.Reborn #QuickBuyRows,
.Reborn #ShopButton {
  background-image: none;
}

/* g:panorama/styles/hud/dota_hud_item_build */
#ItemBuildBackground {
  background-image: none;
  background-color: <&transparent_hud_color_a0>;
}

/* g:panorama/styles/dotastyles */
DOTAItemImage.Reborn #ButtonWell {
  background-image: none;
}

/* g:panorama/styles/dota_ui_shop_item */
#QuickBuyRows #ItemImage {
  box-shadow: fill #00000000 0px 0px 0px 0px;
}

/* g:panorama/styles/dota_hud_radar_button */
#ChargeCount {
  box-shadow: fill #00000000 0px 0px 0px 0px;
}
""",
        },
        notes=notes_md(
            "Makes the in-game HUD panels translucent so you can see more of the map.\n\n"
            "- Four colour settings map to different opacity layers: `*_40`, `*_80`, `*_a0` and `*_d8` (hex RGBA, e.g. `#00000080`).\n"
            "- Removes heavy decorative backgrounds (top bar, minimap, ability and inventory bevels).\n"
            "- Conflicts with other HUD mods.\n"
            "- Requires Workshop Tools.",
            "Делает панели игрового HUD полупрозрачными, чтобы было лучше видно карту.\n\n"
            "- Четыре настройки цвета соответствуют разным уровням прозрачности: `*_40`, `*_80`, `*_a0` и `*_d8` (hex RGBA, например `#00000080`).\n"
            "- Убирает тяжёлые декоративные фоны (верхняя панель, миникарта, рамки способностей и инвентаря).\n"
            "- Конфликтует с другими HUD-модами.\n"
            "- Требует Workshop Tools.",
        ),
    )

    user_style_options = [
        ("remove_hero_portraits", "Remove hero portraits", False),
        ("remove_stat_filters", "Remove stat filters from search", False),
        ("remove_dota_plus_ad", "Remove Dota Plus stats banner", False),
        ("remove_play_backgrounds", "Remove play button backgrounds and dashboard blur", False),
        ("remove_ability_details", "Remove ability detail elements", False),
        ("remove_madstone_animations", "Remove madstone animations", False),
        ("remove_tooltip_transitions", "Remove tooltip transitions", False),
        ("remove_popup_dims_and_blurs", "Remove popup dimming and blurring", False),
        ("expand_pregame", "Expand pregame guide panel", False),
        ("unlist_friends_sections", "Hide selected friends sections", False),
        ("change_item_action_colors", "Change item action menu colors", False),
        ("shrink_shop_ui", "Shrink shop UI and remove animation", False),
        ("hide_monster_hunter_overlay", "Hide Monster Hunter hero overlay", False),
        ("hide_hero_badge_model", "Hide hero badge model", False),
        ("hide_secondary_ability_bar", "Hide seasonal secondary ability bar", False),
        ("hide_last_match_details", "Hide last match details", False),
        ("hide_event_containers", "Hide event containers", False),
    ]
    user_styles_css = """/* if:remove_hero_portraits */
/* g:panorama/styles/hud/hud_reborn */
#PortraitGroup {
  visibility: collapse;
}

#stats_container_bg {
  background-color: none;
}

#center_bg {
  margin-left: 82px;
}

#xp {
  width: 54px;
  margin: 0px 0px 22px 106px;
  z-index: 1;
}
/* endif */

/* if:remove_stat_filters */
/* g:panorama/styles/hud/dota_hud_shop_search_results */
#SearchResultsStatToggles {
  visibility: collapse;
}
/* endif */

/* if:remove_dota_plus_ad */
/* g:panorama/styles/dashboard_page_profile_hero_stats */
#DotaPlusStatsBanner {
  visibility: collapse;
}
/* endif */

/* if:remove_play_backgrounds */
/* g:panorama/styles/play */
.PlayTabBackgroundImage {
  visibility: collapse;
}

/* g:panorama/styles/dashboard */
#DashboardPagesBlocker {
  visibility: collapse;
}

DOTADashboard.PlayTabVisible #DashboardPages,
DOTADashboard.PlayTabVisible #TopBarSecondaryContainer,
DOTADashboard.PopupBackgroundBlur #DashboardForeground,
DOTADashboard.PopupBackgroundBlur #Chat,
DOTADashboard.PopupBackgroundBlur #PartySearch,
DOTADashboard.PopupBackgroundBlur #FriendMenu {
  blur: none;
  wash-color: none;
  saturation: 1;
}
/* endif */

/* if:remove_ability_details */
/* g:panorama/styles/ability_details */
#Contents.AbilityContents {
  background-color: none;
}

DOTAAbilityDetails {
  background-image: none;
}

#AbilityLore,
.HasBuildComment:not(.DescriptionOnly) .AbilityBuildHeader:not(.Edit),
.HasBuildComment:not(.DescriptionOnly) #AbilityBuildComment,
.AdditionalDetails .AltDetailsHelp {
  visibility: collapse;
}

/* g:panorama/styles/facet_details */
.AltDetailsHelp {
  visibility: collapse;
}
/* endif */

/* if:remove_madstone_animations */
/* g:panorama/styles/hud/hud_reborn */
#inventory_neutral_level_up .NeutralLevelUpAvailableGlow,
.GotMadstone .inventory_neutral_got_madstone_container,
.GotMadstone #inventory_neutral_madstone_holder .inventory_neutral_madstone_counter_container #inventory_neutral_madstone_text {
  animation-name: none;
}
/* endif */

/* if:remove_tooltip_transitions */
/* c:panorama/styles/tooltips/tooltip_base */
.TooltipContainer {
  transition-duration: 0s;
}
/* endif */

/* if:remove_popup_dims_and_blurs */
/* c:panorama/styles/popups/popup_manager */
#BlurBackground,
#DimBackground {
  visibility: collapse;
}
/* endif */

/* if:expand_pregame */
/* g:panorama/styles/hud/dota_hud_pregame */
#RightContainer {
  width: 1200px;
  margin-top: 100px;
  margin-right: 0px;
}

.StrategyTabContents {
  width: 1200px;
}

/* g:panorama/styles/ui_cosmetic_picker */
DOTAHudPreGame .RightColumn {
  width: 1200px;
}

/* g:panorama/styles/dota_ui_guide_browser */
#GuidesTab DOTAGuideBrowser {
  width: 1200px;
}

#GuideArea {
  width: 100%;
  margin-top: 0px;
}

#GuideTop {
  height: 560px;
}

.HeaderGroup {
  visibility: collapse;
}

#ItemBuild {
  height: 100%;
}

.SmallMode #RightColumn {
  width: 100%;
}
/* endif */

/* if:unlist_friends_sections */
/* g:panorama/styles/friend_menu */
#GuildMembersOnline.Collapsed,
#FriendsPending.Collapsed {
  visibility: collapse;
}
/* endif */

/* if:change_item_action_colors */
/* g:panorama/styles/hud/context_menu_inventory_item */
.ShowMarkForSellNewBadge #MarkForSellNewBadge {
  visibility: collapse;
}

#Sell {
  background-color: #c92424;
}

#MarkForSell {
  background-color: #c95824;
}

#Disassemble {
  background-color: #9524c9;
}

#UnmarkForSell {
  background-color: #2487c9;
}

#CombineLock {
  background-color: #24c955;
}

#CombineUnlock {
  background-color: #24c9bb;
}
/* endif */

/* if:shrink_shop_ui */
/* g:panorama/styles/hud/dota_hud_shop */
DOTAHUDShop {
  transition-duration: 0s;
  ui-scale: 90%;
}
/* endif */

/* if:hide_monster_hunter_overlay */
/* g:panorama/styles/hero_grid_new */
.Season_MonsterHunter #MonsterHunterHeroAtlasProgressionOverlay {
  visibility: collapse;
}
/* endif */

/* if:hide_hero_badge_model */
/* g:panorama/styles/hero_badge */
DOTAHeroBadge.ModelStyle > DOTAScenePanel {
  visibility: collapse;
}
/* endif */

/* if:hide_secondary_ability_bar */
/* g:panorama/styles/hud/hud_reborn */
#SecondaryAbilityContainer {
  visibility: collapse;
}
/* endif */

/* if:hide_last_match_details */
/* g:panorama/styles/dashboard_background_last_match */
.OnHomePage #MissingDataContainer,
.OnHomePage #DetailsContainer {
  visibility: collapse;
}
/* endif */

/* if:hide_event_containers */
/* g:panorama/styles/dashboard_page_home */
#FrontpageContents {
  visibility: collapse;
}
/* endif */
"""
    write_mod(
        "User Styles",
        {
            "manifest.json": j(
                {
                    "settings": [
                        {"key": key, "text": text, "type": "checkbox", "default": default}
                        for key, text, default in user_style_options
                    ]
                }
            ),
            "styling.css": user_styles_css,
        },
        notes=notes_md(
            "A grab bag of optional interface tweaks, each behind its own checkbox.\n\n"
            "- Every option is off by default; read the setting label and enable only what you want.\n"
            "- Hides portraits, filters, ads, transitions, blurs, some friends sections and event widgets; also shrinks the shop and expands the pregame panel.\n"
            "- Requires Workshop Tools.",
            "Набор необязательных улучшений интерфейса, каждое со своим флажком.\n\n"
            "- Все опции выключены по умолчанию; читайте название и включайте только нужное.\n"
            "- Скрывает портреты, фильтры, рекламу, переходы, размытие, часть разделов друзей и ивентовые виджеты; уменьшает магазин и расширяет панель прегейма.\n"
            "- Требует Workshop Tools.",
        ),
    )


def gen_repopulate_and_stat_site():
    write_mod(
        "Repopulate Unit Query HUD",
        {
            "asset_pack.json": j({"mod": "Repopulate Unit Query HUD", "target": "files"}),
            "script.py": "import helper\n\n\ndef main():\n    return helper.ensure_mod_asset_pack(__file__)\n\n\nif __name__ == \"__main__\":\n    main()\n",
            "xml.json": j(
                {
                    "panorama/layout/hud/dota_hud_query_unit.xml": [
                        {"action": "add_style_include", "src": "s2r://panorama/styles/hud/dota_hud_query_unit_overrides.vcss_c"},
                        {"action": "insert_before", "selector": "#BuybackContainer", "xml": "<Panel id=\"HeaderLeft\" hittest=\"false\" />"},
                        {"action": "move_into", "selector": "#NameAndGold", "new_parent_selector": "#HeaderLeft"},
                        {"action": "add_child", "selector": "#HeaderLeft", "xml": "<DOTAInnateDisplay class=\"FacetInnateDisplay QueryUnit\" />"},
                        {"action": "insert_after", "selector": "#abilities", "xml": "<Panel id=\"AbilitiesRow\" class=\"LeftRightFlow\" hittest=\"false\" />"},
                        {"action": "move_into", "selector": "#abilities", "new_parent_selector": "#AbilitiesRow"},
                        {"action": "insert_after", "selector": "#abilities", "xml": "<DOTAAghsStatusDisplay id=\"AghsStatusContainer\" class=\"QueryUnit\" onmouseover=\"DOTAShowAghsStatusDisplayTooltip()\" onmouseout=\"DOTAHideAghsStatusDisplayTooltip()\" />"},
                        {"action": "add_child", "selector": "#stats_container", "xml": "<Panel id=\"stats_block\" hittest=\"false\" />"},
                        {"action": "move_into", "selector": "#stats", "new_parent_selector": "#stats_block"},
                        {"action": "move_into", "selector": "#stragiint", "new_parent_selector": "#stats_block"},
                    ],
                    "panorama/layout/hud/dota_hud_str_agi_int.xml": [
                        {"action": "add_style_include", "src": "s2r://panorama/styles/hud/dota_hud_str_agi_int_overrides.vcss_c"}
                    ],
                    "panorama/layout/hud/tooltip_unit_damage_armor.xml": [
                        {"action": "add_style_include", "src": "s2r://panorama/styles/hud/tooltip_unit_damage_armor_overrides.vcss_c"}
                    ],
                }
            ),
        },
        notes=notes_md(
            "Brings back a richer unit query panel (innate, Aghs status, proper stat alignment).\n\n"
            "- Patches three HUD layout XML files and ships updated compiled override stylesheets.\n"
            "- The stylesheet files are fetched on first use from the project asset pack (or upstream release) because they are compiled game resources.\n"
            "- Requires Workshop Tools.",
            "Возвращает более информативную панель запроса юнита (врождённая способность, статус Аганима, ровное выравнивание характеристик).\n\n"
            "- Патчит три XML-файла layout HUD и добавляет обновлённые скомпилированные таблицы стилей.\n"
            "- Файлы стилей загружаются при первом использовании из пака ресурсов проекта (или релиза upstream), так как это скомпилированные ресурсы игры.\n"
            "- Требует Workshop Tools.",
        ),
    )

    stat_site_js = """"use strict";

function ssbOpen(url, internal) {
  $.DispatchEvent(internal ? "BrowserGoToURL" : "ExternalBrowserGoToURL", url);
}

function goToStatSiteProfile(site, internal) {
  var id = $("#FriendsID") ? $("#FriendsID").text : "";
  if (!id) return;
  var urls = {
    dotabuff: "https://www.dotabuff.com/players/" + id,
    opendota: "https://www.opendota.com/players/" + id,
    stratz: "https://stratz.com/players/" + id,
  };
  if (urls[site]) ssbOpen(urls[site], !!internal);
}

function goToStatSiteMatch(site, internal) {
  var id = $("#MatchID") ? $("#MatchID").text : "";
  if (!id) return;
  var urls = {
    dotabuff: "https://www.dotabuff.com/matches/" + id,
    opendota: "https://www.opendota.com/matches/" + id,
    stratz: "https://stratz.com/matches/" + id,
  };
  if (urls[site]) ssbOpen(urls[site], !!internal);
}

function goToStatSiteHero(site, internal) {
  try {
    var player = Players.GetLocalPlayer();
    var heroName = Players.GetPlayerSelectedHero(player) || "";
    var heroId = Players.GetSelectedHeroID(player);
    if (!heroName && heroId) {
      heroName = $.Localize("#" + heroId);
    }
    heroName = String($.Localize("#" + heroName) || heroName).replace(/^#/, "").trim();
    var slug = heroName.toLowerCase().replace(/'/g, "").replace(/\\s+/g, "-");
    var urls = {
      d2pt: "https://dota2protracker.com/hero/" + encodeURIComponent(heroName) + "?section=builds",
      dotabuff: "https://www.dotabuff.com/heroes/" + encodeURIComponent(slug),
      stratz: "https://stratz.com/heroes/" + encodeURIComponent(slug),
    };
    if (urls[site]) ssbOpen(urls[site], !!internal);
  } catch (e) {
    $.Msg("[StatSiteButtons] " + e);
  }
}
"""
    post_game_xml = [
        {"action": "add_script", "src": "s2r://panorama/scripts/ssb.vjs"},
    ]
    for flag, suffix, classes in (
        ("enable_panorama_buttons", "true", "DOTABUFF"),
        ("enable_panorama_buttons", "true", "OPENDOTA"),
        ("enable_panorama_buttons", "true", "STRATZ"),
        ("enable_web_buttons", "false", "DOTABUFFexternal"),
        ("enable_web_buttons", "false", "OPENDOTAexternal"),
        ("enable_web_buttons", "false", "STRATZexternal"),
    ):
        site = classes.lower().replace("external", "")
        site_key = {"dotabuff": "dotabuff", "opendota": "opendota", "stratz": "stratz"}[site]
        label = {"dotabuff": "DB", "opendota": "OD", "stratz": "ST"}[site_key]
        title = {"dotabuff": "Dotabuff", "opendota": "OpenDota", "stratz": "STRATZ"}[site_key]
        external = suffix == "false"
        btn_id = f"SSBIPMod{label}{'Ext' if external else ''}"
        post_game_xml.append(
            {
                "if": flag,
                "action": "insert_after",
                "selector": "#MatchID",
                "xml": (
                    f"<Button id='{btn_id}_{site_key}' class='SSBModButton {classes} SimpleIconButton' "
                    f"onactivate='goToStatSiteMatch(&apos;{site_key}&apos;, {suffix})' "
                    f"onmouseover='UIShowTextTooltip(&apos;Open match in {title}{' externally' if external else ''}&apos;)' "
                    f"onmouseout='UIHideTextTooltip()'><Label id='SSBIPModLabel' text='{label}' /></Button>"
                ),
            }
        )
    showcase_xml = [
        {"action": "add_script", "src": "s2r://panorama/scripts/ssb.vjs"},
    ]
    for flag, internal, classes in (
        ("enable_panorama_buttons", "true", "DOTABUFF"),
        ("enable_panorama_buttons", "true", "OPENDOTA"),
        ("enable_panorama_buttons", "true", "STRATZ"),
        ("enable_web_buttons", "false", "DOTABUFFexternal"),
        ("enable_web_buttons", "false", "OPENDOTAexternal"),
        ("enable_web_buttons", "false", "STRATZexternal"),
    ):
        external = internal == "false"
        site_key = classes.lower().replace("external", "")
        label = {"dotabuff": "DB", "opendota": "OD", "stratz": "ST"}[site_key]
        showcase_xml.append(
            {
                "if": flag,
                "action": "add_child",
                "selector": "#SteamFriends",
                "xml": (
                    f"<Panel id='SSBIPMod{label}{'Ext' if external else ''}_{site_key}'><Button class='SSBModButton {classes} SimpleIconButton' "
                    f"onactivate='goToStatSiteProfile(&apos;{site_key}&apos;, {internal})' "
                    f"onmouseover='UIShowTextTooltip(&apos;Open {site_key} profile&apos;)' onmouseout='UIHideTextTooltip()'>"
                    f"<Label id='SSBIPModLabel' text='{label}' /></Button></Panel>"
                ),
            }
        )
    shop_xml = [
        {"if": "enable_guide_buttons", "action": "add_script", "src": "s2r://panorama/scripts/ssb.vjs"},
        {"if": "enable_guide_buttons", "action": "insert_before", "selector": "DOTAHUDItemBuild#ItemBuild", "xml": "<Panel class='GuideButtonContainer'></Panel>"},
        {"if": "enable_guide_buttons", "action": "add_child", "selector": ".GuideButtonContainer", "xml": "<Button class='GuideButton D2PT SimpleIconButton' onactivate='goToStatSiteHero(&apos;d2pt&apos;)'><Label text='D2PT' /></Button>"},
        {"if": "enable_guide_buttons", "action": "add_child", "selector": ".GuideButtonContainer", "xml": "<Button class='GuideButton DOTABUFF SimpleIconButton' onactivate='goToStatSiteHero(&apos;dotabuff&apos;)'><Label text='Dotabuff' /></Button>"},
        {"if": "enable_guide_buttons", "action": "add_child", "selector": ".GuideButtonContainer", "xml": "<Button class='GuideButton STRATZ SimpleIconButton' onactivate='goToStatSiteHero(&apos;stratz&apos;)'><Label text='Stratz' /></Button>"},
    ]
    write_mod(
        "Stat Site Buttons",
        {
            "manifest.json": j(
                {
                    "settings": [
                        {"key": "enable_web_buttons", "text": "Enable web buttons", "type": "checkbox", "default": True},
                        {"key": "enable_panorama_buttons", "text": "Enable Panorama buttons", "type": "checkbox", "default": False},
                        {"key": "enable_guide_buttons", "text": "Enable guide buttons", "type": "checkbox", "default": True},
                    ]
                }
            ),
            "files_uncompiled/panorama/scripts/ssb.js": stat_site_js,
            "styling.css": """/* g:panorama/styles/showcase/dashboard_page_showcase */
.SSBModButton,
.GuideButton {
  border-radius: 5px;
  margin-right: 5px;
  padding: 3px 6px;
  transition-duration: 0.2s;
  transition-property: background-color;
}

.DOTABUFF {
  background-color: #a82a12;
}

.DOTABUFFexternal {
  background-color: #5f160a;
}

.OPENDOTA {
  background-color: #1463a8;
}

.OPENDOTAexternal {
  background-color: #0b3a64;
}

.STRATZ {
  background-color: #201553;
}

.STRATZexternal {
  background-color: #120c30;
}

.D2PT {
  background-color: #1d6b4f;
}

.SSBModButton Label,
.GuideButton Label {
  font-size: 13px;
  color: #ffffff;
  vertical-align: center;
  horizontal-align: center;
  text-align: center;
}

/* g:panorama/styles/dashboard_page_post_game */
#MatchID {
  margin-right: 4px;
}

/* g:panorama/styles/hud/dota_hud_shop */
.GuideButtonContainer {
  flow-children: right;
  horizontal-align: right;
  margin-bottom: 6px;
}
""",
            "xml.json": j(
                {
                    "panorama/layout/dashboard_page_post_game.xml": post_game_xml,
                    "panorama/layout/showcase/dashboard_page_showcase.xml": showcase_xml,
                    "panorama/layout/hud/dota_hud_shop.xml": shop_xml,
                }
            ),
        },
        notes=notes_md(
            "Adds Dotabuff / OpenDota / STRATZ buttons to the post-game screen, profile showcase and shop guide panel.\n\n"
            "- **Enable web buttons** opens the sites in your external browser (on by default).\n"
            "- **Enable Panorama buttons** opens them in the in-game browser (off by default).\n"
            "- **Enable guide buttons** adds D2PT / Dotabuff / STRATZ hero guide shortcuts to the shop (on by default).\n"
            "- Requires Workshop Tools (uses an uncompiled Panorama script plus CSS/XML patches).",
            "Добавляет кнопки Dotabuff / OpenDota / STRATZ на экран после матча, витрину профиля и панель гайдов в магазине.\n\n"
            "- **Enable web buttons** открывает сайты во внешнем браузере (включено по умолчанию).\n"
            "- **Enable Panorama buttons** открывает их во встроенном браузере игры (выключено по умолчанию).\n"
            "- **Enable guide buttons** добавляет в магазин быстрые ссылки на гайды D2PT / Dotabuff / STRATZ (включено по умолчанию).\n"
            "- Требует Workshop Tools (использует скрипт Panorama, а также патчи CSS/XML).",
        ),
    )


# --------------------------------------------------------------------------- #
# 5. compiled-asset mods (auto-fetched asset pack on first use)
# --------------------------------------------------------------------------- #
def add_asset_mod(name: str, manifest: dict | None, en: str, ru: str, extra_files: dict[str, str] | None = None):
    files = {
        "asset_pack.json": j({"mod": name, "target": "files"}),
        "script.py": "import helper\n\n\ndef main():\n    return helper.ensure_mod_asset_pack(__file__)\n\n\nif __name__ == \"__main__\":\n    main()\n",
    }
    if extra_files:
        files.update(extra_files)
    write_mod(name, files, manifest=manifest, notes=notes_md(en, ru))


def gen_asset_mods():
    add_asset_mod(
        "Dark Terrain",
        {"category": "terrains"},
        "Replaces the map terrain with a high-contrast dark version for clearer readability.\n\n"
        "- Compiled terrain materials and textures (~300 files) are downloaded on the first patch from the project asset pack or the upstream release, then cached locally.\n"
        "- Includes dark water, custom team logos and a darker fog look.\n\n"
        "> [!NOTE]\n> Use it with the default terrain. Conflicts with other terrain mods.",
        "Заменяет ландшафт карты на контрастный тёмный вариант для лучшей читаемости.\n\n"
        "- Скомпилированные материалы и текстуры ландшафта (~300 файлов) скачиваются при первом патче из пака ресурсов проекта или релиза upstream и кэшируются локально.\n"
        "- Включает тёмную воду, фирменные логотипы команд и более тёмный туман.\n\n"
        "> [!NOTE]\n> Используйте со стандартным ландшафтом. Конфликтует с другими модами ландшафта.",
    )
    add_asset_mod(
        "Tree Mod",
        {"category": "trees"},
        "Replaces tree models with simpler, lower-clutter versions for better visibility and FPS.\n\n"
        "- The 21 compiled model files are downloaded on the first patch from the project asset pack or the upstream release.\n"
        "- Conflicts with other tree mods.",
        "Заменяет модели деревьев на более простые и менее загромождённые для лучшей видимости и FPS.\n\n"
        "- 21 скомпилированная модель скачивается при первом патче из пака ресурсов проекта или релиза upstream.\n"
        "- Конфликтует с другими модами деревьев.",
    )
    add_asset_mod(
        "Remove River",
        {"category": "river"},
        "Removes the river visuals and replaces the water materials and sounds with blank ones.\n\n"
        "- Blanked water/river materials, splash particles and footstep sounds are applied immediately.\n"
        "- The 14 compiled replacement files are downloaded on the first patch from the project asset pack or the upstream release.\n"
        "- Conflicts with other river mods.",
        "Убирает визуал реки и заменяет водные материалы и звуки пустыми.\n\n"
        "- Очищенные водные материалы, частицы брызг и звуки шагов применяются сразу.\n"
        "- 14 скомпилированных файлов замены скачиваются при первом патче из пака ресурсов проекта или релиза upstream.\n"
        "- Конфликтует с другими модами реки.",
        extra_files={
            "blacklist.txt": "\n".join(
                [
                    "materials/blends/dire_lava_tint_00.vmat_c",
                    "materials/blends/dire_lava.vmat_c",
                    "materials/models/effects/fountain_dire_01.vmat_c",
                    "materials/models/effects/fountain_radiant_00.vmat_c",
                    "materials/models/effects/fountain_waterfall_00.vmat_c",
                    "materials/models/effects/radiant_lightrays.vmat_c",
                    "materials/models/effects/water_edges_00.vmat_c",
                    "models/effects/waterfall_contact_radial_01.vmdl_c",
                    "models/effects/waterfall_pour_splash_00.vmdl_c",
                    ">>sounds/physics/footsteps/common",
                    "sounds/items/river_paint.vsnd_c",
                    "",
                ]
            )
        },
    )
    add_asset_mod(
        "Revert Ping Sounds",
        {"conflicts": ["Remove Pings"]},
        "Brings back the older, more noticeable ping sounds.\n\n"
        "- Replaces the eight ping sound files and silences the newer layered ping sounds.\n"
        "- Audio files are downloaded on the first patch from the project asset pack or the upstream release.\n"
        "- Conflicts with **Remove Pings**.",
        "Возвращает старые, более заметные звуки пингов.\n\n"
        "- Заменяет восемь звуковых файлов пингов и отключает новые слоистые звуки.\n"
        "- Аудиофайлы скачиваются при первом патче из пака ресурсов проекта или релиза upstream.\n"
        "- Конфликтует с **Remove Pings**.",
        extra_files={
            "blacklist.txt": "sounds/ui/ping_attack_layer.vsnd_c\nsounds/ui/ping_warning_layer.vsnd_c\n"
        },
    )
    add_asset_mod(
        "Show NetWorth",
        None,
        "Shows the net worth value in the quick stats HUD panel.\n\n"
        "- Ships a compiled HUD layout override (`dota_hud_quick_stats.vxml_c`) that is downloaded on the first patch from the project asset pack or the upstream release.",
        "Показывает значение net worth в панели быстрой статистики HUD.\n\n"
        "- Добавляет скомпилированный override разметки HUD (`dota_hud_quick_stats.vxml_c`), который скачивается при первом патче из пака ресурсов проекта или релиза upstream.",
    )
    write_mod(
        "Remove Foliage",
        {
            "manifest.json": j(
                {
                    "settings": [
                        {"key": "remove_stairs", "text": "Remove stairs", "type": "checkbox", "default": True},
                    ]
                }
            ),
            "blacklist.txt": "\n".join(
                [
                    ">>materials/models/props_tree",
                    ">>materials/models/props_nature",
                    ">>materials/models/props_debris",
                    ">>materials/models/props_rock",
                    ">>materials/models/props_bones",
                    ">>materials/models/props_wildlife",
                    ">>models/props_tree",
                    ">>models/props_nature",
                    ">>models/props_debris",
                    ">>models/props_rock",
                    ">>models/props_bones",
                    ">>models/props_wildlife",
                    ">>maps/journey_assets/props/foliage",
                    ">>maps/jungle_assets/bushes",
                    ">>maps/summer_assets/bushes",
                    "**materials/nature/card_grass.*",
                    "#if:remove_stairs",
                    "**models/.*stairs.*\\.vmdl_c",
                    "**materials/.*stairs.*\\.vmat_c",
                    "#endif",
                    "",
                ]
            ),
            "remap.json": j(
                {
                    "models/props_tree/tree_oak*.vmdl_c": {
                        "materials/models/props_tree/tree_oak_leaves_05.vmat": "materials/models/props_tree/tree_oak_leaves_00.vmat"
                    },
                    "models/props_tree/dire_tree00*.vmdl_c": {
                        "materials/models/props_tree/tree_oak_leaves_05.vmat": "materials/models/props_tree/tree_oak_leaves_00.vmat"
                    },
                }
            ),
        },
        notes=notes_md(
            "Removes bushes, foliage, rocks, bones, debris, wildlife and other map clutter for a cleaner map and more FPS.\n\n"
            "- Uses broad directory/regex rules for `props_nature`, `props_debris`, `props_rock`, `props_bones`, `props_wildlife`, `props_tree` and their materials.\n"
            "- Keeps ground terrain textures in `materials/nature` intact so the default landscape does not turn black.\n"
            "- **Remove stairs** also hides staircase props and materials.\n"
            "- Remaps tree leaf materials so leftover trees use a simpler material.\n"
            "- Works without Workshop Tools for blacklists; `remap.json` needs Workshop Tools.",
            "Убирает кусты, листву, камни, кости, обломки, животных и другой декор карты для чистоты и FPS.\n\n"
            "- Использует широкие правила для `props_nature`, `props_debris`, `props_rock`, `props_bones`, `props_wildlife`, `props_tree` и их материалов.\n"
            "- Сохраняет наземные текстуры ландшафта в `materials/nature`, чтобы стандартная карта не чернела.\n"
            "- **Remove stairs** также скрывает лестницы и их материалы.\n"
            "- Переназначает материалы листвы, чтобы оставшиеся деревья использовали более простой материал.\n"
            "- Блэклисты работают без Workshop Tools; для `remap.json` нужны Workshop Tools.",
        ),
    )


def main():
    MODS.mkdir(parents=True, exist_ok=True)
    gen_base()
    gen_devtools()
    gen_english_fix()
    gen_auto_accept()
    gen_custom_background_image()
    gen_custom_background_video()
    gen_custom_fonts()
    gen_custom_cursor()
    gen_custom_hero_grids()
    gen_opendota_guides()
    gen_perf_and_sound_mods()
    gen_visual_mods()
    gen_repopulate_and_stat_site()
    gen_asset_mods()
    generate_previews()
    folders = sorted(p.name for p in MODS.iterdir() if p.is_dir())
    expected = 36
    print(f"Generated {len(folders)} mods (expected {expected}):")
    for name in folders:
        print("  -", name)


if __name__ == "__main__":
    main()
