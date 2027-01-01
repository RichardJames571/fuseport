#!/bin/sh
# Makes the Windows release: a zip with FuseportBuilder.exe, the fuseport app (the runtime, without any game code)
# and the builder, which turns the player's own dump into the game on their PC.
#
#   scripts/build_release.sh [workdir]
#
# Uses the same workdir as scripts/build_windows.sh (the patched 3dsrecomp and the Windows dependencies; run that
# first once, or point workdir at a folder where it ran). Nothing from the game goes into the release: the app is
# built with no generated code (CMake GAMES=dof with an empty generated/dof), and the checks at the end refuse to
# package if any game file or generated code got in.
set -eu
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=${1:-$(cd "$HERE/.." && pwd)/fuseport-local}
R="$W/3dsrecomp"
TC="$HERE/cmake/toolchain-mingw-clang.cmake"
export WIN_PREFIX="${WIN_PREFIX:-$W/win-prefix}"
# the version: the VERSION file (major.minor.patch, e.g. 0.1.0), written to version.txt in the release;
# builder.py --check-update compares it, as numbers, with the newest release's tag on GitHub, which is the same
# with a v (v0.1.0). Raise VERSION for every release: the patch number for fixes, the minor one for new features.
VERSION=${VERSION:-$(tr -d '[:space:]' < "$HERE/VERSION")}
case "$VERSION" in
  [0-9]*.[0-9]*.[0-9]*) ;;
  *) echo "VERSION must be major.minor.patch (e.g. 0.1.0), not '$VERSION'" >&2; exit 1 ;;
esac
OUT="$W/release/fuseport-$VERSION-windows"
# the 3dsrecomp tree must carry this repository's patches as they are now (scripts/build_windows.sh keeps their hash
# in $W/3dsrecomp.patches and applies them again when they change)
if [ "$(cut -d' ' -f2 "$W/3dsrecomp.patches" 2>/dev/null)" != "$(cat "$HERE"/patches/3dsrecomp/*.patch | sha256sum | cut -d' ' -f1)" ]; then
  echo "$R does not have the current patches/3dsrecomp: run scripts/build_windows.sh first" >&2; exit 1
fi
# (and SDL3.dll and the builder's static SDL3 this repository's patches/sdl)
SDL_WANT="$(sed -n 's/^SDL_COMMIT=\([0-9a-f]*\).*/\1/p' "$HERE/scripts/build_windows.sh") $(cat "$HERE"/patches/sdl/*.patch | sha256sum | cut -d' ' -f1)"
if [ "$(cat "$W/win-build/sdl3.patches" 2>/dev/null)" != "$SDL_WANT" ]; then
  echo "SDL was not built with the current patches/sdl: run scripts/build_windows.sh first" >&2; exit 1
fi

# the app: runtime only, loading the game's code from dof.dll (exports what that DLL imports; makes its import library)
EMPTY="$W/release/empty-src"
rm -rf "$EMPTY" && mkdir -p "$EMPTY"
# (RECOMP_SOURCE_DIR, the source tree's path, replaced by a path that is on no PC: the release holds no path of the
# machine it was built on)
RELAY=$("$HERE/scripts/relay_address.sh")  # (relay/address.txt; given even when empty: CMake remembers an older one)
cmake -S "$R" -B "$W/release/build" -G Ninja -DCMAKE_TOOLCHAIN_FILE="$TC" -DCMAKE_PREFIX_PATH="$WIN_PREFIX" \
  -DCMAKE_BUILD_TYPE=Release -DGAMES=dof "-DPROJECT_RELAY=$RELAY" -DCMAKE_C_COMPILER_LAUNCHER= -DCMAKE_CXX_COMPILER_LAUNCHER= \
  '-DCMAKE_CXX_FLAGS=-URECOMP_SOURCE_DIR -DRECOMP_SOURCE_DIR=\"/nonexistent/fuseport-source\"'
ninja -C "$W/release/build" recomp

rm -rf "$OUT" && mkdir -p "$OUT/builder/app" "$OUT/builder/lib" "$OUT/builder/include" "$OUT/builder/recomp/tools/recomp" \
  "$OUT/licenses"
