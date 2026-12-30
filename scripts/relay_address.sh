#!/bin/sh
# Prints the address of the relay the program uses for playing over the internet, for the build scripts here (they
# hand it to CMake as PROJECT_RELAY). It is the one line of relay/address.txt, for example wss://relay.example.com.
# That file is the only place for it: git ignores it, and tools/audit.py stops a commit that has the address in it.
# Without the file nothing is printed, and the program knows no relay (players can still enter one of their own).
set -eu
F="$(cd "$(dirname "$0")/.." && pwd)/relay/address.txt"
[ -f "$F" ] || { echo "no relay/address.txt: this build knows no relay" >&2; exit 0; }
A=$(tr -d '\r' < "$F")  # (more than one line stays more than one, and is refused below)
case "$A" in
  wss://*) H=${A#wss://} ;;
  *) echo "relay/address.txt must be one line that starts with wss://" >&2; exit 1 ;;
esac
case "$H" in
  ""|.*|-*|*..*|*.|*[!A-Za-z0-9.-]*)
    echo "relay/address.txt: only the host's name may follow wss:// (letters, digits, dots, hyphens)" >&2; exit 1 ;;
esac
echo "relay/address.txt: this build knows the relay" >&2
printf '%s\n' "$A"
