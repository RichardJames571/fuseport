# Known issues

Everything here is experimental. These are the known gaps of the current build; fixes land as they are made.
If you run into something that isn't listed, please report it on the [Issues page](https://github.com/RichardJames571/fuseport/issues).

## Changed in 0.6.4

- Finished pictures are copied out of the graphics card in one go. Meant for slow fights on Intel Arc (#15), not confirmed there yet.

## Fixed in 0.6.3

- A crash a couple of seconds after every start on some Intel Arc graphics (seen on an Arc B390 laptop).
- Loading a quick save closed the game when its folder had a space in its name.
- The Fill all Energy cheat was refused during battles.
- Status words could stay on screen during attack scenes.
- With Smooth motion on, a picture or two had the wrong shape as widescreen was switched on or off.
- The battle menu could vanish for the rest of a turn after the button that shows both teams was held at the wrong moment.
- A fighter's name plate could stay in a corner after that button was held.
- Messages named the 3DS button instead of the one you press.
- The "Teams" label covered "No" on the question about running from a battle.

## Fixed in 0.6.2

- The game could run slow and uneven on some PCs (its timing waited on the screen).
- A crash with no log details could happen while the game changed its internal resolution (e.g. opening the Warp map).

## Fixed in 0.6.1

- Freeform Fusion: Back on the partner list could freeze or crash the game with a lot of characters.
- A crash could leave a log without its details when another program had replaced the game's crash handler.

## Widescreen (experimental, off by default)

- Windows wider than about 16:9 (ultrawide monitors) show black bars at the sides.

## Smooth motion (experimental, off by default)

- On graphics cards that cannot keep up it turns itself down; motion can still be uneven there, most of all at 60 fps.
- There may still be one half-drawn frame when it steps down (a fix is in, but the problem was never seen in a test).

## Other

- 60 fps is an experimental setting; some animations and timings may still run at the wrong pace.
- The game itself must be the USA version with update 2.2.0. French, German, Italian and Spanish come from the
  European 2.2.0 update (see the builder's "Languages" page).
- On an Intel Arc B580 the game ran at about 15 pictures a second for long stretches in one player's log, with "Smooth edges"
  on. Since 0.6.3 that setting costs less, and the game lowers it by itself when a card can't keep up; not confirmed on that
  card yet. If the game is still slow on an Intel card, please open an issue with your log.txt.
- Linux and Steam Deck are barely tested, far less than Windows. Please report anything you find.
