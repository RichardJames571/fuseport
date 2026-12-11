#!/usr/bin/env python3
"""Draws the game's letter sheets again at 4x with free fonts, for sharp text without upscaling.

The game draws text one letter at a time from its fonts (.jfnt files): each holds a table of the characters it has
and, for the bigger fonts, a sheet with every one of them drawn (IA4 texels; the texture the GPU samples). This reads
every font of every language the game folder has (the update's RomFS, romfs_update.bin, and each language's,
romfs_update_<de|fr|es|it>.bin, made by the builder), finds each letter of a sheet in the table's order (the sheet
holds exactly the table's characters, one cell each, row by row: checked, a font that differs stops the tool), and
draws each one again, four times larger, in the same place with a free font (by default M PLUS Rounded 1c, SIL Open
Font License). Nothing of the game's own art ends up in the output but the letters' places. A sheet is saved under
both names a texture pack can give it (tex1_<w>x<h>_<hash>_9.png: CityHash64 of the texels as stored, and of the
decoded picture, as older packs name it).

It also draws every character of every font, in every language, on its own (letters.png), for the smaller text the
game builds a letter at a time (the default font has no sheet).

Every character is drawn: a letter no free font here has stops the tool (no silent gaps). tools/check_text.py checks
a text folder against a game folder the same way.

Usage: tools/make_text.py <game folder (games/dof)> <output folder> [font.ttf]
"""
import glob
import os
import sys

import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jfnt import BLANK, FontError, font_chars, font_sheet, game_fonts, has_sheet, sheet_names  # noqa: E402

UP = 4  # output scale
SS = 3  # drawn larger still, then reduced
DEFAULT_FONT = os.path.join(os.path.dirname(__file__), "fonts", "MPLUSRounded1c-800.ttf")
# the battle menus' font is a heavy grotesque: those sheets (by texture hash) get Inter Black (SIL Open Font License)
BATTLE_FONT = os.path.join(os.path.dirname(__file__), "fonts", "Inter-Black.otf")
BATTLE_FONTS = ("special01_m", "special02_l")  # (the battle menus' fonts)
LETTERS_FONT = os.path.join(os.path.dirname(__file__), "fonts", "Arimo-600.ttf")  # (the smaller text: the game draws it in a font of the same shapes and widths)

_MORTON = [((i & 1) | ((i >> 1) & 2) | ((i >> 2) & 4), ((i >> 1) & 1) | ((i >> 2) & 2) | ((i >> 3) & 4)) for i in range(64)]


