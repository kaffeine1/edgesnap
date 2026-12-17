#!/bin/sh
# Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net>
# SPDX-License-Identifier: MIT
#
# Rebuild EVERYTHING the package carries, on every lane, from clean:
# the commodity, the library, the preferences program and the test
# client for AmigaOS 4 and MorphOS (locally, in the cross containers),
# and the whole AROS lanes: x86_64 (ABIv11) and both aarch64 builds on
# the bench, x86_64 ABIv1 in Docker, i386 here. Then the host tests.
#
#   scripts/build-all.sh
#
# Why one script: each lane script builds ONE target, and a lane that
# was not rebuilt after a change ships the old binary in silence. The
# first 0.3 package carried PPC libraries still at 2.4 that way. The
# release script now refuses binaries older than the sources, and this
# is the command it points at.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"

run() {
    echo "==> $*"
    "$@"
}

run sh scripts/build-os4.sh clean all
run sh scripts/build-os4lib.sh clean all
run sh scripts/build-os4prefs.sh clean all
run sh scripts/build-os4tool.sh clean all
run sh scripts/build-morphos.sh clean all
run sh scripts/build-moslib.sh clean all
run sh scripts/build-mosprefs.sh clean all
run sh scripts/build-mostool.sh clean all
run sh scripts/build-aros.sh
run sh scripts/build-aros-aarch64.sh
run sh scripts/build-aros-aarch64.sh new
run sh scripts/build-aros-x64-v1.sh
run sh scripts/build-aros-i386.sh
run make -s -f Makefile.host test

echo
echo "all lanes rebuilt:"
for b in os4/EdgeSnap os4/edgesnap.library os4/EdgeSnapPrefs os4/esnaptest \
         morphos/EdgeSnap morphos/edgesnap.library morphos/EdgeSnapPrefs morphos/esnaptest \
         aros-x86_64/EdgeSnap aros-x86_64/edgesnap.library aros-x86_64/EdgeSnapPrefs aros-x86_64/esnaptest \
         aros-aarch64/EdgeSnap aros-aarch64/edgesnap.library aros-aarch64/EdgeSnapPrefs aros-aarch64/esnaptest \
         aros-arm64-new/EdgeSnap aros-arm64-new/edgesnap.library aros-arm64-new/EdgeSnapPrefs aros-arm64-new/esnaptest \
         aros-x86_64-v1/EdgeSnap aros-x86_64-v1/edgesnap.library aros-x86_64-v1/EdgeSnapPrefs aros-x86_64-v1/esnaptest \
         aros-i386/EdgeSnap aros-i386/edgesnap.library aros-i386/EdgeSnapPrefs aros-i386/esnaptest; do
    printf '  %-36s %s\n' "$b" "$(stat -f '%Sm' -t '%Y-%m-%d %H:%M:%S' "build/$b")"
done
