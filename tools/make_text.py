#!/usr/bin/env python3
"""Draws the game's font sheets again at 4x with a free font, for sharp text without upscaling.

The game draws text one letter at a time from a few font sheets (textures holding every letter it needs in a size,
luminance + alpha). This reads the sheets from the player's own texture dump (RECOMP_TEXDUMP: only to find where
each letter sits and how its outline looks) and draws each letter again, four times larger, in the same place with a
free font (by default M PLUS Rounded 1c, SIL Open Font License). Nothing of the game's own art ends up in the
output but the letters' places, except for the few letters the free font lacks (those are the game's own, enlarged).

It also draws every letter on its own (letters.png), for the smaller text the game builds a letter at a time.
The output goes to <game folder>/text/ (the port loads every sheet there, whatever the texture pack settings).
It is made on the player's computer from their own dump and is not part of this repository.

Usage: tools/make_text.py <dump folder> <output folder> [font.ttf]
"""
import glob
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

UP = 4  # output scale
SS = 3  # drawn larger still, then reduced
DEFAULT_FONT = os.path.join(os.path.dirname(__file__), "fonts", "MPLUSRounded1c-800.ttf")
# the battle menus' font is a heavy grotesque: those sheets (by texture hash) get Inter Black (SIL Open Font License)
BATTLE_FONT = os.path.join(os.path.dirname(__file__), "fonts", "Inter-Black.otf")
# (two names for each: the game makes the sheet again, the same to the texel, with a new hash in some places)
BATTLE_SHEETS = ("2E5927762B6B6222", "90F312E12765982E", "36B66226179EB186", "95AC7742B4F7E55B")
LETTERS_FONT = os.path.join(os.path.dirname(__file__), "fonts", "Arimo-600.ttf")  # (the smaller text: the game draws it in a font of the same shapes and widths)

# the order of the letters in a full sheet (154 of them); '|' is drawn as a broken bar
FULL = (list("!\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{¦}~")
        + list("©®ÀÁÂÄÆÇÈÉÊËÌÍÎÏÑÒÓÔÖ×ÙÚÛÜßàáâäæçèéêëìíîïñòóôöùúûüÿŒœŸ")
        + list("？。「」、・"))
assert len(FULL) == 154


def segment(alpha, thr=8):
    """Letters as boxes (x0, y0, x1, y1): rows of the sheet, then runs of columns with ink in each row."""
    on = alpha > thr
    cells = []
    r = on.any(1)
    y = 0
    while y < len(r):
        if not r[y]:
            y += 1
            continue
        y0 = y
        while y < len(r) and r[y]:
            y += 1
        c = on[y0:y].any(0)
        x = 0
        while x < len(c):
            if not c[x]:
                x += 1
                continue
            x0 = x
            while x < len(c) and c[x]:
                x += 1
            ys = np.nonzero(on[y0:y, x0:x].any(1))[0]
            cells.append((x0, y0 + ys[0], x, y0 + ys[-1] + 1))
    return cells


def ink(rgba, box):
    """A letter's fill as the shape to match: brightness times coverage (the outline alone hides close letters)."""
    x0, y0, x1, y1 = box
    c = rgba[y0:y1, x0:x1]
    return c[:, :, 0].astype(np.float32) * c[:, :, 3] / 255


def match_scores(rgba, cells, fulls):
    """How well each letter of a partial sheet matches each letter of the full order: every full sheet's letter is
    reduced to the partial letter's own size and compared texel by texel, with a cost for a different shape."""
    score = np.zeros((len(cells), len(FULL)), np.float32)
    for _, frgba, fcells in fulls:
        for i, b in enumerate(cells):
            w, h = b[2] - b[0], b[3] - b[1]
            a = ink(rgba, b).ravel()
            a -= a.mean()
            a /= np.linalg.norm(a) + 1e-6
            fchars = FULL if len(fcells) == len(FULL) else [c for c in FULL if c != "×"]
            for fch, fb in zip(fchars, fcells):
                j = FULL.index(fch)
                v = np.asarray(Image.fromarray(ink(frgba, fb).astype(np.uint8)).resize((w, h), Image.BOX),
                               np.float32).ravel()
                v -= v.mean()
                v /= np.linalg.norm(v) + 1e-6
                fw, fh = fb[2] - fb[0], fb[3] - fb[1]
                score[i, j] += float(a @ v) - 0.5 * abs(np.log((w / h) / (fw / fh)))
    return score / len(fulls)