cp "$W/release/build/recomp.exe" "$OUT/builder/app/fuseport.exe"
cp "$WIN_PREFIX/bin/SDL3.dll" "$WIN_PREFIX/bin/vulkan-1.dll" /usr/x86_64-w64-mingw32/lib/libwinpthread-1.dll "$OUT/builder/app/"
# the import library dof.dll links with: made from the exports' list for the name the app has in the release (CMake's
# one names recomp.exe, and Windows would then look for a recomp.exe to load dof.dll's imports from)
llvm-dlltool -m i386:x86-64 -d "$R/runtime/win32/recomp_exe.def" -D fuseport.exe -l "$OUT/builder/lib/libfuseport.dll.a"
cp "$R/runtime/cpu.h" "$OUT/builder/include/"
cp "$R/runtime/win32/game_module.def" "$OUT/builder/"
# the recompiler and the extractor (3dsrecomp, EUPL-1.2; patched), where builder.py's run_tool looks for them:
# builder/recomp/tools/extract.py (with ctrcrypto.py, which it imports by plain name) and the package
# builder/recomp/tools/recomp, run as the module tools.recomp.gen (builder/recomp on sys.path)
cp "$R/tools/extract.py" "$R/tools/ctrcrypto.py" "$OUT/builder/recomp/tools/"
cp "$R"/tools/recomp/*.py "$OUT/builder/recomp/tools/recomp/"
touch "$OUT/builder/recomp/tools/__init__.py"
# this edition: the builder, its profile, the hooked functions, the button prompts (drawn from scratch)
cp "$HERE/builder/builder.py" "$HERE/builder/languages.py" "$OUT/builder/"
# RecompLauncher: its manifest at the top of the zip, next to FuseportBuilder.exe, and its windowless setup step
cp "$HERE/recomplauncher.json" "$OUT/"
cp "$HERE/builder/launcher_setup.bat" "$HERE/builder/launcher_setup.ps1" "$OUT/builder/"
cp "$HERE/games/dispatched.txt" "$OUT/builder/dispatched.txt"
cp "$HERE/profiles/00040000001aa900/profile.txt" "$OUT/builder/profile.txt"
# (the European release's own two: made from the ones above, checked to be up to date)
"$HERE/scripts/port_regions.sh" --check
mkdir -p "$OUT/builder/eur"
cp "$HERE/profiles/00040000001aaa00/profile.txt" "$HERE/profiles/00040000001aaa00/dispatched.txt" "$OUT/builder/eur/"
cp "$HERE/profiles/00040000001aa900/pipelines.bin" "$OUT/builder/pipelines.bin"
# (the committed pictures ship as they are: drawn again with another machine's Pillow/FreeType, their pixels change;
# REDRAW=1 draws them again first, with tools/make_glyphs.py and tools/make_prompts.py: commit the result)
[ -z "${REDRAW:-}" ] || python3 "$HERE/tools/make_glyphs.py" > /dev/null
cp -r "$HERE/profiles/00040000001aa900/glyphs" "$OUT/builder/glyphs"
# the font sheets drawn again (sharp text: every letter drawn by tools/make_text.py, none of the game's), checked
# first against every font of every language (the workdir's game folder needs each language's update RomFS,
# romfs_update_<de|fr|es|it>.bin, made by builder/languages.py from a European 2.2.0 update): a missing letter or
# sheet stops the release. TEXT_CHECK=0 skips it (a workdir without the European files).
if [ "${TEXT_CHECK:-1}" != 0 ]; then
  python3 "$HERE/tools/check_text.py" "$W/game" "$HERE/profiles/00040000001aa900/text" ||
    { echo "release check failed: the redrawn text does not cover every letter (tools/make_text.py)" >&2; exit 1; }
fi
cp -r "$HERE/profiles/00040000001aa900/text" "$OUT/builder/text"
# the profile's pictures (battle "Teams" prompts, drawn by tools/make_prompts.py); builder\ui is the window's own
[ -z "${REDRAW:-}" ] || python3 "$HERE/tools/make_prompts.py" > /dev/null
cp -r "$HERE/profiles/00040000001aa900/ui" "$OUT/builder/hud"
# FuseportBuilder.exe: the builder's window (RmlUi on SDL3 and OpenGL 3.3, all linked in: one exe that needs only
# Windows' own DLLs), with its icon and manifest; the window's files (document, style, pictures, fonts) go in
# builder\ui. RmlUi, FreeType and the static SDL3 come from scripts/build_windows.sh; stb_image from 3dsrecomp.
SDLS="$W/win-sdl-static"
RMLUI_SRC="$W/win-src/RmlUi"
RES="$W/release/builder-res"
rm -rf "$RES" && mkdir -p "$RES" "$OUT/builder/ui"
cp "$HERE/builder/gui/FuseportBuilder.rc" "$HERE/builder/gui/FuseportBuilder.manifest" "$RES/"
python3 -c 'import sys; from PIL import Image; Image.open(sys.argv[1]).convert("RGBA").save(sys.argv[2],
  sizes=[(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64), (128, 128), (256, 256)])' \
  "$HERE/builder/gui/icon.png" "$RES/icon.ico"
WINDRES=$(command -v llvm-windres || command -v x86_64-w64-mingw32-windres)
(cd "$RES" && "$WINDRES" -O coff -i FuseportBuilder.rc -o resources.o)
clang++ --target=x86_64-w64-mingw32 -std=c++17 -O2 -DNDEBUG -municode -mwindows -static -fuse-ld=lld \
  -DRMLUI_STATIC_LIB -DRMLUI_SDL_VERSION_MAJOR=3 -I"$HERE/builder" -I"$WIN_PREFIX/include" -I"$SDLS/include" \
  -I"$RMLUI_SRC/Backends" -I"$R/third_party/stb" \
  "$HERE/builder/FuseportBuilder.cpp" "$HERE/builder/gui/host_win.cpp" \
  "$RMLUI_SRC/Backends/RmlUi_Platform_SDL.cpp" "$RMLUI_SRC/Backends/RmlUi_Renderer_GL3.cpp" "$RES/resources.o" \
  -L"$WIN_PREFIX/lib" -L"$SDLS/lib" -lrmlui -lfreetype "$SDLS/lib/libSDL3.a" \
  -lkernel32 -luser32 -lgdi32 -lwinmm -limm32 -lole32 -loleaut32 -lversion -luuid -ladvapi32 -lsetupapi -lshell32 \
  -lwinhttp -lbcrypt -ldwmapi -lcomdlg32 -lpthread -o "$OUT/FuseportBuilder.exe"
cp "$HERE"/builder/gui/*.rml "$HERE"/builder/gui/*.rcss "$HERE"/builder/gui/*.png "$HERE"/builder/gui/*.jpg "$OUT/builder/ui/"
cp -r "$HERE/builder/gui/fonts" "$OUT/builder/ui/fonts"
llvm-strip "$OUT/FuseportBuilder.exe" "$OUT/builder/app/fuseport.exe"
cp "$HERE/builder/README.txt" "$OUT/README.txt"
printf '%s\n' "$VERSION" > "$OUT/version.txt"
cp "$HERE/LICENSE" "$OUT/licenses/fuseport-GPL-3.0.txt"
cp "$R/LICENSE"* "$OUT/licenses/3dsrecomp-EUPL-1.2.txt" 2>/dev/null || true
cp "$W/win-src/SDL/LICENSE.txt" "$OUT/licenses/SDL3-zlib.txt" 2>/dev/null || true
cp "$W/win-src/Vulkan-Loader/LICENSE.txt" "$OUT/licenses/Vulkan-Loader-Apache-2.0.txt" 2>/dev/null || true
cp "$W/win-src/freetype/LICENSE.TXT" "$OUT/licenses/FreeType.txt" 2>/dev/null || true
cp "$W/win-src/harfbuzz/COPYING" "$OUT/licenses/HarfBuzz-MIT.txt" 2>/dev/null || true
cp "$W/win-src/shaderc/LICENSE" "$OUT/licenses/shaderc-Apache-2.0.txt" 2>/dev/null || true
cp "$RMLUI_SRC/LICENSE.txt" "$OUT/licenses/RmlUi-MIT.txt"
cp "$HERE/tools/fonts/Inter-OFL.txt" "$OUT/licenses/Inter-OFL-1.1.txt"

# notices of the code built into fuseport.exe from 3dsrecomp's third_party folder, and of the MinGW-w64 runtime
{
  echo "Third-party code built into fuseport.exe (and stb_image into FuseportBuilder.exe)"; echo
  echo "== CityHash (third_party/cityhash)"; sed -n '1,20p' "$R/third_party/cityhash/cityhash.h" | sed 's#^// \{0,1\}##'; echo
  echo "== stb_image, stb_image_write (third_party/stb)"; awk '/ALTERNATIVE A - MIT License/{f=1} f{print} /^SOFTWARE\.$/{if(f) exit}' "$R/third_party/stb/stb_image.h"; echo
  echo "== bcdec (third_party/bcdec)"; awk '/ALTERNATIVE A - MIT License/{f=1} f{print} /^SOFTWARE\.$/{if(f) exit}' "$R/third_party/bcdec/bcdec.h"; echo
  echo "== MinGW-w64 runtime and winpthreads (libwinpthread-1.dll)"; cat /usr/share/doc/mingw-w64-common/copyright 2>/dev/null
} > "$OUT/licenses/third-party.txt"

# checks: nothing from the game, no generated code, no personal data
for f in FuseportBuilder.exe recomplauncher.json builder/launcher_setup.bat builder/launcher_setup.ps1 builder/ui/builder.rml builder/ui/builder.rcss builder/ui/fonts/Inter-Regular.otf \
         builder/builder.py builder/languages.py builder/recomp/tools/extract.py builder/recomp/tools/ctrcrypto.py \
         builder/recomp/tools/__init__.py builder/recomp/tools/recomp/__init__.py builder/recomp/tools/recomp/gen.py \
         builder/include/cpu.h builder/lib/libfuseport.dll.a builder/game_module.def builder/pipelines.bin builder/eur/profile.txt builder/eur/dispatched.txt \
         version.txt; do
  [ -f "$OUT/$f" ] || { echo "release check failed: $f is missing" >&2; exit 1; }
done
if [ -e "$OUT/fuseport" ]; then  # (the game is built there on the player's PC; a release must not ship that folder)
  echo "release check failed: $OUT/fuseport exists" >&2; exit 1
fi
bash "$HERE/scripts/no_game_data.sh" "$OUT"
# (FuseportBuilder.exe is the one file players start: it must need nothing but Windows' own DLLs)
EXTRA=$(llvm-objdump -p "$OUT/FuseportBuilder.exe" | sed -n 's/.*DLL Name: //p' | tr 'A-Z' 'a-z' | grep -vxE \
  '(kernel32|user32|gdi32|advapi32|shell32|ole32|oleaut32|comdlg32|imm32|winmm|version|setupapi|bcrypt|dwmapi|winhttp|msvcrt)\.dll' \
  || true)
if [ -n "$EXTRA" ]; then
  echo "release check failed: FuseportBuilder.exe needs DLLs that are not part of Windows:" $EXTRA >&2; exit 1
fi
if strings "$OUT/builder/app/fuseport.exe" | grep -q 'f_00100000'; then
  echo "release check failed: the app contains game code" >&2; exit 1
fi
python3 "$HERE/tools/audit.py" --dir "$OUT"
# the zip's name has the version, the processor and the system (what RecompLauncher picks a file by), and ends in
# -windows.zip, which the builders of 0.1.0 look for when they check for updates
# (the test robot has to have passed this source: scripts/robot_gate.sh)
ZIP="fuseport-v$VERSION-x64-windows$("$HERE/scripts/robot_gate.sh" "$W").zip"
(cd "$W/release" && rm -f "$ZIP" && zip -qr "$ZIP" "fuseport-$VERSION-windows")
echo "release: $W/release/$ZIP"
