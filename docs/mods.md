# Mods and profiles

fuseport can load mods: new looks, pictures, texts, and even new characters and transformations. You switch them on and off in the game's own
menu. Your game files are never changed. No mods are shipped with fuseport.

## Using a mod

1. Put the mod into the `mods` folder inside your save folder (`fuseport/save/00040000001aa900/mods`; with the European
   version `fuseport/save/00040000001aaa00/mods`), as you downloaded it: a folder or a `.zip`. Unpack `.rar` and `.7z`
   files first. "Show the mods folder" in Esc > Mods opens it for you.
2. A new mod is on from the next start. Left or right in Esc > Mods switches it off or on again.
3. Restart the game. The page has a row for that.

Select a mod to see what it changes, what was left out and why, and its place in the list. If two mods change the same
thing, the **lower one in the list wins**, and both pages say so (after a start with both switched on). Two mods that
change different things in the same file work together.

**Mods made for the 3DS** (for Luma) work as they are, with their `luma/titles/<id>/romfs` folders. Changes to the game's
program do not (`code.bin`, 3GX plugins and most `.ips` patches), because fuseport's program is a different one. The mod's
page tells you if that was left out.

**If the game crashes** in the first minutes after a start with mods, it leaves them all out the next time. The Mods page
then says so and has a row to use them again.

## Profiles

A profile has its own list of mods and its own save, backups and quick saves. "Default" is your normal save, and no other
profile touches it. Make a new profile on the Mods page, with a copy of your save or a new game. If you delete a
profile, its save is moved to `profiles/deleted` in the save folder, not erased. Cloud saves are only for Default.

## Making a mod

A mod is a folder (or a `.zip` of it) with any mix of these:

| What | How |
|---|---|
| A file of the game | Under the game's own path, such as `chara/hair_213a/hair_213a.jtex`, or just the file by its name |
| A file inside an archive | In a folder named like the archive: `pac/root.jarc/...`. Only what you put there is replaced |
| A 3DS mod | `luma/titles/<id>/romfs/...` or `romfs/...` |
| Pictures, as in texture packs | `tex1_<width>x<height>_<hash>_<format>.png` or `.dds` (see `texture-packs.md`) |
| Texts | `text.txt`, see below |
| About the mod | `mod.json`: `name`, `version`, `author`, `description`. All of them optional |

Please only share what you made yourself, never files copied out of the game.

### Texts

`text.txt` changes English texts. `text_fr.txt`, `text_de.txt`, `text_it.txt` and `text_es.txt` are for the other languages.
One change per line:

    # a line that starts with # is a note
    Old text => New text
    0x1234abcd = New text

The first form changes every text that is exactly the old one. The second changes one text by its number; "Save the
game's texts to a file" in Esc > Mods writes all of them with their numbers. `\n` is a new line. That file is game data,
so do not share it.

### New characters and EX Fusions

This part is new. Try it in a profile of its own first. Up to 53 new characters fit in the game, over all mods together.

```json
{
  "id": "mymod",
  "name": "My mod",
  "characters": [
    {
      "name": "Zed",
      "full_name": "Zed the Bold",
      "description": "Nobody knows where he came from.",
      "like": "Krillin",
      "hair": "zed_hair.jmdl",
      "icon": "zed.jtex"
    },
    { "name": "Zedcha", "like": "Yamcha" }
  ],
  "fusions": [
    { "of": ["Zed", "Yamcha"], "gives": "Zedcha", "rank": "B", "energy": { "red": 20, "green": 10 } }
  ]
}
```

For a character:

- `like` (needed): the game's character it starts as, by its English name ("Goku" is the first one of that name; the full name
  picks another, as "Gohan (Teen)"). Stats, moves and look come from there.
- `name` is the short name (up to 24 letters), `full_name` the long one (up to 30).
- `body`, `leg`, `head`, `hair`, `face`, `exfp`, `item`: its look, piece by piece. Each is a file in your mod (the first five
  only) or the name of a piece the game has. `look` takes a whole look file instead.
- `icon`: a picture in the game's own format (`.jtex`). Without one, the game makes a sharp one from the new look.
- `moves`: `[{"level": 1, "move": "0x..."}]`, up to 16 Special Moves by their number. Without it, those of `like`.
- `key`: a name for the character that never changes. Give one if you may rename the character later, because the save
  finds it by the mod's `id` and this `key` (without a `key`, by its name). Set the mod's `id` once and keep it; without one
  the mod's `name` is used, and changing that would make it a new character.

