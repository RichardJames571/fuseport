#!/bin/sh
# Makes the Linux (x86-64) release: an AppImage of the builder, and the same files as a .tar.gz. Like the Windows
# release (scripts/build_release.sh) it holds no game: the builder (FuseportBuilder, the window of
# builder/FuseportBuilder.cpp with builder/gui/host_linux.cpp), the fuseport app (the runtime without any game code,
# with the libraries it brings), the recompiler and this edition's files. On the player's PC the builder reads their
# dump, translates its code to C, compiles that into dof.so with Zig (downloaded once, pinned) and puts the game
# together in a fuseport folder next to the AppImage: fuseport/fuseport.sh starts it.
#
#   scripts/build_release_linux.sh [workdir]
#
# Linux is LESS TESTED than Windows: say so wherever the release is announced.
#
# Uses the same workdir as scripts/build_windows.sh and scripts/build_release.sh (default ../fuseport-local): the
# patched 3dsrecomp tree ($W/3dsrecomp, made here too if it is not there yet, with the same pinned commit and the same
# stamp of the patches) and the sources in $W/win-src (SDL, Vulkan-Headers, shaderc and RmlUi, fetched here at the same
# pinned commits if they are not there). Its own builds go in $W/linux-*. The pins are read from scripts/build_windows.sh
# (one place for them).
#
# Needs: git, python3 (with Pillow), clang/clang++, lld or ld, cmake, ninja, pkg-config, desktop-file-validate
# (appimagetool runs it), and the development files of FreeType, HarfBuzz, Fontconfig, libcurl, Vulkan and, for SDL3's
# backends, X11 (Xext, Xcursor, Xi, Xrandr, Xss, Xfixes, Xtst), Wayland (wayland-protocols, libxkbcommon, libdecor),
# PulseAudio, PipeWire, ALSA, D-Bus (the file dialogs) and udev (gamepads); the Vulkan headers and shaderc are built
# here from the Windows build's pinned sources (Ubuntu 22.04's are too old, and it has no libshaderc-dev). Build on the
# OLDEST distribution the release should run on: the programs need the glibc they were built with or a newer one
# (GLIBC_MAX below, Ubuntu 22.04's by default; the Steam Deck's is newer). scripts/jammy_root.sh makes an Ubuntu 22.04
# root with all of this and runs this script in it. The game's own code needs no glibc: it is built on the player's PC
# as a shared object without one.
#
# Settings (environment):
#   VERSION=x.y.z         instead of the VERSION file
#   RECOMP_REPO=<url>     where 3dsrecomp is cloned from (default its GitHub repository)
#   PYTHON_TARBALL=<file> a python-build-standalone "install_only" .tar.gz to put in the AppImage (else downloaded,
#                         PY_URL below); BUNDLE_PYTHON=0 makes a release without its own Python, which then needs the
#                         player's python3 (3.9 or newer)
#   APPIMAGETOOL=<file>   appimagetool (else found on the PATH, else scripts/pack_appimage.sh fetches it); without one
#                         the AppDir and the .tar.gz are made, and scripts/pack_appimage.sh packs the AppDir later
#   ALLOW_NEW_GLIBC=1     package even if a program needs a glibc newer than GLIBC_MAX, or a libstdc++ newer than
#                         GLIBCXX_MAX (test builds)
#   ALLOW_PARTIAL_SDL=1   package even if SDL3 was built without one of its Linux backends (test builds)
set -eu
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=${1:-$(cd "$HERE/.." && pwd)/fuseport-local}
W=$(mkdir -p "$W" && cd "$W" && pwd)
pin() { sed -n "s/^$1=\([0-9a-f]*\).*/\1/p" "$HERE/scripts/build_windows.sh"; }
RECOMP_COMMIT=$(pin RECOMP_COMMIT)
SDL_COMMIT=$(pin SDL_COMMIT)
RMLUI_COMMIT=$(pin RMLUI_COMMIT)
VULKAN_HEADERS_COMMIT=$(pin VULKAN_HEADERS_COMMIT)
SHADERC_COMMIT=$(pin SHADERC_COMMIT)
GLSLANG_COMMIT=$(pin GLSLANG_COMMIT)
SPIRV_TOOLS_COMMIT=$(pin SPIRV_TOOLS_COMMIT)
SPIRV_HEADERS_COMMIT=$(pin SPIRV_HEADERS_COMMIT)
RECOMP_REPO=${RECOMP_REPO:-https://github.com/nathsou/3dsrecomp}
GLIBC_MAX=${GLIBC_MAX:-2.35}
GLIBCXX_MAX=${GLIBCXX_MAX:-3.4.30}
# the Python in the AppImage: python-build-standalone (relocatable, any glibc >= 2.17), pinned to the sum in that
# release's SHA256SUMS (a PY_URL of your own needs its PY_SHA256 too; written in groups, as tools/audit.py wants)
PY_URL=${PY_URL:-https://github.com/astral-sh/python-build-standalone/releases/download/20241206/cpython-3.12.8+20241206-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz}
PY_SHA256=$(printf '%s' "${PY_SHA256:-a19f6765df233ec3 943c5e975c104a2f fd60ba1258cb038d 7d6b8208308921c0}" | tr -d ' ')
BUNDLE_PYTHON=${BUNDLE_PYTHON:-1}
for v in RECOMP_COMMIT SDL_COMMIT RMLUI_COMMIT VULKAN_HEADERS_COMMIT SHADERC_COMMIT GLSLANG_COMMIT SPIRV_TOOLS_COMMIT \
         SPIRV_HEADERS_COMMIT; do
  eval "[ -n \"\$$v\" ]" || { echo "could not read $v from scripts/build_windows.sh" >&2; exit 1; }
done
VERSION=${VERSION:-$(tr -d '[:space:]' < "$HERE/VERSION")}
case "$VERSION" in
  [0-9]*.[0-9]*.[0-9]*) ;;
  *) echo "VERSION must be major.minor.patch (e.g. 0.1.0), not '$VERSION'" >&2; exit 1 ;;
