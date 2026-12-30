# fuseport

**Dragon Ball Fusions, rebuilt for PC on a single screen.**

<a href="https://recomplauncher.com"><picture><source media="(prefers-color-scheme: dark)" srcset="https://recomplauncher.com/assets/press/launcher/badge-light.svg"><img alt="Get it on RecompLauncher" src="https://recomplauncher.com/assets/press/launcher/badge-dark.svg" height="48"></picture></a>

fuseport is a native PC port of Dragon Ball Fusions (Nintendo 3DS), made by static recompilation. It is an attempt at a definitive edition: everything from the 3DS's touch screen is built into one picture, as if the game had been made for a single screen, with many quality-of-life additions on top.

### [Download the latest release](https://github.com/RichardJames571/fuseport/releases/latest)

> **No game files are included.** You need your own copy of Dragon Ball Fusions, dumped from your own 3DS.

> **Keep copies of your saves.** fuseport is still being worked on, and there can be bugs.

[Features](#features) · [Requirements](#requirements) · [How to install](#how-to-install) · [Linux and Steam Deck](#linux-and-steam-deck) · [Controls](#controls) · [FAQ](#faq) · [Known issues](#known-issues)

## Features

### One screen

- **Built into the game:** a round minimap in the field, both Ultra Gauges at the top of a battle, and every menu laid out again for one screen.
- **Classic 3DS layout:** both screens as on the 3DS, if you prefer the original.

### Picture

- **60 fps**, on by default. **Smooth motion** adds in-between pictures for faster displays, up to 240 a second.
- **Widescreen:** 16:9 with more of the world at the sides, not a stretched picture.
- **Higher resolution**, up to 8 times the 3DS's, with smoother edges.
- **Sharp text**, with every letter redrawn, and sharp character icons.
- **Texture packs** made for Azahar or Citra, including the 4K community pack.

### Playing

- **Freeform Fusion without StreetPass:** your own recruited characters can be the partners.
- **Autosave, quick saves and save backups.** Saves from Azahar or Citra can be brought over.
- **Fast forward**, faster flying, and skipping for the intro, conversations and story scenes.
- **Character search:** type a name or a number on the character lists.
- **Your own controls:** every key and button can be changed, and the button pictures in the game follow your keyboard, Xbox, PlayStation or Nintendo pad.
- **Cheats and gifts**, all optional: recruit everyone, all clothes, the Dragon Balls, levels, Special Moves and more.

### Your characters

- **Any color** for skin, hair, eyes and clothes, 17 more body types, and a choice of poses.
- **The Changing Room changes everything**, and dresses the allies you recruited too.

### Mods

- **Drop a folder or .zip into the mods folder** and switch it on or off in the game's menu. Most file-replacing mods made for the 3DS (Luma) work.
- **Mods can add characters, EX Fusions and transformations.** Profiles keep separate mods and a separate save. See [the mod guide](docs/mods.md).

### Playing together (experimental)

- **Battles and Special Move trading** on your home network or over the internet, through the game's own Local Multiplayer.
- **StreetPass over the internet:** meet other players' cards and teams while you play.
- No account and no router settings. Nothing is sent before you say yes. See [how it works and what is sent](docs/online.md).

### Languages and versions

- **English, French, German, Italian and Spanish.**
- **Original scenes and signs:** puts back what the US release changed, such as swords instead of wooden sticks. The last few need your own Japanese copy as well.
- **European version** as the main game (experimental).

## Requirements

| | |
|---|---|
| **Game** | Dragon Ball Fusions, USA (`.3ds` or `.cci`), or Europe (experimental) |
| **Update** | Its 2.2.0 update from the same region (`.cia`), unless your game file already has it |
| **System** | Windows 10 or 11, 64-bit. Linux: see [below](#linux-and-steam-deck) |
| **Graphics** | A graphics card with Vulkan 1.1 and a current driver |
| **Disk space** | About 3 GB |
| **Internet** | For the first build, which downloads its compiler (about 180 MB) |

A Japanese copy can't be the main game yet.

## How to install

### With RecompLauncher

Install fuseport in [RecompLauncher](https://recomplauncher.com/game/fuseport), pick your game and its update, and press Play. It builds the game for you and keeps it up to date. A texture pack, more languages and a save from Azahar or Citra can be added there too.

### From GitHub

1. **Dump your game** and its 2.2.0 update from your own 3DS with GodMode9. Decrypted dumps work as they are. For an encrypted one, the builder says which of your own key files it needs.
2. **Download** `fuseport-v<version>-x64-windows.zip` from [Releases](https://github.com/RichardJames571/fuseport/releases/latest) and unzip it into a folder of its own.
3. **Run `FuseportBuilder.exe`** and follow the four steps: your game, a texture pack (optional), a save (optional), build. The first build takes a few minutes, longer on a slower PC.
4. **Play** with the Play button or `fuseport\fuseport.exe`.

Your saves are in `fuseport\save`. The builder looks for new versions when it starts and rebuilds only what changed; your game and saves stay.

## Linux and Steam Deck

> **The Linux version is barely tested, far less than the Windows one. Expect bugs.** Keep copies of your saves, and please [report every problem](https://github.com/RichardJames571/fuseport/issues) with your distribution (or "Steam Deck") and `builder.log`.

It is a native build for x86-64 with a Vulkan driver, without Proton or Wine.

1. Download `fuseport-v<version>-x64-linux.AppImage` from [Releases](https://github.com/RichardJames571/fuseport/releases/latest) into a folder of its own, such as `~/Games/fuseport`.
2. Make it executable (file properties, or `chmod +x`), run it and follow the same four steps. If AppImages don't run on your system, use the `.tar.gz` and start `./FuseportBuilder`.
3. Play with the Play button or `fuseport/fuseport.sh`.

**Steam Deck:** build in Desktop Mode, add `fuseport/fuseport.sh` to Steam as a non-Steam game, then play in Game Mode.

## Controls

These are the standard controls. Change them in the game: **Esc > Sound & controls > Keys and buttons**.

| | Keyboard | Gamepad |
|---|---|---|
| Move | Arrow keys | Left stick |
| Confirm / back | X / Z | A / B (Cross / Circle) |
| The 3DS's X and Y | S / A | X / Y |
| Start / pause | Enter | Start |
| Fly forward / back | W / Q | RT / LT |
| Show both teams in a battle (hold) | C | LB (Nintendo: ZL) |
| Fast forward (hold) | Space | RB (Nintendo: ZR) |
| Full-screen map | Backspace or right Shift | Back / View |
| Search a character list | F | Left stick click |
| Show the other screen large | Tab | Right stick click |
| Settings | Esc | |
| Quick save / next slot / load (press twice) | F5 / F6 / F9 | |
| Screen layout / texture pack on or off | F2 / F4 | |

Keys go by their place on a US keyboard. On a German keyboard, Z is the key marked Y.

## FAQ

**Where can I get the game files?**
From your own 3DS and your own copy. Please don't ask for them or share them here.

**Do I need to keep my dump?**
No. After the build you can move or delete it, and later updates work without it.

**Can I continue my save from Azahar or Citra?**
Yes. The builder copies it over and backs up the save that was there.

**Is this an emulator?**
No. The game's code is translated into a PC program on your own computer. A runtime takes the place of the 3DS's system and graphics.

**Can I share the built game?**
No. It is made from your copy of the game. Share the link to this page instead.

## Known issues

See [the list of known issues](docs/known-issues.md). If something isn't on it, please [open an issue](https://github.com/RichardJames571/fuseport/issues) and attach `log.txt`. **Esc > Advanced > Copy info for a report** copies your version, graphics card and settings.

Please leave out game files, keys and ROM links. They can't be shared here, so posts with them will be removed. Thank you!

What changed in each version is in the [changelog](CHANGELOG.md).

## Building from source

Players don't need this; the release builds everything. For development, see [docs/building.md](docs/building.md). How the parts work: [one screen](docs/one-screen.md), [60 fps](docs/60fps.md), [texture packs](docs/texture-packs.md), [Linux](docs/linux.md).

## Support my work

If you enjoy my projects and want to support my work, you can donate on [Ko-fi](https://ko-fi.com/richardjames571). Donations support my
projects in general and help with server costs and other development costs. It's completely optional: my projects are
free and stay free, and everyone gets the same thing whether they donate or not.

## Credits

- [3dsrecomp](https://github.com/nathsou/3dsrecomp) by nathsou (EUPL-1.2): the translator and runtime fuseport is built on, with fuseport's own changes in `patches/3dsrecomp/`.
- [TriAevum](https://github.com/coccofresco/TriAevum) by coccofresco (GPL-3.0-or-later): reference for the single-screen layout and 60 fps work.

## License

fuseport's own code is licensed under GPL-3.0-or-later. See [LICENSE](LICENSE).

This is an unofficial fan project. It is not affiliated with or endorsed by Nintendo, Bandai Namco or Bird Studio/Shueisha. Dragon Ball Fusions belongs to its rights holders. This repository contains none of the game's code, assets or keys.