For an EX Fusion:

- `of`: the two who fuse. `gives`: who comes out. Names of the game's characters, of your own, or `"Hero"` for the player's
  character. Only one pair can give the same character, and the game's own fusions already have most of the game's
  characters, so `gives` is best a new one. A fusion that does not fit is left out, and Esc > Mods says why.
- `rank` (`C`, `B`, `A`, `S`, `G`), `energy` (`red`, `blue`, `purple`, `yellow`, `green`), `skill` (a move's number) and `conditions`
  can be left out. They then come from the game's own fusion with the same result.
- `conditions`: up to six of `{"type": "...", "value": ...}`. The types are `first_level`, `second_level`, `story_event`,
  `sub_event`, `defeated`, `first_fused_with`, `second_fused_with`, `first_knows`, `second_knows`, `allies_over`, `title`,
  `history_seen` and `has_ally`.

**What happens to a save:** a small file next to the save, `recomp_characters.txt`, remembers which character is which. Keep
it with the save if you copy the save by hand. If a mod is off, its characters leave the teams and the lists, and
the save remembers their level and moves for when the mod is back.

### Transformations

This part is new. A transformation is a Special Move like Super Saiyan: the character gets it at the start of each battle, a
scene plays, and the new look and strength stay for some turns.

```json
{
  "id": "mymod",
  "name": "My mod",
  "transformations": [
    {
      "name": "Crimson Fury",
      "for": ["Goku", "Hero", { "character": "Krillin", "level": 30 }],
      "description": "Burning red hair.",
      "ki": 5,
      "boost": 150,
      "turns": 3,
      "hair": "super saiyan",
      "hair_color": "#FF2020",
      "eye_color": "#FF0000",
      "aura": "#FF3010"
    }
  ]
}
```

Only `name` and `for` are needed. Without any of the look fields, it looks like Super Saiyan.

- `name`: up to 24 letters.
- `for`: who can use it. English names of the game's characters or of your own, `"Hero"` for the player's character, or
  `"everyone"` for the player's whole team. With `{ "character": ..., "level": ... }` it starts at that level.
- `enemies`: `false` keeps it from these characters when they are on the other side. (In our tests the computer never used
  one, so do not count on enemies who transform.)
- `description` (up to 100 letters) and `label` (up to 8, shown over the fighter; without it, the first letters of the name).
- `ki`: what it costs, 0 to 10 (5). `boost`: how much stronger attacks get, in percent, 0 to 1600 (100). `guard`: the same
  for defence, -90 to 1600 (0). `turns`: how long it lasts, up to 99 (3); 0 is until the battle ends.
- `scene`: the English name of a Special Move of the game whose scene plays, as `"Kaioken"`.
- `look`: the whole look of another character as the game has it, or `"super saiyan"`.
- `hair`: `"own"`, `"super saiyan"`, the name of a character with that hair, the name of a piece the game has, or a
  `.jmdl` file in your mod. `body`, `leg`, `head`, `face`, `exfp` and `item` work the same way.
- `hair_color`, `hair_color_2`, `eye_color`, `aura`, `glow`: colours as `"#RRGGBB"`. `aura` can be `"rainbow"`. `glow` is the
  shine around the body; without it, it is as the aura.

**Limits:** up to 4 transformations over all mods together. A fighter has room for 7 moves in battle, so one with 4 moves
gets 3 of them at most. From one transformation a fighter can only go on to a later one in the list, never back. A
transformation cannot change speed. What does not fit is left out, and Esc > Mods says why for the mod.

**With the cheat "Super Saiyan 2 and 3":** both work together, but from three transformations on, Super Saiyan 3 makes room
for them, and with four, Super Saiyan 2 as well.

**What happens to a save:** nothing. The character learns nothing, so without the mod everything is as before.

### Packages with "items"

`mod.json` packages with a list of "items" are read too, as far as
they use these kinds: `file`, `texture`, `part`, `look`, `character`, `ex_fusion`, `transformation`, and `rows` for the tables of stats, joining and
learning. New clothes for the creation screen are not used yet. This was built from the public
description of the format and has not been tried with packages from the web, so please report what does not work.

## Not working?

Look at the mod's page in Esc > Mods first: it has notes about what was left out. `log.txt` has the same in lines that start
with `[mods]` and `[characters]`.
