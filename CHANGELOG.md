# Changelog

Versions are `major.minor.patch`. 1.0.0 is kept for a version that is complete and stable.

## 0.7.1

- **Fill all Energy** could always say "try again in the field" when the game was played in Italian or some other languages, in the USA and the European version (#18). It now works in every language.
- **All seven Dragon Balls** (Esc > Cheats) could do nothing for the same reason.

## 0.7.0

**New**

- **The European version, experimental.** Give the builder (or RecompLauncher's Easy Setup) your European game and its European 2.2.0 update, just like the USA ones. English, French, German, Italian and Spanish are all in it. We could only test it with the European update and program, not with a complete European copy, so please tell us how it goes. A Japanese copy can't be the main game yet; the builder now says so and tells you what it can be used for.
- **Mods.** Put a mod into the mods folder, as a folder or a .zip. It is on from the next start, and Esc > Mods switches it off and on. Mods made for the 3DS work as they are. If two mods change the same thing, the page says which one wins. If the game crashes soon after it starts, it leaves the mods out the next time. How to make your own: `docs/mods.md`.
- **Mods can add characters and EX Fusions**, up to 53 characters. Switching such a mod off keeps your save safe: the character waits until the mod is back.
- **Mods can add transformations**, up to 4, for the game's characters, added ones or your own: with their own look, aura, strength and length. Nothing of it goes into your save.
- **Play with others, experimental.** Battles and Special Move trading work between two PCs on the same home network, or over the internet. You choose the same things in the game's Local Multiplayer as on the 3DS. The game asks you once, before anything is sent, and players far away never see your internet address. Your mods may differ: both games use what they have in common. We could only test it with two copies on one PC, so please tell us how it goes between two homes. The server is free and has a daily limit; if it is used up, play goes on at 0:00 UTC.
- **StreetPass over the internet:** meet other players' cards and teams while you play, fight them, and use their characters for Freeform Fusion. This has a question and a switch of its own.
- **Ziku-kan Radar:** finds networks to scan without a 3DS, so all its rifts and their characters can be reached.
- **Esc > Playing together** shows whether you are looking for a player or playing with somebody, and switches each of these on or off. What is sent and kept: `docs/online.md`.
- **Profiles.** Each has its own mods and its own save, so you can try things without touching your main game.
- **Any color** for your character's skin, hair, eyes and clothes, with three sliders.
- **17 more body types, and poses** you can pick yourself: standing, second and victory pose.
- **The Changing Room changes everything:** also hair, face, eyes, skin, body type and poses.
- **Dress your allies too.** In the Changing Room, the top face button (Y on an Xbox pad) or a click on the name picks any ally you have recruited: hair, colors, clothes, face, body type and poses. Battles, menus and icons show it, and "Original look" puts everything back. The look belongs to the character, so the same one met as an enemy wears it too.
- **Search on the character lists.** Press F or click the left stick and type a name or a number. With a gamepad, letters are picked on a pad on screen. The same pad works for naming your hero.
- **Change any key or button** in Esc > Sound & controls > Keys and buttons. The pictures of buttons in the game follow.
- **Gifts and Edit characters** on the Cheats page: recruit everyone, top level for all allies, all clothes, the seven Dragon Balls, and any ally's level and Special Moves. A copy of your save is made first.
- **New cheats:** Full Ultra Gauge, Unlimited ki, and Super Saiyan 2 and 3 for your fighters who can turn Super Saiyan.
- **Sharp character icons** in the character lists (on by default).
- **"Sharp menus and textures"** makes the game's own art look cleaner without a texture pack. It replaces the old "Upscale textures" setting and is off by default (Esc > Picture). Texture packs work the same as before.
- **Hold Start to skip** conversations and story scenes.
- **A copy of your save each time you save.** Older ones are thinned out by age, and Esc > Saves > Backups brings one back.
- **Add to Steam** in Esc > Game, with pictures for your library.
- **QR code rewards** in Esc > Game: the characters and clothes that came from QR codes.
- **The character's number** on the Profile page of its card.
- **Profiles as files:** save a profile as one file to keep it or to take it to another PC.
- **"Copy info for a report"** in Esc > Advanced puts your version, graphics card and settings on the clipboard, without names or folders.
- **A new look** for the Esc menu, its messages and the builder's window, in the style of the game's own menus. The frame rate counter is new too, and shows the added in-between pictures separately.
- **Flight turning** in Esc > Game: how quickly you turn while flying, from 25% to 150%.
- **New versions are announced** with a small line on the title screen. Nothing is downloaded by itself, and you can switch it off.

**Better**

- Fast forward now draws fewer pictures instead of rushing through all of them, so it is faster on weaker PCs, and the sound stays normal.
- Menus moved to the main screen can be clicked with the mouse, right where the buttons are drawn. A click also goes on with a conversation.
- The battle camera goes round a fighter on its way back instead of through them, and moves at the right speed at 60 fps. After a transformation there is no more picture of the old look or an empty place.
- Pictures in moved menus sit exactly where they belong.
- **The game's menus are tidier on one screen.** Characters and their cards are no longer covered on the character lists, Team Edit, the Changing Room, the fusion pages and Special Move learning. The lists run in one row along the bottom, and questions with Yes and No have the same place on nearly every page.
- One click on Yes or No chooses it.
- Teachable Characters no longer stops for a moment at every move when you have very many allies.
- Starting a new save stays on one screen the whole time.
- An encrypted game that needs a `seeddb.bin` now says so plainly, and the builder takes that file like the other key files.
- More of the menu is translated into French, German, Italian and Spanish.

**Fixed**

- With 60 fps on, flying turned and climbed twice as fast as on the 3DS. It now turns at the original speed.
- On the title's Options page, the "Press Start" banner could come back over the menu.
- On the same page, the "Delete Save" button was cut off at the right edge.
- Some buttons in moved menus did not react to clicks.
- The game did not start from a folder with letters of other languages in its name (needs Windows 10 version 1903 or newer).
- Minimizing the game could crash it on some PCs.
- Saying No to "Use this character?" no longer brings back two screens.
- After "Save and quit", the title and the Main Menu could show both screens side by side.
- Some titles had no space between two words.

**Also**

- "Restore swords" is now "Original scenes and signs" and puts back everything the US release changed: also Satan City's name on its signs and posters. With your own Japanese copy of the game (a new, optional choice in the builder and in RecompLauncher's Easy Setup) also the city's banner, one background picture and the sounds of three sword attacks. The language stays yours.
- RecompLauncher's Easy Setup now offers everything the builder does: a texture pack, more languages (from the European update), your save from Azahar or Citra, and key files for an encrypted dump. All of them are optional, and a wrong file is pointed out before the build starts.
- Bringing a save over: you can now choose the emulator's own folder, and the newest save of the game in it is found for you.
- The builder has a small "Donate (Ko-fi)" link, if you want to support my work. It's optional, and nothing is unlocked by it.
- Linux and Steam Deck are still barely tested, far less than Windows: expect bugs, and keep copies of your saves.

## 0.6.4

- Finished pictures are now copied out of the graphics card in one go instead of being written to the PC's memory in very many small pieces. This is our best guess at why fights are slow on an Intel Arc B580 (#15); it is not confirmed on that card, and other cards should notice no difference.
- The log now says how the graphics card's time is split between drawing, screen images and copies back to the game, to help with speed reports.

## 0.6.3

- Fixed a crash right at start-up on some Intel Arc graphics (seen on an Arc B390 laptop). The game saved its copy of the compiled shaders while it was still building new ones into it, and that driver crashed on it; the save now waits until nothing is building. If saving ever crashes anyway, the next start runs without that copy instead of crashing again (and after a second such crash it stays off on that PC).
- Loading a quick save no longer closes the game when its folder has a space in its name (for example "My Games"). If the game ever fails to start again by itself, it now says so.
- The Fill all Energy cheat now works anywhere once a save is loaded, also in the middle of a battle. Before, it could say "try again in the field".
- Motion at 30 fps should be more even on graphics cards that are slow to show each picture (#15). This is about the choppier fights some players saw since 0.6.2. We could only test it with a simulated slow card, so please tell us how it runs for you.
- "Smooth edges" makes about a quarter less work for the graphics card and looks the same. If a card still can't keep up, the game lowers the setting or turns it off by itself until you close the game, and says so on screen; your own choice stays saved. This is for the slow game on an Intel Arc B580 (#15), and is only tested on a card slowed down on purpose.
- Automatic resolution can no longer stop adjusting itself after a while on some graphics cards.
- Status words such as "Unseal" no longer stay on screen during attack scenes after you hold the button that shows both teams (#15).
- Widescreen with Smooth motion: switching widescreen on or off no longer shows a picture or two in the wrong shape.
- The battle menu no longer vanishes for the rest of a turn when the button that shows both teams (LB / C) is held as the menu opens or closes (#8).
- A fighter's name plate no longer stays in a corner after you hold that button.
- Smooth motion is more even on graphics cards that are slow to show each picture, and turns itself down when a card cannot keep up.
- The game now prepares the effects it is known to use at start-up, so the first minutes after installing (or after a graphics driver update) should be a little smoother.
- Messages that name a button now show the button you really press, on a controller or the keyboard (also German, French and other keyboard layouts), instead of the 3DS one.
- The "Teams" label no longer covers "No" on the question about running from a battle.
- The Back button's red shadow no longer sticks out behind the button shown in its place.
- A panel the game has closed (the radar, for example) can no longer come back by itself.
- If an effect ever crashes the graphics driver, the game no longer remembers it and builds it again at every start; after two start-up crashes in a row over remembered effects, it starts with a fresh list.
- Builder: long lines are no longer cut off at the right in a small window.
- The log from before a restart (a quick load, or "Restart game") is now always kept as log.txt.prev, and the log says how busy the graphics card is, to help with speed reports.

## 0.6.2

- **The game no longer slows down on some PCs** (#15). It now keeps its own steady 60 ticks a second; before, our timing waited on the screen every tick, and on some setups it could drop to about 45 ticks a second, so it ran slow and stuttered.
- Fixed a crash with no details in the log that could happen while the game changed its internal resolution, for example when opening the Warp map (#14).

## 0.6.1

- **Freeform Fusion:** pressing Back on the "Choose a Fusion Partner" list no longer freezes or crashes the game when you have a lot of characters; every recruited character is still in the list and can be picked (#13).
- Crash logs: a crash now always writes its details to the log, also when another program (an overlay, a driver, another crash reporter) had replaced the game's crash handler.

## 0.6.0

- The radar and battle bars no longer cover a Zenkai Attack.
- Fullscreen: no more brief flash of an old picture on some NVIDIA cards.
- Widescreen: start-up logos and other full-screen pictures keep their shape instead of being stretched.
- Widescreen: switching it on or off in the settings no longer shows a stretched picture for a moment.
- Widescreen: the two characters in Photo Fusion stand at the right distance.
- Smooth motion: button prompts no longer appear or vanish one picture early.
- Learning Machine: the move lists no longer flash back between two of Trunks' messages.
- Builder: adding the European languages no longer fails with an "ID" error on some update files (#11).
- Widescreen: the Dragon Ball History list reaches the screen edge, with its scroll bar.
- Widescreen: the Photo Fusion page shows one screen instead of two side by side.
- The stray "Select" label no longer shows on "Go outside?" and other dialogue boxes.
- Learning Machine: Trunks' text and name no longer sit on the box's round badge.
- **Freeform Fusion works without StreetPass:** your own recruited characters, each at its own level with its own Special Moves, are the fusion partners (#10).
- StreetPass: leaving the StreetPass menu after registering no longer shows "An error has occurred with StreetPass", and the registration is kept after a restart.
- Fast forward now always speeds the game up, also when its setting was at or below the game speed.
- A button, mouse click or touch still held when the settings menu (Esc) closes no longer counts as a new press (Start on the title opened the Main Menu).

## 0.5.2

- **Fixed the battle menu buttons vanishing for the rest of a fight** after using the team key (L1 / LB / C) at a turn change.
- **Closed the last rare case of the battle results-screen freeze.**
- **Multiplayer lobby pages** and the team cost limit page now show on one screen.
- **Notices** (new ally, new clothing, Learning Machine) now have a backing and are easy to read; "EXP earned" reads correctly.
- **Learning Machine:** Trunks's dialogue no longer covers the energy list.
- **Tips List** title and the **Dragon Ball History** name bar fixed.

## 0.5.1

- **RecompLauncher:** the launcher was ignoring fuseport's setup file, so Easy Setup, the settings in the launcher and
  save backups didn't come from fuseport. Fixed. The launcher now also checks that the files you pick are Dragon Ball
  Fusions (USA) and its 2.2.0 update, and the Linux download carries the setup file too. Nothing in the game itself
  changed.

## 0.5.0

- **More languages: French, German, Italian and Spanish** (optional). The builder has a new "Languages" page: add
  the European release's 2.2.0 update (.cia) from your own 3DS and it makes the four languages from it (about a
  minute; the European game itself is not needed). Choose one in the in-game menu (Esc, "Language"); it applies from
  the next start. Only the game's text, its pictures with words and its fonts come from the European update:
  everything else stays your US game's. "Restore swords" works in every language. English is unchanged.
- **Smooth motion** (experimental, off by default; in-game menu: "Smooth motion"). For displays faster than 60 Hz: the
  game draws extra in-between pictures between its own frames, so movement looks smoother at 120 or 240 pictures a
  second (Off / 120 a second / 240 a second / Match the display). The game itself still runs at its normal speed. It
  never shows more than your display can, and steps down by itself if the graphics card cannot keep up. On 144 and 165
  Hz displays it shows 120 a second, which can look slightly uneven without variable refresh rate (FreeSync / G-Sync).
  Vulkan renderer only.
- **Smooth motion** now also covers fades, panels sliding in, the battle timeline and other HUD pieces that move,
  and scrolling textures such as clouds. Text stays sharp: it is never blended between two frames. The field
  minimap still moves at the game's own rate.
- **New in-game menu** (Esc). One panel with the sections on the left (Game, Picture, Sound & controls, Saves,
  Cheats, Advanced) and their settings beside them, switches for On/Off, one short explanation for the row you are
  on, and key hints that follow keyboard or controller. Every setting is still there; some moved or got a plainer
  name (Graphics is now Picture, "Internal resolution" is "Resolution", "Anti-aliasing" is "Smooth edges").
- **The in-game menu follows the game's language.** With the game in French, German, Italian or Spanish, the Esc
  menu and the quick-save messages are in that language too, and the team names (Team A to Team H) of a save made
  in English show in the game's language.
- **Classic 3DS layout** (Esc menu, Picture): both screens as the 3DS shows them, with the menus and HUD where
  the 3DS had them, for players who prefer the original. Off by default; it applies from the next start.
- Sort Refine (a list's Sort page) and the QR Code page are on one screen too.
- New players can get through the first start with Enter; the builder lists the keyboard keys.
- Autosave no longer saves over a shop or quiz list that opens right as it saves.
- Profile page: no hint line alone on a black screen as it opens.
- Saves made inside a Timespace Rift load on one screen.
- Enter skips the opening movie, and the Press Enter sign no longer flickers over it.
- The Training List's Back label no longer lingers after the list closes.
- Frame rate counter: with Smooth motion on it shows both numbers, the game's frames and the pictures shown a
  second (for example "60 fps  240 fg").
- **Fast forward:** hold RB (R1, or ZR on a Nintendo pad) or Space and the game runs three times as fast, without
  sound; let go and it is back to normal. How fast (200, 300 or 400%) or Off: Esc > Game > Fast forward.
- **Language picker at the first start.** With the European languages added, the game asks once, before the title
  screen, which language to play in (English, Deutsch, Español, Français, Italiano), and starts straight in it.
  Keyboard, controller and mouse all work. Change it later in the in-game menu (Esc, Game, "Language").
- **Learn any Special Move** (Esc > Cheats, off by default): your own character can learn and set every Special Move,
  whatever its race or level. Moves you learn stay when you turn it off.
- **Fuse without requirements** (Esc > Cheats, off by default): any two characters that have an EX Fusion can fuse
  without its level or story requirements. Energy is still needed.
- **Fixed a freeze on the battle results screen** (the game stopped with one character card still loading). It could
  happen at random after any battle.

## 0.4.0

- **Sharper picture** (Vulkan renderer). Internal resolution can go above 4× (in-game menu, Graphics page: up to
  8×, as far as the graphics card's memory allows; "Auto" now goes up to 6× on large windows and screens). Edges of
  cut-out textures (leaves, grass, fences) are softened along with the anti-aliasing setting, and with anisotropic
  filtering on, floors and walls no longer show a line where a texture switches to its smaller copy.
- **Sharper Dragon Ball icons** (with a texture pack). The seven ball icons in the field's bar and the pause menu
  are cut from the pack's large picture of the balls themselves instead of an enlarged 18-pixel icon (new profile
  rule `texcrop`). Without a texture pack nothing changes.
- **Widescreen** (experimental, off by default; in-game menu, Graphics page: "Widescreen"). In a window or screen at
  least 16:9 wide the picture fills 16:9 (or a maximized window a little wider than that) instead of the 3DS's 5:3
  with bars at the sides: the 3D view shows more of
  the world at the left and right, text, icons and menus keep their shape, and bars and backdrops that ran to the
  screen's edge still do. Interface pieces by the screen's edges (the battle radar and team lists, the minimap, Back
  and the buttons along a side) sit by the wider picture's edges, as far from them as on the 3DS. Vulkan renderer
  only.
- Special Move Learning Machine: with autosaves on, the "Choose a Special Move to learn" screen could come up
  without its cursor and stay stuck (an autosave started just as it opened). No save is made on the move learning
  screens now; it is made once they close.
- Dragon Quiz: with autosaves on, an autosave could start while the genre list or a question was up (a save
  held back by the 2 minute gap came due there) and leave the answers dead, the game stuck. No autosave or quick
  save is made any more while a town service runs (the Quiz, the Learning Machine, shops, Team Edit, the Changing
  Room...) or a talk box or choice list is open; the save is made once you are walking again.
- No more flash of both screens side by side around the game's notices ("<name> has become your ally!", "You can
  now buy new clothing!", a Training reward) or between a shop's messages: the top screen stays alone while a
  one-screen page comes up or closes. A page that still lives on the bottom screen shows side by side 2 seconds
  after it opens.
- Title screen: pressing Start no longer flashes the bottom screen ("Press button to start") for a moment
  before the Main Menu; the logo stays up until the menu slides in.
- Title screen: going back from the Main Menu (B) returns to the "Press Start" screen drawn on one screen, as at
  first start, instead of the game's bottom-screen picture.
- Photo Fusions on one screen: the Take Photo page shows the START FUSION! button between the two faces and Back in
  the top left, instead of both screens side by side; opening and leaving its menu no longer flashes both screens.
- Multiplayer Room in the adventure (pause menu, "Ziku-kan Quest" list) on one screen, laid out as the title
  screen's room, instead of both screens side by side.
- Ending credits on one screen: the cast and staff names (the 3DS's bottom screen) show at the left of the story
  pictures, above the running characters, instead of staying on the hidden second screen.

## 0.3.1

- **Autosave** (on by default; in-game menu, Saves page: "Autosave after battles and talks"). The game makes its own
  save, "Saving..." box and all, each time you have control again after a battle; after talks and events at most
  every 2 minutes. Never while you are just walking or flying, and no quick save slot is touched.
- **Fix: a freeze after battle results** (seen after World Tournament fights). With the Vulkan renderer, a finished
  picture could be written into memory the game had already reused. Late writes now only land if the game has not
  touched that memory.
- **Fix: "Skip intro" did nothing on some graphics cards**: the opening played in full.
- **Fix: short frame drops** introduced in 0.3.0 by the freeze guard (it took a lock hundreds of times a frame).
- **The mouse pointer hides** while you play with a keyboard or controller and comes back when you move the mouse.
- One screen, drawn by the game itself instead of copied pictures (no more brief flash of two screens): the pause
  menu, battle results, and the second page of Special Move learning.
- Battle: the Teams view (hold C / LB) no longer overlaps the radar; the radar and the Teams prompt stand aside
  during attack scenes.
- A Main or Sub event's "successfully cleared!" notice shows beside the player, not over the event card.

## 0.3.0

- **Fix: the game could freeze right after a battle** (most often after the fights near Fortuneteller Baba's). The
  one-screen code kept adjusting the battle's display after the game had freed it; once that memory was reused, the
  game's memory bookkeeping got damaged and the game looped forever. Freed screens are now dropped the moment the game
  frees them.
- **Cheats** in the in-game menu (Esc): Fill all Energy (up to what your team can carry), Play Coins to 300, and Skip
  ahead one day (for the once-a-day Quiz and Adventure Bonus; save, then restart and Continue for it to count). Cheats
  change your save once the game saves.
- **Button prompts** setting (in-game menu, Graphics): Auto (follows your controller), Xbox, PlayStation, Nintendo or
  Keyboard, for pads that are detected wrongly (e.g. custom or remapped controllers).
- One screen: replacing a Special Move when a character's list is full (the list of current moves now shows beside the
  card), the "has become your ally!", "You can now buy new clothing!" and Time Rift story notices, the barrier unlock
  orb, the Multiplayer Room (with Change Title and Players Met), the "Use this character?" step of character creation,
  Training Information, Freeform Fusion's "Choose a Fusion Partner" and Shenron's "Choose your wish!".
- **Linux (x86-64) and Steam Deck: a native release. It is VERY BUGGY and barely tested** (far less than Windows):
  expect problems, keep backups of your saves, and please report every issue on GitHub. An AppImage of the builder
  (`fuseport-v<version>-x64-linux.AppImage`, and the same files as a `.tar.gz`) does what the Windows builder does:
  pick your game and update (encrypted dumps with your own boot9.bin), a texture pack, a save from Azahar / Citra
  (Flatpak installs too), then Build. It downloads its compiler once (Zig, about 85 MB, pinned) and builds the game
  into a `fuseport` folder next to the AppImage; `fuseport/fuseport.sh` starts it (on a Steam Deck, add that file to
  Steam as a non-Steam game). No Proton needed. If anything goes wrong on Linux, please report it on GitHub (without
  any game files).
- Battle team list: the star beside a recruitable enemy's level is the game's star again (it was shown as a gamepad's
  A button).
- Texture packs: the open sea is blue again with the 4K pack (it was black). Some pack images lost the colour under
  their transparent parts, and the game draws the sea from that colour; it is now filled back in from the game's own
  texture when a pack image has lost it.
- Shift+F12 also saves the next frame's drawing work (a `dump_<frame>` folder next to the game, about 140 MB) for
  replaying a drawing bug; F12 alone is unchanged.
- Battles: the team view (LB / L1) and the radar could stay empty in a battle that came soon after another one. The
  previous battle's hidden panels were still remembered after that battle ended, and once their memory was reused
  the game's other pictures were taken off screen in their place; panels from a finished battle are now forgotten.
- One screen: the Quiz (genre list on the right of the plaza, the "Anime Part 1" / "All done!" banners across the top,
  the questions and answers) and new-game character creation (race, gender, parts, outfits and colours beside the
  character, as in the Changing Room) are drawn on one screen.
- One screen: the Special Move learning screen after a battle is laid out like the Spec. Move List (it was cut into
  strips by the results screen's rules). Trunks' first-time explanation on that screen is shown on the top screen
  too (it was out of sight).
- One screen: the Profile (card, Change Title, Players Met), the Colosseum (Today's Tournament, Ranking Outlook,
  100 Man Fight) and Fusion pages (EX Fusion partner pick, Reverse EX Fusion, Freeform Fusion) are drawn on one
  screen. Pages that only show with more of the game played (filled title and player lists, a registered Freeform
  Fusion character) are not yet seen in play.
- One screen: the Colosseum's "Enter the tournament?" prompt no longer sits over the rules, and the reward screens
  after the Adventure Bonus (EXP earned, energy, saving) are drawn on one screen.
- Map: Select (Backspace or right Shift on a keyboard, Back / View on a gamepad) opens the area's map full screen
  while you walk around; A changes its view (place names), Select or B closes it. Elsewhere Select works as before.
- Quick saves: F5 saves to the current slot (three slots; F6 picks the next one), and F9 pressed twice within three
  seconds loads it. The in-game menu has the same (a "Quick save slot" row, and "Load quick save" with a confirmation).
  A quick save uses the game's own save, so a load starts again at the entrance of the map it was made in. Before a
  load the current save is backed up (the last three such backups are kept), and a slot is only used once it was
  written whole.

## 0.2.1

- Battles in the Cell Games area (and any other area whose battles run without the usual battle object): the battle
  HUD shows on your turn, LB / L1 opens the team view, and the attack menu keeps its backgrounds. Found by checking
  the battle object itself, so every such area is covered, not a list of places.
- One screen: a hidden battle panel's words, numbers and bars (the attack menu's labels, the team lists' numbers, the
  battle goal's green bar) no longer stay on screen; they leave the game's own draw list while hidden.

## 0.2.0 (released; includes the unreleased 0.1.3)

- One screen: the Main Menu is drawn beside the logo; the Event List, Spec. Move List and Warp show their list and
  their details side by side on one screen; the Save menu's buttons and its question box ("Save current adventure
  progress?", "Save canceled.") are drawn over the field. No more side-by-side screens in these menus.
- New "Restore swords" setting (on by default): the attack and story scenes where the US release swapped swords for
  wooden sticks use the original versions, which are still in the US game files.
- Your dump after building: the builder now says plainly that your original game files aren't needed once the game
  is built (you can move or delete them). Choosing the same dump from another folder no longer extracts it again, and
  a rebuild after moving or deleting it uses what was extracted before.
- Builder fixes: the update chosen as the game (or the same file twice), seed-encrypted dumps, a leftover update.tmp,
  choosing the installed texture pack again, and a save import leaving old save files behind are all handled with a
  clear message; a rebuild now notices every changed runtime header.
- Profiles: a colour check that tests red, green and blue separately (`in 0xRRGGBB..0xRRGGBB`), used by the new
  Options rules; the older checks stay as they are until each is measured (a blind conversion broke three screens in
  testing). A menu's node is moved only while it is still that menu's (a freed menu's memory can hold another one).
- One screen: the Character List, Training List and Options (pause menu and title) are drawn on one screen, and
  Team Members shows its team strip. Polish across the pause menu's entries: bigger Event List and Warp lists, a
  "Back" label beside every B button, Options' help line and mission bar no longer cut off.
- An Xbox button icon no longer generated was still shipped; removed.
- One screen: the Clothing Shop (both of its lists beside the character, above Current Energy).
- One screen: the Special Move Learning Machine, Team Edit (with Switch Chara.), Dragon Ball History, the Changing
  Room (parts, outfits and colours; new-game character creation is unchanged), the Adventure Bonus cards and the
  Tips list, all drawn by the game on the top screen and polished to the pause menu's standard.
- Profiles: `uitop ... only when <condition>` moves a layout only when the condition holds as it loads (for pages a
  town menu shares with the new-game screens).
- Tests: the Clock setting's offset now also applies in deterministic test runs, so once-a-day menus can be reopened.
- Photo Fusions no longer stops with a fatal error: the game gets a working camera service. The camera view opens
  (a plain grey picture, as there is no camera), but a portrait can't be taken yet.
- Tests: live `CALL` / `PEEK` commands (RECOMP_LIVE) run a game function from a test, used to open any town
  service's menu in one step.

### 0.1.3 (never released on its own)

- Builder and RecompLauncher setup: if Windows' tar cannot unpack a download ("Could not download Python (unpacking failed)" on some PCs), it is unpacked with .NET's zip reader instead.
- Builder: the first step says plainly to add either the game and its 2.2.0 update, or one game file that already has the update in it.
- Pause menu: no longer flickers between the one-screen layout and both screens side by side.

## 0.1.2

- Builder: a game or update file that is still encrypted is now said so plainly, and the builder decrypts it
  itself with your own 3DS's boot9.bin (and aes_keys.txt for the update), which it asks for (or finds in Azahar's
  or Citra's folder).
- Builder and RecompLauncher: a game file that already has the 2.2.0 update in it works on its own; the update
  .cia is then left out.
- Windows: if the game crashes, `log.txt` now ends with a short crash report (the error, where it happened and the
  call stack), so bug reports can say what went wrong.
- Xbox and PlayStation pads: A / cross confirms and B / circle goes back, and the on-screen prompts say so.
- Title screen: the logo with "Press Start" first, then the main menu.
- Pause menu: one screen (energy on the left, menu on the right over the field) for every save, also with all
  entries unlocked, with no flicker as it opens.
- Xbox and PlayStation pads: fly forward / back on RT / LT (R2 / L2), the triggers most PC games use; the team view
  moved to LB / L1. Nintendo pads keep the 3DS layout.
- Battles: the team view darkens the screen behind both teams' lists so they stand out.
- Main menu: a "Back" label beside the Back button.
- Battle results: the Results card fills the screen, with the "Next" button in its corner, instead of two small
  screens side by side.
- Battles: while the team key is held, the attack menu, the special move list and the name tag step aside so both teams' lists
  are clear.
- Field: no more brief two-screen flash as a battle starts, and no black box in the minimap corner as a dialogue
  opens.
- Settings: "Flight speed" (100%, 150%, 200%) makes flying faster; walking in towns and other characters are
  unchanged, and it works with 60 fps on or off.
- Graphics: the 3DS's procedural textures (generated in the GPU, often used for water) are now drawn by the PC
  renderer instead of reading as black; a likely fix for the dark open sea (not yet checked there).
- Xbox and PlayStation pads: 13 more of the game's 3DS button icons follow the pad (the touch buttons' A / X / Y,
  START, the D-pad and the Circle Pad shown in the game's text).
- Settings: "Skip intro" goes straight to the title screen (about 12 seconds after start), past the logos and the
  opening movie. Off by default.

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
