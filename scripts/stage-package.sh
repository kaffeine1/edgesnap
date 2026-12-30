#!/bin/sh
# Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net>
# SPDX-License-Identifier: MIT
#
# Fill a directory with the release package, so that the CD image and a
# copy on a card are the same thing built once:
#
#   Install (+ icon)        the Commodore Installer - double-click it
#   EdgeSnap.guide (+icon)  the documentation
#   EdgeSnap.readme (+icon) the Aminet-style summary
#   EdgeSnap.prefs          the commented settings template (no icon)
#   os4/ mos/ aros64/ aarch64/ i386/  one build per system, picked by the installer
#
# The AROS drawers hold no edgesnap.library and no esnaptest: the
# commodity has the engine linked in there, and the library is an
# archive of its own (scripts/make-aros-library.sh).
#
# Only those three carry icons. The programs themselves are deliberately
# invisible: the installer knows where they go, and a drawer full of
# executables invites people to start the wrong one by hand.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
DEST="${1:?usage: stage-package.sh <directory>}"

if [ ! -f "$ROOT/build/os4/EdgeSnap" ]; then
    echo "ERROR: build/os4/EdgeSnap missing - run scripts/build-os4.sh first" >&2
    exit 1
fi

mkdir -p "$DEST/os4" "$DEST/mos"

cp "$ROOT/build/os4/EdgeSnap"          "$DEST/os4/EdgeSnap"
cp "$ROOT/build/os4/edgesnap.library"  "$DEST/os4/edgesnap.library"
cp "$ROOT/build/os4/esnaptest"         "$DEST/os4/esnaptest"
if [ -f "$ROOT/build/os4/EdgeSnapPrefs" ]; then
    cp "$ROOT/build/os4/EdgeSnapPrefs" "$DEST/os4/EdgeSnapPrefs"
    # (infos) in the installer copies the icon along with the program,
    # so the icon has to travel next to it. The icons of the two
    # programs are Carlo Spadoni's, one set per system
    # (scripts/make-system-icons.py).
    cp "$ROOT/assets/os4/EdgeSnapPrefs.info" "$DEST/os4/EdgeSnapPrefs.info"
fi
# The commodity's own Workbench icon: the installer puts the program
# into SYS:Utilities/Commodities with it, and it is what the user drags
# into SYS:Prefs/WBStartup to have Workbench start it. The icon holds
# DONOTWAIT and every setting as a commented tooltype.
cp "$ROOT/assets/os4/EdgeSnap.info" "$DEST/os4/EdgeSnap.info"
if [ -f "$ROOT/build/morphos/EdgeSnap" ]; then
    cp "$ROOT/build/morphos/EdgeSnap"         "$DEST/mos/EdgeSnap"
    cp "$ROOT/build/morphos/edgesnap.library" "$DEST/mos/edgesnap.library"
    cp "$ROOT/build/morphos/esnaptest"        "$DEST/mos/esnaptest"
    if [ -f "$ROOT/build/morphos/EdgeSnapPrefs" ]; then
        cp "$ROOT/build/morphos/EdgeSnapPrefs" "$DEST/mos/EdgeSnapPrefs"
        cp "$ROOT/assets/mos/EdgeSnapPrefs.info" "$DEST/mos/EdgeSnapPrefs.info"
    fi
    cp "$ROOT/assets/mos/EdgeSnap.info" "$DEST/mos/EdgeSnap.info"
else
    echo "WARNING: no MorphOS build - mos/ left empty" >&2
fi

# AROS x86_64: built on the bench (scripts/build-aros.sh brings the
# binaries back), with icons in AROS's own PNG format beside the
# programs; the installer puts the commodity into SYS:WBStartup
# there, so its icon travels with it. No EdgeSnapPrefs on AROS: the
# preferences window is part of the commodity.
mkdir -p "$DEST/aros64"
if [ -f "$ROOT/build/aros-x86_64/EdgeSnap" ]; then
    cp "$ROOT/build/aros-x86_64/EdgeSnap"          "$DEST/aros64/EdgeSnap"
    # Icons in AROS's own format (scripts/make-aros-icons.py): the
    # classic ones are read badly by AROS's icon.library.
    cp "$ROOT/assets/aros/EdgeSnap.info"           "$DEST/aros64/EdgeSnap.info"
