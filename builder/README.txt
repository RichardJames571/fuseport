fuseport
========

A fan PC version of Dragon Ball Fusions (Nintendo 3DS), built on your PC from
your own copy of the game.

  *************************************************************************
  *  fuseport is an attempt at a definitive edition of the game:          *
  *  one screen, and many quality-of-life additions.                      *
  *                                                                       *
  *  It is still being worked on, and there can be bugs.                  *
  *  Keep copies of your saves.                                           *
  *************************************************************************


What this is
------------

This zip does NOT contain the game. It contains:

  FuseportBuilder.exe  the builder: turns your own dump into the game
  builder\             what the builder uses (the fuseport app, which is the
                       runtime without any game code, the recompiler, this
                       edition's profile, button prompts and redrawn text,
                       and the builder window's pictures and fonts)
  licenses\            the licenses of fuseport and of what it uses
  README.txt           this file

The builder reads your dump, extracts the game's code and files, translates
the code to C, compiles it with a compiler it downloads once (llvm-mingw),
and puts the game together in the fuseport folder. Everything happens on
your PC. Nothing from the game is downloaded or sent anywhere.

What this edition adds:

  - One screen: the touch screen's map, menus and battle info are part of
    the main picture. "Classic 3DS layout" (Esc, Picture) brings both
    screens back.
  - 60 fps (on by default; some animations may run at the wrong speed),
    and extra in-between pictures for faster displays.
  - Widescreen, a higher resolution, sharp text and sharp
    character icons.
  - Texture packs made for Azahar or Citra, added in the builder.
  - Saves from Azahar or Citra, brought over in the builder.
  - Autosave, quick saves, and a copy of your save each time you save.
  - Freeform Fusion without StreetPass, with your own characters.
  - Playing together (experimental): battles, Special Move trading and
    StreetPass, at home or over the internet. Nothing is sent before you
    say yes.
  - Mods and profiles: put a mod (a folder or a .zip) into fuseport\save\mods
    and switch it on in the menu (Esc, Mods). Mods can also add characters.
    A profile has its own mods and its own save.
  - Any color for your character, more body types and poses. The Changing
    Room changes everything about the look, for your allies too.
  - Search on the character lists (F, or a click of the left stick).
  - Fast forward, faster flying, Skip intro, and skipping of conversations
    and story scenes (hold Start).
  - Gifts, cheats and "Edit characters" (Esc, Cheats).
  - Every key and gamepad button can be changed. The pictures of buttons
    follow your keyboard or your Xbox, PlayStation or Nintendo pad.
  - Original scenes and signs: puts back what the US release changed,
    swords instead of wooden sticks and Satan City's name on its signs (on
    by default). The city's banner, one background picture and three
    attacks' sounds come from your own Japanese copy of the game, if you add
    one: "Original signs" on the builder's Ready to play screen.
  - English, French, German, Italian and Spanish.


What you need
-------------

  - Your own copy of Dragon Ball Fusions, USA or Europe, dumped from your
    own 3DS with GodMode9:
      1. the game: a .3ds or .cci file
      2. its 2.2.0 update: a .cia file (not needed if your game file
         already has the 2.2.0 update in it)
    Both must be from the same region: a USA game with the USA update, or a
    European game with the European update. Other update versions do not
    work. A Japanese copy cannot be the main game; it can add the last
    original signs and sounds after the build ("Original signs").
    The European game has English, French, German, Italian and Spanish in
    it already. The USA game gets the other four from the European update.
    Decrypted dumps work as they are. For an encrypted one the builder asks
    for your own 3DS's boot9.bin (GodMode9 saves it from the [M:] drive;
    an encrypted update also needs an aes_keys.txt) and decrypts it itself.
    The European game can also need a seeddb.bin. The builder says so if it
    does; GodMode9 makes one from your own 3DS.
    Key files Azahar or Citra already have are found on their own.
  - Windows 10 or 11, 64-bit.
  - A graphics card with Vulkan support.
  - An internet connection for the first build: the builder downloads
    Python (about 11 MB) and the compiler (about 170 MB) once.
  - About 3 GB of free disk space.


Building
--------

  1. Unzip the whole zip to a folder of its own (not inside Program Files).
  2. Run FuseportBuilder.exe.
  3. Follow the four steps:
       1 Game: choose the game (.3ds / .cci) and the 2.2.0 update (.cia)
         with the Browse buttons, or drop the files on the window. A game
         file that already has the update in it is enough on its own.
       2 Texture pack: add one, or Skip.
       3 Save: bring a save over from Azahar or Citra, or Skip.
       4 Build: press "Build the game" and wait.
     The first build takes a while
     (downloading the compiler, then compiling: a few minutes, longer on a
     slower PC). Later builds only redo what changed.

When it is done the game is in the fuseport folder next to the builder.
Your original game files are not needed any more: you can move or delete
them. Rebuilds and updates work without them, and the whole folder can be
moved anywhere.
The fuseport\build folder can be deleted to save space; keeping it makes
the next build faster.


Playing
-------

Press Play in the builder, or start fuseport\fuseport.exe.

Saves are in fuseport\save. Back them up now and then. To continue a game
from Azahar or Citra, use the builder's save step, or "Bring one over"
on its Ready to play screen (the save that was there
is backed up first).

