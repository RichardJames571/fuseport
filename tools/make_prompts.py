#!/usr/bin/env python3
"""Draws the on-screen key prompts the profile's "image" rules show (profiles/<title id>/ui/).

In battle, under the radar: the key that shows both teams ("C" on a keyboard, the left trigger on a gamepad, named
as that kind of pad names it) and what it does. Drawn from scratch with a free font (the font the redrawn text
uses) and the shoulder-key shape of tools/make_glyphs.py; no game image is read.

Usage: tools/make_prompts.py
"""
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "fonts", "MPLUSRounded1c-800.ttf")
OUT = os.path.join(HERE, "..", "profiles", "00040000001aa900", "ui")
H = 14      # height on the top screen (of 400x240)
UP = 10     # pixels per top-screen pixel (sharp up to 4K)
SS = 4      # drawn larger still, then reduced (smooth edges)

PROMPTS = {  # file -> (key label, action)
    "teams_key.png": ("C", "Teams"),
    "teams_xbox.png": ("LT", "Teams"),
    "teams_playstation.png": ("L2", "Teams"),
    "teams_nintendo.png": ("ZL", "Teams"),
}


def text_size(d, s, f):
    l, t, r, b = d.textbbox((0, 0), s, font=f)
    return l, t, r - l, b - t


def prompt(key, action):
    k = UP * SS
    h = H * k
    f_key = ImageFont.truetype(FONT, int(h * (0.56 if len(key) > 1 else 0.62)))
    f_act = ImageFont.truetype(FONT, int(h * 0.62))
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    kw = max(h, text_size(probe, key, f_key)[2] + h * 0.55)  # the key: square, or wider for two letters
    al, at, aw, ah = text_size(probe, action, f_act)
    pad = h * 0.22
    w = int(pad + kw + h * 0.25 + aw + pad * 1.6)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # a dark pill behind it all, so it reads on any background
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=h / 2, fill=(10, 12, 20, 165))
    # the key (white frame, dark face, white label: the shoulder keys' look)
    m = h * 0.12
    x0, y0, x1, y1 = pad * 0.6, m, pad * 0.6 + kw, h - m
    kh = y1 - y0
    d.rounded_rectangle([x0, y0, x1, y1], radius=kh * 0.2, fill=(255, 255, 255, 255))
    i = kh * 0.11
    d.rounded_rectangle([x0 + i, y0 + i, x1 - i, y1 - i], radius=kh * 0.14, fill=(60, 62, 70, 255))
    l, t, tw, th = text_size(d, key, f_key)
    d.text(((x0 + x1 - tw) / 2 - l, (y0 + y1 - th) / 2 - t), key, font=f_key, fill=(255, 255, 255, 255))
    # what it does: white with a dark outline, as the game's own labels
    tx = x1 + h * 0.25
    d.text((tx - al, (h - ah) / 2 - at), action, font=f_act, fill=(255, 255, 255, 255),
           stroke_width=int(h * 0.07), stroke_fill=(20, 20, 30, 255))
    return im.resize((max(1, w // SS), H * UP), Image.LANCZOS)


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, (key, action) in PROMPTS.items():
        im = prompt(key, action)
        im.save(os.path.join(OUT, name))
        print(name, "%dx%d" % im.size, "(%.1f top-screen pixels wide)" % (im.size[0] / UP))


if __name__ == "__main__":
    main()
