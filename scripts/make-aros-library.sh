#!/bin/sh
# Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net>
# SPDX-License-Identifier: MIT
#
# Pack edgesnap.library for AROS, on its own. The EdgeSnap commodity has
# the engine linked in there and its package carries no library; this
# archive is for a program that calls the library's API. One archive for
# the five AROS builds, named after the library's version like the SDK:
#
#   EdgeSnapLibrary/<build>/libraries/edgesnap.library
#   EdgeSnapLibrary/<build>/esnaptest
#
# "libraries" is the drawer a program carries beside itself, put on the
# search path with "Assign LIBS: libraries ADD", so nothing has to go
# into the system's own LIBS:.
#
#   scripts/make-aros-library.sh  -> build/EdgeSnap-library-<version>-AROS.lha
#
# Called by make-release.sh, which has checked that the builds are
# newer than the sources.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
LIBVER=$(sed -n 's/^version  *\([0-9][0-9.]*\).*/\1/p' "$ROOT/library/aros/edgesnap.conf")
[ -n "$LIBVER" ] || { echo "ERROR: no library version in library/aros/edgesnap.conf" >&2; exit 1; }
LHA_BIN=${LHA_BIN:-"$HOME/amiga-dev/tools/lha-src/src/lha"}
STAGE="$ROOT/build/aros-library"
OUT="$ROOT/build/EdgeSnap-library-$LIBVER-AROS.lha"
D="$STAGE/EdgeSnapLibrary"

[ -x "$LHA_BIN" ] || { echo "ERROR: no LhA encoder at $LHA_BIN" >&2; exit 1; }
rm -rf "$STAGE"
mkdir -p "$D"

# build directory : drawer in the archive
for pair in aros-x86_64:x86_64-v11 aros-x86_64-v1:x86_64-v1 \
            aros-aarch64:aarch64 aros-arm64-new:aarch64-new aros-i386:i386; do
    src="$ROOT/build/${pair%%:*}"; dst="$D/${pair#*:}"
    for f in edgesnap.library esnaptest; do
        [ -s "$src/$f" ] || { echo "ERROR: $src/$f is missing - run scripts/build-all.sh" >&2; exit 1; }
    done
    mkdir -p "$dst/libraries"
    cp "$src/edgesnap.library" "$dst/libraries/edgesnap.library"
    cp "$src/esnaptest" "$dst/esnaptest"
done
cp "$ROOT/LICENSE" "$D/LICENSE"
cp "$ROOT/assets/aros/EdgeSnapDrawer.info" "$STAGE/EdgeSnapLibrary.info"
cp "$ROOT/assets/aros/EdgeSnap.readme.info" "$D/EdgeSnapLibrary.readme.info"

cat > "$D/EdgeSnapLibrary.readme" <<EOF
Short:        Window snapping library for AROS programs
Author:       michele.dipace@kaffeine.net (Michele Dipace)
Version:      $LIBVER
Architecture: x86_64-aros; aarch64-aros; i386-aros
License:      MIT

edgesnap.library is EdgeSnap's window snapping offered to any program.
You do not need it to use EdgeSnap: on AROS the EdgeSnap commodity has
the same engine built in. It is here for programs that call its API, for
instance a tiling window manager.

There is one drawer for each AROS:

  x86_64-v11    x86_64 with ABIv11, as in AROS One 1.3
  x86_64-v1     x86_64 with ABIv1, the AROS of the current sources
  aarch64       the Raspberry Pi's AROS built before 24 November 2026
  aarch64-new   the Raspberry Pi's AROS built on that day or later
  i386          the 32-bit AROS with ABI v0, as in AROS One x86

"Version exec.library FULL" in a Shell names the processor and the day
the system was built.

A program that needs the library can carry the "libraries" drawer beside
itself and add it to the search path before it starts, from its own
drawer:

  Assign LIBS: libraries ADD

or the library can be copied into LIBS: for every program.

esnaptest is a small test client that drives the whole API. Run it from
its drawer, after that Assign: it needs no copy of the library in the
system.

The headers, the autodoc and an example are in the SDK,
EdgeSnap-SDK-$LIBVER.lha, on the same page as this archive:
https://github.com/kaffeine1/edgesnap/releases
EOF

rm -f "$OUT"
( cd "$STAGE" && "$LHA_BIN" a "$OUT" EdgeSnapLibrary.info EdgeSnapLibrary >/dev/null )
check="$ROOT/build/aros-library-check"
rm -rf "$check"
mkdir -p "$check"
(cd "$check" && lha xfq "$OUT" >/dev/null 2>&1) || true
if ! diff -r "$STAGE" "$check" >/dev/null 2>&1; then
    echo "ERROR: $(basename "$OUT") does not unpack to what went in" >&2
    diff -r "$STAGE" "$check" | head -10 >&2
    exit 1
fi
rm -rf "$check"
echo "verified: $(basename "$OUT") unpacks byte for byte"
ls -l "$OUT"
