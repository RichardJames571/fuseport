#!/bin/sh
# Cross-builds the Windows (x86-64) version of Dragon Ball Fusions on the 3dsrecomp runtime, from Linux.
#
#   scripts/build_windows.sh <base .3ds/.cci> <update .cia> [workdir]
#
# Needs on the Linux machine: git, python3, clang, lld, cmake, ninja and the MinGW-w64 POSIX-threads
# toolchain (Ubuntu: g++-mingw-w64-x86-64-posix). Dependencies (SDL3, Vulkan, shaderc, FreeType,
# HarfBuzz, and RmlUi for FuseportBuilder.exe's window) are fetched at pinned commits and built for Windows.
# Everything derived from the game goes in <workdir> (default ../fuseport-local), outside this
# repository; the resulting package contains recompiled game code and must never be shared.
set -eu
BASE=$1; UPD=$2; W=${3:-$(cd "$(dirname "$0")/../.." && pwd)/fuseport-local}
HERE=$(cd "$(dirname "$0")/.." && pwd)
RECOMP_COMMIT=1649de2175fb5a83994917f8a9d78e44d27edbd9
SDL_COMMIT=349e419cbce8ebd3845ed50beff8b68a3a156b48
VULKAN_HEADERS_COMMIT=d277a0a3cda9c682708c93279f0c72cd6b0ae3f3
VULKAN_LOADER_COMMIT=7d76ff3c3eac272ed37f606e13915b3bd288c30b
FREETYPE_COMMIT=68db2bb4a471c2e3883697961b4f2244b245aed3
HARFBUZZ_COMMIT=ce1c798f59528046e19acfdce22b1ba7eae2b046
SHADERC_COMMIT=c3e1f22aed55183768795a060e3b1ff45fac867a
GLSLANG_COMMIT=291d83913ac47c8103daf7138d16bc8072efdce3
SPIRV_TOOLS_COMMIT=b1d2dc272aee6e6c9454d202fe88cbcbbeaab72c
SPIRV_HEADERS_COMMIT=f6f78c717057ac7f5f3ea021f3f962aaf9d4da7e
RMLUI_COMMIT=58c751531f4c1a1eb2dc56f409b8e8a323a0c9ad  # (tag 6.1)

TC="$HERE/cmake/toolchain-mingw-clang.cmake"
SRC="$W/win-src"; BLD="$W/win-build"; export WIN_PREFIX="$W/win-prefix"
mkdir -p "$SRC" "$BLD" "$WIN_PREFIX"

fetch() {  # fetch <dir> <repo> <commit>
  [ -d "$SRC/$1/.git" ] && return
  git init -q "$SRC/$1" && git -C "$SRC/$1" remote add origin "https://github.com/$2"
  git -C "$SRC/$1" fetch -q --depth 1 origin "$3" && git -C "$SRC/$1" checkout -q FETCH_HEAD
}
dep() {  # dep <name> <source dir> [cmake options]
  [ -f "$BLD/$1.done" ] && return
  n=$1; s=$2; shift 2
  cmake -S "$s" -B "$BLD/$n" -G Ninja -DCMAKE_TOOLCHAIN_FILE="$TC" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX="$WIN_PREFIX" -DCMAKE_PREFIX_PATH="$WIN_PREFIX" "$@"
  cmake --build "$BLD/$n" && cmake --install "$BLD/$n" && touch "$BLD/$n.done"
}

fetch SDL libsdl-org/SDL $SDL_COMMIT
fetch Vulkan-Headers KhronosGroup/Vulkan-Headers $VULKAN_HEADERS_COMMIT
fetch Vulkan-Loader KhronosGroup/Vulkan-Loader $VULKAN_LOADER_COMMIT
fetch freetype freetype/freetype $FREETYPE_COMMIT
fetch harfbuzz harfbuzz/harfbuzz $HARFBUZZ_COMMIT
fetch shaderc google/shaderc $SHADERC_COMMIT
fetch shaderc/third_party/glslang KhronosGroup/glslang $GLSLANG_COMMIT
fetch shaderc/third_party/spirv-tools KhronosGroup/SPIRV-Tools $SPIRV_TOOLS_COMMIT
fetch shaderc/third_party/spirv-headers KhronosGroup/SPIRV-Headers $SPIRV_HEADERS_COMMIT
fetch RmlUi mikke89/RmlUi $RMLUI_COMMIT