esac
SRC="$W/win-src"
R="$W/3dsrecomp"
PREFIX="$W/linux-prefix"      # SDL3 (shared: the app and the builder use the one copy, bundled with each), shaderc
RMLUI_PREFIX="$W/linux-rmlui" # RmlUi (static, in FuseportBuilder)
B="$W/linux-release"
OUT="$B/fuseport-$VERSION-linux"   # the AppDir: the AppImage's files, and the .tar.gz's
mkdir -p "$SRC" "$B"

fetch() {  # fetch <dir> <repo> <commit> (as in scripts/build_windows.sh)
  [ -d "$SRC/$1/.git" ] && return
  git init -q "$SRC/$1" && git -C "$SRC/$1" remote add origin "https://github.com/$2"
  git -C "$SRC/$1" fetch -q --depth 1 origin "$3" && git -C "$SRC/$1" checkout -q FETCH_HEAD
}
fetch SDL libsdl-org/SDL "$SDL_COMMIT"
fetch RmlUi mikke89/RmlUi "$RMLUI_COMMIT"
fetch Vulkan-Headers KhronosGroup/Vulkan-Headers "$VULKAN_HEADERS_COMMIT"
fetch shaderc google/shaderc "$SHADERC_COMMIT"
fetch shaderc/third_party/glslang KhronosGroup/glslang "$GLSLANG_COMMIT"
fetch shaderc/third_party/spirv-tools KhronosGroup/SPIRV-Tools "$SPIRV_TOOLS_COMMIT"
fetch shaderc/third_party/spirv-headers KhronosGroup/SPIRV-Headers "$SPIRV_HEADERS_COMMIT"
for d in SDL:$SDL_COMMIT RmlUi:$RMLUI_COMMIT Vulkan-Headers:$VULKAN_HEADERS_COMMIT shaderc:$SHADERC_COMMIT \
         shaderc/third_party/glslang:$GLSLANG_COMMIT shaderc/third_party/spirv-tools:$SPIRV_TOOLS_COMMIT shaderc/third_party/spirv-headers:$SPIRV_HEADERS_COMMIT; do
  [ "$(git -C "$SRC/${d%%:*}" rev-parse HEAD)" = "${d#*:}" ] || { echo "$SRC/${d%%:*} is not at ${d#*:}" >&2; exit 1; }
