#!/usr/bin/env python3
"""Draws the button prompt images for controllers other than the 3DS's own buttons.

The port shows these in place of the game's own L / R / X ... icons when a gamepad of that kind is connected
(profiles/<title id>/glyphs/<kind>/). Everything here is drawn from scratch: shapes and a free font. No game
image is read. File names carry the hash a texture dump gives the icon they stand in for.

Usage: tools/make_glyphs.py [font.ttf]
"""
import os
import sys
from PIL import Image, ImageDraw, ImageFont

FONT = sys.argv[1] if len(sys.argv) > 1 else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
OUT = os.path.join(os.path.dirname(__file__), "..", "profiles", "00040000001aa900", "glyphs")
UP = 4  # times the game's texture size
SS = 4  # drawn larger still, then reduced (smooth edges)

# name of the dumped texture -> (style, box in game texels (x0, y0, x1, y1), the 3DS button it shows)
ICONS = {
    "tex1_32x32_1F6A25C4E694F163_13": ("key", (0, 0, 23, 22), "R"),
    "tex1_32x32_A893B92745F0923B_13": ("key", (0, 0, 23, 22), "L"),
    "tex1_32x32_D9402A2DA834BE24_4": ("smallkey", (0, 0, 17, 17), "R"),
    "tex1_16x16_C36153D1AE809AEB_13": ("round", (0, 0, 16, 16), "X"),
    "tex1_32x32_81436203D44AA251_4": ("disc", (0, 2, 28, 30), "B"),    # the game's "back" arrow
    # character creation (and other menus): the shoulder keys, X, the hexagon A and the START box
    "tex1_32x32_280ED49F58304F20_4": ("smallkey", (0, 0, 17, 17), "L"),
    "tex1_32x32_2E9E2BFDA625F156_4": ("smallkey", (0, 0, 17, 17), "R"),
    "tex1_32x32_B9EF05FE795205DC_13": ("key", (0, 0, 23, 22), "R"),
    "tex1_32x32_C7FE073C4F78A8D1_13": ("key", (0, 0, 23, 22), "L"),
    "tex1_16x16_76A53476B165E024_13": ("disc", (0, 0, 16, 16), "X"),
    "tex1_64x16_2BEF2D074E1C0B08_13": ("label", (0, 0, 50, 15), "START"),
    # the button icons the game writes into its text ("Press and hold [X] to ..."), by their place in the icon list
    "tex1_32x32_000AD11F5BFB3420_4": ("disc", (0, 0, 18, 17), "A"),    # 0
    "tex1_32x32_A9B92A7B0E111BD5_4": ("disc", (0, 0, 18, 17), "B"),    # 1
    "tex1_32x32_8AB238BE0E6C00A7_4": ("disc", (0, 0, 17, 17), "X"),    # 27
    "tex1_32x32_6027457D595FEB57_4": ("disc", (0, 0, 17, 17), "Y"),    # 28
    # (29, tex1_16x16_A8F6D53A8A26D3BE_4, is not a button: the star beside a recruitable enemy's level)
    "tex1_32x32_7BBD90F56200A832_4": ("disc", (1, 1, 25, 25), "A"),    # 30
    "tex1_32x32_162A285E9F073951_4": ("dpad", (0, 0, 18, 17), "DPAD"),  # 13
    "tex1_16x32_A6B2C2AE0736F1FB_4": ("stick", (0, 0, 16, 17), "STICK"),  # 17: the Circle Pad
    "tex1_64x16_55624E778CFDA66E_4": ("plate", (0, 0, 37, 12), "START"),  # 18
    # the touch buttons of the lower screen ("Sort", "Nav Settings", ...): each lit, and dark while it cannot be used
    "tex1_16x16_09D5E9332739B37F_13": ("disc", (0, 0, 16, 16), "A"),
    "tex1_16x16_25C6827CC5DB45DA_13": ("dimdisc", (0, 0, 16, 16), "A"),
    "tex1_16x16_A152EDAA1FDDA2C3_13": ("dimdisc", (0, 0, 16, 16), "X"),
    "tex1_16x16_BB9597D725276C28_13": ("disc", (0, 0, 16, 16), "Y"),
    "tex1_16x16_EA6F45457CCC83CB_13": ("dimdisc", (0, 0, 16, 16), "Y"),
    "tex1_32x32_803874F5BD257CBA_4": ("disc", (0, 0, 30, 30), "A"),
    "tex1_32x32_97611CA7CC250429_13": ("dimdisc", (0, 0, 31, 31), "A"),
    "tex1_64x64_4C5597525B4F531B_4": ("disc", (0, 0, 33, 33), "A"),
    "tex1_32x32_990EA9E7CEB5FA60_13": ("stick", (0, 0, 22, 21), "STICK"),
    "tex1_64x16_AA1B7557F7A64328_13": ("plate", (0, 0, 50, 15), "START"),
}
# icons that share one texture with other pictures: each drawn on its own, and the port puts it over that box of the
# texture (the pack's image of it, or the game's). name -> [(style, box in game texels (x, y, w, h), the 3DS button)]
PATCHES = {
    "tex1_512x256_6CAACFB5890D0BA3_0": [   # the field's HUD pictures
        ("disc", (435, 37, 28, 28), "A", (2.5, 1.5, 2.5, 3)),  # "Talk / Search / Exit" over a person or a door
        ("hex", (476, 1, 32, 20), "A"),
        ("smallkey", (257, 179, 26, 26), "R"),
    ],
}
PATCH_UP = 8  # patches go over a pack's image too, which can be larger than UP times the game's