else
    echo "WARNING: no AROS build - aros64/ left empty" >&2
fi

# AROS aarch64, the native Raspberry Pi system: the same sources built on
# the bench with the aarch64 toolchain (scripts/build-aros-aarch64.sh),
# the same AROS icons. The installer tells the two AROS processors apart
# by exec.library's version string.
mkdir -p "$DEST/aarch64"
if [ -f "$ROOT/build/aros-aarch64/EdgeSnap" ]; then
    cp "$ROOT/build/aros-aarch64/EdgeSnap"          "$DEST/aarch64/EdgeSnap"
    cp "$ROOT/assets/aros/EdgeSnap.info"            "$DEST/aarch64/EdgeSnap.info"
else
    echo "WARNING: no AROS aarch64 build - aarch64/ left empty" >&2
fi

# AROS i386, ABI v0 (AROS One x86): the same sources built on this Mac
# with the alt-abiv0 toolchain and AROS One x86's SDK
# (scripts/build-aros-i386.sh), the same AROS icons. Install tells it
# from the others by exec.library's version string ("pc-i386").
mkdir -p "$DEST/i386"
if [ -f "$ROOT/build/aros-i386/EdgeSnap" ]; then
    cp "$ROOT/build/aros-i386/EdgeSnap"          "$DEST/i386/EdgeSnap"
    cp "$ROOT/assets/aros/EdgeSnap.info"         "$DEST/i386/EdgeSnap.info"
else
    echo "WARNING: no AROS i386 build - i386/ left empty" >&2
fi

