"""Replace Dota 2's Radiance/Reaver UI fonts with a font of your choice.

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
