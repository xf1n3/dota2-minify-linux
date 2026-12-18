"""Configure Dota 2 cursor size/auto-scale and generate custom cursor BMPs from an Xcursor theme.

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
