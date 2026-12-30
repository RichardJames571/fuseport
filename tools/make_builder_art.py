#!/usr/bin/env python3
"""Draws the builder window's pictures (all original, nothing from the game): the background, the logo and the
window icon, into builder/gui/. Run again after changing them (the pictures are kept in the repository).

    python3 tools/make_builder_art.py
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "builder", "gui")
FONTS = os.path.join(OUT, "fonts")


def glow(size, cx, cy, r, color, alpha):
    """a soft round light"""
    im = Image.new("RGBA", size, color + (0,))
    d = ImageDraw.Draw(im)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color + (alpha,))
    return im.filter(ImageFilter.GaussianBlur(r * 0.55))


def background(w=1280, h=800):
    """what is behind the panel: a near-black red with wide rays and rings, from the side the gold disc is on (the
    disc itself is drawn by builder.rcss, so it stays round at any window size)"""
    k = 2
    im = Image.new("RGB", (w * k, h * k), (30, 12, 15))
    cx, cy = -160 * k, h * k * 0.5
    rays = Image.new("L", im.size, 0)
    d = ImageDraw.Draw(rays)
    far = 2000 * k
    for i in range(0, 72, 2):
        a0, a1 = (math.radians(i * 5 + o) for o in (0, 2.5))
        d.polygon([(cx, cy), (cx + far * math.cos(a0), cy + far * math.sin(a0)),
                   (cx + far * math.cos(a1), cy + far * math.sin(a1))], fill=70)
    for r, width in ((760, 26), (960, 8), (1130, 40), (1330, 10)):
        d.ellipse([cx - r * k, cy - r * k, cx + r * k, cy + r * k], outline=120, width=width * k)
    im.paste((86, 18, 24), mask=rays)
    im = im.resize((w, h), Image.LANCZOS)
    # darker to the right and at the bottom
    shade = Image.new("L", (w, h))
    shade.putdata([int(170 * min(1.0, 0.75 * x / w + 0.35 * y / h)) for y in range(h) for x in range(w)])
    im.paste((12, 8, 10), mask=shade)
    im.save(os.path.join(OUT, "bg.jpg"), quality=90)


def star(d, cx, cy, r, turn, fill, inner=0.46):
    d.polygon([(cx + q * math.cos(a), cy + q * math.sin(a))
               for i in range(10) for a in (math.radians(turn + i * 36),) for q in (r if i % 2 == 0 else r * inner,)],
              fill=fill)


def logo(w=960, h=400):
    """the name in white with a dark edge over a red star, as the port's menu has its title"""
    k = 2
    im = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy = 196 * k, 214 * k
    for r, c in ((212, (255, 255, 255, 255)), (190, (255, 196, 32, 255)), (172, (222, 24, 34, 255))):
        star(d, cx, cy, r * k, -100, c)
    font = ImageFont.truetype(os.path.join(FONTS, "InterDisplay-BlackItalic.otf"), 164 * k)
    l, t, r, b = font.getbbox("FUSEPORT", stroke_width=13 * k)
    d.text((w * k - r - 4 * k, 226 * k - (t + b) / 2), "FUSEPORT", font=font, fill=(255, 255, 255, 255),
           stroke_width=13 * k, stroke_fill=(16, 12, 14, 255))
    # (kept small: the window draws it at about 240 points wide, and has no mipmaps)
    im = im.resize((w, h), Image.LANCZOS)
    im = im.crop(im.getbbox())
    im = im.resize((720, round(im.height * 720 / im.width)), Image.LANCZOS)
    im.save(os.path.join(OUT, "logo.png"), optimize=True)
    print("logo.png", im.size)


def icon():
    s = 256
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((8, 8, s - 8, s - 8), radius=56, fill=(24, 20, 44, 255))
    im = Image.alpha_composite(im, glow((s, s), 170, 170, 120, (255, 120, 24), 200))
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle((8, 8, s - 8, s - 8), radius=56, fill=255)
    im.putalpha(mask)
    font = ImageFont.truetype(os.path.join(FONTS, "InterDisplay-BlackItalic.otf"), 190)
    d = ImageDraw.Draw(im)
    l, t, r, b = font.getbbox("F")
    x, y = (s - (r - l)) / 2 - l, (s - (b - t)) / 2 - t
    d.text((x + 4, y + 6), "F", font=font, fill=(10, 6, 20, 200))
    d.text((x, y), "F", font=font, fill=(255, 214, 90, 255))
    im.save(os.path.join(OUT, "icon.png"))


if __name__ == "__main__":
    background()
    logo()
    icon()
    print("builder art written to", os.path.normpath(OUT))
