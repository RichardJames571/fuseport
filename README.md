# fuseport

<a href="https://recomplauncher.com"><picture><source media="(prefers-color-scheme: dark)" srcset="https://recomplauncher.com/assets/press/launcher/badge-light.svg"><img alt="Get it on RecompLauncher" src="https://recomplauncher.com/assets/press/launcher/badge-dark.svg" height="48"></picture></a>

**Dragon Ball Fusions, rebuilt for PC as a single-screen definitive edition.**

fuseport is a native PC recompilation of Dragon Ball Fusions (Nintendo 3DS). It is an attempt at making a definitive
edition of the game, with lots of quality-of-life and single-screen additions: everything from the 3DS's second
screen is redrawn into one picture, as if the game had been made for a single screen.

> **Everything here is temporary and extremely experimental.** Expect bugs, crashes and things that change or
> disappear between versions, and keep backups of your saves. "fuseport" is a working name.

## Highlights

- **One screen, done natively.** The game draws its own HUD on the main screen instead of a second window or an
  overlay: a round minimap in the field, Yes/No choices floating beside the dialogue, and a clean battle screen
  with both Ultra Gauges in a versus header at the top. Hold one key to see both teams.
- **Sharp text.** Every letter of the game's fonts is redrawn by this project's own tools, so text stays crisp at any
  resolution instead of being upscaled.
- **Texture packs.** Azahar / Citra packs (PNG or DDS, as a folder, .zip, .rar or .7z) load at run time; the 4K
  community pack works out of the box.
- **60 fps.** An experimental setting that runs the game's own logic at 60 (on by default).
- **Skip intro.** A setting that goes straight to the title screen, past the logos and the opening movie.
- **Flight speed.** Fly at 100%, 150% or 200% of the normal speed (settings menu); walking in towns is unchanged.
- **Restore swords.** The scenes where the US release swapped swords for wooden sticks use the original versions
  (a setting, on by default).
- **Made for controllers and keyboards.** On-screen prompts follow the device you are using (keyboard, Xbox,
  PlayStation or Nintendo layouts).
- **Keep your progress.** The builder imports a save from Azahar or Citra.

## Getting started

Releases ship a builder, not the game, like other recompilation projects. You bring your own copy; the builder turns
it into the PC game on your machine.

1. Dump your own copy with GodMode9 on your own 3DS: Dragon Ball Fusions (USA) as a decrypted `.3ds` / `.cci`, and
   its 2.2.0 update as a decrypted `.cia`.
