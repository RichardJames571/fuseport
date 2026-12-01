# Texture packs

fuseport can replace the game's textures at run time with images you install yourself. Packs made for Azahar or
Citra work without changes. No pack is shipped with fuseport.

## Installing a pack

Put the pack's files (the `tex1_...png` images and its `pack.json`, if it has one; subfolders are fine) in one of
these folders. The first that exists is used:

1. the folder named by the `RECOMP_TEXTURES` environment variable
2. `textures` inside the game data folder (`data/dof/textures`)
3. `textures/00040000001AA900` next to the program
4. `load/textures/00040000001AA900` in the program's app data folder

The log says how many textures were found at start. Only the Vulkan renderer uses packs.

## What is supported

- PNG and DDS images named `tex1_<width>x<height>_<hash>_<format>.png` or `.dds` (with or without `_mip0`).
  DDS: uncompressed 24 / 32 bit, BC1 (DXT1), BC2 (DXT3), BC3 (DXT5), BC4 and BC7; only the first level is read.
- `pack.json` options `use_new_hash` and `flip_png_files`, and its `textures` map (hash to file names).
  Without a `pack.json`, Azahar's legacy hash is assumed, as Azahar does.
- Any image size. The image is fitted to the game's texture size times a power of two (up to 32x, 4096 pixels a side
  by default; `RECOMP_TEXPACK_MAX` changes the cap). Smaller levels are generated.
- Not read yet: KTX images, normal maps (`.norm.png`), separate mip level files.

The legacy hash was written from Azahar's source and has not been checked against a real legacy pack yet.
A texture the stated hash does not find is looked up by the other one too, so a mislabelled pack still works.
`RECOMP_TEXPACK_HASH=new` or `legacy` forces one only.

## Making a pack

Run with `RECOMP_TEXDUMP=<folder>`. Every texture the game uses is written there under the name a pack needs, with a
`pack.json`. Edit or upscale the images and install the folder as above. Dumped textures are game data: do not share
the dump itself.

## Switching a pack on and off

F4 switches the pack off and on while playing, and so does "Texture pack" in the settings menu (shown when a pack
folder exists). Switching it on reads the folder again, so files added while the game runs show up. The choice is
remembered. `RECOMP_TEXPACK=0` turns packs off for one run. `RECOMP_VERBOSE=1` logs each texture looked up and whether the pack had it.