# SDL with patches/sdl: both builds of it below are made again when the patches change
SDL_STAMP=$(sh "$HERE/scripts/patch_sdl.sh" "$SRC/SDL" "$SDL_COMMIT")
if [ "$(cat "$BLD/sdl3.patches" 2>/dev/null)" != "$SDL_STAMP" ]; then
  rm -f "$BLD/sdl3.patches" "$BLD/sdl3.done" "$BLD/sdl3-static.done"
fi

dep vulkan-headers "$SRC/Vulkan-Headers"
dep sdl3 "$SRC/SDL" -DSDL_TESTS=OFF -DSDL_EXAMPLES=OFF -DSDL_SHARED=ON -DSDL_STATIC=OFF
dep vulkan-loader "$SRC/Vulkan-Loader" -DBUILD_TESTS=OFF -DUPDATE_DEPS=OFF -DUSE_MASM=OFF -DUSE_GAS=OFF \
  -DVulkanHeaders_DIR="$WIN_PREFIX/share/cmake/VulkanHeaders"
dep freetype "$SRC/freetype" -DFT_DISABLE_ZLIB=ON -DFT_DISABLE_BZIP2=ON -DFT_DISABLE_PNG=ON \
  -DFT_DISABLE_HARFBUZZ=ON -DFT_DISABLE_BROTLI=ON -DBUILD_SHARED_LIBS=OFF
dep harfbuzz "$SRC/harfbuzz" -DHB_HAVE_FREETYPE=ON -DBUILD_SHARED_LIBS=OFF -DHB_BUILD_TESTS=OFF
dep shaderc "$SRC/shaderc" -DSHADERC_SKIP_TESTS=ON -DSHADERC_SKIP_EXAMPLES=ON -DSHADERC_SKIP_COPYRIGHT_CHECK=ON \
  -DSPIRV_SKIP_EXECUTABLES=ON -DSPIRV_SKIP_TESTS=ON -DENABLE_GLSLANG_BINARIES=OFF -DBUILD_SHARED_LIBS=OFF
# FuseportBuilder.exe's window (scripts/build_release.sh): RmlUi, static, with the FreeType above; and SDL3 once more,
# static (one exe with no DLLs next to it), in a prefix of its own so the app keeps finding the SDL3.dll one
dep rmlui "$SRC/RmlUi" -DBUILD_SHARED_LIBS=OFF -DRMLUI_FONT_ENGINE=freetype -DRMLUI_SAMPLES=OFF \
  -DFREETYPE_LIBRARY="$WIN_PREFIX/lib/libfreetype.a" -DFREETYPE_INCLUDE_DIRS="$WIN_PREFIX/include/freetype2"
if [ ! -f "$BLD/sdl3-static.done" ]; then
  cmake -S "$SRC/SDL" -B "$BLD/sdl3-static" -G Ninja -DCMAKE_TOOLCHAIN_FILE="$TC" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX="$W/win-sdl-static" -DSDL_TESTS=OFF -DSDL_EXAMPLES=OFF -DSDL_SHARED=OFF -DSDL_STATIC=ON
  cmake --build "$BLD/sdl3-static"  # (each on its own line: set -e does not stop at a failure inside an && list)
  cmake --install "$BLD/sdl3-static"
  touch "$BLD/sdl3-static.done"
fi
if [ -f "$BLD/sdl3.done" ] && [ -f "$BLD/sdl3-static.done" ]; then printf '%s\n' "$SDL_STAMP" > "$BLD/sdl3.patches"; fi

