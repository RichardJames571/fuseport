# One-screen play

With the profile in `profiles/00040000001aa900/profile.txt` installed next to the game files, the game starts in the
"Top screen only" layout and the runtime decides what to do with the bottom screen:

- Before the adventure (title menu, character creation), the bottom screen's menus show as a card over the top screen.
- In the adventure, the top screen fills the window and the bottom screen (the area map) sits in a corner.
- Whenever the bottom screen is black (logos, loading, dialogue, cutscenes) only the top screen is shown, and the
  corner view does not pop up for a black screen (patch 0008). A dialogue's list of
  choices (drawn on the bottom screen) shows as a card. These are told apart by how dark the bottom screen's
  picture is (the profile's `bottom_dark` value), checked through the prologue and the opening.
- Tab, or a click of the right stick, shows the other screen large for as long as needed. F2 cycles the layouts, and
  the choice is remembered.
- In battles the game draws its own HUD on the top screen: a versus header at the top (the player's Ultra Gauge, the
  attack type icon, the enemies' Ultra Gauge) and the radar top right. Holding C (or LB / L1 on a gamepad, ZL on a Nintendo one) shows both teams' lists, large, at the sides, with
  the mission banner; they stay out of sight otherwise. A small prompt under the radar names that key for the device
  in use ("C", or LB / L1 / ZL by the gamepad's kind), drawn by `tools/make_prompts.py` (profile `image` rules).

- Menus that used both screens are drawn by the game on the top screen (profile `uitop` rules, layout files found
  with `RECOMP_LOGCALL=3fd2e4`, which logs every layout the game loads): the Main Menu beside the logo, the Event
  List, Spec. Move List and Warp (list and details side by side), the Save menu and the system message box.

## Known gaps

- In-adventure menus and battles get the corner view for now (Tab enlarges the bottom screen). Telling them apart
  needs more game-state values, found by playing further.
- In character creation the card covers the character preview. Hiding the bottom screen's backdrop so the menu floats
  would fix it; that needs the backdrop pane's address.
- The value is an address in the 2.2.0 update's program. Other versions need their own.

## How the value was found

Memory snapshots (`RECOMP_MEMDUMP`) at known moments of a deterministic scripted run (`RECOMP_DETERMINISTIC=1`,
`RECOMP_INPUT`), compared for words that are stable in the adventure and different before it.
