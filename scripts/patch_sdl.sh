#!/bin/sh
# Puts patches/sdl/*.patch on the SDL sources (for build_windows.sh and build_release_linux.sh) and prints a stamp of
# them: what was built from other sources is built again. Not for two builds at once in the same work folder.
#   scripts/patch_sdl.sh <SDL source folder, fetched by the script> <pinned commit>
set -eu
D=$1; COMMIT=$2; HERE=$(cd "$(dirname "$0")/.." && pwd)
STAMP="$COMMIT $(cat "$HERE"/patches/sdl/*.patch | sha256sum | cut -d' ' -f1)"
[ "$(git -C "$D" rev-parse HEAD)" = "$COMMIT" ] || {
  echo "$D is not at $COMMIT: not patching it (move it away to have it fetched again)" >&2; exit 1; }
if [ "$(cat "$D/.git/fuseport.patches" 2>/dev/null)" != "$STAMP" ]; then
  rm -f "$D/.git/fuseport.patches"
  if ! git -C "$D" diff --quiet HEAD; then
    B="$D/.git/fuseport.before-reset.$(date +%Y%m%d%H%M%S).diff"
    git -C "$D" diff --binary HEAD > "$B"
    echo "patches/sdl changed: $D goes back to $COMMIT (what was changed in it is kept in $B)" >&2
  fi
  git -C "$D" reset -q --hard "$COMMIT"
  # (--index: the next reset takes away the files the patches create, too)
  for p in "$HERE"/patches/sdl/*.patch; do git -C "$D" apply --index "$p"; done
  printf '%s\n' "$STAMP" > "$D/.git/fuseport.patches"
fi
printf '%s\n' "$STAMP"
