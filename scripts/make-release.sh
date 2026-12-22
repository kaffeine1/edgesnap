#!/bin/sh
# Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net>
# SPDX-License-Identifier: MIT
#
# Build the LhA archive that goes to testers: a drawer with its icon,
# three things to click, and the programs out of sight.
#
#   scripts/make-release.sh [version]
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
VERSION="${1:-0.61}"

# The version lives in include/edgesnap_version.h; the scripts and the
# Installer cannot include a C header, so they are checked against it
# here. A package that says one number on the tin and another in the
# banner is a mistake nobody catches until a user reports it.
HDR="$ROOT/include/edgesnap_version.h"
HDR_VERSION=$(sed -n 's/^#define ES_VERSION  *"\([^"]*\)".*/\1/p' "$HDR")
if [ "$HDR_VERSION" != "$VERSION" ]; then
    echo "ERROR: building $VERSION but edgesnap_version.h says $HDR_VERSION" >&2
    exit 1
fi
for pair in \
    "installer/Install:(set #app-version \"$VERSION beta\")" \
    "packaging/EdgeSnap.guide.in:EdgeSnap $VERSION beta" \
    "scripts/stage-package.sh:Version:      $VERSION (beta)"
do
    f="${pair%%:*}"
    want="${pair#*:}"
    if ! grep -qF "$want" "$ROOT/$f"; then
        echo "ERROR: $f does not carry version $VERSION" >&2
        exit 1
    fi
done
# The AROS launcher installs by itself where the Installer cannot copy:
# its requesters name the release.
if [ "$(grep -o 'EdgeSnap [0-9][0-9.]* beta' "$ROOT/installer/Install-aros" | sort -u)" != "EdgeSnap $VERSION beta" ]; then
    echo "ERROR: installer/Install-aros does not name version $VERSION everywhere" >&2
    exit 1
fi
# AROS hands a command at most 256 characters of arguments (ReadArgs
# reads them with FGets into 257 bytes): a longer requester text made
# RequestChoice fail, and the Shell end the script, before anything
# showed on the Raspberry Pi 400. Every line's arguments are measured
# with its variables at their longest; a variable not listed here is an
# error, since it cannot be measured.
if ! awk '
    /^[ \t]*;/ || /^[ \t]*$/ { next }
    {
        s = $0
        sub(/^[ \t]*[^ \t]+[ \t]*/, "", s)
        while (s ~ /^[<>]/) sub(/^[<>]+[^ \t]*[ \t]*/, "", s)
        gsub(/\$esguidef/, "SYS:Documentation/EdgeSnap.guide", s)
        gsub(/\$esguide/, "SYS:Documentation", s)
        gsub(/\$esbuild/, "aarch64", s)
        gsub(/\$(EdgeSnapAns|esold|esdone)/, "1", s)
        if (s ~ /\$/) { printf "line %d: a variable the check cannot measure\n", NR; bad = 1 }
        if (length(s) > 250) { printf "line %d: %d characters of arguments\n", NR, length(s); bad = 1 }
    }
    END { exit bad }' "$ROOT/installer/Install-aros" >&2; then
    echo "ERROR: installer/Install-aros passes a command more than AROS takes" >&2
    exit 1
fi
echo "version $VERSION agrees across header, installer, guide and staging"

# The translations agree with the sources: every text the programs ask
# for is in catalogs/edgesnap.cd, prefs/es_strings.h matches it, and no
# .ct breaks a format, a shortcut or Latin-1.
if ! python3 "$ROOT/scripts/catalog.py" check; then
    echo "ERROR: the catalogs do not agree with the sources" >&2
    exit 1
fi

# The host tests are the only proof the portable core has; a release
# that skips them is a release that trusts the last person to have run
# them. They take a second.
if ! make -s -f "$ROOT/Makefile.host" -C "$ROOT" test >/dev/null 2>&1; then
    echo "ERROR: host tests fail - not packaging" >&2
    make -s -f "$ROOT/Makefile.host" -C "$ROOT" test 2>&1 | grep -v "passed" >&2
    exit 1
