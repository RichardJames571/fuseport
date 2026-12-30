#!/usr/bin/env python3
"""Draws the button prompt images for the devices whose buttons are not named as the 3DS's: controllers and the keyboard.

The port shows these in place of the game's own L / R / X ... icons (in its sentences too, which name buttons only by
these icons) while a gamepad of that kind, or the keyboard, is in use (profiles/<title id>/glyphs/<kind>/). Everything here is
drawn from scratch: shapes and a free font. No game image is read. File names carry the hash a texture dump gives the icon they stand in for.

Usage: tools/make_glyphs.py [font.ttf]
"""
import os
import sys
from PIL import Image, ImageDraw, ImageFont

FONT = sys.argv[1] if len(sys.argv) > 1 else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
OUT = os.environ.get("GLYPHS_OUT") or os.path.join(os.path.dirname(__file__), "..", "profiles", "00040000001aa900", "glyphs")
UP = 4  # times the game's texture size
SS = 4  # drawn larger still, then reduced (smooth edges)

# name of the dumped texture -> (style, box in game texels (x0, y0, x1, y1), the 3DS button it shows)
ICONS = {
    "tex1_32x32_1F6A25C4E694F163_13": ("key", (0, 0, 23, 22), "R"),
    "tex1_32x32_A893B92745F0923B_13": ("key", (0, 0, 23, 22), "L"),
    "tex1_32x32_D9402A2DA834BE24_4": ("smallkey", (0, 0, 17, 17), "R"),
    "tex1_16x16_C36153D1AE809AEB_13": ("round", (0, 0, 16, 16), "X"),
    "tex1_32x32_81436203D44AA251_4": ("disc", (0.25, 2.25, 26.75, 28.75), "B"),    # the game's "back" arrow (its box shows less than 28 of its width)
    "tex1_32x32_17D994CCFF028EB6_4": ("blank", (0, 0, 0, 0), "B"),  # the little ball behind it: its red shadow stuck out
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
# (the same HUD pictures with another language's words: French, Spanish, Italian; the German game has the English ones)
for other in ("366AB329E619F028", "89ADC3B1225A72C5", "96D6D176A3E9679B"):
    PATCHES["tex1_512x256_%s_0" % other] = PATCHES["tex1_512x256_6CAACFB5890D0BA3_0"]
DARK = {"tex1_64x16_AA1B7557F7A64328_13"}  # (START while it cannot be pressed)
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
    # (a Nintendo pad has the 3DS's own buttons, played as on a 3DS: only START has another name, the game's icons
    # stay for the rest)
    "nintendo": {"START": "+"},
    # the runtime's keys (frontend.cpp, poll_input_devices), each drawn as a key cap. The runtime reads them by their
    # place on the keyboard; the letter there depends on the keyboard's layout: KEYS
    "keyboard": {"START": "Enter", "STICK": "ARROWS"},
}
# the keys with letters: 3DS button -> what its key can have, by the keyboard's layout: any letter, and the other
# characters some layouts have there (Dvorak ' , ; the French bepo's accents, the Turkish F's o). Each goes into its own
# folder, keyboard/<button>_<letter> (another character: its code, u00e9), and the runtime takes the one the layout says
# (frontend.cpp, key_name); one without a folder leaves the game's own icon.
KEYS = {b: list("ABCDEFGHIJKLMNOPQRSTUVWXYZ") + list(more) for b, more in
        (("A", "\u00d6"), ("B", ";\u00c0"), ("X", ""), ("Y", ""), ("L", "'"), ("R", ",\u00c9"))}
# (up, left, down, right: US and the like, Dvorak, Colemak, Workman, bepo, Turkish F)
KEYS["DPAD"] = ["IJKL", "CHTN", "UNEI", "UNEO", "DTSR", "NKML"]


def key_name(k):
    return "".join(c.lower() if "A" <= c <= "Z" else "u%04x" % ord(c.lower()) for c in k)