# the runtime, patched for Fusions and for Windows. The pinned commit and a hash of the patches are kept in
# $W/3dsrecomp.patches: when either changes, the tree goes back to the pinned commit and the patches go on again
# (--index adds the files they create, so the reset takes those away too; build-win, generated and data are not
# tracked and stay). Only a tree the script made is reset: one at another commit (a working copy) is refused.
if [ ! -d "$W/3dsrecomp" ]; then
  git clone https://github.com/nathsou/3dsrecomp "$W/3dsrecomp"
  git -C "$W/3dsrecomp" checkout -q "$RECOMP_COMMIT"
fi
STAMP="$RECOMP_COMMIT $(cat "$HERE"/patches/3dsrecomp/*.patch | sha256sum | cut -d' ' -f1)"
if [ "$(cat "$W/3dsrecomp.patches" 2>/dev/null)" != "$STAMP" ]; then
  if [ "$(git -C "$W/3dsrecomp" rev-parse HEAD)" != "$RECOMP_COMMIT" ]; then
    echo "$W/3dsrecomp is not at $RECOMP_COMMIT: not resetting it (move it away to have it cloned again)" >&2; exit 1
  fi
  echo "patches/3dsrecomp changed: applying them again to $W/3dsrecomp"
  rm -f "$W/3dsrecomp.patches"
  git -C "$W/3dsrecomp" reset -q --hard "$RECOMP_COMMIT"
  for p in "$HERE"/patches/3dsrecomp/*.patch; do
    # (a tree patched before --index has the files the patches create as untracked files: they go first)
    git apply --summary "$p" | sed -n 's/^ create mode [0-7]* //p' | while read -r f; do rm -f "$W/3dsrecomp/$f"; done
    git -C "$W/3dsrecomp" apply --index "$p"
  done
  rm -f "$W/3dsrecomp/generated/dof/dispatched.txt"  # (the game's code is made again with the patched recompiler)
  printf '%s\n' "$STAMP" > "$W/3dsrecomp.patches"
fi
cd "$W/3dsrecomp"
if [ ! -f "$W/game/code.bin" ]; then
  python3 tools/extract.py "$UPD" "$W/game" --no-unpack
  mv "$W/game/romfs.bin" "$W/game/romfs_update.bin"
  python3 tools/extract.py "$BASE" "$W/base" --no-unpack
  mv "$W/base/romfs.bin" "$W/game/romfs.bin"
fi
mkdir -p generated data
ln -sfn "$W/game" data/dof
cp "$HERE/profiles/00040000001aa900/profile.txt" "$W/game/profile.txt"  # one-screen play
cp "$HERE/profiles/00040000001aa900/pipelines.bin" "$W/game/pipelines.bin"  # known pipelines, built ahead
# (made again when the list of functions the runtime hooks changes)
if [ ! -f generated/dof/table.c ] || ! cmp -s "$HERE/games/dispatched.txt" generated/dof/dispatched.txt; then
  python3 -m tools.recomp.gen data/dof generated/dof --dispatched "$HERE/games/dispatched.txt"
  cp "$HERE/games/dispatched.txt" generated/dof/dispatched.txt
fi
RELAY=$("$HERE/scripts/relay_address.sh")  # (relay/address.txt; given even when empty: CMake remembers an older one)
cmake -S . -B build-win -G Ninja -DCMAKE_TOOLCHAIN_FILE="$TC" -DCMAKE_PREFIX_PATH="$WIN_PREFIX" \
  -DCMAKE_BUILD_TYPE=Release -DGAME=dof "-DPROJECT_RELAY=$RELAY"
ninja -C build-win

# package: the program, its DLLs and the game files it reads (data/dof)
PKG="$W/fuseport-windows"
rm -rf "$PKG" && mkdir -p "$PKG/data/dof"
cp build-win/dof.exe "$PKG/fuseport.exe"
cp "$WIN_PREFIX/bin/SDL3.dll" "$WIN_PREFIX/bin/vulkan-1.dll" "$PKG/"
cp /usr/x86_64-w64-mingw32/lib/libwinpthread-1.dll "$PKG/"
echo "packaged: $PKG (data/dof must hold code.bin, exheader.bin, info.json, romfs.bin and romfs_update.bin from $W/game)"