# The translations: one catalog per language, the same file for every
# system, made from catalogs/*.ct (scripts/catalog.py). The installers
# put each into the drawer of LOCALE:Catalogs that the system names
# that language with.
python3 "$ROOT/scripts/catalog.py" catalogs >/dev/null
for lang in "$ROOT"/build/catalogs/*/; do
    lang=$(basename "$lang")
    mkdir -p "$DEST/Catalogs/$lang"
    cp "$ROOT/build/catalogs/$lang/edgesnap.catalog" "$DEST/Catalogs/$lang/edgesnap.catalog"
done

# The licence travels with the package. The readme and the guide both
# say the MIT text is in here, and a licence that is only in the
# repository is not in the hands of the person holding the archive.
cp "$ROOT/LICENSE"                     "$DEST/LICENSE"

cp "$ROOT/installer/Install"           "$DEST/Install"
# Carlo Spadoni's, one icon each for AmigaOS 4 and MorphOS
# (scripts/make-system-icons.py).
cp "$ROOT/assets/Install.info"          "$DEST/Install.info"
cp "$ROOT/assets/EdgeSnap.guide.info"   "$DEST/EdgeSnap.guide.info"
cp "$ROOT/assets/EdgeSnap.readme.info"  "$DEST/EdgeSnap.readme.info"

"$ROOT/scripts/make-guide.sh" "$DEST/EdgeSnap.guide" >/dev/null

cat > "$DEST/EdgeSnap.readme" <<'EOF'
Short:        Tile windows by dragging them to an edge
Author:       michele.dipace@kaffeine.net (Michele Dipace)
Uploader:     michele.dipace@kaffeine.net (Michele Dipace)
Type:         util/cdity
Version:      0.63 (beta)
Architecture: ppc-amigaos >= 4.0.0; ppc-morphos; x86_64-aros; aarch64-aros; i386-aros
License:      MIT

EdgeSnap gives AmigaOS 4.x, MorphOS and AROS (x86_64, aarch64 and i386)
the window snapping of Windows and macOS. Drag a window by its title bar
until the POINTER touches a screen edge or corner: a frame shows where it
will land, and letting go fills that half or quarter of the screen.

  - docks and panels are detected and never covered;
  - two windows side by side share their edge: press the seam and the
    pointer becomes a double arrow, drag it and both are resized;
  - hotkeys for those who prefer them (ctrl alt cursor keys, ctrl alt c
    for the middle of the screen, ctrl alt z for a selector under
    the pointer);
  - it is a commodity: it starts with the system and Exchange enables,
    disables or removes it like any other.

On AmigaOS 4 and MorphOS the behaviour lives in edgesnap.library, not
in the commodity, so any program can ask for the same things: the
commodity is a client like any other. esnaptest, in the package, is a
worked example. On AROS the commodity has the same engine built in, and
nothing goes into LIBS:. Programs that want the library find it, with
esnaptest, in an archive of its own, EdgeSnap-library-@LIBVER@-AROS.lha,
on the project's page. An edgesnap.library that EdgeSnap up to 0.61 put
into LIBS: is left there; EdgeSnap no longer uses it.

AmigaOS 4 and MorphOS share one archive; AROS has one for each
processor and ABI:

  - AROS64: x86_64 with ABIv11, as in AROS One 1.3;
  - AROS64-v1: x86_64 with ABIv1, the AROS of the current sources
    (nightly builds, AROS.games);
  - AROS-aarch64: the native AROS on the Raspberry Pi, built before
    24 November 2026 (I tried it on a Pi 400);
  - AROS-aarch64-new: the native AROS on the Raspberry Pi, built on
    24 November 2026 or later;
  - AROS-i386: the 32-bit AROS with ABI v0, as in AROS One x86.

WHICH ARM PACKAGE? In a Shell, type: Version exec.library FULL
The date in brackets is the day the system was built, for example
(12/13/26) for 13 December 2026. Built before 24 November 2026: take
AROS-aarch64. On that day or later: AROS-aarch64-new. AROS changed a
system structure on that day, and a program built for one side
crashes on the other.

TO INSTALL: double-click the Install icon. It recognises the system,
proposes the matching build, and puts everything where it belongs,
so snapping is simply there from the next boot: on MorphOS with one
line in S:User-Startup, on AmigaOS 4 with that line or from Workbench's
start list, as you choose (the commodity goes into
SYS:Utilities/Commodities), on AROS from SYS:WBStartup.
On the Raspberry Pi and on 32-bit AROS, and on any AROS whose own
Installer cannot copy files, Install does the work itself after one
question. Updating is installing again: no reboot needed.

0.63 is a release for AROS only; on AmigaOS 4 and MorphOS 0.6 is still
the current version. On AROS the preferences window is now part of
EdgeSnap itself: Show in Exchange, the popkey, or starting EdgeSnap
again open it, and Hide or its close gadget close it. SYS:Prefs/EdgeSnap
is no longer needed, and the installer removes the copy an older version
put there. Your settings are kept. The logo is now in the About window,
not beside the buttons. EdgeSnapPrefs OFFSCREEN in a script becomes
EdgeSnap OFFSCREEN. EdgeSnap 0.63 is also in contrib, the programs built
along with AROS.

Since 0.62, also for AROS only: on some recent builds of the Raspberry
Pi's AROS (I saw it on one of 13 December 2026, and not on piAROS 0.6),
dragging a window to the left edge could freeze the whole system: an
error in AROS strikes when a window that sticks out of the screen is
redrawn, and the glide into place redrew it many times. On AROS, EdgeSnap
now puts a window that sticks out into place in one step; a window that
is wholly on the screen still glides. If you have AROS-aarch64-new 0.61,
please update.
The commodity has its engine built in and nothing goes into LIBS: any
more; the settings are saved as an IFF preferences file, as AROS keeps
its own, and a plain text file is read as before (an older EdgeSnap is
not made for the new file); and CX_PRIORITY, in the icon's tooltypes or
on the command line, sets the commodity's priority.

Since 0.61 there are two more archives, for the AROS of the current
sources, AROS64-v1 and AROS-aarch64-new, and EdgeSnap can live in a
drawer of its own, as AROS's package manager (apkg, PkgManager)
installs it.

Since 0.6, the preferences window and the commodity speak Italian, German,
French and Spanish when the system does, as set in the Locale
preferences, and English otherwise: the installer puts one catalog per
language into LOCALE:Catalogs, on MorphOS into MOSSYS:Locale/Catalogs.
Snapping works as in 0.56, and edgesnap.library is still 2.28.

Since 0.56, a notification on screen no longer takes room from the
windows: on MorphOS a MagicBeacon notification in a corner of the top
edge looked like a short dock, and a window snapped while it was there
came out shorter. edgesnap.library 2.28 never takes the windows of the
notification server, MagicBeacon on MorphOS and Ringhio on AmigaOS 4,
for a dock. On AmigaOS 4 the installer puts the commodity into
SYS:Utilities/Commodities and asks whether it starts from S:User-Startup
or from Workbench's start list; a copy left in C: by an older version is
removed.

Since 0.55, on MorphOS, Expose (Amiga-Tab) shows EdgeSnap with its own
icon; on MorphOS and AROS the preferences window shows its icon when
iconified, and on a screen under 720 lines its pages scroll. For
programmers there is an SDK, in an archive of its own: headers,
autodocs, the .fd and a small example client for the three systems.

Since 0.54, Docks, Margins and the system's "Windows can move
off-screen" have a page of their own in the preferences, Screen, so
the window fits a screen 768 pixels high.

Since 0.53, on AmigaOS 4 without compositing and with windows dragged
with their contents, EdgeSnap shows no preview frame, and the window
still snaps: the window carried the frame's pixels along as it moved,
and the frame left horizontal lines on the windows until a window was
unreadable. The preferences window says so under "Show the preview
frame". With compositing on, or windows dragged as an outline, the
frame is there as before.

Since 0.52, on AmigaOS 4, closing one of two windows side by side with its close
gadget, which sits beside the seam, could freeze the whole system:
EdgeSnap asked Intuition to move the seam's handle in front of that
window just as it was going. It no longer does. edgesnap.library 2.27
also tells apart a window opened where one was just closed, so an
exclusion, a layout group or a seam no longer passes to the new
window. The preferences have a Project menu with About... and Support
development....

Since 0.51, how far the mouse must push a window held at an edge before
that counts as the edge is a setting: "Push against an edge" on the
Snapping page of the preferences (PUSHPX, 24 pixels as before). On
AmigaOS 4 with edge resistance set in the GUI preferences, the window
rests at the edge for a while, and the push used to snap it when you
only meant to lay it against the edge. At 0 the push is off: a window
snaps only once the pointer itself reaches the edge, after the window
has gone past the resistance. This needs edgesnap.library 2.26, which
comes with this version; with an older library the commodity says so
and keeps 24. On AROS, where a window is dragged as an outline, the
push never counted with off-screen moving turned off in IControl, so a
window taken from the middle of the screen did not snap by drag; now
it does.

Since 0.5 every hotkey can be changed on the Hotkeys page of the
preferences, in the icon's tooltypes or as a Shell argument, with an
input description as Exchange writes it (HOTKEYLEFT=ctrl alt
cursor_left); none, or an empty field, leaves an action without a key.
The keys as they come are the ones of 0.43. The four quarters get
actions of their own (HOTKEYTOPLEFT and so on), with no key until you
give them one, and CX_POPKEY (also POPKEY) opens the preferences, as
Exchange's Show button does. The keys are on the Hotkeys page of the
preferences, with the width cycle setting beside the side keys. The
window refuses a key the system does not understand, or two actions
on the same key, with a requester, while the commodity skips such a key
and says so in its output instead of not starting. Keys change at once
when the preferences are saved, without a restart.

An ARexx port, EDGESNAP, lets a script, a dock button or a file manager
do what the hotkeys do: SNAP (LEFT RIGHT MAXIMIZE TOPLEFT TOPRIGHT
BOTTOMLEFT BOTTOMRIGHT CENTRE), RESTORE, QUERY (RESULT is where the
window is snapped), SELECT, PREFS, ENABLE, DISABLE, VERSION, HELP and
QUIT, on the active window or on another window matched by a TITLE
AmigaDOS pattern, for example rx "ADDRESS EDGESNAP 'SNAP LEFT'". On
MorphOS an ARexx interpreter must be installed, as the system's own
rexxsyslib has none; on AROS One the command is SYS:Rexxc/RX.

A snapped window that you drag away by its title bar, and let go away
from the edges, gets back the size it had before it was snapped,
under the pointer, as on Windows. "Old size when dragged away" in the
preferences turns that off.

A seam between windows kept apart by a gap, as a tiling window manager
lays them out, keeps the gap when dragged, and the whole gap can be
grabbed, not only a thin strip in its middle.

A corner is now the corner itself. If you saved EdgeSnap's preferences
with an earlier version, they keep the corner size they had, 4, a band
along each side: set Corner size to 0 in the preferences for the
corners as they come now.

A window that may not go past the edge of the screen keeps the pointer
from reaching it. The preferences show the system's own setting for
that, "Windows can move off-screen", on all three systems; on MorphOS,
where it is off as delivered, the first installation turns it on and
says so.

The icons are by Carlo Spadoni, who drew them for EdgeSnap.

Full documentation is in EdgeSnap.guide. The source of this version:
https://github.com/kaffeine1/edgesnap/tree/v@VERSION@
EOF
VERSION=$(sed -n 's/^#define ES_VERSION  *"\([^"]*\)".*/\1/p' "$ROOT/include/edgesnap_version.h")
LIBVER=$(sed -n 's/^version  *\([0-9][0-9.]*\).*/\1/p' "$ROOT/library/aros/edgesnap.conf")
sed "s/@LIBVER@/$LIBVER/; s/@VERSION@/$VERSION/" "$DEST/EdgeSnap.readme" > "$DEST/EdgeSnap.readme.new"
mv "$DEST/EdgeSnap.readme.new" "$DEST/EdgeSnap.readme"