done

# --- SDL3, shared, with the backends a Linux PC or a Steam Deck can need (it loads them when it starts) ----------------
SDL_STAMP=$(sh "$HERE/scripts/patch_sdl.sh" "$SRC/SDL" "$SDL_COMMIT")  # (patches/sdl; built again when they change)
if [ ! -f "$PREFIX/lib/libSDL3.so.0" ] || [ "$(cat "$PREFIX/sdl3.patches" 2>/dev/null)" != "$SDL_STAMP" ]; then
  rm -f "$PREFIX/sdl3.patches"
  cmake -S "$SRC/SDL" -B "$W/linux-sdl-build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$PREFIX" \
    -DCMAKE_INSTALL_LIBDIR=lib -DCMAKE_C_COMPILER=clang -DSDL_SHARED=ON -DSDL_STATIC=OFF -DSDL_TESTS=OFF \
    -DSDL_EXAMPLES=OFF -DSDL_X11=ON -DSDL_WAYLAND=ON -DSDL_PULSEAUDIO=ON -DSDL_PIPEWIRE=ON -DSDL_ALSA=ON -DSDL_DBUS=ON \
    -DSDL_HIDAPI=ON -DSDL_RPATH=OFF
  cmake --build "$W/linux-sdl-build"  # (each on its own line: set -e does not stop at a failure inside an && list)
  cmake --install "$W/linux-sdl-build"
  printf '%s\n' "$SDL_STAMP" > "$PREFIX/sdl3.patches"
fi
MISSING=""
for f in SDL_VIDEO_DRIVER_X11 SDL_VIDEO_DRIVER_WAYLAND SDL_AUDIO_DRIVER_PULSEAUDIO SDL_AUDIO_DRIVER_PIPEWIRE \
         SDL_AUDIO_DRIVER_ALSA HAVE_DBUS_DBUS_H HAVE_LIBUDEV_H SDL_VIDEO_VULKAN; do
  grep -q "^#define $f 1" "$W/linux-sdl-build/include-config-release/build_config/SDL_build_config.h" || MISSING="$MISSING $f"
done
if [ -n "$MISSING" ]; then
  echo "SDL3 was built without:$MISSING (install their development files, delete $PREFIX and $W/linux-sdl-build)" >&2
  [ "${ALLOW_PARTIAL_SDL:-0}" = 1 ] || exit 1
fi

# --- the Vulkan headers (the runtime uses newer extensions than an old distribution's headers have; the library is
# still the system's libvulkan, the loader, which finds the GPU driver's) ---------------------------------------------
if [ ! -f "$PREFIX/include/vulkan/vulkan_core.h" ]; then
  cmake -S "$SRC/Vulkan-Headers" -B "$W/linux-vulkan-headers-build" -G Ninja -DCMAKE_INSTALL_PREFIX="$PREFIX"
  cmake --install "$W/linux-vulkan-headers-build"
fi

# --- shaderc, shared (the app compiles its Vulkan shaders with it; glslang and SPIRV-Tools are built into it) ----------
if [ ! -f "$PREFIX/lib/libshaderc_shared.so.1" ]; then
  cmake -S "$SRC/shaderc" -B "$W/linux-shaderc-build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX="$PREFIX" -DCMAKE_INSTALL_LIBDIR=lib -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ \
    -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
    -DSHADERC_SKIP_TESTS=ON -DSHADERC_SKIP_EXAMPLES=ON -DSHADERC_SKIP_COPYRIGHT_CHECK=ON -DSPIRV_SKIP_EXECUTABLES=ON \
    -DSPIRV_SKIP_TESTS=ON -DENABLE_GLSLANG_BINARIES=OFF -DBUILD_SHARED_LIBS=OFF
  cmake --build "$W/linux-shaderc-build" && cmake --install "$W/linux-shaderc-build"
