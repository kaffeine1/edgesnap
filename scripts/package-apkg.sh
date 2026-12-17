#!/bin/sh
# Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net>
# SPDX-License-Identifier: MIT
#
# Make the APKG packages (arospkg: AROS's package manager, apkg in the
# Shell and PkgManager on Workbench) of a release, from the AROS
# archives make-release.sh packed, so the programs inside are the bytes
# of the archives on GitHub, Aminet and the AROS Archives.
#
#   sh scripts/package-apkg.sh [version]
#
# Needs python3 >= 3.11, lha (Lhasa is enough to unpack) and
# apkg-pack.pyz in $APKG_PACK (default ~/amiga-dev/tools/apkg-pack/;
# https://github.com/tomaszstaniak/arospkg/blob/main/docs/guide/authoring.md).
# Output in build/apkg-<version>/: one EdgeSnap-<version>-<lane>-apkg.zip
# per variant, to be uploaded unchanged to the GitHub release and then
# submitted with "apkg-pack submit <url> --pr".
#
# The catalogue holds one package per (id, CPU, ABI): i386 v0, x86_64
# v11 (AROS One), x86_64 v1 and aarch64 v1, the last two for the AROS of
# the current sources. The Raspberry Pi's AROS built before 2026-11-24
# is aarch64 v1 as well, but its build crashes on the newer one: the
# catalogue has room for one, and it goes to the current AROS.
#
# apkg installs a package as one drawer, SYS:Packages/edgesnap, and
# puts nothing into LIBS:, SYS:Prefs or SYS:WBStartup. So the drawer
# holds the commodity, the preferences program and the library side by
# side: AROS opens a library from the program's own drawer, the
# commodity opens the EdgeSnapPrefs beside it when SYS:Prefs/EdgeSnap
# is not there (0.61), and locale.library finds the catalogs in
# PROGDIR:Catalogs. Install and its scripts stay out: they would copy
# EdgeSnap into the system behind apkg's back. esnaptest stays out too.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
VERSION=${1:-$(sed -n 's/^#define ES_VERSION  *"\([^"]*\)".*/\1/p' "$ROOT/include/edgesnap_version.h")}
REVISION=${REVISION:-1}
APKG_PACK=${APKG_PACK:-$HOME/amiga-dev/tools/apkg-pack/apkg-pack.pyz}
PY=${PYTHON:-python3}
REPO=kaffeine1/edgesnap
OUT="$ROOT/build/apkg-$VERSION"

[ -f "$APKG_PACK" ] || { echo "ERROR: apkg-pack.pyz not found at $APKG_PACK" >&2; exit 1; }
$PY -c 'import sys; sys.exit(sys.version_info < (3, 11))' ||
    { echo "ERROR: $PY is older than 3.11 (set PYTHON)" >&2; exit 1; }
rm -rf "$OUT"; mkdir -p "$OUT"

# lane  archive suffix  build drawer  arch  abi  C runtime libraries
LANES='aros-i386 AROS-i386 i386 i386 v0 -
aros-x86_64 AROS64 aros64 x86_64 v11 crt.library,stdlib.library
aros-x86_64-v1 AROS64-v1 aros64 x86_64 v1 posixc.library,stdc.library,stdcio.library
aros-arm64-new AROS-aarch64-new aarch64 aarch64 v1 posixc.library,stdc.library,stdcio.library'

# The commit of the release tag dates the zip members, so the same
# archives give the same bytes.
EPOCH=$(git -C "$ROOT" log -1 --format=%ct "v$VERSION^{commit}" 2>/dev/null || true)
if [ -z "$EPOCH" ]; then
    echo "WARNING: no tag v$VERSION yet: the zips are dated now" >&2
    EPOCH=$(date +%s)
fi

echo "$LANES" | while read -r lane suffix drawer arch abi libs; do
    lha_file="$ROOT/build/EdgeSnap-$VERSION-$suffix.lha"
    [ -f "$lha_file" ] || { echo "ERROR: $lha_file missing - run scripts/make-release.sh" >&2; exit 1; }
    work="$OUT/work-$lane"
    mkdir -p "$work/x" "$work/pkg/EdgeSnap"
    (cd "$work/x" && lha xq "$lha_file")
    src="$work/x/EdgeSnap"
    dst="$work/pkg/EdgeSnap"
    for f in EdgeSnap EdgeSnap.info EdgeSnapPrefs EdgeSnapPrefs.info edgesnap.library; do
        cp "$src/$drawer/$f" "$dst/$f"
    done
    cp -R "$src/Catalogs" "$dst/Catalogs"
    for f in EdgeSnap.guide EdgeSnap.guide.info LICENSE; do
        cp "$src/$f" "$dst/$f"
    done
    cp "$work/x/EdgeSnap.info" "$work/pkg/EdgeSnap.info"

    req=""
    if [ "$libs" != "-" ]; then
        for l in $(echo "$libs" | tr , ' '); do
            req="$req
[[requires_system]]
type = \"library\"
id   = \"$l\"
"
        done
    fi
    case "$lane" in
        aros-i386)      when='"For the 32-bit AROS with ABI v0, as AROS One x86.",' ;;
        aros-x86_64)    when='"For AROS One x86_64 and other ABIv11 systems.",' ;;
        aros-x86_64-v1) when='"For AROS x86_64 with ABIv1: current nightlies, AROS.games.",' ;;
        aros-arm64-new) when='"For the Raspberry Pi AROS built on 2026-11-24 or later (Version exec.library FULL says).",' ;;
    esac
    cat > "$dst.arospkg.toml" <<EOF
id              = "edgesnap"
version         = "$VERSION"
revision        = $REVISION
summary         = "Tile windows by dragging them to an edge"
category        = "utility/workbench"
license         = "MIT"
kind            = "app"
arch            = "$arch"
abi             = "$abi"
subdir          = "EdgeSnap"
icon            = "EdgeSnap.info"
depends         = []
depends_checked = true
post_install_notes = [
  $when
  "Start EdgeSnap from its icon. Exchange's Show or the popkey opens the preferences.",
  "To start it at every boot, add to S:User-Startup: Run >NIL: SYS:Packages/edgesnap/EdgeSnap",
  "If an older EdgeSnap is in SYS:WBStartup (from its Install), remove that one first.",
  "The manual is EdgeSnap.guide in the drawer.",
]
$req
[source]
repository = "https://github.com/$REPO"
revision   = "v$VERSION"

[launch]
executable = "EdgeSnap"
mode       = "workbench"
EOF
    $PY "$APKG_PACK" check "$dst"
    out="$OUT/EdgeSnap-$VERSION-$lane-apkg.zip"
    SOURCE_DATE_EPOCH=$EPOCH $PY "$APKG_PACK" build "$dst" --output "$out"
    $PY "$APKG_PACK" check "$out"
    echo "ok $out"
done
( cd "$OUT" && shasum -a 256 ./*.zip | sed 's| \./| |' > SHA256SUMS-apkg.txt && cat SHA256SUMS-apkg.txt )
