#!/bin/sh
# Runs scripts/build_release_linux.sh in an Ubuntu 22.04 ("jammy") root, so the release's programs need no glibc newer
# than 2.35 and no libstdc++ newer than GCC 12's (Ubuntu 22.04, the Steam Deck), whatever this machine runs. For a
# build machine or container on a newer distribution; on Ubuntu 22.04 itself, run build_release_linux.sh directly.
#
#   sudo scripts/jammy_root.sh <rootdir> [workdir]
#
# Needs root, debootstrap and chroot. <rootdir> is made once (debootstrap, then the build's packages) and kept for the
# next release. The repository is mounted in it at /src/fuseport and the workdir (default ../fuseport-local, as for
# build_release_linux.sh) at /work; the release lands in <workdir>/linux-release. The proxy and CA settings of this
# shell (HTTPS_PROXY, SSL_CERT_FILE, ...) are passed in; VERSION, JOBS, BUNDLE_PYTHON, APPIMAGETOOL... too (a file
# setting such as PYTHON_TARBALL or APPIMAGETOOL is a path inside the root: put the file in the workdir, /work/...).
set -eu
[ $# -ge 1 ] || { echo "usage: $0 <rootdir> [workdir]" >&2; exit 2; }
HERE=$(cd "$(dirname "$0")/.." && pwd)
J=$(mkdir -p "$1" && cd "$1" && pwd)
W=${2:-$(cd "$HERE/.." && pwd)/fuseport-local}
W=$(mkdir -p "$W" && cd "$W" && pwd)
MIRROR=${MIRROR:-http://archive.ubuntu.com/ubuntu}
PKGS="git python3 python3-pil clang lld llvm cmake ninja-build pkg-config curl ca-certificates file binutils xz-utils
  desktop-file-utils
  libfreetype-dev libharfbuzz-dev libfontconfig-dev libcurl4-openssl-dev libvulkan-dev libstdc++-12-dev
  libx11-dev libxext-dev libxcursor-dev libxi-dev libxrandr-dev libxss-dev libxfixes-dev libxtst-dev
  libwayland-dev wayland-protocols libxkbcommon-dev libdecor-0-dev libegl-dev libgl-dev libgles-dev libdrm-dev
  libgbm-dev libpulse-dev libpipewire-0.3-dev libasound2-dev libdbus-1-dev libudev-dev"

if [ ! -x "$J/usr/bin/apt-get" ]; then
  debootstrap --variant=minbase --arch=amd64 jammy "$J" "$MIRROR"
fi
mkdir -p "$J/src/fuseport" "$J/work"
umount_all() {
  for m in work src/fuseport dev/pts dev proc; do mountpoint -q "$J/$m" && umount "$J/$m"; done; :
}
trap umount_all EXIT INT TERM
umount_all
mount -t proc proc "$J/proc"
mount --bind /dev "$J/dev"
mount --bind /dev/pts "$J/dev/pts"
mount --bind "$HERE" "$J/src/fuseport"
mount --bind "$W" "$J/work"
cp /etc/resolv.conf "$J/etc/resolv.conf"
# (a proxy's own CA bundle, if this shell uses one: the root trusts it too, also for programs that read only the
# system's bundle, such as appimagetool fetching its runtime)
CA=""
if [ -n "${SSL_CERT_FILE:-}" ] && [ -f "$SSL_CERT_FILE" ]; then cp "$SSL_CERT_FILE" "$J/etc/build-ca.crt"; CA=/etc/build-ca.crt; fi

if [ ! -f "$J/etc/fuseport-root.pkgs" ] || [ "$(cat "$J/etc/fuseport-root.pkgs")" != "$PKGS" ]; then
  printf 'deb %s jammy main universe\ndeb %s jammy-updates main universe\ndeb %s jammy-security main universe\n' \
    "$MIRROR" "$MIRROR" "$MIRROR" > "$J/etc/apt/sources.list"
  chroot "$J" env DEBIAN_FRONTEND=noninteractive sh -c "apt-get update -q && apt-get install -y -q --no-install-recommends $(echo $PKGS)"
  printf '%s' "$PKGS" > "$J/etc/fuseport-root.pkgs"
fi
[ -n "$CA" ] && cp "$J$CA" "$J/etc/ssl/certs/ca-certificates.crt"

# the environment inside: a clean one, plus the proxy, the CA and the release settings of this shell
set -- env -i PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin HOME=/root LANG=C.UTF-8
for v in HTTPS_PROXY https_proxy HTTP_PROXY http_proxy NO_PROXY no_proxy VERSION JOBS RECOMP_REPO BUNDLE_PYTHON \
         PYTHON_TARBALL PY_URL PY_SHA256 APPIMAGETOOL APPIMAGETOOL_URL APPIMAGETOOL_SHA256 RUNTIME_FILE \
         ALLOW_NEW_GLIBC ALLOW_PARTIAL_SDL GLIBC_MAX GLIBCXX_MAX; do
  eval "[ -n \"\${$v+x}\" ]" && set -- "$@" "$v=$(eval "printf '%s' \"\$$v\"")"
done
[ -n "$CA" ] && set -- "$@" SSL_CERT_FILE=$CA CURL_CA_BUNDLE=$CA GIT_SSL_CAINFO=$CA REQUESTS_CA_BUNDLE=$CA
chroot "$J" "$@" sh -c 'git config --global --add safe.directory "*" && /src/fuseport/scripts/build_release_linux.sh /work'