def align(score):
    """Which letter of the full order each of a partial sheet's letters is (they keep the order): the best monotone
    match."""
    n, m = score.shape
    best = np.full((n + 1, m + 1), -1e9, np.float32)
    best[0, :] = 0
    take = np.zeros((n + 1, m + 1), bool)
    for i in range(1, n + 1):
        for j in range(i, m + 1):
            a = best[i, j - 1]
            b = best[i - 1, j - 1] + score[i - 1, j - 1]
            best[i, j], take[i, j] = (b, True) if b >= a else (a, False)
    out, i, j = [], n, m
    while i > 0:
        if take[i, j]:
            out.append(j - 1)
            i -= 1
        j -= 1
    return out[::-1]


def style(rgba):
    """The letters' fill and outline brightness, and the outline's width in texels."""
    L, A = rgba[:, :, 0].astype(np.float32), rgba[:, :, 3]
    solid = A > 200
    fill = float(np.percentile(L[solid], 97))
    line = float(np.percentile(L[solid], 3))
    mid = (fill + line) / 2
    inner = solid & (L >= mid)
    dark = (A > 128) & (L < mid)
    edge = inner.copy()  # fill texels next to something that is not fill
    edge[1:-1, 1:-1] &= ~(inner[:-2, 1:-1] & inner[2:, 1:-1] & inner[1:-1, :-2] & inner[1:-1, 2:])
    width = 0.6 * dark.sum() / max(1, edge.sum())  # the outline's area over the fill's edge (corners count extra)
    return int(fill), int(line), float(np.clip(width, 0.5, 4))


TOP = set("'\"`^*°")  # signs that hang from the top of the line


SCALE = float(os.environ.get("TEXT_SCALE", "0.92"))  # the redrawn letters' size against the game's