fi
echo "host tests: all suites pass"

# Every binary that goes into the package must be newer than every
# source it is built from. Each lane script builds ONE target, so a
# lane that was not rebuilt after a change ships the old binary in
# silence: the first 0.3 package carried PPC libraries still at 2.4
# for exactly that reason (2026-09-06). The newest source sets the
# bar; any binary older than it stops the release and names the
# command that rebuilds everything. include/aros is left out: those
# headers are generated on the bench and come back with the AROS
# binaries, so they are newer than the PPC lanes whenever AROS was
# built last.
newest=$(find "$ROOT/core" "$ROOT/library" "$ROOT/commodity" "$ROOT/prefs" \
              "$ROOT/include" "$ROOT/tools/esnaptest.c" "$ROOT"/Makefile.* \
              -path "$ROOT/include/aros" -prune -o \
              -type f \( -name '*.c' -o -name '*.h' -o -name '*.conf' \
                         -o -name 'Makefile.*' \) -print0 \
         | xargs -0 stat -f '%m %N' | sort -n | tail -1)
newest_mtime=${newest%% *}
newest_name=${newest#* }
stale=0
for b in os4/EdgeSnap os4/edgesnap.library os4/EdgeSnapPrefs os4/esnaptest \
         morphos/EdgeSnap morphos/edgesnap.library morphos/EdgeSnapPrefs morphos/esnaptest \
         aros-x86_64/EdgeSnap aros-x86_64/edgesnap.library aros-x86_64/EdgeSnapPrefs aros-x86_64/esnaptest \
         aros-aarch64/EdgeSnap aros-aarch64/edgesnap.library aros-aarch64/EdgeSnapPrefs aros-aarch64/esnaptest \
         aros-arm64-new/EdgeSnap aros-arm64-new/edgesnap.library aros-arm64-new/EdgeSnapPrefs aros-arm64-new/esnaptest \
         aros-x86_64-v1/EdgeSnap aros-x86_64-v1/edgesnap.library aros-x86_64-v1/EdgeSnapPrefs aros-x86_64-v1/esnaptest \
         aros-i386/EdgeSnap aros-i386/edgesnap.library aros-i386/EdgeSnapPrefs aros-i386/esnaptest; do
    f="$ROOT/build/$b"
    if [ ! -f "$f" ]; then
        echo "ERROR: build/$b is missing" >&2
        stale=1
    elif [ "$(stat -f '%m' "$f")" -lt "$newest_mtime" ]; then
        echo "ERROR: build/$b is older than ${newest_name#$ROOT/}" >&2
        stale=1
    fi
done
if [ "$stale" != "0" ]; then
    echo "       rebuild every lane first: scripts/build-all.sh" >&2
    exit 1
fi
echo "binaries: all 28 newer than the newest source (${newest_name#$ROOT/})"
# The AROS archives carry no edgesnap.library, so a commodity built as
# its client (STATIC=0) would install and then not start. Such a build
# holds the library's name as a string of its own, for OpenLibrary.
for l in aros-x86_64 aros-aarch64 aros-arm64-new aros-x86_64-v1 aros-i386; do
    if strings -a "$ROOT/build/$l/EdgeSnap" | grep -x 'edgesnap\.library' >/dev/null; then
        echo "ERROR: build/$l/EdgeSnap opens edgesnap.library (built with STATIC=0)" >&2
        exit 1
    fi
done
echo "AROS: the five commodities have the engine linked in"
STAGE="$ROOT/build/release"
OUT="$ROOT/build/EdgeSnap-$VERSION.lha"
# AROS travels on its own: Aminet has no x86_64 token and the AROS
# Archives want the platform in the file name, so the same stage is
# packed twice, once without aros64/ and once with nothing else.
OUT_AROS="$ROOT/build/EdgeSnap-$VERSION-AROS64.lha"
# And AROS on the Raspberry Pi has its own: the same AROS stage with the
# aarch64 build in place of the x86_64 one.
OUT_ARM="$ROOT/build/EdgeSnap-$VERSION-AROS-aarch64.lha"
# And the 32-bit AROS (ABI v0: AROS One x86) its own, the same way.
OUT_I386="$ROOT/build/EdgeSnap-$VERSION-AROS-i386.lha"
# Two more since 0.61, for the AROS of the current sources: the
# Raspberry Pi's built since 2026-11-24, whose struct Task lost a field
# (the older aarch64 build crashes there, and this one on the older
# systems), and x86_64 with ABIv1 (nightlies, AROS.games), where the
# ABIv11 build does not load. Each is the archive of its processor with
# the other build in the same drawer, so Install needs no change.
OUT_ARMNEW="$ROOT/build/EdgeSnap-$VERSION-AROS-aarch64-new.lha"
OUT_X64V1="$ROOT/build/EdgeSnap-$VERSION-AROS64-v1.lha"

rm -rf "$STAGE"
mkdir -p "$STAGE/EdgeSnap"
"$ROOT/scripts/stage-package.sh" "$STAGE/EdgeSnap"
cp "$ROOT/assets/EdgeSnapDrawer.info" "$STAGE/EdgeSnap.info"

# Every file the package promises, by name. 0.1 shipped once without
# EdgeSnap.info, the icon the manual told people to put in WBStartup,
# and nobody noticed until the archive was listed by hand: the staging
# script copies what it finds, so a build that did not happen is a
# file that is quietly not there. This list is the promise; a missing
# entry stops the release.
MANIFEST="
EdgeSnap.info
EdgeSnap/Install
EdgeSnap/Install.info
EdgeSnap/LICENSE
EdgeSnap/EdgeSnap.guide
EdgeSnap/EdgeSnap.guide.info
EdgeSnap/EdgeSnap.readme
EdgeSnap/EdgeSnap.readme.info
EdgeSnap/EdgeSnap.prefs
EdgeSnap/Catalogs/deutsch/edgesnap.catalog
EdgeSnap/Catalogs/espanol/edgesnap.catalog
EdgeSnap/Catalogs/francais/edgesnap.catalog
EdgeSnap/Catalogs/italiano/edgesnap.catalog
EdgeSnap/os4/EdgeSnap
EdgeSnap/os4/EdgeSnap.info
EdgeSnap/os4/edgesnap.library
EdgeSnap/os4/esnaptest
EdgeSnap/os4/EdgeSnapPrefs
EdgeSnap/os4/EdgeSnapPrefs.info
EdgeSnap/mos/EdgeSnap
EdgeSnap/mos/EdgeSnap.info
EdgeSnap/mos/edgesnap.library
EdgeSnap/mos/esnaptest
EdgeSnap/mos/EdgeSnapPrefs
EdgeSnap/mos/EdgeSnapPrefs.info
EdgeSnap/aros64/EdgeSnap
EdgeSnap/aros64/EdgeSnap.info
EdgeSnap/aros64/EdgeSnapPrefs
EdgeSnap/aros64/EdgeSnapPrefs.info
EdgeSnap/aarch64/EdgeSnap
EdgeSnap/aarch64/EdgeSnap.info
EdgeSnap/aarch64/EdgeSnapPrefs
EdgeSnap/aarch64/EdgeSnapPrefs.info
EdgeSnap/i386/EdgeSnap
EdgeSnap/i386/EdgeSnap.info
EdgeSnap/i386/EdgeSnapPrefs
EdgeSnap/i386/EdgeSnapPrefs.info
"
missing=0
for f in $MANIFEST; do
    if [ ! -s "$STAGE/$f" ]; then
        echo "ERROR: package is missing $f" >&2
        missing=1
    fi
done
extra=$(cd "$STAGE" && find . -type f | sed 's|^\./||' | sort)
for f in $extra; do
    case " $(echo $MANIFEST) " in
        *" $f "*) ;;
        *) echo "ERROR: package contains $f, which is not in the manifest" >&2
           missing=1 ;;
    esac
