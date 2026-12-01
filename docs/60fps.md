# 60 fps

Status: experimental, off by default. "60 fps" in the settings menu (shown because the game's profile supports it)
switches the game between 30 and 60 frames a second while it runs. Walking in the field has been measured to cover
the same distance per second in both modes, and the walk animation to play at the same speed. Most of the game has not been checked yet: expect some animations,
effects or camera moves at the wrong speed, and report them so they can be corrected one by one.

All addresses are for the 2.2.0 update's program.

## How the game paces itself

- The engine has a frame-rate setting. A function at 0x10c52c stores the rate in a global (0x6fed9c) and writes
  `60 / rate - 1` into the frame pacing structure (0x6fe584, field +0x1c). It is called once at start-up with 30.
- At the end of each frame (0x108130) the game waits for `[+0x1c] + [+0x20]` vertical blanks, swaps both screens, and
  waits for one more. With +0x1c at 1 that is two blanks a frame: 30 fps. With 0 it is one: 60 fps.
- About 170 places read the rate and add `60 / rate` to a counter, so timers count 60ths of a second whatever the
  rate is. Those behave at 60.
- The physics world (the object at `[0x6fe81c]`) keeps its own copy of the step, made once when it is created:
  +0xc8 the step as a float (2.0), +0xcc its inverse (0.5), +0xd0 the step as a byte (2). Velocities, gravity and
  friction are scaled by it in the body update (0x5161a0, a virtual method).
- Characters are not moved by velocity. Their controller adds a fixed distance per frame to the body's
  "move this frame" vector (body +0x3c, three floats), which the body update adds to the position unscaled. This is
  why walking doubled at 60 even with the rate and the physics step corrected.
- The effects system has its own step: a float 2.0 at 0x6fecb8 (written once at 0x5014c8), read through 0x6fecb4.

## What the profile does when the setting is on

| Change | Why |
| --- | --- |
| rate (0x6fed9c) = 60, pacing (+0x1c) = 0 | one game frame per vertical blank; the engine's timers follow |
| physics step = 1.0, inverse = 1.0, byte = 1 | the physics world copied the step while the rate was still 30 |
| effects step (0x6fecb8) = 1.0 | effects advance half as far per frame |
| animation step (0x6fed74) = 1.000122 | menu screens keep their animations at single speed (see Menus) |
| `scale 0x5161a0 r0 0x3c 3 50` | the per-frame character move is halved as the body update is entered |

When the setting is off the profile writes the original values back, so it can be switched while playing.
With the setting off a scripted run is identical to one without the profile lines (same positions frame by frame).

## Measurements (deterministic scripted run, same inputs, walking forward)

| Mode | Distance per vertical blank at full speed |
| --- | --- |
| 30 fps (original) | 0.1083 (0.2167 per game frame) |
| 60, rate and pacing only | 0.2167 (double) |
| 60, plus the physics step | 0.2167 (double: walking does not go through velocity) |
| 60, plus the halved per-frame move | 0.1083 (0.1083 per game frame) |

The walk animation was compared too (pictures every two vertical blanks, the difference between pictures a given
time apart): the cycle repeats after the same time in both modes, so animation playback follows the engine's rate.

## Menus

Menu and HUD screens advance their layout animations in 0x512978, by `speed (+0xf4) x step x [0x6fed74]` per frame.
0x6fed74 is a global float, 1.0. When a screen is built (0x53bd84, 0x53c5b4, 0x5425d0, 0x543598) it reads that
global and, if it is exactly 1.0, sets its animation speed to 2.0: the animations are authored for 60 and the game
plays two steps per 30 fps frame. In 60 mode the profile writes 1.000122 (0x3f800400) to the global, the test fails
and the speed stays 1.0. Measured on a front end screen: counters advance 2.0 per game frame at 30 and 1.0 per game
frame at 60, the same per second. A screen that is already open when the setting is switched keeps its speed until
it is built again.

## Only in the adventure

The profile applies 60 mode only once the adventure has started (`mode == 10`) and writes the original values
otherwise. The logo fades were timed and take the same time at 30 and 60, and the menu fix above works in the
front end too, but the scripted test run goes out of step when the front end runs at 60 (loading is shorter), so
the rest of it could not be compared automatically. Removing `and mode == 10` from the profile turns it on
everywhere for anyone who wants to try.

## Known differences at 60

- Speed ramps that add a fixed amount per frame reach full speed in half the time (the player is about half a step
  ahead of a 30 fps run after starting to walk). The camera's smoothing is per frame too.
- Anything else that moves a fixed amount per frame without going through a physics body is still twice as fast.
  Those need to be found by playing: battles, flight and cutscenes have not been checked.

## How to find the next one

`RECOMP_WATCH=<address>[+bytes] RECOMP_WATCH_FROM=<frame>` logs every write to a guest address with the recompiled
function that made it, which is how the movement code was found: dump memory at a few frames while something moves
(`RECOMP_MEMDUMP`), find the float that changes, watch it, read the function. `RECOMP_FPS60=1` turns the setting on
for a scripted run. The `scale` profile rule multiplies floats in an object as a virtual method is entered.

## Fallback

If the long tail of per-frame code turns out too long, the alternative is frame interpolation in the renderer (the
game stays at 30 and in-between pictures are drawn). That is a large change to the Vulkan backend and has not been
started.
