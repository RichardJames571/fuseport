# Changelog

Versions are `major.minor.patch`. Everything before 1.0.0 is experimental.

## 0.1.1

- RecompLauncher support: `recomplauncher.json` in the release. The launcher asks for your game and update, builds
  the game with a windowless setup step (`builder\launcher_setup.bat`, the same build as the builder's), starts it,
  backs up its saves and shows the 60 fps and outlines settings on the game's page. A copy installed by the launcher
  never updates itself; the launcher does.
- The release zip is now named `fuseport-vX.Y.Z-x64-windows.zip`.

## 0.1.0 (first release)

- Builder: a step-by-step window (game and update, texture pack, save import, build) that makes the game from your
  own dump; updates itself from GitHub releases and rebuilds only what changed.
- One screen: the game's own minimap, dialogue choices and battle HUD drawn on the main screen; Tab shows the other
  screen large.
- Battle HUD: a versus header with both Ultra Gauges and the attack type at the top, the radar top right; hold C (or
  the left trigger) to show both teams. The prompt for that key follows the device in use.
- Sharp text: every letter of the game's fonts redrawn.
- Texture packs (Azahar / Citra, PNG or DDS; folder, .zip, .rar or .7z), always on except for the redrawn text.
- 60 fps (experimental, on by default for new players); outlines off by default.
