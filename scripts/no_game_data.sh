#!/usr/bin/env bash
# no_game_data.sh <release folder>: fails if the folder holds game data or code generated from it, by the files' names.
# Any .bin is refused but one, builder/pipelines.bin (profiles/<title>/pipelines.txt says what it is), and that one only
# if it is, byte for byte, the file committed in this repository.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"; OUT="${1:?release folder}"
P=builder/pipelines.bin; SRC=profiles/00040000001aa900/pipelines.bin
[ -f "$OUT/$P" ] && [ ! -L "$OUT/$P" ] || { echo "release check failed: $P is missing" >&2; exit 1; }
GOOD="$(mktemp)"; trap 'rm -f "$GOOD"' EXIT
git -C "$HERE" show "HEAD:$SRC" > "$GOOD" 2>/dev/null || { echo "release check failed: $SRC is not committed" >&2; exit 1; }
cmp -s "$GOOD" "$OUT/$P" || { echo "release check failed: $P is not the committed $SRC" >&2; exit 1; }
BAD="$(cd "$OUT" && find . \( -iname '*.bin' -o -iname 'code_*.c' -o -iname 'table.c' -o -iname '*.3ds' -o -iname '*.cia' \
  -o -iname 'romfs*' -o -iname 'dof.so' \) ! -path "./$P")"
if [ -n "$BAD" ]; then
  echo "release check failed: game data or generated code in $OUT:" $BAD >&2; exit 1
fi