def save(im, path, small):  # small: with a palette of 64 colours, a third of the file (there are many of them)
    if small:
        im = im.quantize(64, method=Image.Quantize.FASTOCTREE, kmeans=4, dither=Image.Dither.NONE)
    im.save(path, optimize=small)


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
    if style == "blank":  # nothing: a piece of the game's that would show behind an icon of ours
        return Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    if style == "key":  # white frame, dark face
        d.rounded_rectangle([x0, y0, x1 - 1, y1 - 1], radius=h * 0.16, fill=(255, 255, 255, 255))
        m = h * 0.10
        d.rounded_rectangle([x0 + m, y0 + m, x1 - 1 - m, y1 - 1 - m], radius=h * 0.10, fill=(64, 64, 64, 255))
        wide = len(label) > 1  # two letters (LB, R1): use the face's full width, they read small otherwise
        inner = (x0 + m * (1.3 if wide else 2.0), y0 + m * (1.8 if wide else 2.2), x1 - m * (1.3 if wide else 2.0), y1 - m * (1.8 if wide else 2.2))
        fit_text(d, inner, label, (255, 255, 255, 255), h * (0.7 if wide else 0.62))
    elif style in ("cap", "dimcap"):  # a keyboard's key: dark rim, white frame, dark face; greys while it does nothing
        white, face = ((255, 255, 255, 255), (60, 62, 70, 255)) if style == "cap" else ((150, 150, 150, 255), (52, 52, 52, 255))

        def cap(x0, y0, x1, y1, rim, frame):
            c = min(x1 - x0, y1 - y0)
            d.rounded_rectangle([x0, y0, x1 - 1, y1 - 1], radius=c * 0.2, fill=(20, 20, 20, 255))
            d.rounded_rectangle([x0 + rim, y0 + rim, x1 - 1 - rim, y1 - 1 - rim], radius=c * 0.17, fill=white)
            m = rim + frame
            d.rounded_rectangle([x0 + m, y0 + m, x1 - 1 - m, y1 - 1 - m], radius=c * 0.1, fill=face)
        if label == "ARROWS" or label in KEYS["DPAD"]:  # four keys: one over three
            kw, kh = w / 3, min(h / 2, w / 3 * 1.35)
            top = y0 + (h - 2 * kh) / 2
            for i, (cx, cy) in enumerate(((1, 0), (0, 1), (1, 1), (2, 1))):  # up, left, down, right
                a, b = x0 + cx * kw, top + cy * kh
                cap(a, b, a + kw, b + kh, kw * 0.05, kw * 0.07)
                mx, my, r = a + kw / 2, b + kh / 2, kw * 0.27
                if label != "ARROWS":
                    fit_text(d, (a + kw * 0.15, b + kh * 0.15, a + kw * 0.85, b + kh * 0.85), label[i], white, kh * 0.62)
                else:
                    dx, dy = ((0, -1), (-1, 0), (0, 1), (1, 0))[i]
                    d.polygon([(mx + dx * r, my + dy * r), (mx - dx * r * 0.7 - dy * r, my - dy * r * 0.7 - dx * r),
                               (mx - dx * r * 0.7 + dy * r, my - dy * r * 0.7 + dx * r)], fill=white)
        else:
            if len(label) == 1 and w > h * 1.2:  # (one letter in a wide box: a square key in its middle)
                x0, x1 = x0 + (w - h) // 2, x0 + (w + h) // 2
            cap(x0, y0, x1, y1, h * 0.05, h * 0.08)
            m = h * (0.2 if len(label) == 1 else 0.17)
            fit_text(d, (x0 + m, y0 + m, x1 - m, y1 - m), label, white, h * 0.72)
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
        fit_text(d, inner, label, (245, 245, 245, 255), h * (1.2 if label == "+" else 0.62))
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
        fit_text(d, inner, label, (30, 20, 10, 255), h * (1.2 if label == "+" else 0.62))
    else:  # round: a dark blue disc
        d.ellipse([x0, y0, x1 - 1, y1 - 1], fill=(0, 64, 113, 255))
        m = h * 0.24
        inner = (x0 + m, y0 + m, x1 - m, y1 - m)
        if is_shape:
            shape(d, inner, label, (221, 255, 255, 255), max(1, int(h * 0.09)))
        else:
            fit_text(d, inner, label, (221, 255, 255, 255), h * 0.7)
    return im.resize((tw * up, th * up), Image.LANCZOS)