done
if [ "$missing" != "0" ]; then
    exit 1
fi
echo "manifest: all $(echo $MANIFEST | wc -w | tr -d ' ') files present, nothing extra"

# A real LhA encoder compresses (-lh5-); scripts/make-lha.py only stores
# (-lh0-), which is fine for a GitHub download and wasteful for Aminet -
# 154K against 525K for the same files. The Mac's own `lha` is Lhasa,
# which only extracts, so this wants Koji Arai's:
#   git clone https://github.com/jca02266/lha && ./configure && make
LHA_BIN=${LHA_BIN:-"$HOME/amiga-dev/tools/lha-src/src/lha"}

# pack_one <archive> <stage copy> : pack, unpack again and compare. An
# archive nobody has opened is a promise, not a package.
pack_one() {
    out="$1"; src="$2"
    rm -f "$out"
    if [ -x "$LHA_BIN" ]; then
        ( cd "$src" && "$LHA_BIN" a "$out" EdgeSnap.info EdgeSnap >/dev/null )
        echo "packed $(basename "$out") with $LHA_BIN (compressed)"
    else
        python3 "$ROOT/scripts/make-lha.py" "$out" "$src" EdgeSnap.info EdgeSnap
        echo "WARNING: no LhA encoder at $LHA_BIN - the archive is STORED, not" >&2
        echo "         compressed. Fine for GitHub, not what Aminet expects." >&2
    fi
    check="$ROOT/build/release-check"
    rm -rf "$check"
    mkdir -p "$check"
    (cd "$check" && lha xfq "$out" >/dev/null 2>&1) || true
    if diff -r "$src" "$check" >/dev/null 2>&1; then
        echo "verified: $(basename "$out") unpacks byte for byte"
    else
        echo "ERROR: $(basename "$out") does not unpack to what went in" >&2
        diff -r "$src" "$check" | head -10 >&2
        exit 1
    fi
}