fi

# --- RmlUi, static (FuseportBuilder's window), with the system's FreeType -------------------------------------------
if [ ! -f "$RMLUI_PREFIX/lib/librmlui.a" ]; then
  cmake -S "$SRC/RmlUi" -B "$W/linux-rmlui-build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF \
    -DCMAKE_CXX_COMPILER=clang++ -DCMAKE_POSITION_INDEPENDENT_CODE=ON -DRMLUI_FONT_ENGINE=freetype \
    -DRMLUI_SAMPLES=OFF -DCMAKE_INSTALL_PREFIX="$RMLUI_PREFIX" -DCMAKE_INSTALL_LIBDIR=lib
  cmake --build "$W/linux-rmlui-build" && cmake --install "$W/linux-rmlui-build"
fi

# --- the runtime, patched (the same tree and stamp as scripts/build_windows.sh: either script can make or renew it) ----
if [ ! -d "$R" ]; then
  git clone "$RECOMP_REPO" "$R"
  git -C "$R" checkout -q "$RECOMP_COMMIT"
fi
STAMP="$RECOMP_COMMIT $(cat "$HERE"/patches/3dsrecomp/*.patch | sha256sum | cut -d' ' -f1)"
if [ "$(cat "$W/3dsrecomp.patches" 2>/dev/null)" != "$STAMP" ]; then
  if [ "$(git -C "$R" rev-parse HEAD)" != "$RECOMP_COMMIT" ]; then
    echo "$R is not at $RECOMP_COMMIT: not resetting it (move it away to have it cloned again)" >&2; exit 1
  fi
  echo "patches/3dsrecomp changed: applying them again to $R"
  rm -f "$W/3dsrecomp.patches"
  git -C "$R" reset -q --hard "$RECOMP_COMMIT"
  for p in "$HERE"/patches/3dsrecomp/*.patch; do
    git apply --summary "$p" | sed -n 's/^ create mode [0-7]* //p' | while read -r f; do rm -f "$R/$f"; done
    git -C "$R" apply --index "$p"
  done
  rm -f "$R/generated/dof/dispatched.txt"
  printf '%s\n' "$STAMP" > "$W/3dsrecomp.patches"
fi

# --- the app: the runtime only, which loads the game's code from dof.so (built on the player's PC) ------------------
# GAMES=dof builds the multi-game executable (it exports its symbols for the module, -rdynamic); only that target is
# built, so no generated code is compiled even if $R/generated/dof has some. Its libraries are found next to it
# ($ORIGIN/lib: SDL3 and shaderc, bundled, from $PREFIX) or on the system (glibc, libstdc++, Vulkan, FreeType,
# HarfBuzz, Fontconfig, libcurl). FFmpeg is kept out (only for AAC music, which this game does not use; as on Windows).
NOFF="$B/pkg-config-no-ffmpeg"
cat > "$NOFF" <<'EOF'
#!/bin/sh
for a in "$@"; do case "$a" in libav*|libsw*) exit 1 ;; esac; done
exec pkg-config "$@"
EOF
chmod +x "$NOFF"
# (RECOMP_SOURCE_DIR, the source tree's path, is where a development build looks for files it has not got: replaced by
# a path that is on no PC, so the release holds no path of the machine it was built on)
RELAY=$("$HERE/scripts/relay_address.sh")  # (relay/address.txt; given even when empty: CMake remembers an older one)
cmake -S "$R" -B "$B/app-build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DGAMES=dof "-DPROJECT_RELAY=$RELAY" -DCMAKE_C_COMPILER=clang \
  -DCMAKE_CXX_COMPILER=clang++ -DCMAKE_PREFIX_PATH="$PREFIX" -DPKG_CONFIG_EXECUTABLE="$NOFF" \
  -DCMAKE_BUILD_WITH_INSTALL_RPATH=ON '-DCMAKE_INSTALL_RPATH=$ORIGIN/lib' -DCMAKE_EXE_LINKER_FLAGS= -DCMAKE_SKIP_RPATH=OFF \
  '-DCMAKE_CXX_FLAGS=-URECOMP_SOURCE_DIR -DRECOMP_SOURCE_DIR=\"/nonexistent/fuseport-source\"' \
  -DCMAKE_C_COMPILER_LAUNCHER= -DCMAKE_CXX_COMPILER_LAUNCHER=
ninja -C "$B/app-build" ${JOBS:+-j "$JOBS"} recomp

# --- the release's files (the AppDir) ----------------------------------------------------------------------------------
rm -rf "$OUT" && mkdir -p "$OUT/lib" "$OUT/builder/app/lib" "$OUT/builder/include" "$OUT/builder/recomp/tools/recomp" \
  "$OUT/builder/ui" "$OUT/licenses"
cp "$B/app-build/recomp" "$OUT/builder/app/fuseport"
cp -L "$PREFIX/lib/libSDL3.so.0" "$PREFIX/lib/libshaderc_shared.so.1" "$OUT/builder/app/lib/"
cp "$HERE/builder/linux/fuseport.sh" "$OUT/builder/app/fuseport.sh"
chmod 755 "$OUT/builder/app/fuseport.sh"
cp "$HERE/builder/gui/icon.png" "$OUT/builder/app/fuseport.png"
cp "$R/runtime/cpu.h" "$OUT/builder/include/"
cp "$R/tools/extract.py" "$R/tools/ctrcrypto.py" "$OUT/builder/recomp/tools/"
cp "$R"/tools/recomp/*.py "$OUT/builder/recomp/tools/recomp/"
touch "$OUT/builder/recomp/tools/__init__.py"
cp "$HERE/builder/builder.py" "$HERE/builder/languages.py" "$OUT/builder/"
# RecompLauncher: its manifest at the AppDir root (inside the AppImage, and at the top of the .tar.gz), as in the zip
cp "$HERE/recomplauncher.json" "$OUT/"
cp "$HERE/builder/linux/launcher_setup.sh" "$OUT/builder/"
chmod 755 "$OUT/builder/launcher_setup.sh"
cp "$HERE/games/dispatched.txt" "$OUT/builder/dispatched.txt"
cp "$HERE/profiles/00040000001aa900/profile.txt" "$OUT/builder/profile.txt"
# (the European release's own two: made from the ones above, checked to be up to date)
"$HERE/scripts/port_regions.sh" --check
mkdir -p "$OUT/builder/eur"
cp "$HERE/profiles/00040000001aaa00/profile.txt" "$HERE/profiles/00040000001aaa00/dispatched.txt" "$OUT/builder/eur/"
cp "$HERE/profiles/00040000001aa900/pipelines.bin" "$OUT/builder/pipelines.bin"
# (the committed pictures ship as they are, as in scripts/build_release.sh; REDRAW=1 draws them again first)
[ -z "${REDRAW:-}" ] || python3 "$HERE/tools/make_glyphs.py" > /dev/null
cp -r "$HERE/profiles/00040000001aa900/glyphs" "$OUT/builder/glyphs"
cp -r "$HERE/profiles/00040000001aa900/text" "$OUT/builder/text"
[ -z "${REDRAW:-}" ] || python3 "$HERE/tools/make_prompts.py" > /dev/null
cp -r "$HERE/profiles/00040000001aa900/ui" "$OUT/builder/hud"
cp "$HERE"/builder/gui/*.rml "$HERE"/builder/gui/*.rcss "$HERE"/builder/gui/*.png "$HERE"/builder/gui/*.jpg "$OUT/builder/ui/"
cp -r "$HERE/builder/gui/fonts" "$OUT/builder/ui/fonts"

# FuseportBuilder: the window (RmlUi on SDL3 and OpenGL 3.3), with the SDL3 above next to it in lib/
FT_CFLAGS=$(pkg-config --cflags freetype2)
FT_LIBS=$(pkg-config --libs freetype2)
clang++ -std=c++17 -O2 -DNDEBUG -DRMLUI_STATIC_LIB -DRMLUI_SDL_VERSION_MAJOR=3 -I"$HERE/builder" \
  -I"$RMLUI_PREFIX/include" -I"$SRC/RmlUi/Backends" -I"$R/third_party/stb" -I"$PREFIX/include" $FT_CFLAGS \
  "$HERE/builder/FuseportBuilder.cpp" "$HERE/builder/gui/host_linux.cpp" \
  "$SRC/RmlUi/Backends/RmlUi_Platform_SDL.cpp" "$SRC/RmlUi/Backends/RmlUi_Renderer_GL3.cpp" \
  -L"$RMLUI_PREFIX/lib" -lrmlui $FT_LIBS -L"$PREFIX/lib" -lSDL3 -ldl -lpthread \
  '-Wl,-rpath,$ORIGIN/lib' -o "$OUT/FuseportBuilder"
cp -L "$PREFIX/lib/libSDL3.so.0" "$OUT/lib/"
strip "$OUT/FuseportBuilder" "$OUT/builder/app/fuseport"  # (the app's exported symbols stay: dof.so links to them)
strip --strip-unneeded "$OUT"/lib/*.so* "$OUT"/builder/app/lib/*.so*

# AppImage's parts: AppRun, the .desktop file and the icon
cp "$HERE/builder/linux/AppRun" "$OUT/AppRun"
chmod 755 "$OUT/AppRun"
cp "$HERE/builder/linux/fuseport-builder.desktop" "$OUT/"
cp "$HERE/builder/gui/icon.png" "$OUT/fuseport-builder.png"
ln -sf fuseport-builder.png "$OUT/.DirIcon"

# its own Python (relocatable, from python-build-standalone): builder.py then needs nothing from the system but glibc
# and libcrypto (decrypting an encrypted dump)
if [ "$BUNDLE_PYTHON" = 1 ]; then
  PYT=${PYTHON_TARBALL:-$B/python.tar.gz}
  if [ -z "${PYTHON_TARBALL:-}" ] && [ ! -f "$PYT" ]; then
    [ -n "$PY_SHA256" ] || { echo "PY_SHA256 is empty: pin the sum of $PY_URL (BUNDLE_PYTHON=0 to leave Python out)" >&2; exit 1; }
    curl -fL -o "$PYT.part" "$PY_URL" && mv "$PYT.part" "$PYT"
  fi
  if [ -n "$PY_SHA256" ] && [ "$(sha256sum "$PYT" | cut -d' ' -f1)" != "$PY_SHA256" ]; then
    echo "$PYT is not the pinned Python (SHA-256 $(sha256sum "$PYT" | cut -d' ' -f1))" >&2; exit 1
  fi
  tar -xzf "$PYT" -C "$OUT"   # (its top folder is python/)
  rm -rf "$OUT/python/include" "$OUT/python/share" "$OUT/python/lib/python3"*/test "$OUT/python/lib/python3"*/idlelib \
    "$OUT/python/lib/python3"*/tkinter "$OUT/python/lib/python3"*/ensurepip "$OUT/python/lib/python3"*/lib2to3 \
    "$OUT/python/lib/python3"*/lib-dynload/_tkinter* "$OUT/python/lib/tcl"* "$OUT/python/lib/tk"* \
    "$OUT/python/lib/Tix"* "$OUT/python/lib/itcl"* "$OUT/python/lib/thread"*   # (Tcl/Tk: only for tkinter)
  [ -x "$OUT/python/bin/python3" ] || { echo "$PYT has no python/bin/python3" >&2; exit 1; }
  cp "$OUT/python/LICENSE"* "$OUT/licenses/Python-PSF.txt" 2>/dev/null || true