def decode_ia4(raw, w, h):
    """The sheet as an RGBA picture (top row first), from IA4 texels in 8x8 Morton tiles (the GPU's rows run from the
    bottom: the picture's last row is the texture's first)."""
    a = np.frombuffer(raw, np.uint8).reshape(h // 8, w // 8, 64)
    img = np.zeros((h, w), np.uint8)
    for i, (x, y) in enumerate(_MORTON):
        img[y::8, x::8] = a[:, :, i]
    i_, a_ = (img >> 4) * 17, (img & 15) * 17
    return np.stack([i_, i_, i_, a_], -1).astype(np.uint8)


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


def order_check(game, drawn, cells):
    """Whether the drawn sheet's letters sit in the game's order: for each letter, our letter in its cell should
    match the game's letter there better than our letters in the cells beside it do (a sheet whose letters are
    shifted by one has the neighbour win). Measured on every sheet of 12-11: right order wins 66% to 91% of the
    letters that look different enough from their neighbours, with at most 4 losses to the same side in a row; shifted
    by one, at most 18% and runs of 6 or more. Returns (share won, longest run, where it is) or raises nothing."""
    def vec(img, box, size):
        x0, y0, x1, y1 = box
        c = np.asarray(Image.fromarray(np.ascontiguousarray(img[y0:y1, x0:x1])).resize(size, Image.BOX), np.float32)
        a = (c[:, :, 0] * c[:, :, 3] / 255).ravel()
        a -= a.mean()
        return a / (np.linalg.norm(a) + 1e-6)
    wins = tot = run = longest = at = last = 0
    for i in range(1, len(cells) - 1):
        box = cells[i]
        size = (max(1, box[2] - box[0]), max(1, box[3] - box[1]))
        g = vec(game, box, size)
        sc = [float(g @ vec(drawn, cells[k], size)) for k in (i - 1, i, i + 1)]
        if max(sc) - min(sc) < 0.05:
            continue  # (letters alike: no say)
        tot += 1
        d = 0 if sc[1] >= max(sc) else (-1 if sc[0] > sc[2] else 1)
        wins += d == 0
        run = run + 1 if d and d == last else (1 if d else 0)
        last = d
        if run > longest:
            longest, at = run, i
    return wins / max(1, tot), longest, at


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
SUBST = {"？": "?", "・": "·", "･": "·", "｡": "。", "｢": "「", "｣": "」", "､": "、"}  # (half-width ones too)
SHAPES = set("。「」、")
FALLBACK_FONT = os.path.join(os.path.dirname(__file__), "fonts", "Inter-Black.otf")  # (a sign the sheet's font lacks)
# (and then, for a sign none of the others has, such as the reference mark, the rounded font, which has it)
LAST_FONT = DEFAULT_FONT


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


def letter_shape(ch, size, sw, half=False):
    """。「」、 for the letters: (coverage with the outline, fill), as draw_shape draws them in the sheets, at the size
    of a letter (a box of about two thirds of the font size, the bracket taller)."""
    stroke = max(2, int(size * 0.11))
    w, h = (int(size * 0.45), int(size * 0.45)) if ch in "。、" else (int(size * 0.4), int(size * 0.75))
    if half:
        w, h = int(w * 0.6), int(h * 0.8)
    pad = sw + stroke
    W, H = w + 2 * pad, h + 2 * pad
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    a = pad + stroke // 2
    L, T, R, B = a, a, W - a - 1, H - a - 1
    if ch == "。":
        d.ellipse((pad, pad, W - pad - 1, H - pad - 1), outline=255, width=stroke)
    elif ch == "「":
        d.line([(R, T), (L, T), (L, B)], fill=255, width=stroke, joint="curve")
    elif ch == "」":
        d.line([(L, B), (R, B), (R, T)], fill=255, width=stroke, joint="curve")
    else:
        d.line([(L, T), (R, B)], fill=255, width=stroke)
    cover = m.filter(ImageFilter.MaxFilter(2 * sw + 1))
    box = cover.getbbox()
    return cover.crop(box), m.crop(box)


def make_letters(out, font, chars, size=96, stroke_ratio=0.05):
    """letters.png / letters.txt: every character of every font (chars) drawn large on its own, red = the fill's coverage,
    alpha = the outline's and the fill's together. The port redraws the game's letter caches (the smaller text, whose
    sheets fill up while the game runs) from it: a letter's place in a cache and its character come from the game's
    own list of the letters it holds."""
    f = ImageFont.truetype(font, size)
    sw = max(1, round(size * stroke_ratio))
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    tiles = []
    missing = []
    for ch in chars:
        if ch in BLANK:
            continue
        c = "|" if ch == "\u00a6" else SUBST.get(ch, ch)
        if c in SHAPES:  # (drawn as strokes, as in the sheets; the half-width ones narrower)
            cover, fill = letter_shape(c, size, sw, half=ch != c)
            w, h = cover.size
            tiles.append((ord(ch), Image.merge("RGBA", (fill, Image.new("L", (w, h), 0), Image.new("L", (w, h), 0), cover))))
            continue
        got = None
        for path in (font, FALLBACK_FONT, LAST_FONT):  # (the first font whose drawing of it is not empty)
            if not has_glyph(path, c):
                continue
            ff = f if path == font else ImageFont.truetype(path, size)
            l, t, r, b = d.textbbox((0, 0), c, font=ff, stroke_width=sw)
            w, h = r - l, b - t
            if w <= 0 or h <= 0:
                continue
            cover = Image.new("L", (w, h), 0)
            ImageDraw.Draw(cover).text((-l, -t), c, font=ff, fill=255, stroke_width=sw, stroke_fill=255)
            fill = Image.new("L", (w, h), 0)
            ImageDraw.Draw(fill).text((-l, -t), c, font=ff, fill=255)
            ink = cover.getbbox()
            if ink:
                got = cover, fill, ink
                break
        if not got:
            missing.append(ch)
            continue
        cover, fill, ink = got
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
    return missing


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    game, out = sys.argv[1], sys.argv[2]
    font = sys.argv[3] if len(sys.argv) > 3 else DEFAULT_FONT
    os.makedirs(out, exist_ok=True)
    manifest = os.path.join(out, "text.json")
    if os.path.exists(manifest):
        os.remove(manifest)  # (written again only when every letter of every font is drawn)
    try:
        fonts = game_fonts(game)
    except FontError as e:
        sys.exit(f"NOT EVERY LETTER IS DRAWN: {e}")
    try:
        allchars = sorted({ch for _, _, b in fonts for ch in font_chars(b)})
    except FontError as e:
        sys.exit(f"NOT EVERY LETTER IS DRAWN: a font's table: {e}")
    problems = make_letters(out, LETTERS_FONT if len(sys.argv) <= 3 else font, allchars)
    problems = [f"letters: no font here has {ch!r} (U+{ord(ch):04X})" for ch in problems]
    done, sheets = set(), {}
    for lg, fname, b in fonts:
        try:
            sheet = font_sheet(fname, b)
        except FontError as e:
            problems.append(f"{lg} {fname}: {e}")
            continue
        if not sheet:
            continue
        w, h, raw = sheet
        rgba = decode_ia4(raw, w, h)
        names = sheet_names(w, h, raw)
        A = rgba[:, :, 3]
        cells = segment(A)
        chars = font_chars(b)
        if len(cells) != len(chars):
            problems.append(f"{lg} {fname}: {len(cells)} letters in its sheet, {len(chars)} in its table")
            continue
        if names[0] in done:
            continue  # (the same sheet, and table, in another language)
        done.add(names[0])
        p = f"{lg}/{fname}"
        battle = any(n in fname for n in BATTLE_FONTS)
        sfont = BATTLE_FONT if len(sys.argv) <= 3 and battle else font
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
            if ch in BLANK:
                continue  # (a space: nothing to draw)
            ch = SUBST.get(ch, ch)
            if ch in SHAPES:
                got = draw_shape(ch, box, size, fill, line, width * UP)
            elif ch and has_glyph(sfont, ch):
                got = draw_letter(ch, box, sfont, size, fill, line, width * UP)
            elif ch and has_glyph(FALLBACK_FONT, ch):
                got = draw_letter(ch, box, FALLBACK_FONT, size, fill, line, width * UP)
            elif ch and has_glyph(LAST_FONT, ch):
                got = draw_letter(ch, box, LAST_FONT, size, fill, line, width * UP)
            else:
                got = None
            if got is None:  # the game's own letter, enlarged (and reported: every letter should be drawn)
                im = Image.fromarray(rgba[y0:y1, x0:x1]).resize(((x1 - x0) * UP, (y1 - y0) * UP), Image.LANCZOS)
                got = (im, box[:2])
                kept += 1
                problems.append(f"{lg} {fname}: {ch!r} (U+{ord(ch):04X}) kept from the game (no free font has it)")
            canvas.alpha_composite(got[0], got[1])
        drawn = np.asarray(canvas.resize((W, H), Image.BOX))
        share, run, at = order_check(rgba, drawn, cells)
        if share < 0.45 or run >= 6:
            problems.append(f"{lg} {fname}: its letters do not look in the game's order (our letter matches the game's "
                            f"in {share:.0%} of the cells, {run} wrong in a row near {chars[at]!r})")
        for name in names:
            canvas.save(os.path.join(out, name + ".png"))
        sheets[names[0]] = sheets[names[1]] = {"font": p, "letters": len(chars), "order": round(share, 2)}
        print(f"{p} -> {names[0]}, {names[1]}: {len(cells)} letters, fill {fill} outline {line} ({width:.2f} texels), "
              f"{kept} kept from the game")
    if problems:
        print("\n".join(["NOT EVERY LETTER IS DRAWN:"] + problems))
        sys.exit(1)
    import json
    with open(manifest, "w") as f:
        json.dump({"languages": sorted({lg for lg, _, _ in fonts}), "fonts": len(fonts), "letters": len(allchars)
                   - sum(ch in BLANK for ch in allchars), "sheets": sheets}, f, indent=1, sort_keys=True)
    print(f"every letter of every font drawn ({len(fonts)} fonts, {len(allchars)} characters, {len(done)} sheets)")


if __name__ == "__main__":
    main()
