#!/usr/bin/env python3
"""Draws the on-screen key prompts the profile's "image" rules show (profiles/<title id>/ui/).

In battle, under the radar: the key that shows both teams ("C" on a keyboard, the left trigger on a gamepad, named
as that kind of pad names it) and what it does. Drawn from scratch with a free font (the font the redrawn text
uses) and the shoulder-key shape of tools/make_glyphs.py; no game image is read.

On the title screen: a centred "Press [key] to start" banner, START named as each kind of input names it
(Enter on a keyboard, the runtime's START key; Menu on an Xbox pad, OPTIONS on a PlayStation one, + on a Nintendo
one), drawn the same way.

Beside the game's Back button (bottom left of its menus): the word "Back" (and its French, German, Italian and
Spanish words, for those languages).

On the Results page of playing together: its heading, which the game leaves empty.

Usage: tools/make_prompts.py
"""
import math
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
    "teams_xbox.png": ("LB", "Teams"),
    "teams_playstation.png": ("L1", "Teams"),
    "teams_nintendo.png": ("ZL", "Teams"),
}

# (the key is found by its place: the letter a keyboard's layout can have there instead, and a key without one for
# any other character; the profile's "key C" picks the picture)
KEYS = {"teams_key%s.png" % (c.lower() if c != " " else "blank"): (c, "Teams") for c in " ABDEFGHIJKLMNOPQRSTUVWXYZ"}