else
  echo "note: no Python in this release (BUNDLE_PYTHON=0): players need python3 3.9 or newer"
fi

cp "$HERE/builder/README.txt" "$OUT/README.txt"
printf '%s\n' "$VERSION" > "$OUT/version.txt"
cp "$HERE/LICENSE" "$OUT/licenses/fuseport-GPL-3.0.txt"
cp "$R/LICENSE"* "$OUT/licenses/3dsrecomp-EUPL-1.2.txt" 2>/dev/null || true
cp "$SRC/SDL/LICENSE.txt" "$OUT/licenses/SDL3-zlib.txt"
cp "$SRC/RmlUi/LICENSE.txt" "$OUT/licenses/RmlUi-MIT.txt"
cp "$HERE/tools/fonts/Inter-OFL.txt" "$OUT/licenses/Inter-OFL-1.1.txt"
cp "$SRC/shaderc/LICENSE" "$OUT/licenses/shaderc-Apache-2.0.txt"
{
  echo "Third-party code built into fuseport (and stb_image into FuseportBuilder)"; echo
  echo "== CityHash (third_party/cityhash)"; sed -n '1,20p' "$R/third_party/cityhash/cityhash.h" | sed 's#^// \{0,1\}##'; echo
  echo "== stb_image, stb_image_write (third_party/stb)"; awk '/ALTERNATIVE A - MIT License/{f=1} f{print} /^SOFTWARE\.$/{if(f) exit}' "$R/third_party/stb/stb_image.h"; echo
  echo "== bcdec (third_party/bcdec)"; awk '/ALTERNATIVE A - MIT License/{f=1} f{print} /^SOFTWARE\.$/{if(f) exit}' "$R/third_party/bcdec/bcdec.h"
} > "$OUT/licenses/third-party.txt"

