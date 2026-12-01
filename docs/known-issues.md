# Known issues

Everything here is experimental. These are the known gaps of the current build; fixes land as they are made.

## One screen

- Dialogue choices, the field map and the battle HUD are drawn by the game itself on the top screen. Other
  bottom-screen screens (pause, team, results, character creation) are still shown beside or over the picture as
  a card, and are being moved the same way.
- The field minimap is a round view of the game's own map; areas not yet explored show as they do on the 3DS.

## Graphics

- The sea can render near-black in some places (a shader difference under investigation).
- Smaller text drawn by the game a letter at a time is not yet redrawn sharp.
- Some button prompts (the red "A" over doors, the battle attack menu) still show the 3DS buttons with an Xbox
  or PlayStation controller.

## Other

- 60 fps is an experimental setting; some animations and timings may still run at the wrong pace.
- No save states yet.
- Only the USA version with update 2.2.0 is supported (the profile's addresses are for that program).
