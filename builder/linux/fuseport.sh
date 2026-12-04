#!/bin/sh
# Starts fuseport from its own folder, where it finds its game files, saves, settings and texture packs (the builder
# puts this file in the fuseport folder). On a Steam Deck: in Desktop Mode, add this file to Steam as a non-Steam game
# ("Add a Game", then Browse), and play it from Game Mode.
cd "$(dirname "$(readlink -f "$0")")" || exit 1
exec ./fuseport "$@"