START_H = 18  # the title screen's banner: height on the top screen
START = {  # file -> key kind
    "press_start_key.png": "key",
    "press_start_xbox.png": "xbox",
    "press_start_playstation.png": "playstation",
    "press_start_nintendo.png": "nintendo",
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
    # (every language on the English word's line: an accent or a descender does not move it)
    _, rt, _, rh = text_size(probe, "Teams", f_act)
    d.text((tx - al, (h - rh) / 2 - rt), action, font=f_act, fill=(255, 255, 255, 255),
           stroke_width=int(h * 0.07), stroke_fill=(20, 20, 30, 255))
    return im.resize((max(1, w // SS), H * UP), Image.LANCZOS)


def small(im):  # the same picture with a palette of 64 colours: a fifth of the file
    return im.quantize(64, method=Image.Quantize.FASTOCTREE, kmeans=4, dither=Image.Dither.NONE)


def start_key(d, kind, x0, h, f_key):
    """Draws the START key at x0 (left edge), centred in a banner h tall; returns its right edge."""
    m = h * 0.14
    y0, y1 = m, h - m
    kh = y1 - y0
    i = kh * 0.11
    white, face = (255, 255, 255, 255), (60, 62, 70, 255)
    if kind in ("xbox", "nintendo"):  # a small round face button
        x1 = x0 + kh
        d.ellipse([x0, y0, x1, y1], fill=white)
        d.ellipse([x0 + i, y0 + i, x1 - i, y1 - i], fill=face)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if kind == "xbox":  # Menu: three horizontal lines
            lw, lh = kh * 0.40, kh * 0.075
            for dy in (-kh * 0.15, 0, kh * 0.15):
                d.rounded_rectangle([cx - lw / 2, cy + dy - lh / 2, cx + lw / 2, cy + dy + lh / 2], radius=lh / 2,
                                    fill=white)
        else:  # +
            a, b = kh * 0.24, kh * 0.065
            d.rounded_rectangle([cx - a, cy - b, cx + a, cy + b], radius=b, fill=white)
            d.rounded_rectangle([cx - b, cy - a, cx + b, cy + a], radius=b, fill=white)
        return x1
    label = "Enter" if kind == "key" else "OPTIONS"
    l, t, tw, th = text_size(d, label, f_key)
    x1 = x0 + max(kh, tw + kh * 0.7)
    r = kh * 0.2 if kind == "key" else kh / 2  # a keyboard key; the PlayStation's OPTIONS key is a pill
    d.rounded_rectangle([x0, y0, x1, y1], radius=r, fill=white)
    d.rounded_rectangle([x0 + i, y0 + i, x1 - i, y1 - i], radius=max(1, r - i), fill=face)
    d.text(((x0 + x1 - tw) / 2 - l, (y0 + y1 - th) / 2 - t), label, font=f_key, fill=white)
    return x1


# the other languages' words (pictures <name>_<language>.png, used while the game runs in that language): the battle
# prompt's action (German keeps "Teams") and the title banner's two parts around the key
TEAMS = {"fr": "\u00c9quipes", "it": "Squadre", "es": "Equipos"}
START_WORDS = {"de": ("Dr\u00fccke", "zum Starten"), "fr": ("Appuie sur", "pour commencer"),
               "it": ("Premi", "per iniziare"), "es": ("Pulsa", "para empezar")}


def press_start(kind, words=("Press", "to start")):
    k = UP * SS
    h = START_H * k
    f_txt = ImageFont.truetype(FONT, int(h * 0.56))
    f_key = ImageFont.truetype(FONT, int(h * (0.36 if kind == "playstation" else 0.42)))
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    sizes = [text_size(probe, s, f_txt) for s in words]
    gap, pad = h * 0.22, h * 0.5
    # measured by drawing the key once on a scratch image
    kw = start_key(ImageDraw.Draw(Image.new("RGBA", (4 * h, h))), kind, 0, h, f_key)
    w = int(pad + sizes[0][2] + gap + kw + gap + sizes[1][2] + pad)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=h / 2, fill=(10, 12, 20, 165))
    stroke = dict(font=f_txt, fill=(255, 255, 255, 255), stroke_width=int(h * 0.07), stroke_fill=(20, 20, 30, 255))
    # the words sit on one baseline (that of "Press", in every language), so "to start" lines up with it
    _, pt, _, ph = text_size(probe, "Press", f_txt)
    y = (h - ph) / 2 - pt
    x = pad
    d.text((x - sizes[0][0], y), words[0], **stroke)
    x = start_key(d, kind, x + sizes[0][2] + gap, h, f_key) + gap
    d.text((x - sizes[1][0], y), words[1], **stroke)
    return im.resize((max(1, w // SS), START_H * UP), Image.LANCZOS)


def label(text, h_px=13):
    """A word beside one of the game's own buttons (on the bottom screen): white with a dark outline, as the game's
    own labels, h_px bottom-screen pixels tall."""
    k = UP * SS
    h = int(h_px * k)
    f = ImageFont.truetype(FONT, int(h * 0.78))
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    l, t, tw, th = text_size(probe, text, f)
    sw = int(h * 0.11)
    w = int(tw + 2 * sw + h * 0.1)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    _, rt, _, rh = text_size(probe, "Back", f)  # (every language on the English word's line)
    d.text((sw - l, (h - rh) / 2 - rt), text, font=f, fill=(255, 255, 255, 255), stroke_width=sw,
           stroke_fill=(20, 20, 30, 255))
    return im.resize((max(1, w // SS), h_px * UP), Image.LANCZOS)


LABELS = {"back_label.png": "Back"}  # next to the game's Back button (bottom left of its menus)
# (the other languages' words: <name>_<language>.png, used instead while the game runs in that language, by the
# profile's "language" rule's file names)
LABELS.update({"back_label_de.png": "Zur\u00fcck", "back_label_fr.png": "Retour", "back_label_es.png": "Atr\u00e1s",
               "back_label_it.png": "Indietro"})


def radar_ring(px=384):
    """The battle radar's rim: a thin gold ring with a dark band inside it and a soft shadow outside, the same as the
    round field map's (frontend.cpp). The radar's own edge is at 1 / 1.14 of the picture's half."""
    im = Image.new("RGBA", (px, px))
    at = im.load()
    unit = px / 2 / 1.14
    mix = lambda a, b, t: a + (b - a) * min(1.0, max(0.0, t))
    for y in range(px):
        for x in range(px):
            q = math.hypot(x + 0.5 - px / 2, y + 0.5 - px / 2) / unit  # (1: the radar's edge)
            low = math.hypot(x + 0.5 - px / 2, y + 0.5 - px / 2 - 0.03 * unit) / unit
            band = mix(0, 0.62, (q - 0.80) / 0.14)
            shadow = mix(0.42, 0, (low - 1.02) / 0.09)
            dark = band if q < 1 else shadow
            edge = 0.008
            gold = min(1.0, max(0.0, (q - 0.985) / edge)) * min(1.0, max(0.0, (1.035 - q) / edge))
            t = (q - 0.985) / 0.05
            alpha = gold + dark * (1 - gold)
            if alpha <= 0:
                continue
            c = [mix(g0, g1, t) * gold + d * dark * (1 - gold) for g0, g1, d in ((255, 245, 10), (204, 158, 8), (61, 26, 10))]
            at[x, y] = tuple(round(v / alpha) for v in c) + (round(alpha * 255),)
    return im
# the Results page of playing together: the game leaves its heading empty beside the red star; this one looks as its others do
# (the first letter white on the star, the rest dark grey with a white edge; the letters' height, places and gaps measured on
# "Rematch Menu")
TITLES = {"results_title.png": "Results", "results_title_de.png": "Ergebnisse", "results_title_fr.png": "R\u00e9sultats",
          "results_title_es.png": "Resultados", "results_title_it.png": "Risultati"}


def title(text, w=150, h=26, cap=14.4, gap=1.1):
    """w x h top-screen pixels, the letters `cap` tall with their feet 7 above the lower edge"""
    k = UP * SS
    f = ImageFont.truetype(FONT, int(cap * k / 0.73))
    im = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    edge = int(1.3 * k)
    x, at = 2.5 * k, []
    for c in text:
        at.append((x - d.textbbox((0, 0), c, font=f)[0], c))
        x = at[-1][0] + d.textlength(c, font=f) + gap * k
    for i, (x, c) in enumerate(at[1:]):  # (all the edges first: none over the letter before it)
        d.text((x, (h - 7) * k), c, font=f, anchor="ls", fill="white", stroke_width=edge, stroke_fill="white")
    for i, (x, c) in enumerate(at):
        d.text((x, (h - 7) * k), c, font=f, anchor="ls", fill=(60, 60, 60, 255) if i else "white")
    return im.resize((w * UP, h * UP), Image.LANCZOS)


def main():
    os.makedirs(OUT, exist_ok=True)
    radar_ring().save(os.path.join(OUT, "radar_ring.png"), optimize=True)
    for name, text in TITLES.items():
        title(text).save(os.path.join(OUT, name), optimize=True)
    for name, text in LABELS.items():
        im = label(text)
        im.save(os.path.join(OUT, name))
        print(name, "%dx%d" % im.size, "(%.1f bottom-screen pixels wide)" % (im.size[0] / UP))
    for lg, action in [("", "Teams")] + list(TEAMS.items()):
        for name, (key, _) in KEYS.items():
            small(prompt(key, action)).save(os.path.join(OUT, name.replace(".png", "_%s.png" % lg if lg else ".png")), optimize=True)
    for name, (key, action) in PROMPTS.items():
        im = prompt(key, action)
        im.save(os.path.join(OUT, name))
        print(name, "%dx%d" % im.size, "(%.1f top-screen pixels wide)" % (im.size[0] / UP))
    for name, kind in START.items():
        im = press_start(kind)
        im.save(os.path.join(OUT, name))
        print(name, "%dx%d" % im.size, "(%.1f top-screen pixels wide)" % (im.size[0] / UP))
    for lg, action in TEAMS.items():
        for name, (key, _) in PROMPTS.items():
            n = name.replace(".png", "_%s.png" % lg)
            im = prompt(key, action)
            im.save(os.path.join(OUT, n))
            print(n, "%dx%d" % im.size)
    for lg, words in START_WORDS.items():
        for name, kind in START.items():
            n = name.replace(".png", "_%s.png" % lg)
            im = press_start(kind, words)
            im.save(os.path.join(OUT, n))
            print(n, "%dx%d" % im.size)


if __name__ == "__main__":
    main()