cat > "$DEST/EdgeSnap.prefs" <<'EOF'
# EdgeSnap preferences
# Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net> - MIT.
#
# Copy to ENVARC:EdgeSnap.prefs (the installer offers to do it). Every
# setting is optional and every line here is commented out, so the file
# changes nothing until you remove a '#'. The same KEY=VALUE words also
# work as Shell arguments:  EdgeSnap ZONES=halves EDGEPX=24
#
# ZONES       which zones react: all | none | halves | corners |
#             left,right,topleft,topright,bottomleft,bottomright,maximize
# EDGEPX      how close to an edge the POINTER must be (default 12)
# CORNERDIV   0: a corner only where the pointer is pushed into it
#             (default); 2..16: a band, usable height / this
# DRAGMINPX   pointer travel before a drag counts (default 4)
# PUSHPX      mouse travel against an edge that holds the window back
#             before it counts as the edge; 0: off (default 24)
# PREVIEW     show the zone preview frame: yes | no
# PANELDETECT reserve dock/panel strips: yes | no
# PANELMARGIN breathing room around a detected dock (default 8)
# MARGINLEFT/TOP/RIGHT/BOTTOM  extra margins of your own (default 0)
# BYPASSQUAL  hold to drag past the zones: none | alt | ctrl | shift
# CYCLESIZES  the same side hotkey again gives two thirds, then one
#             third, then a half again: yes | no
# ANIMATE     glide into the zone instead of jumping: yes | no
# DRAGRESTORE a snapped window dragged away from the edges gets its old
#             size back: yes | no

#ZONES=all
#EDGEPX=12
#PREVIEW=yes
#PANELDETECT=yes
#PANELMARGIN=8
#BYPASSQUAL=alt
#CYCLESIZES=yes
#ANIMATE=yes
#DRAGRESTORE=yes
EOF