def draw_letter(ch, box, font_path, size, fill, line, stroke):
    """The letter drawn at the sheet's one size (output pixels) in the place of the game's: every letter keeps its own
    shape and the same weight, only shrunk when it would not fit; its foot on the foot of the game's letter (its top
    for signs that hang from the top of the line), centred across."""
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    f = ImageFont.truetype(font_path, max(1, int(size * SS)))
    if ch == "¦":
        ch = "|"
    sw = max(1, int(stroke * SS))
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    l, t, r, b = d.textbbox((0, 0), ch, font=f, stroke_width=sw)
    w, h = r - l, b - t
    if w <= 0 or h <= 0:
        return None
    im = Image.new("RGBA", (w, h), (line, line, line, 0))
    ImageDraw.Draw(im).text((-l, -t), ch, font=f, fill=(fill, fill, fill, 255), stroke_width=sw,
                            stroke_fill=(line, line, line, 255))
    ink = im.getchannel("A").getbbox()  # (the text box is the line's, not the ink's)
    if not ink:
        return None
    im = im.crop(ink)
    w, h = im.size
    k = min(1 / SS, (bw + 4) / w, (bh + 4) / h)  # (a little past the game's box is still clear of the next letter)
    tw, th = max(1, round(w * k)), max(1, round(h * k))
    y = y0 if ch in TOP else y1 - th
    return im.resize((tw, th), Image.LANCZOS), (x0 + (bw - tw) // 2, y)


# Japanese punctuation left in the sheets (the font has no Japanese): the question mark and the middle dot from the
# font, the rest drawn as shapes filling the game's box for it, so every letter of a sheet is drawn here
SUBST = {"？": "?", "・": "·"}
SHAPES = set("。「」、")
# signs the order cannot name (a partial sheet's letter that matched an accented one, or another sign), by sheet
# and place: the same for every copy of the game (looked at by eye)
# (two names for each of these sheets: the game makes it again with a new hash in some places)
KNOWN = {(h, x): c for hs, signs in ((("21CFEC10394F163C", "E94A10DDCC29F7BB"), ((1, "®"), (1001, "©"))),
                                     (("1B4EA93F6E013D25", "277ED0DD1E4A3021"), ((16, "↑"), (29, "↓"))))
         for h in hs for x, c in signs}
FALLBACK_FONT = os.path.join(os.path.dirname(__file__), "fonts", "Inter-Black.otf")  # (a sign the sheet's font lacks)


def draw_shape(ch, box, size, fill, line, stroke):
    """。「」、 drawn as strokes filling the game's box (the box is the sign's own ink), with the sheet's outline."""
    x0, y0, x1, y1 = box
    k = SS
    w, h = (x1 - x0) * k, (y1 - y0) * k
    sw = max(2, int(size * k * 0.11))  # (the stroke of the font's letters at this size)
    ow = max(1, int(stroke * k))
    pad = ow + 2
    W, H = w + 2 * pad, h + 2 * pad
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    a = pad + sw // 2
    L, T, R, B = a, a, W - a - 1, H - a - 1
    if ch == "。":
        d.ellipse((pad, pad, W - pad - 1, H - pad - 1), outline=255, width=sw)
    elif ch == "「":
        d.line([(R, T), (L, T), (L, B)], fill=255, width=sw, joint="curve")
    elif ch == "」":
        d.line([(L, B), (R, B), (R, T)], fill=255, width=sw, joint="curve")
    elif ch == "、":
        d.line([(L, T), (R, B)], fill=255, width=sw)
    for (px, py) in ((L, T), (R, B), (L, B), (R, T)):
        if ch in "「」、" and m.getpixel((int(px), int(py))):
            d.ellipse((px - sw / 2, py - sw / 2, px + sw / 2, py + sw / 2), fill=255)  # (round ends)
    out = m.filter(ImageFilter.MaxFilter(2 * ow + 1)) if ow else m
    im = Image.new("RGBA", (W, H), (line, line, line, 0))
    im.putalpha(out)
    im.paste((fill, fill, fill, 255), mask=m)
    tw, th = max(1, round(W / k)), max(1, round(H / k))
    return im.resize((tw, th), Image.LANCZOS), (x0 - pad // k, y0 - pad // k)


def has_glyph(font_path, ch):
    from fontTools.ttLib import TTFont
    cmap = has_glyph.cache.get(font_path)
    if cmap is None:
        cmap = has_glyph.cache[font_path] = TTFont(font_path).getBestCmap()
    return ord("|" if ch == "¦" else ch) in cmap


has_glyph.cache = {}


def make_letters(out, font, size=96, stroke_ratio=0.05):
    """letters.png / letters.txt: every letter of the full order drawn large on its own, red = the fill's coverage,
    alpha = the outline's and the fill's together. The port redraws the game's letter caches (the smaller text, whose
    sheets fill up while the game runs) from it: a letter's place in a cache and its character come from the game's
    own list of the letters it holds."""
    f = ImageFont.truetype(font, size)
    sw = max(1, round(size * stroke_ratio))
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    tiles = []
    for ch in FULL:
        if not has_glyph(font, ch):
            continue
        c = "|" if ch == "¦" else ch
        l, t, r, b = d.textbbox((0, 0), c, font=f, stroke_width=sw)
        w, h = r - l, b - t
        if w <= 0 or h <= 0:
            continue
        cover = Image.new("L", (w, h), 0)
        ImageDraw.Draw(cover).text((-l, -t), c, font=f, fill=255, stroke_width=sw, stroke_fill=255)
        fill = Image.new("L", (w, h), 0)
        ImageDraw.Draw(fill).text((-l, -t), c, font=f, fill=255)
        ink = cover.getbbox()
        if not ink:
            continue
        cover, fill = cover.crop(ink), fill.crop(ink)
        w, h = cover.size
        tiles.append((ord(ch), Image.merge("RGBA", (fill, Image.new("L", (w, h), 0), Image.new("L", (w, h), 0), cover))))
    W, x, y, rowh, places = 2048, 0, 0, 0, []
    for code, im in tiles:
        if x + im.width > W:
            x, y, rowh = 0, y + rowh + 2, 0
        places.append((code, x, y, im.width, im.height))
        x += im.width + 2
        rowh = max(rowh, im.height)
    sheet = Image.new("RGBA", (W, y + rowh), (0, 0, 0, 0))
    for (code, x, y, w, h), (_, im) in zip(places, tiles):
        sheet.paste(im, (x, y))
    sheet.save(os.path.join(out, "letters.png"))
    with open(os.path.join(out, "letters.txt"), "w") as t:
        t.write("# character code, x, y, width, height in letters.png (red: fill, alpha: fill and outline)\n")
        for p in places:
            t.write("%d %d %d %d %d\n" % p)
    print(f"letters.png: {len(places)} letters for the letter caches")


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    dump, out = sys.argv[1], sys.argv[2]
    font = sys.argv[3] if len(sys.argv) > 3 else DEFAULT_FONT
    os.makedirs(out, exist_ok=True)
    make_letters(out, LETTERS_FONT if len(sys.argv) <= 3 else font)
    sheets = sorted(glob.glob(os.path.join(dump, "**", "tex1_*_9_mip0.png"), recursive=True))
    loaded = []
    for p in sheets:
        rgba = np.array(Image.open(p).convert("RGBA"))
        cells = segment(rgba[:, :, 3])
        if len(cells) < 40:
            continue  # (not a font sheet)
        loaded.append((p, rgba, cells))
    # (the battle font's sheet has every letter but the multiplication sign: a full sheet too)
    NO_TIMES = [c for c in FULL if c != "×"]
    fulls = [x for x in loaded if len(x[2]) == len(FULL)]
    if not fulls:
        fulls = [x for x in loaded if len(x[2]) == len(NO_TIMES)]
    if not fulls:
        sys.exit("no full font sheet in the dump (open a menu with text while dumping)")
    for p, rgba, cells in loaded:
        A = rgba[:, :, 3]
        if len(cells) == len(FULL):
            chars = FULL
        elif len(cells) == len(NO_TIMES):
            chars = NO_TIMES
        else:  # a partial sheet: match its letters against the full sheet closest in size
            chars = [FULL[j] for j in align(match_scores(rgba, cells, fulls))]
            # (a partial sheet holds what English text needs: a letter matched to an accented one is some other
            # sign, such as an arrow, and stays the game's own)
            chars = [ch if ord(ch) < 0xc0 or ord(ch) > 0x2000 else None for ch in chars]
        sfont = BATTLE_FONT if len(sys.argv) <= 3 and any(h in os.path.basename(p) for h in BATTLE_SHEETS) else font
        fill, line, width = style(rgba)
        H, W = A.shape
        canvas = Image.new("RGBA", (W * UP, H * UP), (line, line, line, 0))
        # one size for the sheet: the capital H fills its box
        hbox = cells[chars.index("H")] if "H" in chars else max(cells, key=lambda c: c[3] - c[1])
        target = (hbox[3] - hbox[1]) * UP
        f = ImageFont.truetype(sfont, 100)
        d = ImageDraw.Draw(Image.new("L", (1, 1)))
        sw = int(width * UP * 100 / target)
        probe = Image.new("L", (200, 200), 0)
        ImageDraw.Draw(probe).text((20, 20), "H", font=f, fill=255, stroke_width=sw, stroke_fill=255)
        l, t, r, b = probe.getbbox()
        size = 100 * target / (b - t) * SCALE  # (a touch under the game's own letter looks the same size)
        kept = 0
        for ch, (x0, y0, x1, y1) in zip(chars, cells):
            box = (x0 * UP, y0 * UP, x1 * UP, y1 * UP)
            ch = KNOWN.get((os.path.basename(p).split("_")[2].upper(), x0), ch)
            ch = SUBST.get(ch, ch)
            if ch in SHAPES:
                got = draw_shape(ch, box, size, fill, line, width * UP)
            elif ch and has_glyph(sfont, ch):
                got = draw_letter(ch, box, sfont, size, fill, line, width * UP)
            elif ch and has_glyph(FALLBACK_FONT, ch):
                got = draw_letter(ch, box, FALLBACK_FONT, size, fill, line, width * UP)
            else:
                got = None
            if got is None:  # the game's own letter, enlarged
                im = Image.fromarray(rgba[y0:y1, x0:x1]).resize(((x1 - x0) * UP, (y1 - y0) * UP), Image.LANCZOS)
                got = (im, box[:2])
                kept += 1
            canvas.alpha_composite(got[0], got[1])
        name = os.path.basename(p).replace("_mip0", "")
        canvas.save(os.path.join(out, name))
        print(f"{name}: {len(cells)} letters, fill {fill} outline {line} ({width:.2f} texels), {kept} kept from the game")


if __name__ == "__main__":
    main()