MAIN="$ROOT/build/release-main"
AROS="$ROOT/build/release-aros"
ARM="$ROOT/build/release-aros-aarch64"
I386="$ROOT/build/release-aros-i386"
rm -rf "$MAIN" "$AROS" "$ARM" "$I386"
cp -R "$STAGE" "$MAIN" && rm -rf "$MAIN/EdgeSnap/aros64" "$MAIN/EdgeSnap/aarch64" "$MAIN/EdgeSnap/i386"
cp -R "$STAGE" "$AROS" && rm -rf "$AROS/EdgeSnap/os4" "$AROS/EdgeSnap/mos" "$AROS/EdgeSnap/aarch64" "$AROS/EdgeSnap/i386"
cp -R "$STAGE" "$ARM" && rm -rf "$ARM/EdgeSnap/os4" "$ARM/EdgeSnap/mos" "$ARM/EdgeSnap/aros64" "$ARM/EdgeSnap/i386"
cp -R "$STAGE" "$I386" && rm -rf "$I386/EdgeSnap/os4" "$I386/EdgeSnap/mos" "$I386/EdgeSnap/aros64" "$I386/EdgeSnap/aarch64"
# The combined stage names all three lanes; each archive names only
# what it contains. Aminet's i386-aros filing workaround belongs in its
# channel readme, not in the package's actual architecture declaration.
package_readme() {
    package_arch="$1"; package_dest="$2/EdgeSnap/EdgeSnap.readme"
    sed "s/^Architecture:.*/Architecture: $package_arch/" \
        "$STAGE/EdgeSnap/EdgeSnap.readme" > "$package_dest"
    if [ "$(grep -c '^Architecture:' "$package_dest")" -ne 1 ] || \
       ! grep -qxF "Architecture: $package_arch" "$package_dest"; then
        echo "ERROR: wrong package architecture in $package_dest" >&2
        exit 1
    fi
}
package_readme 'ppc-amigaos >= 4.0.0; ppc-morphos' "$MAIN"
package_readme 'x86_64-aros' "$AROS"
package_readme 'aarch64-aros' "$ARM"
package_readme 'i386-aros' "$I386"
# The AROS archive carries icons in AROS's own PNG format in place of
# the classic Workbench ones, which AROS's icon.library reads badly:
# one sent the Installer into an illegal access, another had Wanderer
# open the Install script as a document. Made by
# scripts/make-aros-icons.py: the commodity and the prefs icons from a
# contributed AROS One style set, the rest drawn until the set covers them.
cp "$ROOT/assets/aros/EdgeSnapDrawer.info"   "$AROS/EdgeSnap.info"
cp "$ROOT/assets/aros/Install.info"          "$AROS/EdgeSnap/Install.info"
cp "$ROOT/assets/aros/EdgeSnap.guide.info"   "$AROS/EdgeSnap/EdgeSnap.guide.info"
cp "$ROOT/assets/aros/EdgeSnap.readme.info"  "$AROS/EdgeSnap/EdgeSnap.readme.info"
# Double-clicked, AROS's Installer looks for its script in the tooltypes
# of its own icon and finds none ("No SCRIPT ToolType in Icon", first
# seen on a Raspberry Pi 400): it reads them from sm_ArgList[0], the
# tool, not from the Install icon. So on AROS the Installer script is
# Install.script, and Install is a Shell script that IconX runs in the
# package's drawer, handing the Installer its script on the command line.
mv "$AROS/EdgeSnap/Install" "$AROS/EdgeSnap/Install.script"
cp "$ROOT/installer/Install-aros" "$AROS/EdgeSnap/Install"
for f in EdgeSnap.info EdgeSnap/Install.info EdgeSnap/EdgeSnap.guide.info EdgeSnap/EdgeSnap.readme.info; do
    cp "$AROS/$f" "$ARM/$f"
    cp "$AROS/$f" "$I386/$f"