# face button colours (the disc style)
COLOURS = {"A": (16, 140, 40), "B": (200, 30, 30), "X": (20, 90, 200), "Y": (230, 180, 20),
           "cross": (40, 110, 220), "circle": (220, 40, 50), "square": (210, 90, 190), "triangle": (30, 180, 150)}
# what each kind of gamepad calls the button the port maps to that 3DS button (the runtime's mapping: A / cross
# confirms and B / circle goes back, as in PC games; X and Y by position: the top button plays the 3DS's X)
LABELS = {
    "xbox": {"R": "RT", "L": "LT", "X": "Y", "Y": "X", "A": "A", "B": "B", "START": "MENU", "STICK": "LS",
             "DPAD": ""},
    "playstation": {"R": "R2", "L": "L2", "X": "triangle", "Y": "square", "A": "cross", "B": "circle",
                    "START": "OPTIONS", "STICK": "L", "DPAD": ""},
}


def fit_text(d, box, s, fill, max_h):
    x0, y0, x1, y1 = box
    size = int(max_h)
    while size > 4:
        f = ImageFont.truetype(FONT, size)
        l, t, r, b = d.textbbox((0, 0), s, font=f)
        if r - l <= (x1 - x0) and b - t <= (y1 - y0):
            break
        size -= 1
    d.text(((x0 + x1 - (r - l)) / 2 - l, (y0 + y1 - (b - t)) / 2 - t), s, font=f, fill=fill)


def shape(d, box, name, fill, width):
    x0, y0, x1, y1 = box
    cx, cy, r = (x0 + x1) / 2, (y0 + y1) / 2, min(x1 - x0, y1 - y0) / 2
    if name == "triangle":
        d.polygon([(cx, cy - r), (cx + r * 0.95, cy + r * 0.75), (cx - r * 0.95, cy + r * 0.75)], outline=fill, width=width)
    elif name == "square":
        d.rectangle([cx - r * 0.8, cy - r * 0.8, cx + r * 0.8, cy + r * 0.8], outline=fill, width=width)
    elif name == "circle":
        d.ellipse([cx - r * 0.9, cy - r * 0.9, cx + r * 0.9, cy + r * 0.9], outline=fill, width=width)
    elif name == "cross":
        d.line([cx - r * 0.8, cy - r * 0.8, cx + r * 0.8, cy + r * 0.8], fill=fill, width=width)
        d.line([cx - r * 0.8, cy + r * 0.8, cx + r * 0.8, cy - r * 0.8], fill=fill, width=width)