def icons_list():
    """icons.txt: where the game shows its buttons and in which style, for the runtime, which draws the picture itself
    when the player changed a control (3dsrecomp runtime/keyart.cpp)."""
    with open(os.path.join(OUT, "icons.txt"), "w", newline="\n") as f:
        f.write("# texture[@part], style, box in its texels (x0 y0 x1 y1), the 3DS's button, dim: it cannot be used then\n")
        for name, (style, box, button) in ICONS.items():
            f.write("%s %s %g %g %g %g %s%s\n" % ((name, style) + tuple(box) + (button, " dim" if style == "dimdisc" or name in DARK else "")))
        hud = list(PATCHES)
        for style, (x, y, w, h), button, *inset in PATCHES[hud[0]]:
            l, t, r, b = inset[0] if inset else (0, 0, 0, 0)
            f.write("%s@%d,%d,%d,%d %s %g %g %g %g %s\n" % (hud[0].replace("_0", "+_0") if hud[0].endswith("_0") else hud[0], x, y, w, h, style, l, t, w - r, h - b, button))


def main():
    sets = list(LABELS.items()) + [("keyboard/%s_%s" % (b.lower(), key_name(k)), {b: k}) for b, ks in KEYS.items() for k in ks]
    # the folders hold only what this script draws: pictures left from an icon taken off the lists above would still
    # replace the game's texture, so they go first (and the letter folders that are not drawn any more, whole)
    for kind in LABELS:
        os.makedirs(os.path.join(OUT, kind), exist_ok=True)
    for kind in [k for k in LABELS] + ["keyboard/" + d for d in sorted(os.listdir(os.path.join(OUT, "keyboard")))
                                       if os.path.isdir(os.path.join(OUT, "keyboard", d))]:
        for f in os.listdir(os.path.join(OUT, kind)):
            if f.endswith(".png"):
                os.remove(os.path.join(OUT, kind, f))
        if kind not in dict(sets) and not os.listdir(os.path.join(OUT, kind)):
            os.rmdir(os.path.join(OUT, kind))
    for kind, labels in sets:
        os.makedirs(os.path.join(OUT, kind), exist_ok=True)
        letter = kind.startswith("keyboard/")
        for name, (style, box, button) in ICONS.items():
            if button not in labels:
                continue
            if kind.startswith("keyboard") and style != "blank":
                style = "dimcap" if style == "dimdisc" or name in DARK else "cap"
            tw, th = [int(v) for v in name.split("_")[1].split("x")]
            save(draw(style, box, labels[button], tw, th), os.path.join(OUT, kind, name + ".png"), letter)
        patches = PATCHES
        if letter:  # (one file for the HUD pictures of all the languages, "+": see same.txt)
            hud = list(PATCHES)
            assert all(PATCHES[n] is PATCHES[hud[0]] for n in hud)
            patches = {hud[0].replace("_0", "+_0") if hud[0].endswith("_0") else hud[0]: PATCHES[hud[0]]}
        for name, items in patches.items():
            for style, (x, y, w, h), button, *inset in items:
                if button not in labels:
                    continue
                if letter:
                    style = "cap"
                l, t, r, b = inset[0] if inset else (0, 0, 0, 0)  # (the game shows a little less than the box)
                img = draw(style, (l, t, w - r, h - b), labels[button], w, h, PATCH_UP)
                save(img, os.path.join(OUT, kind, "%s@%d,%d,%d,%d.png" % (name, x, y, w, h)), letter)
    with open(os.path.join(OUT, "same.txt"), "w", newline="\n") as f:  # (the textures a picture "<hash>+" is for)
        f.write(" ".join(n.split("_")[2] for n in PATCHES) + "\n")
    icons_list()
    print("glyphs written to", os.path.normpath(OUT))


if __name__ == "__main__":
    main()
