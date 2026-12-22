#!/bin/sh
# Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net>
# SPDX-License-Identifier: MIT
#
# Compose the EdgeSnap directory for the AROS contrib repository:
#
#   sh scripts/make-contrib.sh DIR      (default build/contrib/EdgeSnap)
#
# DIR is workbench/commodities/EdgeSnap in a contrib checkout. The C files
# are the ones packaging/contrib/mmakefile.src names, the headers the ones
# those include, so a file forgotten there fails here and not in an AROS
# build. An existing DIR is refused: remove it first.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
DEST="${1:-$ROOT/build/contrib/EdgeSnap}"
MM="$ROOT/packaging/contrib/mmakefile.src"
cd "$ROOT"

if [ -e "$DEST" ]; then
    echo "ERROR: $DEST exists, remove it first" >&2
    exit 1
fi

put() {     # put FILE [NAME]: into DEST, under the same path or NAME
    mkdir -p "$(dirname "$DEST/${2:-$1}")"
    cp "$1" "$DEST/${2:-$1}"
}

SRC=$(awk '$1 ~ /^(core|commodity|library|prefs)\// { print $1 ".c" }' "$MM")
[ -n "$SRC" ] || { echo "ERROR: no source files in $MM" >&2; exit 1; }
for f in $SRC; do put "$f"; done

# Headers, to the last one included by another. A header that is in no
# directory of ours belongs to the system, or to the other two systems.
todo=$SRC
seen=" "
while [ -n "$todo" ]; do
    next=
    for f in $todo; do
        for h in $(sed -n 's/^ *# *include *"\([^"]*\)".*/\1/p' "$f"); do
            case $h in interfaces/*) continue ;; esac
            found=
            for d in "$(dirname "$f")" core include library prefs; do
                [ -f "$d/$h" ] && { found=$d/$h; break; }
            done
            [ -n "$found" ] || { echo "ERROR: $f includes $h, not found" >&2; exit 1; }
            case $found in *../*) found=${found#*../} ;; esac
            case $seen in *" $found "*) continue ;; esac
            seen="$seen$found "
            put "$found"
            next="$next $found"
        done
    done
    todo=$next
done

VER=$(sed -n 's/^#define ES_VERSION  *"\([^"]*\)".*/\1/p' include/edgesnap_version.h)
DATE=$(sed -n 's/^#define ES_VERSION_DATE  *"\([^"]*\)".*/\1/p' include/edgesnap_version.h)
[ -n "$VER" ] && [ -n "$DATE" ] || { echo "ERROR: no version or date" >&2; exit 1; }

# FlexCat wants a version in every translation and copies the texts as they
# are, so here they are Latin-1, the codeset they declare.
put catalogs/edgesnap.cd
for f in catalogs/*.ct; do
    { echo "## version \$VER: edgesnap.catalog $VER ($DATE)"; cat "$f"; } |
        iconv -f UTF-8 -t ISO-8859-1 > "$DEST/$f"
done
put LICENSE
put assets/aros/EdgeSnap.info EdgeSnap.info
put assets/aros/EdgeSnapPrefs.info EdgeSnapPrefs.info
put assets/aros/EdgeSnap.guide.info EdgeSnap.guide.info

# The guide, with the page about installing replaced: there is no
# installer in contrib. Latin-1, so awk must not read it as UTF-8.
sh scripts/make-guide.sh "$ROOT/build/contrib.guide" >/dev/null
LC_ALL=C awk -v page=packaging/contrib/install.guide.in '
    /^@node INSTALL / { while ((getline line < page) > 0) print line; skip = 1; n++ }
    !skip { print }
    skip && /^@endnode/ { skip = 0 }
    END { if (n != 1 || skip) exit 1 }
' "$ROOT/build/contrib.guide" > "$DEST/EdgeSnap.guide" || {
    echo "ERROR: no INSTALL page in the guide" >&2; exit 1; }
rm -f "$ROOT/build/contrib.guide"
put packaging/contrib/mmakefile.src mmakefile.src
put packaging/contrib/catalogs/mmakefile.src catalogs/mmakefile.src

COMMIT=$(git rev-parse --short HEAD 2>/dev/null || echo unknown)
[ -z "$(git status --porcelain 2>/dev/null)" ] || COMMIT="$COMMIT-modified"
sed -e "s/@VER@/$VER/" -e "s/@COMMIT@/$COMMIT/" \
    packaging/contrib/README.md.in > "$DEST/README.md"

echo "$DEST: $(find "$DEST" -type f | wc -l | tr -d ' ') files"
