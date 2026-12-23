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
            # es_logo.h is for the window as a program of its own, not here
            case $h in interfaces/*|es_logo.h) continue ;; esac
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

# The links for supporting development stay out of contrib, where About has
# the repository's: the code under ES_NO_SUPPORT_LINKS here, their texts
# below, and the guide's section with the page about installing.
# unifdef says 1 when it changed the file.
for f in prefs/support.c prefs/support.h prefs/mui/edgesnap_prefs.c; do
    unifdef -B -DES_NO_SUPPORT_LINKS "$f" > "$DEST/$f" && {
        echo "ERROR: $f has nothing under ES_NO_SUPPORT_LINKS" >&2; exit 1; }
    [ $? -eq 1 ] || { echo "ERROR: unifdef $f" >&2; exit 1; }
done
LINKS='Patreon|Ko-fi|Support development|link could not be put'
grep -vE "$LINKS" prefs/es_strings.h > "$DEST/prefs/es_strings.h"

# drop_links FILE N: a catalog without those texts. A text is N lines from
# its MSG_ name on, the last one its English.
drop_links() {
    LC_ALL=C awk -v n="$2" -v links="$LINKS" '
        /^MSG_/ { t = $0
                  for (i = 1; i < n; i++) { getline line; t = t "\n" line }
                  if (line !~ links) print t
                  next }
        { print }' "$1"
}

VER=$(sed -n 's/^#define ES_VERSION  *"\([^"]*\)".*/\1/p' include/edgesnap_version.h)
DATE=$(sed -n 's/^#define ES_VERSION_DATE  *"\([^"]*\)".*/\1/p' include/edgesnap_version.h)
[ -n "$VER" ] && [ -n "$DATE" ] || { echo "ERROR: no version or date" >&2; exit 1; }

# FlexCat wants a version in every translation and copies the texts as they
# are, so here they are Latin-1, the codeset they declare.
mkdir -p "$DEST/catalogs"
drop_links catalogs/edgesnap.cd 2 > "$DEST/catalogs/edgesnap.cd"
for f in catalogs/*.ct; do
    { echo "## version \$VER: edgesnap.catalog $VER ($DATE)"; drop_links "$f" 3; } |
        iconv -f UTF-8 -t ISO-8859-1 > "$DEST/$f"
done
put LICENSE
put assets/aros/EdgeSnap.info EdgeSnap.info
put assets/aros/EdgeSnap.guide.info EdgeSnap.guide.info

# The guide, with the page about installing replaced: there is no
# installer in contrib. Latin-1, so awk must not read it as UTF-8.
sh scripts/make-guide.sh "$ROOT/build/contrib.guide" >/dev/null
LC_ALL=C awk -v page=packaging/contrib/install.guide.in '
    /^@node INSTALL / { while ((getline line < page) > 0) print line; skip = 1; n++ }
    index($0, "@{b}Supporting development@{ub}") == 1 { skip = 1; n++ }
    !skip { print }
    skip && /^@endnode/ { if (n == 2) print; skip = 0 }
    END { if (n != 2 || skip) exit 1 }
' "$ROOT/build/contrib.guide" > "$DEST/EdgeSnap.guide" || {
    echo "ERROR: no INSTALL page or no support section in the guide" >&2; exit 1; }
rm -f "$ROOT/build/contrib.guide"
put packaging/contrib/mmakefile.src mmakefile.src
put packaging/contrib/catalogs/mmakefile.src catalogs/mmakefile.src

COMMIT=$(git rev-parse --short HEAD 2>/dev/null || echo unknown)
[ -z "$(git status --porcelain 2>/dev/null)" ] || COMMIT="$COMMIT-modified"
sed -e "s/@VER@/$VER/" -e "s/@COMMIT@/$COMMIT/" \
    packaging/contrib/README.md.in > "$DEST/README.md"

if grep -rniE 'patreon|ko-fi|support development|supporting development\.\.\.' "$DEST"; then
    echo "ERROR: links for supporting development in $DEST" >&2
    exit 1
fi

echo "$DEST: $(find "$DEST" -type f | wc -l | tr -d ' ') files"
