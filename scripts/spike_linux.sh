#!/bin/sh
# Spike build of Dragon Ball Fusions on the 3dsrecomp runtime (Linux, x86-64).
#
#   scripts/spike_linux.sh <base .3ds/.cci> <update .cia> [workdir]
#
# Everything derived from the game (extracted files, generated C, the build) goes in
# <workdir> (default: ../fuseport-local), outside this repository. Nothing is committed.
# Needs: git, python3, clang, cmake, ninja, SDL 3.4, Vulkan headers 1.4+, shaderc,
# freetype2, harfbuzz, fontconfig, libcurl (ffmpeg optional).
set -eu
BASE=$1; UPD=$2; W=${3:-$(cd "$(dirname "$0")/../.." && pwd)/fuseport-local}
HERE=$(cd "$(dirname "$0")/.." && pwd)
RECOMP_COMMIT=1649de2175fb5a83994917f8a9d78e44d27edbd9
mkdir -p "$W"
if [ ! -d "$W/3dsrecomp" ]; then
  git clone https://github.com/nathsou/3dsrecomp "$W/3dsrecomp"
  git -C "$W/3dsrecomp" checkout -q "$RECOMP_COMMIT"
  for p in "$HERE"/patches/3dsrecomp/*.patch; do git -C "$W/3dsrecomp" apply "$p"; done
fi
cd "$W/3dsrecomp"
# the update supplies the code that runs; the base supplies the main RomFS
python3 tools/extract.py "$UPD" "$W/game" --no-unpack
mv "$W/game/romfs.bin" "$W/game/romfs_update.bin"
python3 tools/extract.py "$BASE" "$W/base" --no-unpack
mv "$W/base/romfs.bin" "$W/game/romfs.bin"
mkdir -p generated data
ln -sfn "$W/game" data/dof
python3 -m tools.recomp.gen data/dof generated/dof --dispatched "$HERE/games/dispatched.txt"
RELAY=$("$HERE/scripts/relay_address.sh")  # (relay/address.txt; given even when empty: CMake remembers an older one)
cmake -S . -B build-dof -G Ninja -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ -DGAME=dof \
  "-DPROJECT_RELAY=$RELAY"
ninja -C build-dof
echo "built: $W/3dsrecomp/build-dof/dof (run it from $W/3dsrecomp)"
