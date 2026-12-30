# The Linux release

**Status: barely tested, far less than the Windows release. Expect bugs.** Built and checked in a container (the builder window
renders, the release packs, the pipeline's pieces run); not yet played through on a real Linux PC or a Steam Deck
from a real dump. Linux players are asked to report problems on GitHub (README, `builder/README.txt`, the builder's
window and the CHANGELOG say so).

## What it is, next to the Windows release

The Linux release mirrors the Windows one piece for piece: it ships a builder, never the game, and the player's PC
builds the game from their own dump.

| | Windows | Linux |
|---|---|---|
| Download | `fuseport-v<v>-x64-windows.zip` | `fuseport-v<v>-x64-linux.AppImage` (and the same files as `-x64-linux.tar.gz`) |
| The builder | `FuseportBuilder.exe` (`builder/FuseportBuilder.cpp` + `gui/host_win.cpp`) | `FuseportBuilder` in the AppImage (the same `FuseportBuilder.cpp` + `gui/host_linux.cpp`) |
| Python for `builder.py` | embeddable Python, downloaded once | the AppImage's own (python-build-standalone), else the system's `python3` (3.9+) |
| Compiler | llvm-mingw, downloaded once (pinned) | Zig 0.14.1 (its clang, LLVM 19 as llvm-mingw's), downloaded once from PyPI's file host (pinned SHA-256) |
| Game code built on the PC | `dof.dll` (imports from `fuseport.exe`) | `dof.so` (no libc of its own; its symbols resolve against `fuseport`, which exports them) |
| The app (no game code) | `builder\app\fuseport.exe` + DLLs | `builder/app/fuseport` + `lib/` (SDL3, shaderc), `fuseport.sh`, `fuseport.png` |
| Where things go | next to `FuseportBuilder.exe` | next to the AppImage (`FUSEPORT_HOME`); `~/.local/share/fuseport` if that folder cannot be written |
| Start the game | `fuseport\fuseport.exe` | `fuseport/fuseport.sh` (or `fuseport.desktop`) |
| Updates | `builder.py --self-update` replaces the release folder | the same; from an AppImage it replaces the AppImage file |
| Launcher setup step | `builder\launcher_setup.bat` | `builder/launcher_setup.sh` (`recomplauncher.json` at the AppImage root lists both) |

Everything the build does on the player's PC is `builder/builder.py`, the same file on both systems: extract the dump
(3dsrecomp's `extract.py`, which decrypts with the player's own boot9.bin; on Linux AES comes from the system's
libcrypto), translate the code (`tools.recomp.gen`), compile every generated file and link the module, and put the
folder together (profile, glyphs, text, HUD pictures, the app). The window's steps and texts are the same, with a
"barely tested" note.

## Why these choices

- **AppImage for the builder.** One file that runs on any distribution and on SteamOS, and that the builder can
  replace when it updates itself. Its files (`builder/`, the app, Python) are read-only inside it; everything the
  builder writes goes next to the AppImage, the same layout as next to `FuseportBuilder.exe`. The `.tar.gz` holds the
  same files for systems that cannot mount AppImages (or run `--appimage-extract`), and for launchers.
- **The game as a folder with a launcher script, not an AppImage.** The built game is about 1.5 GB of the player's own
  extracted files plus `dof.so`, rebuilt in place when only part of it changes; packing that into a squashfs on every
  build would need mksquashfs on the player's PC, copy a gigabyte each time, and the saves, settings and texture packs
  would still have to live outside it. A folder is what the Windows release builds too, needs no FUSE, can be moved,
  and `fuseport.sh` is the one thing to add to Steam. The script is needed because the runtime looks for `save/` and
  `textures/` in the current folder (on Windows the builder starts `fuseport.exe` in its folder for the same reason).
- **Zig as the compiler.** The Steam Deck and many desktops have no C compiler, and a system compiler would make
  builds differ from PC to PC. Zig is one static program (no glibc needed) that brings clang and the C headers, is
  about 85 MB to download (llvm-mingw is 170), and is pinned by URL and SHA-256 like llvm-mingw. It is fetched as the
  `ziglang` PyPI package, which is a zip of the official Zig release (ziglang.org itself publishes `.tar.xz` files and
  rotates its mirrors). `-target x86_64-linux-gnu` builds for any x86-64 CPU, as on Windows.
- **`dof.so` without a C library** (`-shared -nostdlib`, undefined symbols allowed): the generated code only calls the
  runtime (`rt_*`, `g_mem`, ...), which the `fuseport` executable exports (`ENABLE_EXPORTS`, `-rdynamic`), plus what
  the compiler itself may call (`memcpy`, `memset`), which glibc in the process provides. So the module does not depend
  on the player's glibc, and nothing needs to be installed.
- **Libraries.** `fuseport` and `FuseportBuilder` carry SDL3 (built from the same pinned commit as on Windows, with
  X11, Wayland, PipeWire, PulseAudio, ALSA, D-Bus for the file dialogs and udev for gamepads) and `fuseport` carries
  shaderc (built from the Windows build's pinned sources), in `lib/` next to them (`$ORIGIN/lib` rpath, so nothing
  goes into `LD_LIBRARY_PATH` of the programs the builder starts). They take from the system only what every desktop
  Linux and SteamOS has: glibc, libstdc++, libvulkan (the GPU driver's), FreeType, HarfBuzz, Fontconfig and libcurl.
  FFmpeg is left out (as on Windows: only for AAC music, which this game does not use). `scripts/build_release_linux.sh` checks this list.
- **glibc.** The programs need the glibc (and libstdc++) they were built with, or a newer one. Release builds must
  therefore be made on an old distribution (the script refuses anything that needs more than glibc 2.35 or
  `GLIBCXX_3.4.30`, Ubuntu 22.04's, unless `ALLOW_NEW_GLIBC=1`). The Steam Deck's SteamOS has newer ones than that.
  On a newer machine, `scripts/jammy_root.sh` builds in an Ubuntu 22.04 root made with debootstrap (rather than
  cross-compiling with Zig against an old glibc: Zig's C++ is libc++, which would mix with the system's libstdc++ in
  one process). Python is not affected: python-build-standalone runs on glibc 2.17 and newer.

## Steam Deck

Build in Desktop Mode (run the AppImage from Dolphin). Then add `fuseport/fuseport.sh` to Steam as a non-Steam game
and play from Game Mode: a native Vulkan game under gamescope, no Proton. Steam Input presents the Deck's controls as
an Xbox pad, which the game's prompts follow. The file dialogs use the desktop's portal (KDE in Desktop Mode); if none
answers, dropping files on the window works too.

## Making a release

    scripts/build_release_linux.sh [workdir]

on the oldest distribution it should run on (Ubuntu 22.04 or the Steam Runtime 3 "sniper" SDK image), with the
development packages listed at the top of the script; or, from any newer Linux machine or container (as root):

    scripts/jammy_root.sh <rootdir> [workdir]

which makes an Ubuntu 22.04 root in `<rootdir>` once (debootstrap and those packages) and runs the script in it.
The script shares the workdir with `scripts/build_windows.sh` and `scripts/build_release.sh` (the patched 3dsrecomp
tree and its stamp, the SDL, Vulkan-Headers, shaderc and RmlUi sources), builds SDL3, shaderc, RmlUi and the app
(`GAMES=dof`, no generated code), the builder, the AppDir, runs the release checks (no game data or generated code,
`tools/audit.py`, the library list, the glibc and libstdc++ versions), then makes the `.tar.gz` and, with
appimagetool (`scripts/pack_appimage.sh`), the AppImage. Upload both to the same GitHub release as the Windows zip:
the builders' updaters pick their own file by name.

The downloads are pinned: the bundled Python (python-build-standalone 20241206, CPython 3.12.8, `PY_SHA256` as in
its release's `SHA256SUMS`; `BUNDLE_PYTHON=0` leaves it out, players then need `python3` 3.9+) and appimagetool 1.9.0
(`APPIMAGETOOL_SHA256`). appimagetool puts in the static type-2 runtime, so the AppImage starts without libfuse2; it
downloads that runtime from its moving `continuous` release when it packs, so `RUNTIME_FILE=<file>` is the way to pack
with a runtime of your own choosing.

## Testing still needed

- A full build from a real dump on a Linux PC and on a Steam Deck: Zig compiling and linking `dof.so` (the flags were
  checked with the system clang only), the game loading it, Vulkan, audio, the controller, saves, a texture pack.
- The file dialogs on GNOME, KDE (the Deck's Desktop Mode) and a desktop with only zenity.
- The self-update of an AppImage and of an unpacked `.tar.gz`, once two Linux releases exist.
