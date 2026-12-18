#!/usr/bin/env python3
"""Generate the original dota2-minify-linux logo, icon and favicon.

Run from the repository root: python3 scripts/gen_brand_assets.py
Requires Pillow (python-pillow on Arch).
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / "minify_linux" / "assets" / "bin" / "images"
DOCS_ASSETS = ROOT / "docs" / "assets"


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def gradient(size, c1, c2):
    img = Image.new("RGB", (size, size))
    px = img.load()
    for y in range(size):
        for x in range(size):
            t = (x + y) / (2 * (size - 1))
            px[x, y] = lerp(c1, c2, t)
    return img


def rounded_mask(size, radius):
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    return mask


def make_icon(size: int) -> Image.Image:
    # dark rounded tile
    bg = gradient(size, (24, 28, 46), (14, 17, 28))
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    img.paste(bg, (0, 0), rounded_mask(size, int(size * 0.24)))

    # soft accent glow in the corner
    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([size * 0.55, -size * 0.15, size * 1.2, size * 0.5], fill=(79, 214, 232, 95))
    glow = glow.filter(ImageFilter.GaussianBlur(size * 0.09))
    img.alpha_composite(Image.composite(glow, Image.new("RGBA", (size, size), (0, 0, 0, 0)), rounded_mask(size, int(size * 0.24))))

    draw = ImageDraw.Draw(img)
    # diamond / upward "minify" arrow mark (original shape)
    cx = size * 0.5
    top = size * 0.16
    mid = size * 0.47
    half = size * 0.31
    shaft = size * 0.115
    bottom = size * 0.83
    outer = [(cx, top), (cx + half, mid), (cx + shaft, mid), (cx + shaft, bottom), (cx - shaft, bottom), (cx - shaft, mid), (cx - half, mid)]
    line_w = max(4, int(size * 0.055))
    # gradient stroke: draw segments with interpolated colours
    c_a, c_b = (154, 140, 255), (79, 214, 232)
    for i in range(len(outer)):
        p1 = outer[i]
        p2 = outer[(i + 1) % len(outer)]
        col = lerp(c_a, c_b, i / len(outer))
        draw.line([p1, p2], fill=col + (255,), width=line_w, joint="curve")
        r = line_w / 2
        draw.ellipse([p1[0] - r, p1[1] - r, p1[0] + r, p1[1] + r], fill=col + (255,))
    # inner bar
    bar_y = size * 0.62
    draw.line([(cx - shaft, bar_y), (cx + shaft, bar_y)], fill=(154, 140, 255, 255), width=line_w)
    # accent dot top-right
    r = size * 0.075
    dx, dy = size * 0.76, size * 0.23
    draw.ellipse([dx - r, dy - r, dx + r, dy + r], fill=(79, 214, 232, 255))
    circle_glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    cgd = ImageDraw.Draw(circle_glow)
    cgd.ellipse([dx - r * 2.4, dy - r * 2.4, dx + r * 2.4, dy + r * 2.4], fill=(79, 214, 232, 70))
    circle_glow = circle_glow.filter(ImageFilter.GaussianBlur(size * 0.04))
    img = Image.alpha_composite(circle_glow, img)
    return img


def main():
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_ASSETS.mkdir(parents=True, exist_ok=True)
    master = make_icon(1024)
    icon = master.resize((512, 512), Image.LANCZOS)
    icon.save(IMG_DIR / "icon.png")
    master.resize((256, 256), Image.LANCZOS).save(IMG_DIR / "logo.png")
    master.resize((64, 64), Image.LANCZOS).save(IMG_DIR / "favicon.png")
    master.save(IMG_DIR / "favicon.ico", format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
    icon.save(DOCS_ASSETS / "logo.png")
    print("Brand assets written to", IMG_DIR)


if __name__ == "__main__":
    main()
