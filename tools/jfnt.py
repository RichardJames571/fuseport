"""The game's fonts (.jfnt) in every language a game folder has: their characters and their letter sheets, with the
names a texture pack gives a sheet. Standard library only (tools/make_text.py draws from it, tools/check_text.py
checks a text folder with it).

A .jfnt: "jFNT", then at 0x10 the number of character ranges, each (first, last, index of first) as u16; the bigger
fonts end with their letter sheet, IA4 texels in 8x8 Morton tiles, 1024 wide (256 for the small ruby font), every
character of the table drawn in its own cell, row by row, in the table's order.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "builder"))
import languages  # noqa: E402  (the RomFS, CPK and jARC reader)
from cityhash import cityhash64  # noqa: E402

LANGS = ("en", "de", "fr", "es", "it")
BLANK = "  　"  # (spaces: nothing to draw; the French fonts' no-break space cell holds a stray "?")


class FontError(ValueError):
    pass


def font_chars(b):
    """A .jfnt's characters, in its sheet's order. The ranges' own index of their first character must run on with
    no gap or overlap (else the order is not the table's: the tools stop rather than guess)."""
    if b[:4] != b"jFNT":
        raise FontError("not a jFNT font")
    n = struct.unpack_from("<H", b, 0x10)[0]
    out = []
    for i in range(n):
        a, z, idx = struct.unpack_from("<HHH", b, 0x12 + 6 * i)
        if z < a or idx != len(out):
            raise FontError(f"range {i} (U+{a:04X}..U+{z:04X}) starts at index {idx}, not {len(out)}")
        out += [chr(c) for c in range(a, z + 1)]
    return out


def has_sheet(name):
    return "default" not in name.rsplit("/", 1)[-1]  # (the default font has no sheet: its letters are drawn in caches)


def font_sheet(name, b):
    """(width, height, texels as stored) of a font's letter sheet, or None for a font without one. The sheet is the
    file's end, after its tables (header, ranges, the per-letter table): the biggest of the known sizes that leaves
    room for them."""
    if not has_sheet(name):
        return None
    tables = 0x12 + 6 * struct.unpack_from("<H", b, 0x10)[0]
    w = 256 if "ruby" in name.rsplit("/", 1)[-1] else 1024
    for h in (256, 128, 64):
        if w * h + tables <= len(b) and len(b) - w * h <= 0x2000:
            return w, h, b[len(b) - w * h:]
    raise FontError(f"no letter sheet of a known size in it ({len(b)} bytes)")


_MORTON = [((i & 1) | ((i >> 1) & 2) | ((i >> 2) & 4), ((i >> 1) & 1) | ((i >> 2) & 2) | ((i >> 3) & 4))
           for i in range(64)]


def sheet_names(w, h, raw):
    """The two names a texture pack can give the sheet (tex1_<w>x<h>_<hash>_9): CityHash64 of the texels as stored,
    and of the decoded texture (RGBA8 per texel, bottom row first), as older packs name it."""
    rgba = bytearray(w * h * 4)
    k = 0
    for ty in range(h // 8):
        for tx in range(w // 8):
            for x, y in _MORTON:
                v = raw[k]
                k += 1
                i, a = (v >> 4) * 17, (v & 15) * 17
                p = ((h - 1 - (ty * 8 + y)) * w + tx * 8 + x) * 4  # (the texture's first row is the picture's last)
                rgba[p:p + 4] = bytes((i, i, i, a))
    return (f"tex1_{w}x{h}_{cityhash64(raw):016X}_9", f"tex1_{w}x{h}_{cityhash64(bytes(rgba)):016X}_9")


def game_fonts(game, strict=True):
    """Every font of the game folder, every language: [(language, name, bytes)]. The update's RomFS has the English
    ones (and a few others, such as Photo Fusion's); each language's own RomFS (romfs_update_<lg>.bin, made by the
    builder) has its fonts in their place. strict: every language must be there."""
    out = []
    for lg in LANGS:
        path = os.path.join(game, "romfs_update.bin" if lg == "en" else f"romfs_update_{lg}.bin")
        if not os.path.isfile(path):
            if strict or lg == "en":
                raise FontError(f"no {path} (every language's fonts are needed)")
            continue
        c = languages.Cpk(path)
        for r in c.toc:
            p = c.path(r)
            if not (r["FileSize"] and p.startswith("pac/") and p.endswith(".jarc")):
                continue
            b = languages.plain(c, r)
            for name, off, size in languages.jarc_members(b):
                if name.endswith(".jfnt") and (lg == "en" or name.startswith("ui/common/")):
                    out.append((lg, name, b[off:off + size]))
    return out