Keys:

  Enter (or Start)                start / pause; the title screen waits for it
  X / Z (A / B, or cross / circle) confirm / back
  W / Q (RT / LT, or R2 / L2)     fly forward / back
  C (or hold LB / L1, or ZL)      in a battle, show both teams while held
  Space (or hold RB / R1, or ZR)  fast forward while held (how fast: settings, Game)
  Tab (or click the right stick)  show the other screen large (again: back)
  F2                              cycle the screen layouts (remembered)
  F4                              texture pack off / on

  The keys go by their place on a US keyboard. On a German keyboard the key
  for Z is the one marked Y; on a French one the keys for Z, A, W and Q are
  the ones marked W, Q, Z and A. The buttons the game shows have the letters
  of your keyboard.

  F (or click the left stick)     search a list of characters

All keys and buttons can be changed in the menu (Esc, Sound & controls,
Keys and buttons). Most other things are switched there too.


Linux and Steam Deck
--------------------

  *************************************************************************
  *  The Linux version is barely tested, far less than the Windows one.   *
  *  Expect bugs, and keep copies of your saves.                          *
  *  If something goes wrong, please report it on the project's GitHub    *
  *  page (github.com/RichardJames571/fuseport/issues) with your          *
  *  distribution (or "Steam Deck") and builder.log, without game files.  *
  *************************************************************************

The Linux release is the same builder as an AppImage
(fuseport-v<version>-x64-linux.AppImage), and the same files as a .tar.gz.
It needs Linux on x86-64 with a Vulkan driver; no Proton or Wine.

  1. Put the AppImage in a folder of its own (for example ~/Games/fuseport),
     make it executable (its file properties, or chmod +x) and run it.
     Without AppImage support, unpack the .tar.gz and run ./FuseportBuilder.
  2. The same four steps. The first build downloads the compiler once
     (Zig, about 85 MB, from PyPI's file host, checked against a pinned
     SHA-256) instead of llvm-mingw.
  3. The game is built into the fuseport folder next to the AppImage:
     start fuseport/fuseport.sh (or press Play). Saves are in
     fuseport/save. builder.log and the downloaded tools are next to the
     AppImage too.

Steam Deck: build in Desktop Mode. Then, still in Desktop Mode, add
fuseport/fuseport.sh to Steam (Steam, Games, "Add a Non-Steam Game to My
Library", Browse) and play it from Game Mode; the controller works as an
Xbox pad. The fuseport.desktop file in the fuseport folder shows the game
with its icon in a file manager.

Texture packs in .rar or .7z need 7-Zip (the 7zip or p7zip package) or
bsdtar; a .zip or an unpacked folder always works. Saves are also found in
the Flatpak versions of Azahar, Lime3DS and Citra.

The AppImage updates itself like the Windows builder: the new AppImage
replaces the old file, and the tools, the game and the saves next to it
stay.


Updating
--------

When it starts, the builder checks the project's GitHub releases
(github.com/RichardJames571/fuseport) for a new version. If there is one it
downloads it, updates itself, and rebuilds only what changed. The
downloaded tools, the built game and your saves are kept.


Texture packs
-------------

Packs made for Azahar or Citra work without changes. None is included.
The builder's texture pack step links to a 4K pack: download it, then press
"Add texture pack..." and choose the .zip (or the folder you unpacked it
to). The text is drawn separately by fuseport, so the pack only changes the
3D models and world textures.

To add a pack by hand, put its files (the tex1_...png / .dds images and its
pack.json, if it has one; subfolders are fine) in:

  fuseport\textures\00040000001AA900

F4, or "Texture pack" in the settings menu, switches the pack off and on
while playing. Switching it on reads the folder again, so files added while
the game runs show up.

Supported: PNG and DDS (uncompressed, BC1, BC2, BC3, BC4, BC7), any image
size. Not read yet: KTX images, normal maps, separate mip level files.


Troubleshooting
---------------

  - "the ... is not Dragon Ball Fusions": the file is another game. The USA
    and the European version work, each with its own 2.2.0 update.
  - The builder says the two files are from different regions: use the
    update that belongs to your game.
  - "the ... file is still encrypted": press "Choose your boot9.bin" (or
    aes_keys.txt) and pick the file from your own 3DS, or dump the game
    again with GodMode9 and choose the decrypted option.
  - "The builder folder is missing": unzip the whole zip, not just the exe.
  - A download fails: check your internet connection and run the builder
    again.
  - The game does not start or the window stays black: update your graphics
    driver (the game needs Vulkan).
  - The game does not start after you added a mod: start it again. After
    a crash in the first minutes it leaves the mods out, and the Mods page
    says so.
  - A build that keeps failing: delete the fuseport\build folder (your saves
    are in fuseport\save, not there) and build again.
  - Something looks or plays wrong: please report it on the project's
    GitHub page, without any game files.


Legal
-----

fuseport includes no game code, assets, keys or ROM data, and downloads
none. You must own the game and dump it from your own 3DS. Do not share the
built game folder: it is made from your copy of the game.

fuseport is a fan project. It is not affiliated with or endorsed by
Nintendo, Bandai Namco or Bird Studio/Shueisha. Dragon Ball Fusions belongs
to its rights holders.


Licenses
--------

fuseport's own code is GPL-3.0-or-later. It is built on 3dsrecomp
(EUPL-1.2) and uses SDL3, the Vulkan loader, FreeType, HarfBuzz and shaderc;
the builder window uses RmlUi and the Inter font.
Their licenses are in the licenses folder. Python and llvm-mingw are
downloaded from their own sites and come with their own licenses.