2. Download the newest release from [Releases](https://github.com/RichardJames571/fuseport/releases), unzip it and run
   `FuseportBuilder.exe` (Windows 10/11 x64, a Vulkan GPU, about 3 GB free).
3. Follow the four steps: pick your game and update, add a texture pack (or skip), import a save (or skip), build.
   The first build downloads its compiler once (about 180 MB, checked against pinned SHA-256s) and takes a few
   minutes; later builds only redo what changed.
4. Play `fuseport\fuseport.exe`. Saves live in `fuseport\save`.

**Your dump after building:** not needed any more. The build copies everything the game uses into the fuseport
folder, so you can move or delete your original game files. Rebuilds and updates work without them, and the fuseport
folder itself can be moved anywhere.

**With RecompLauncher:** install fuseport there, pick your game and update on its setup screen, and it builds the
game for you (the same build, without the builder's window) and keeps it up to date. Its Add-ons step has the
builder's other choices: a texture pack, the European update for more languages, a save from Azahar or Citra, and key
files for an encrypted dump; 60 fps and outlines are on the
game's page. The launcher then handles updates, so the builder's own update check stays off in that copy.

The builder checks for new releases when it starts, updates itself and rebuilds only what changed, keeping your
tools, game and saves. The full player guide ships in the zip as `README.txt` (`builder/README.txt` here).

### Linux and Steam Deck (very buggy)

> **The Linux release (since 0.3.0) is VERY BUGGY and barely tested, far less than the Windows one.** Expect
> problems and keep backups of your saves. Please report every issue: [open an issue](https://github.com/RichardJames571/fuseport/issues) with your distribution (or "Steam Deck") and
> `builder.log` (no game files).

A native build, no Proton or Wine. Linux x86-64 with a Vulkan driver, about 3 GB free; the Steam Deck works
(build in Desktop Mode, play in Game Mode).

1. Dump your game and update as above.
2. Download `fuseport-v<version>-x64-linux.AppImage` from [Releases](https://github.com/RichardJames571/fuseport/releases)
   into a folder of its own (for example `~/Games/fuseport`), make it executable (file properties, or
   `chmod +x`) and run it. The same four steps follow. The first build downloads its compiler once (Zig, about
   85 MB, checked against a pinned SHA-256). If your system cannot run AppImages, use the `.tar.gz` instead: unpack
   it and run `./FuseportBuilder`.
3. Play `fuseport/fuseport.sh` (or press Play in the builder). Saves live in `fuseport/save`. On a Steam Deck, add
   `fuseport/fuseport.sh` to Steam as a non-Steam game (Desktop Mode: Steam, "Add a Non-Steam Game", Browse) and start
   it from Game Mode; the controller works as an Xbox pad.

The tools, the built game and `builder.log` go next to the AppImage, as they go next to `FuseportBuilder.exe` on
Windows. More in `docs/linux.md`.

## Controls

The game's own buttons map to a gamepad or to the keyboard. A (cross on PlayStation) confirms and B (circle) goes
back, by each pad's own labels. The title screen waits for Start (Enter on the keyboard). On the keyboard X confirms, Z
goes back, S and A are the 3DS's X and Y, and the arrow keys move. The keys go by their place on a US keyboard: on a
German one Z is the key marked Y, on a French one Z, A, W and Q are the keys marked W, Q, Z and A (the game's own
pictures show the letters of your keyboard). On top of those:

| | Keyboard | Gamepad |
|---|---|---|
| Fly forward / back | W / Q | RT / LT (R2 / L2) |
| Show both teams in a battle (hold) | C | LB / L1 (Nintendo pads: ZL) |
| Fast forward (hold; speed in the settings, Game) | Space | RB / R1 (Nintendo pads: ZR) |
| Show the other screen large (press again to go back) | Tab | Right stick click |
| Cycle the screen layouts | F2 | |
| Switch the texture pack on or off | F4 | |

## Status

Playable through the opening and battles, and changing quickly. Known problems are in `docs/known-issues.md`; open
decisions are in `docs/needs-approval.md`. How the pieces work: `docs/one-screen.md`, `docs/texture-packs.md`,
`docs/60fps.md`.

## Bring your own game

This repository contains **no game code, assets, keys or ROM data**, and never will.
To use it you must own the game and dump your own copy (for example with GodMode9 on
your own console). The builder reads your dump locally and builds everything on your
machine. Generated code and extracted files stay on your machine and are git-ignored.

Do not open issues or pull requests that contain game files, ROM links, keys or
extracted data. They will be deleted.

## Building from source

`scripts/build_release.sh [workdir]` makes the Windows release zip (run `scripts/build_windows.sh` once first for the
patched 3dsrecomp and the Windows dependencies). It builds the app with no generated code, builds
`FuseportBuilder.exe` from `builder/FuseportBuilder.cpp`, copies the builder, profile, button prompts, the
`README.txt` and the licenses, and refuses to package if any game file, generated code or personal data got in. Upload
the zip (named `fuseport-v<version>-x64-windows.zip`) to a GitHub release tagged `v<version>`; the builder's updater looks
for that name.

Versions are `major.minor.patch` (the `VERSION` file, now 0.1.3; the next release is 0.2.0): the patch number goes up for fixes, the minor one
for new features, and 1.0.0 is kept for a version that is complete and stable. Changes per version: `CHANGELOG.md`.

`scripts/build_release_linux.sh [workdir]` makes the Linux release the same way (on the oldest distribution it should
run on; see `docs/linux.md`): `fuseport-v<version>-x64-linux.AppImage` and `fuseport-v<version>-x64-linux.tar.gz`,
both uploaded to the same GitHub release.

For development, `scripts/build_windows.sh` cross-builds a full Windows build from Linux, and the game also runs on
Linux.

Before committing, enable the repository hook, which blocks game data and personal information:

    git config core.hooksPath .githooks

## Based on

- [3dsrecomp](https://github.com/nathsou/3dsrecomp) (EUPL-1.2): the translator and runtime,
  fetched at a pinned commit and patched from `patches/3dsrecomp/`. Not vendored here.
- [TriAevum](https://github.com/coccofresco/TriAevum) (GPL-3.0-or-later): reference for the single-screen
  layout and 60fps interpolation work.

## License

GPL-3.0-or-later for the original code in this repository. See `LICENSE`.
No license is granted for, and this project includes nothing from, the original game,
which belongs to its rights holders. This project is not affiliated with or endorsed by
Nintendo, Bandai Namco or Bird Studio/Shueisha.
