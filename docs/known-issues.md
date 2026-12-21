# Known issues

Everything here is experimental. These are the known gaps of the current build; fixes land as they are made.
If you run into something that isn't listed, please report it on the [Issues page](https://github.com/RichardJames571/fuseport/issues).

## Fixed in 0.6.3

- A crash a couple of seconds after every start on some Intel Arc graphics (seen on an Arc B390 laptop).

## Fixed in 0.6.2

- The game could run slow and uneven on some PCs (its timing waited on the screen).
- A crash with no log details could happen while the game changed its internal resolution (e.g. opening the Warp map).

## Fixed in 0.6.1

- Freeform Fusion: Back on the partner list could freeze or crash the game with a lot of characters.
- A crash could leave a log without its details when another program had replaced the game's crash handler.

## Widescreen (experimental, off by default)

- Windows wider than about 16:9 (ultrawide monitors) show black bars at the sides.
- The picture can look wrong for a single frame at the moment widescreen is switched on or off.

## Smooth motion (experimental, off by default)

- There may still be one half-drawn frame when it steps down (a fix is in, but the problem was never seen in a test).

## Other

- 60 fps is an experimental setting; some animations and timings may still run at the wrong pace.
- The game itself must be the USA version with update 2.2.0. French, German, Italian and Spanish come from the
  European 2.2.0 update (see the builder's "Languages" page).
- Linux and Steam Deck are barely tested, far less than Windows. Please report anything you find.
