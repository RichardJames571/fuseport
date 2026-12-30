#!/bin/sh
# The European release's profile and list of hooked functions (profiles/00040000001aaa00), made from the US ones by
# 3dsrecomp's tools/region/port_profile.py. They hold addresses only. They are made here and shipped, not on the
# player's PC: the tool compares both releases' code, and a player has one of them.
#
#   scripts/port_regions.sh <US game folder> <European game folder> <patched 3dsrecomp>   makes them (each game folder
#                                                                   as extract.py leaves it: code.bin, info.json ...)
#   scripts/port_regions.sh --check      fails if the US profile, its list or the patches changed since (the releases
#                                        are not made then; needs no game)
set -eu
HERE=$(cd "$(dirname "$0")/.." && pwd)
US="$HERE/profiles/00040000001aa900/profile.txt"; LIST="$HERE/games/dispatched.txt"; EU="$HERE/profiles/00040000001aaa00"
# (what they are made from, as a sum in groups of 16 digits: the patches count for the addresses the runtime itself names)
sum() { cat "$US" "$LIST" "$HERE"/patches/3dsrecomp/*.patch | sha256sum | cut -c1-64 | sed 's/.\{16\}/& /g; s/ $//'; }
if [ "${1:-}" = --check ]; then
  [ "$(cat "$EU/made_from.txt" 2>/dev/null)" = "$(sum)" ] && exit 0
  echo "the European profile is older than the US one or the patches: run scripts/port_regions.sh (see its top)" >&2; exit 1
fi
[ $# = 3 ] || { sed -n '2,12p' "$0" >&2; exit 2; }
python3 -B "$3/tools/region/port_profile.py" "$1" "$2" "$US" "$LIST" "$EU"
sum > "$EU/made_from.txt"
