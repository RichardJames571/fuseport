#!/usr/bin/env python3
"""Draws the pictures that "Add to Steam" gives the game in the Steam library (all original, nothing from the game), in
the look of the builder's window, into profiles/00040000001aa900/ui/. Run again after changing them.

    python3 tools/make_steam_art.py [<folder>]
"""
import math
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from make_builder_art import OUT as BUILDER, glow  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "profiles", "00040000001aa900", "ui")


def scene(w, h, cx, cy, r, seed):
    """two lights that become one: a warm and a cool one, their speed lines, and the ring around where they meet"""
    rnd = random.Random(seed)
    size = (w, h)
    im = Image.new("RGBA", size, (9, 12, 26, 255))
    im = Image.alpha_composite(im, glow(size, int(cx - r * 1.5), int(cy - r * 0.9), int(r * 1.5), (40, 92, 255), 170))
    im = Image.alpha_composite(im, glow(size, int(cx + r * 1.2), int(cy + r * 0.8), int(r * 1.6), (255, 96, 20), 190))
    im = Image.alpha_composite(im, glow(size, cx, cy, int(r * 0.7), (255, 214, 120), 210))
    lines = Image.new("RGBA", size)
    d = ImageDraw.Draw(lines)
    for _ in range(220):
        a = rnd.uniform(0, 2 * math.pi)
        r0 = r * rnd.uniform(0.9, 1.5)
        r1 = r0 + r * rnd.uniform(0.6, 3.2)
        warm = math.cos(a - 0.6) > 0
        color = (255, 190, 110) if warm else (140, 180, 255)
        d.line([(cx + r0 * math.cos(a), cy + r0 * math.sin(a)), (cx + r1 * math.cos(a), cy + r1 * math.sin(a))],
               fill=color + (rnd.randint(25, 85),), width=rnd.choice((1, 2, 2, 3)))
    im = Image.alpha_composite(im, lines.filter(ImageFilter.GaussianBlur(0.8)))
    ring = Image.new("RGBA", size)
    d = ImageDraw.Draw(ring)
    for k, a in ((0.82, 200), (1.12, 90)):
        d.ellipse((cx - r * k, cy - r * k, cx + r * k, cy + r * k), outline=(255, 220, 150, a), width=max(3, r // 60))
    im = Image.alpha_composite(im, ring.filter(ImageFilter.GaussianBlur(5)))
    im = Image.alpha_composite(im, ring.filter(ImageFilter.GaussianBlur(1)))
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(w * h // 9000):
        x, y, s = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(0.8, 2.4)
        d.ellipse((x - s, y - s, x + s, y + s), fill=(255, 230, 190, rnd.randint(40, 150)))
    return im


def with_logo(im, width, cy):
    logo = Image.open(os.path.join(BUILDER, "logo.png")).convert("RGBA")
    logo = logo.resize((width, logo.height * width // logo.width), Image.LANCZOS)
    im.alpha_composite(logo, ((im.width - width) // 2, cy - logo.height // 2))
    return im


def save(im, name):
    im.convert("RGB").save(os.path.join(OUT, name), quality=90)


if __name__ == "__main__":
    save(with_logo(scene(600, 900, 300, 400, 200, 3), 540, 400), "steam_portrait.jpg")
    save(with_logo(scene(920, 430, 460, 215, 150, 4), 640, 215), "steam_wide.jpg")
    save(scene(1920, 620, 1380, 300, 230, 5), "steam_hero.jpg")  # (Steam lays the logo over its left part)
    Image.open(os.path.join(BUILDER, "logo.png")).save(os.path.join(OUT, "steam_logo.png"))