done
mv "$ARM/EdgeSnap/Install" "$ARM/EdgeSnap/Install.script"
cp "$ROOT/installer/Install-aros" "$ARM/EdgeSnap/Install"
mv "$I386/EdgeSnap/Install" "$I386/EdgeSnap/Install.script"
cp "$ROOT/installer/Install-aros" "$I386/EdgeSnap/Install"
ARMNEW="$ROOT/build/release-aros-aarch64-new"
X64V1="$ROOT/build/release-aros-x86_64-v1"
rm -rf "$ARMNEW" "$X64V1"
cp -R "$ARM" "$ARMNEW"
cp -R "$AROS" "$X64V1"
for b in EdgeSnap EdgeSnapPrefs; do
    cp "$ROOT/build/aros-arm64-new/$b" "$ARMNEW/EdgeSnap/aarch64/$b"
    cp "$ROOT/build/aros-x86_64-v1/$b" "$X64V1/EdgeSnap/aros64/$b"
done
# A copy that kept its sibling's build would be the wrong archive.
for d in "$ARMNEW" "$X64V1"; do
    if cmp -s "$d/EdgeSnap/aarch64/EdgeSnap" "$ARM/EdgeSnap/aarch64/EdgeSnap" || \
       cmp -s "$d/EdgeSnap/aros64/EdgeSnap" "$AROS/EdgeSnap/aros64/EdgeSnap"; then
        echo "ERROR: $(basename "$d") carries the same build as its sibling" >&2
        exit 1
    fi
done
pack_one "$OUT" "$MAIN"
pack_one "$OUT_AROS" "$AROS"
pack_one "$OUT_ARM" "$ARM"
pack_one "$OUT_I386" "$I386"
pack_one "$OUT_ARMNEW" "$ARMNEW"
pack_one "$OUT_X64V1" "$X64V1"
# The library for AROS programs that want it, an archive of its own.
sh "$ROOT/scripts/make-aros-library.sh"

ls -l "$OUT" "$OUT_AROS" "$OUT_ARM" "$OUT_I386" "$OUT_ARMNEW" "$OUT_X64V1"
