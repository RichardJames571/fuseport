#!/bin/sh
# Packs the Linux release's AppDir (made by scripts/build_release_linux.sh) into an AppImage with appimagetool.
#
#   scripts/pack_appimage.sh <AppDir> <out.AppImage>
#
# appimagetool is APPIMAGETOOL, else the one on the PATH, else downloaded once from its GitHub releases
# (APPIMAGETOOL_URL, checked against APPIMAGETOOL_SHA256: 1.9.0's sum by default, empty to skip) next to the AppDir.
# It is run with APPIMAGE_EXTRACT_AND_RUN=1, so it needs no FUSE. RUNTIME_FILE: an AppImage runtime to use instead
# of the one it downloads (type 2, static: AppImages that start without libfuse2, as on a Steam Deck).
# Exits with 3 when there is no appimagetool to be had (the AppDir and the .tar.gz are complete without it).
set -eu
DIR=$1; OUTFILE=$2
APPIMAGETOOL_URL=${APPIMAGETOOL_URL:-https://github.com/AppImage/appimagetool/releases/download/1.9.0/appimagetool-x86_64.AppImage}
# (the sum is written in groups, as tools/audit.py wants)
APPIMAGETOOL_SHA256=$(printf '%s' "${APPIMAGETOOL_SHA256-46fdd785094c7f6e 545b61afcfb0f3d9 8d8eab243f644b4b 17698c01d06083d1}" | tr -d ' ')
TOOL=${APPIMAGETOOL:-$(command -v appimagetool || true)}
if [ -z "$TOOL" ]; then
  TOOL="$(dirname "$DIR")/appimagetool-x86_64.AppImage"
  if [ ! -x "$TOOL" ]; then
    if ! curl -fsSL -o "$TOOL.part" "$APPIMAGETOOL_URL"; then
      rm -f "$TOOL.part"
      echo "AppImage not made: no appimagetool (APPIMAGETOOL=<file>, or put it on the PATH) and it could not be" \
           "downloaded. The AppDir is ready: $DIR; run $0 \"$DIR\" \"$OUTFILE\" where appimagetool is." >&2
      exit 3
    fi
    if [ -n "${APPIMAGETOOL_SHA256:-}" ] && [ "$(sha256sum "$TOOL.part" | cut -d' ' -f1)" != "$APPIMAGETOOL_SHA256" ]; then
      rm -f "$TOOL.part"; echo "the appimagetool download does not match APPIMAGETOOL_SHA256" >&2; exit 1
    fi
    [ -n "${APPIMAGETOOL_SHA256:-}" ] || echo "note: appimagetool not pinned (SHA-256 $(sha256sum "$TOOL.part" | cut -d' ' -f1))"
    chmod +x "$TOOL.part" && mv "$TOOL.part" "$TOOL"
  fi
fi
rm -f "$OUTFILE"
APPIMAGE_EXTRACT_AND_RUN=1 ARCH=x86_64 "$TOOL" --no-appstream ${RUNTIME_FILE:+--runtime-file "$RUNTIME_FILE"} \
  "$DIR" "$OUTFILE"
echo "release: $OUTFILE"
