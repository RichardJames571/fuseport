#!/bin/sh
# The Linux counterpart of launcher_setup.bat / launcher_setup.ps1: the setup step a launcher runs with no window.
# What FuseportBuilder does when a player presses Build: gets the compiler once (Zig, the same pinned address and
# SHA-256 as FuseportBuilder.cpp, into the same tools/ folder, so both ways share it), then runs builder.py --prepare,
# which builds the game into fuseport/ from the player's own dump and prints "progress <0..1> <text>" lines.
#
# The player's files: FUSEPORT_GAME (the .3ds / .cci) and FUSEPORT_UPDATE (the 2.2.0 update .cia). Both left out:
# built again from what the last build kept. FUSEPORT_HOME: where tools/ and fuseport/ go (default: the release folder).
# FUSEPORT_TEXTURES, FUSEPORT_LANGUAGES, FUSEPORT_JAPANESE, FUSEPORT_SAVE, FUSEPORT_BOOT9, FUSEPORT_SEEDDB and
# FUSEPORT_AESKEYS (the optional extras) are read by builder.py itself (EXTRAS).
BUILDER=$(cd "$(dirname "$0")" && pwd)
RELEASE=$(dirname "$BUILDER")
FUSEPORT_HOME=${FUSEPORT_HOME:-$RELEASE}
export FUSEPORT_HOME
TOOLS="$FUSEPORT_HOME/tools"

CC_URL='https://files.pythonhosted.org/packages/py3/z/ziglang/ziglang-0.14.1-py3-none-manylinux_2_12_x86_64.manylinux2010_x86_64.musllinux_1_1_x86_64.whl'
CC_SHA='6eb9d4d759b292c8 3810dbee2e9e8e3f bfbf01d864e6e981 1bae711fd74e1c2f'
CC_DIR='zig-0.14.1'

# the Python: FUSEPORT_PYTHON, the release's own, else the system's python3
PY=${FUSEPORT_PYTHON:-}
[ -z "$PY" ] && [ -x "$RELEASE/python/bin/python3" ] && PY="$RELEASE/python/bin/python3"
[ -z "$PY" ] && PY=$(command -v python3)
if [ -z "$PY" ]; then
  echo "Setup failed: Python 3 is missing (install python3 from your distribution)"
  exit 2
fi

echo "progress 0 Getting ready"
if [ ! -x "$TOOLS/$CC_DIR/zig" ]; then
  echo "progress 0.01 Getting the compiler (Zig, about 85 MB, once)"
  # (its "fetch <bytes> <total>" lines become progress up to 0.1, where the build's own progress starts)
  "$PY" -X utf8 -u "$BUILDER/builder.py" --fetch "$CC_URL" "$CC_SHA" ziglang "$TOOLS/$CC_DIR" |
    awk '$1 == "fetch" && $3 > 0 { printf "progress %.3f Getting the compiler (%d of %d MB, once)\n", 0.01 + 0.09 * $2 / $3, $2 / 1e6, $3 / 1e6; fflush(); next }
         { print; fflush() }'
  if [ ! -x "$TOOLS/$CC_DIR/zig" ]; then
    echo "Setup failed: the compiler could not be downloaded: try again"
    exit 2
  fi
fi

set -- -X utf8 -u "$BUILDER/builder.py" --prepare
[ -n "${FUSEPORT_GAME:-}" ] && set -- "$@" "--base=$FUSEPORT_GAME"
[ -n "${FUSEPORT_UPDATE:-}" ] && set -- "$@" "--update=$FUSEPORT_UPDATE"
exec "$PY" "$@"