def draw(style, box, label, tw, th, up=UP):
    k = up * SS
    im = Image.new("RGBA", (tw * k, th * k), (255, 255, 255, 0) if style != "smallkey" else (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = [int(v * k) for v in box]
    w, h = x1 - x0, y1 - y0
    is_shape = label in ("triangle", "square", "circle", "cross")
    if style == "key":  # white frame, dark face
        d.rounded_rectangle([x0, y0, x1 - 1, y1 - 1], radius=h * 0.16, fill=(255, 255, 255, 255))
        m = h * 0.10
        d.rounded_rectangle([x0 + m, y0 + m, x1 - 1 - m, y1 - 1 - m], radius=h * 0.10, fill=(64, 64, 64, 255))
        wide = len(label) > 1  # two letters (LB, R1): use the face's full width, they read small otherwise
        inner = (x0 + m * (1.3 if wide else 2.0), y0 + m * (1.8 if wide else 2.2), x1 - m * (1.3 if wide else 2.0), y1 - m * (1.8 if wide else 2.2))
        fit_text(d, inner, label, (255, 255, 255, 255), h * (0.7 if wide else 0.62))
    elif style == "smallkey":  # dark rim, light frame, grey face
        d.rounded_rectangle([x0, y0, x1 - 1, y1 - 1], radius=h * 0.16, fill=(0, 0, 0, 255))
        m = h * 0.07
        d.rounded_rectangle([x0 + m, y0 + m, x1 - 1 - m, y1 - 1 - m], radius=h * 0.13, fill=(200, 200, 200, 255))
        d.rounded_rectangle([x0 + m * 2.2, y0 + m * 2.2, x1 - 1 - m * 2.2, y1 - 1 - m * 2.2], radius=h * 0.08, fill=(102, 102, 102, 255))
        inner = (x0 + m * 3.2, y0 + m * 3.6, x1 - m * 3.2, y1 - m * 3.6)
        fit_text(d, inner, label, (238, 238, 238, 255), h * 0.6)
    elif style == "ring":  # white ring with the label cut out of nothing: the game tints it
        d.ellipse([x0, y0, x1 - 1, y1 - 1], outline=(255, 255, 255, 255), width=max(1, int(h * 0.12)))
        m = h * 0.25
        inner = (x0 + m, y0 + m, x1 - m, y1 - m)
        if is_shape:
            shape(d, inner, label, (255, 255, 255, 255), max(1, int(h * 0.1)))
        else:
            fit_text(d, inner, label, (255, 255, 255, 255), h * 0.6)
    elif style == "disc":  # the pad's own colour, a white label
        d.ellipse([x0, y0, x1 - 1, y1 - 1], fill=(20, 20, 20, 255))
        m = h * 0.06
        d.ellipse([x0 + m, y0 + m, x1 - 1 - m, y1 - 1 - m], fill=COLOURS.get(label, (90, 90, 90)) + (255,))
        m = h * 0.26
        inner = (x0 + m, y0 + m, x1 - m, y1 - m)
        if is_shape:
            shape(d, inner, label, (255, 255, 255, 255), max(1, int(h * 0.1)))
        else:
            fit_text(d, inner, label, (255, 255, 255, 255), h * 0.62)
    elif style == "dimdisc":  # the disc of a button that cannot be pressed now: greys
        d.ellipse([x0, y0, x1 - 1, y1 - 1], fill=(20, 20, 20, 255))
        m = h * 0.06
        d.ellipse([x0 + m, y0 + m, x1 - 1 - m, y1 - 1 - m], fill=(62, 62, 62, 255))
        m = h * 0.26
        inner = (x0 + m, y0 + m, x1 - m, y1 - m)
        if is_shape:
            shape(d, inner, label, (170, 170, 170, 255), max(1, int(h * 0.1)))
        else:
            fit_text(d, inner, label, (170, 170, 170, 255), h * 0.62)
    elif style == "stick":  # a thumbstick from above: dark rim, grey cap, the stick's name
        d.ellipse([x0, y0, x1 - 1, y1 - 1], fill=(20, 20, 20, 255))
        m = h * 0.08
        d.ellipse([x0 + m, y0 + m, x1 - 1 - m, y1 - 1 - m], fill=(200, 200, 200, 255))
        m = h * 0.2
        d.ellipse([x0 + m, y0 + m, x1 - 1 - m, y1 - 1 - m], fill=(96, 96, 96, 255))
        m = h * 0.3
        fit_text(d, (x0 + m, y0 + m, x1 - m, y1 - m), label, (240, 240, 240, 255), h * 0.5)
    elif style == "dpad":  # a cross of four arrows' keys: dark outline, grey face
        def cross(e):
            a, b = w * 0.3 - e, w * 0.7 + e
            c, f = h * 0.3 - e, h * 0.7 + e
            return [(x0 + a, y0 - e), (x0 + b, y0 - e), (x0 + b, y0 + c), (x1 + e, y0 + c), (x1 + e, y0 + f),
                    (x0 + b, y0 + f), (x0 + b, y1 + e), (x0 + a, y1 + e), (x0 + a, y0 + f), (x0 - e, y0 + f),
                    (x0 - e, y0 + c), (x0 + a, y0 + c)]
        d.polygon(cross(-h * 0.01), fill=(20, 20, 20, 255))
        d.polygon(cross(-h * 0.1), fill=(170, 170, 170, 255))
        r = h * 0.07
        d.ellipse([x0 + w / 2 - r, y0 + h / 2 - r, x0 + w / 2 + r, y0 + h / 2 + r], fill=(110, 110, 110, 255))
    elif style == "plate":  # a grey box with a light word (the START of the game's text and lower screen)
        d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(30, 30, 30, 255))
        m = h * 0.1
        d.rectangle([x0 + m, y0 + m, x1 - 1 - m, y1 - 1 - m], fill=(120, 120, 120, 255))
        inner = (x0 + w * 0.06, y0 + h * 0.2, x1 - w * 0.06, y1 - h * 0.2)
        fit_text(d, inner, label, (245, 245, 245, 255), h * 0.62)
    elif style == "hex":  # a pink hexagon, a dark label
        m = h * 0.06
        pts = [(x0 + w * 0.22, y0 + m), (x1 - w * 0.22, y0 + m), (x1 - m, (y0 + y1) / 2), (x1 - w * 0.22, y1 - m),
               (x0 + w * 0.22, y1 - m), (x0 + m, (y0 + y1) / 2)]
        d.polygon(pts, fill=(20, 10, 20, 255))
        c = ((x0 + x1) / 2, (y0 + y1) / 2)
        inset = [(c[0] + (px - c[0]) * 0.82, c[1] + (py - c[1]) * 0.78) for px, py in pts]
        d.polygon(inset, fill=(250, 60, 150, 255))
        inner = (x0 + w * 0.3, y0 + h * 0.2, x1 - w * 0.3, y1 - h * 0.2)
        if is_shape:
            shape(d, inner, label, (20, 10, 20, 255), max(1, int(h * 0.1)))
        else:
            fit_text(d, inner, label, (20, 10, 20, 255), h * 0.7)
    elif style == "label":  # an orange box with a dark word (the game's START box)
        d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(120, 40, 0, 255))
        m = h * 0.08
        d.rectangle([x0 + m, y0 + m, x1 - 1 - m, y1 - 1 - m], fill=(255, 128, 0, 255))
        inner = (x0 + w * 0.08, y0 + h * 0.2, x1 - w * 0.08, y1 - h * 0.2)
        fit_text(d, inner, label, (30, 20, 10, 255), h * 0.62)
    else:  # round: a dark blue disc
        d.ellipse([x0, y0, x1 - 1, y1 - 1], fill=(0, 64, 113, 255))
        m = h * 0.24
        inner = (x0 + m, y0 + m, x1 - m, y1 - m)
        if is_shape:
            shape(d, inner, label, (221, 255, 255, 255), max(1, int(h * 0.09)))
        else:
            fit_text(d, inner, label, (221, 255, 255, 255), h * 0.7)
    return im.resize((tw * up, th * up), Image.LANCZOS)


def main():
    for kind, labels in LABELS.items():
        os.makedirs(os.path.join(OUT, kind), exist_ok=True)
        # the folder holds only what this script draws: pictures left from an icon taken off the lists above would
        # still replace the game's texture, so they go first
        for f in os.listdir(os.path.join(OUT, kind)):
            if f.endswith(".png"):
                os.remove(os.path.join(OUT, kind, f))
        for name, (style, box, button) in ICONS.items():
            tw, th = [int(v) for v in name.split("_")[1].split("x")]
            draw(style, box, labels[button], tw, th).save(os.path.join(OUT, kind, name + ".png"))
        for name, items in PATCHES.items():
            for style, (x, y, w, h), button, *inset in items:
                l, t, r, b = inset[0] if inset else (0, 0, 0, 0)  # (the game shows a little less than the box)
                img = draw(style, (l, t, w - r, h - b), labels[button], w, h, PATCH_UP)
                img.save(os.path.join(OUT, kind, "%s@%d,%d,%d,%d.png" % (name, x, y, w, h)))
    print("glyphs written to", os.path.normpath(OUT))


if __name__ == "__main__":
    main()
