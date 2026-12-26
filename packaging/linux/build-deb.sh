#!/bin/bash
# Builds Savesmith's Linux package (Debian, Ubuntu, Mint; 64-bit x86): a Python of its own + Savesmith's code + its two
# libraries, in dist/savesmith_<version>_amd64.deb.
#
#   packaging/linux/build-deb.sh
#
# Needs git, curl, dpkg-deb and a Python 3 with pip (only to fetch the wheels). Only files tracked by git go in: no saves,
# no kcd2-cheat tables, no local references.
set -euo pipefail

# python-build-standalone: a Python that runs from any folder, for glibc 2.17 or later
PY_VERSION=3.13.18
PY_BUILD=20261215
PY_SHA256=ff74eb4cbfedf13968cb04545b4626bbcd1c05bf976f7dbaa625cb5143ef44b7
PY_TAG=${PY_VERSION%.*}

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
CACHE=$REPO/packaging/cache
PKG=$REPO/build/deb
APP=$PKG/opt/savesmith
VERSION=$(tr -d '[:space:]' < "$REPO/VERSION")
DEB=$REPO/dist/savesmith_${VERSION}_amd64.deb
echo "Savesmith $VERSION"

# ---- 1. Python
mkdir -p "$CACHE" "$REPO/dist"
name=cpython-$PY_VERSION+$PY_BUILD-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz
if [ ! -f "$CACHE/$name" ]; then
    echo "Downloading Python $PY_VERSION"
    curl -fsSL --retry 3 -o "$CACHE/$name.part" \
        "https://github.com/astral-sh/python-build-standalone/releases/download/$PY_BUILD/${name/+/%2B}"
    mv "$CACHE/$name.part" "$CACHE/$name"
fi
if ! echo "$PY_SHA256  $CACHE/$name" | sha256sum --check --status; then
    echo "$CACHE/$name doesn't match its pinned SHA-256: delete it and try again" >&2
    exit 1
fi

# ---- 2. layout
rm -rf "${REPO:?}/build/deb"
mkdir -p "$APP"
L=python/lib/python$PY_TAG
# without the parts of Python that Savesmith never uses
tar -xzf "$CACHE/$name" -C "$APP" --exclude='python/include' --exclude='python/share' --exclude='python/lib/libpython*' \
    --exclude='python/lib/pkgconfig' --exclude='python/lib/tcl*' --exclude='python/lib/tk*' --exclude='python/lib/itcl*' \
    --exclude='python/lib/thread*' --exclude="$L/test" --exclude="$L/idlelib" --exclude="$L/tkinter" \
    --exclude="$L/turtledemo" --exclude="$L/ensurepip" --exclude="$L/config-*" --exclude="$L/site-packages/*" \
    --exclude='python/bin/2to3*' --exclude='python/bin/idle*' --exclude='python/bin/pip*' --exclude='python/bin/pydoc*' \
    --exclude='python/bin/*-config' --exclude='python/bin/python' --exclude='python/bin/python3'

echo 'Fetching cryptography and psutil (wheels for this Python)'
python3 -m pip install --disable-pip-version-check --quiet --only-binary=:all: --platform manylinux2014_x86_64 \
    --python-version "$PY_VERSION" --implementation cp --target "$APP/$L/site-packages" -r "$REPO/requirements.txt"

git -C "$REPO" ls-files -z core vendor games savesmith.pyw LICENSE NOTICE README.md README.es.md VERSION |
    tar -C "$REPO" --null -T - -cf - | tar -C "$APP" -xf -

install -Dm755 "$HERE/savesmith" "$PKG/usr/bin/savesmith"
install -Dm644 "$HERE/savesmith.desktop" "$PKG/usr/share/applications/savesmith.desktop"
install -Dm644 "$REPO/core/ui/icon.svg" "$PKG/usr/share/icons/hicolor/scalable/apps/savesmith.svg"
install -Dm644 "$REPO/NOTICE" "$PKG/usr/share/doc/savesmith/copyright"

# Quick check: the bundled Python must import Savesmith and its libraries on its own. Then compile everything, since
# users can't write in /opt.
PY=$APP/python/bin/python$PY_TAG
env -u PYTHONPATH PYTHONNOUSERSITE=1 SAVESMITH_DATA="$REPO/build/check" "$PY" -B -c "
import sys; sys.path[:0] = ['$APP/core', '$APP/vendor']
import cryptography, psutil, webserver, poc.dt_source; webserver.load_pages(); print('bundle ok')"
"$PY" -m compileall -q -s "$PKG" "$APP"

# ---- 3. package
chmod -R u=rwX,go=rX "$PKG"
mkdir -p "$PKG/DEBIAN"
for f in postinst prerm; do install -m755 "$HERE/debian/$f" "$PKG/DEBIAN/$f"; done
sed -e "s/@VERSION@/$VERSION/" -e "s/@SIZE@/$(du -sk --exclude=DEBIAN "$PKG" | cut -f1)/" \
    "$HERE/debian/control" > "$PKG/DEBIAN/control"
dpkg-deb --root-owner-group -Zxz --build "$PKG" "$DEB"
echo "$(basename "$DEB")  $(du -h "$DEB" | cut -f1)  SHA-256 $(sha256sum "$DEB" | cut -d' ' -f1)"
