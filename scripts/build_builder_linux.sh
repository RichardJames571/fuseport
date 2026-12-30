#!/bin/sh
# Builds the Linux demo of the builder's window (FuseportBuilder.cpp with builder/gui/host_demo.cpp): the same window
# as FuseportBuilder.exe, but everything it would do is simulated, so it can be looked at and screenshotted on Linux.
# It is not a builder: the real ones are made by scripts/build_release.sh (Windows) and scripts/build_release_linux.sh
# (Linux, with builder/gui/host_linux.cpp). FUSEPORT_DEMO_LINUX=1 shows the window as the Linux builder words it.
#
#   scripts/build_builder_linux.sh [workdir]
#
# Needs: clang++, cmake, ninja, SDL3 (its CMake package or pkg-config), FreeType, OpenGL (Mesa). RmlUi is fetched at
# the same pinned commit as scripts/build_windows.sh and built into <workdir>/lin-rmlui unless RMLUI_PREFIX points at
# a build of it already; RMLUI_SRC (its source, for the backends) and STB_DIR (stb_image.h, stb_image_write.h; by
# default 3dsrecomp's copy) can be given too.
#
# Then, from anywhere (the window's files are read from builder/gui in this repository):
#   <workdir>/builder-demo/fuseport-builder-demo
#   FUSEPORT_SHOT=game.png FUSEPORT_SHOT_SCREEN=game xvfb-run -s "-screen 0 1600x1200x24" <that program>
# Scenes: game, fresh, ready, ready-all, solo-pack, solo-saves, banner, missing, pack, pack-on, pack-busy, saves,
# saves-none, saves-new, game-european, game-japanese, ready-european, build, build-all, work, work-log, done, error; live (the simulated startup) and live-build
# (startup, then a simulated build), shot after FUSEPORT_SHOT_DELAY
# seconds. FUSEPORT_SCALE=1.5 draws at 150%, FUSEPORT_SIZE=860x600 sets the size; FUSEPORT_SHOT_MOUSE and
# FUSEPORT_SHOT_KEYS (FuseportBuilder.cpp, demo_input) show what is under the mouse or has the focus. host_demo.cpp lists its FUSEPORT_DEMO_* settings.
set -eu
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=${1:-$(cd "$HERE/.." && pwd)/fuseport-local}
RMLUI_COMMIT=58c751531f4c1a1eb2dc56f409b8e8a323a0c9ad  # (tag 6.1)
RMLUI_SRC=${RMLUI_SRC:-$W/win-src/RmlUi}
RMLUI_PREFIX=${RMLUI_PREFIX:-$W/lin-rmlui}
STB_DIR=${STB_DIR:-$W/3dsrecomp/third_party/stb}
OUT="$W/builder-demo"
mkdir -p "$OUT"

if [ ! -d "$RMLUI_SRC/.git" ] && [ ! -f "$RMLUI_SRC/Backends/RmlUi_Renderer_GL3.cpp" ]; then
  git init -q "$RMLUI_SRC" && git -C "$RMLUI_SRC" remote add origin https://github.com/mikke89/RmlUi
  git -C "$RMLUI_SRC" fetch -q --depth 1 origin $RMLUI_COMMIT && git -C "$RMLUI_SRC" checkout -q FETCH_HEAD
fi
if [ ! -f "$RMLUI_PREFIX/lib/librmlui.a" ]; then
  cmake -S "$RMLUI_SRC" -B "$W/lin-rmlui-build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF \
    -DRMLUI_FONT_ENGINE=freetype -DRMLUI_SAMPLES=OFF -DCMAKE_INSTALL_PREFIX="$RMLUI_PREFIX"
  cmake --build "$W/lin-rmlui-build" && cmake --install "$W/lin-rmlui-build"
fi

SDL_CFLAGS=$(pkg-config --cflags sdl3 2>/dev/null || echo "-I/usr/local/include")
SDL_LIBS=$(pkg-config --libs sdl3 2>/dev/null || echo "-L/usr/local/lib -lSDL3")
clang++ -std=c++17 -O2 -DNDEBUG -DFUSEPORT_DEMO -DRMLUI_STATIC_LIB -DRMLUI_SDL_VERSION_MAJOR=3 -DFUSEPORT_UI_DIR="\"$HERE/builder/gui\"" \
  -I"$HERE/builder" -I"$RMLUI_PREFIX/include" -I"$RMLUI_SRC/Backends" -I"$STB_DIR" $SDL_CFLAGS \
  "$HERE/builder/FuseportBuilder.cpp" "$HERE/builder/gui/host_demo.cpp" \
  "$RMLUI_SRC/Backends/RmlUi_Platform_SDL.cpp" "$RMLUI_SRC/Backends/RmlUi_Renderer_GL3.cpp" \
  -L"$RMLUI_PREFIX/lib" -lrmlui $(pkg-config --libs freetype2) $SDL_LIBS -ldl -lpthread \
  -Wl,-rpath,/usr/local/lib -o "$OUT/fuseport-builder-demo"
echo "built: $OUT/fuseport-builder-demo"