# --- checks: nothing from the game, no generated code, no personal data; what the programs need from the system ------
for f in AppRun FuseportBuilder recomplauncher.json lib/libSDL3.so.0 fuseport-builder.desktop fuseport-builder.png version.txt README.txt \
         builder/builder.py builder/languages.py builder/launcher_setup.sh builder/app/fuseport builder/app/fuseport.sh \
         builder/app/lib/libSDL3.so.0 builder/app/lib/libshaderc_shared.so.1 builder/include/cpu.h \
         builder/recomp/tools/extract.py \
         builder/recomp/tools/ctrcrypto.py builder/recomp/tools/__init__.py builder/recomp/tools/recomp/gen.py \
         builder/ui/builder.rml builder/ui/builder.rcss builder/ui/fonts/Inter-Regular.otf builder/profile.txt \
         builder/dispatched.txt builder/pipelines.bin builder/eur/profile.txt builder/eur/dispatched.txt; do
  [ -e "$OUT/$f" ] || { echo "release check failed: $f is missing" >&2; exit 1; }
done
if [ -e "$OUT/fuseport" ]; then
  echo "release check failed: $OUT/fuseport exists" >&2; exit 1
fi
bash "$HERE/scripts/no_game_data.sh" "$OUT"
if strings "$OUT/builder/app/fuseport" | grep -q 'f_00100000'; then
  echo "release check failed: the app contains game code" >&2; exit 1
