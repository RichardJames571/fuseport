#!/usr/bin/env python3
"""Draws the builder window's pictures (all original, nothing from the game): the background, the logo and the
window icon, into builder/gui/. Run again after changing them (the pictures are kept in the repository).

    python3 tools/make_builder_art.py
"""
import math
import os
import random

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
    rnd = random.Random(7)
    im = Image.new("RGBA", (w, h), (9, 12, 26, 255))
    # a vertical shade, lighter at the top
    shade = Image.new("RGBA", (w, h))
    sd = ImageDraw.Draw(shade)
    for y in range(h):
        t = y / h
        sd.line([(0, y), (w, y)], fill=(18, 24, 48, int(150 * (1 - t))))
    im = Image.alpha_composite(im, shade)
    # energy: a big warm light at the right, a cool one at the top left
    im = Image.alpha_composite(im, glow((w, h), int(w * 0.86), int(h * 0.62), 360, (255, 112, 24), 150))
    im = Image.alpha_composite(im, glow((w, h), int(w * 0.92), int(h * 0.58), 150, (255, 196, 64), 150))
    im = Image.alpha_composite(im, glow((w, h), int(w * 0.10), int(h * 0.05), 380, (40, 92, 255), 110))
    # speed lines out of the warm light
    lines = Image.new("RGBA", (w, h))
    ld = ImageDraw.Draw(lines)
    cx, cy = w * 0.88, h * 0.6
    for _ in range(150):
        a = rnd.uniform(0, 2 * math.pi)
        r0 = rnd.uniform(120, 260)
        r1 = r0 + rnd.uniform(140, 520)
        width = rnd.choice((1, 1, 2, 2, 3))
        alpha = rnd.randint(18, 60)
        ld.line([(cx + r0 * math.cos(a), cy + r0 * math.sin(a)), (cx + r1 * math.cos(a), cy + r1 * math.sin(a))],
                fill=(255, 190, 110, alpha), width=width)
    im = Image.alpha_composite(im, lines.filter(ImageFilter.GaussianBlur(0.8)))
    # a ring of light around it
    ring = Image.new("RGBA", (w, h))
    rd = ImageDraw.Draw(ring)
    for r, a in ((210, 70), (300, 35)):
        rd.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 210, 140, a), width=3)
    im = Image.alpha_composite(im, ring.filter(ImageFilter.GaussianBlur(2.5)))
    # sparks
    sp = Image.new("RGBA", (w, h))
    spd = ImageDraw.Draw(sp)
    for _ in range(90):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        s = rnd.uniform(0.8, 2.2)
        spd.ellipse((x - s, y - s, x + s, y + s), fill=(255, 230, 190, rnd.randint(30, 120)))
    im = Image.alpha_composite(im, sp)
    # the left side darker, where the text is
    veil = Image.new("RGBA", (w, h))
    vd = ImageDraw.Draw(veil)
    for x in range(w):
        t = max(0.0, 1 - x / (w * 0.62))
        vd.line([(x, 0), (x, h)], fill=(8, 10, 22, int(170 * t ** 1.4)))
    im = Image.alpha_composite(im, veil)
    # fine grain
    noise = Image.effect_noise((w, h), 18).convert("L")
    grain = Image.merge("RGBA", (noise, noise, noise, Image.new("L", (w, h), 10)))
    im = Image.alpha_composite(im, grain)
    im.convert("RGB").save(os.path.join(OUT, "bg.jpg"), quality=90)


def logo():
    font = ImageFont.truetype(os.path.join(FONTS, "InterDisplay-BlackItalic.otf"), 150)
    text = "FUSEPORT"
    l, t, r, b = font.getbbox(text)
    pad = 40
    w, h = r - l + pad * 2, b - t + pad * 2
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((pad - l, pad - t), text, font=font, fill=255)
    # the fill: yellow at the top to orange to red at the bottom
    grad = Image.new("RGBA", (w, h))
    gd = ImageDraw.Draw(grad)
    stops = [(0.0, (255, 236, 120)), (0.45, (255, 168, 36)), (1.0, (232, 64, 20))]
    for y in range(h):
        t_ = min(1.0, max(0.0, (y - pad) / max(1, h - 2 * pad)))
        for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
            if p0 <= t_ <= p1:
                k = (t_ - p0) / (p1 - p0)
                c = tuple(int(c0[i] + (c1[i] - c0[i]) * k) for i in range(3))
                break
        gd.line([(0, y), (w, y)], fill=c + (255,))
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    # outer glow, dark outline, then the fill
    glow_ = Image.new("RGBA", (w, h), (255, 120, 20, 0))
    glow_.putalpha(mask.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(14)).point(lambda v: v * 0.55))
    out = Image.alpha_composite(out, glow_)
    outline = Image.new("RGBA", (w, h), (20, 10, 30, 0))
    outline.putalpha(mask.filter(ImageFilter.MaxFilter(11)))
    out = Image.alpha_composite(out, outline)
    fill = grad.copy()
    fill.putalpha(mask)
    out = Image.alpha_composite(out, fill)
    # a shine across the top half
    shine = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    sm = Image.new("L", (w, h), 0)
    ImageDraw.Draw(sm).rectangle((0, 0, w, pad + (b - t) * 0.42), fill=70)
    from PIL import ImageChops
    shine.putalpha(ImageChops.multiply(sm, mask))
    out = Image.alpha_composite(out, shine)
    out = out.crop(out.getbbox())
    out.save(os.path.join(OUT, "logo.png"))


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
