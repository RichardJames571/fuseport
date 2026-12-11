#!/usr/bin/env python3
"""Checks that a text folder made by tools/make_text.py covers every letter of every font of a game folder, in every
language (all of romfs_update.bin and romfs_update_<de|fr|es|it>.bin must be there): every font's letter sheet under
both of its names, listed in the folder's text.json (written by make_text.py only when every letter was drawn, in
the game's order), and every character of every font (but spaces) in letters.txt. Exit 1 and a list of what is
missing otherwise. Standard library only (the builder's own Python can run it).

  tools/check_text.py <game folder (games/dof)> <text folder>
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jfnt  # noqa: E402


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    game, text = sys.argv[1:]
    problems = []
    try:
        fonts = jfnt.game_fonts(game)
    except jfnt.FontError as e:
        sys.exit(f"TEXT CHECK FAILED: {e}")
    try:
        with open(os.path.join(text, "text.json")) as f:
            made = json.load(f)
    except (OSError, ValueError):
        made = {"sheets": {}}
        problems.append("no text.json: the text folder was not made, or make_text.py did not finish cleanly")
    letters = set()
    try:
        with open(os.path.join(text, "letters.txt")) as f:
            for line in f:
                if line[:1].isdigit():
                    letters.add(int(line.split()[0]))
    except OSError:
        problems.append("no letters.txt")
    sheets = 0
    for lg, name, b in fonts:
        try:
            chars = jfnt.font_chars(b)
            sheet = jfnt.font_sheet(name, b)
        except jfnt.FontError as e:
            problems.append(f"{lg} {name}: {e}")
            continue
        for ch in chars:
            if ch not in jfnt.BLANK and ord(ch) not in letters:
                problems.append(f"{lg} {name}: {ch!r} (U+{ord(ch):04X}) not in letters.txt")
        if not sheet:
            continue
        for n in jfnt.sheet_names(*sheet):
            sheets += 1
            entry = made["sheets"].get(n)
            if not os.path.isfile(os.path.join(text, n + ".png")):
                problems.append(f"{lg} {name}: its sheet {n} is not redrawn")
            elif not entry or entry.get("letters") != len(chars):
                problems.append(f"{lg} {name}: its sheet {n} is not one make_text.py finished for this font")
    langs = sorted({lg for lg, _, _ in fonts})
    if problems:
        print("\n".join(sorted(set(problems))))
        print(f"TEXT CHECK FAILED: {len(set(problems))} problems ({len(fonts)} fonts, languages {', '.join(langs)})")
        sys.exit(1)
    print(f"text check passed: {len(fonts)} fonts, languages {', '.join(langs)}, {sheets} sheet names, "
          f"{len(letters)} letters")


if __name__ == "__main__":
    main()