fi
# (no path of this machine in the programs; and each finds its libraries next to it)
for bin in FuseportBuilder builder/app/fuseport; do
  if strings "$OUT/$bin" | grep -qF -e "$W" -e "$HERE" -e "$HOME/"; then
    echo "release check failed: $bin holds a path of this machine" >&2; exit 1
  fi
  readelf -d "$OUT/$bin" | grep -q 'R.*PATH.*\[\$ORIGIN/lib\]' || { echo "release check failed: $bin has no \$ORIGIN/lib rpath" >&2; exit 1; }
done
# every library a program needs is either bundled next to it or one every desktop Linux (and SteamOS) has
SYSTEM='(libc|libm|libdl|libpthread|librt|libstdc\+\+|libgcc_s|ld-linux-x86-64|libvulkan|libfontconfig|libfreetype|libharfbuzz|libcurl)\.so\.[0-9]+'
BINS=$(cd "$OUT" && echo FuseportBuilder lib/*.so* builder/app/fuseport builder/app/lib/*.so*)
for bin in $BINS; do
  dir=$(dirname "$OUT/$bin")
  for n in $(readelf -d "$OUT/$bin" | sed -n 's/.*(NEEDED).*\[\(.*\)\]/\1/p'); do
    if [ -e "$dir/$n" ] || [ -e "$dir/lib/$n" ] || echo "$n" | grep -qxE "$SYSTEM"; then continue; fi
    echo "release check failed: $bin needs $n, which is neither bundled nor part of every Linux" >&2; exit 1
  done
done
NEED=$( (for bin in $BINS; do objdump -T "$OUT/$bin"; done) | grep -o 'GLIBC_[0-9.]*' | sed 's/GLIBC_//' | sort -uV | tail -1)
echo "the programs need glibc $NEED or newer"
if [ "$(printf '%s\n%s\n' "$NEED" "$GLIBC_MAX" | sort -V | tail -1)" != "$GLIBC_MAX" ]; then
  echo "release check failed: glibc $NEED is newer than $GLIBC_MAX (build on an older distribution)" >&2
  [ "${ALLOW_NEW_GLIBC:-0}" = 1 ] || exit 1
fi
# (and the libstdc++ they were built with: GLIBCXX_MAX, Ubuntu 22.04's GCC 12)
NEEDXX=$( (for bin in $BINS; do objdump -T "$OUT/$bin"; done) | grep -o 'GLIBCXX_[0-9.]*' | sed 's/GLIBCXX_//' | sort -uV | tail -1)
echo "the programs need libstdc++ GLIBCXX_${NEEDXX:-none} or newer"
if [ -n "$NEEDXX" ] && [ "$(printf '%s\n%s\n' "$NEEDXX" "$GLIBCXX_MAX" | sort -V | tail -1)" != "$GLIBCXX_MAX" ]; then
  echo "release check failed: libstdc++ GLIBCXX_$NEEDXX is newer than $GLIBCXX_MAX (build on an older distribution)" >&2
  [ "${ALLOW_NEW_GLIBC:-0}" = 1 ] || exit 1
fi
# (tools/audit.py lets a release's .exe and .dll be over its size limit; the Linux programs and libraries have no such
# names: a size complaint about an ELF file is let through, anything else stops the release. In python/, the pinned
# python-build-standalone archive checked by its SHA-256 above, the standard library's text matches the personal-data
# patterns (its authors' e-mail addresses, hex constants, example paths): only game files and 3DS data stop it there)
AUDIT=$(python3 "$HERE/tools/audit.py" --dir "$OUT" || true)
BAD=$(printf '%s\n' "$AUDIT" | sed -n 's/^BLOCKED \(.*\): \(.*\)$/\1\t\2/p' | while IFS="$(printf '\t')" read -r f why; do
  case "$f" in python/*) case "$why" in *"game file type"*|*"contains 3DS"*) ;; *) continue ;; esac ;; esac
  case "$why" in "file is "*" KB (over "*) [ "$(head -c 4 "$OUT/$f" | od -An -c | tr -d ' ')" = 177ELF ] && continue ;; esac
  echo "$f: $why"
done)
if [ -n "$BAD" ]; then
  printf 'release check failed (tools/audit.py):\n%s\n' "$BAD" >&2; exit 1
fi
echo "audit: clean (programs and libraries over the size limit: $(printf '%s\n' "$AUDIT" | grep -c 'KB (over'))"

# --- the .tar.gz (the same files, unpacked anywhere: ./FuseportBuilder) and the AppImage ------------------------------------
# (named like the Windows zip, with the system: fuseport-v<version>-x64-linux; builder.py's updater looks for them)
# (the test robot has to have passed this source: scripts/robot_gate.sh)
TESTED=$("$HERE/scripts/robot_gate.sh" "$W")
TGZ="fuseport-v$VERSION-x64-linux$TESTED.tar.gz"
(cd "$B" && rm -f "$TGZ" && tar --owner=0 --group=0 --numeric-owner -czf "$TGZ" "fuseport-$VERSION-linux")
echo "release: $B/$TGZ"
if "$HERE/scripts/pack_appimage.sh" "$OUT" "$B/fuseport-v$VERSION-x64-linux$TESTED.AppImage"; then :; else
  r=$?; [ $r = 3 ] || exit $r   # (3: no appimagetool here; the AppDir and the .tar.gz are made)
fi
