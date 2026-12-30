#!/usr/bin/env python3
# Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net>
# SPDX-License-Identifier: MIT
#
# Build the readme files for the five distribution channels from ONE
# source, so they cannot drift apart, and check them against the rules
# each channel enforces before a human ever sees them.
#
#   python3 scripts/make-channels.py [version]
#
# Output, one directory per channel:
#
#   build/channels/aminet/          edgesnap.lha + edgesnap.readme
#   build/channels/os4depot/        edgesnap.lha + edgesnap_lha.readme
#   build/channels/morphos-storage/ edgesnap.lha + edgesnap.readme
#   build/channels/aminet-aros/     edgesnap.x86_64-aros.lha + .readme
#   build/channels/aminet-aarch64/  edgesnap.aarch64-aros.lha + .readme
#   build/channels/aminet-i386/     edgesnap.i386-aros.lha + .readme
#   build/channels/aminet-x64v1/    edgesnap.x86_64-aros-v1.lha + .readme
#   build/channels/aminet-armnew/   edgesnap.aarch64-new.lha + .readme
#   build/channels/arosarchives/    edgesnap.x86_64-aros-v11.lha + _lha.readme
#                                   edgesnap.aarch64-aros.lha + _lha.readme
#                                   edgesnap.i386-aros.lha + _lha.readme
#                                   edgesnap.x86_64-aros.lha + _lha.readme
#                                   edgesnap-new.aarch64-aros.lha + _lha.readme
#
# AROS has an archive of its own (make-release.sh packs it): Aminet has
# no x86_64 token, so the x86_64 build is declared i386-aros and carries
# the platform in the file name like every other x86_64 package there;
# the AROS Archives (archives.arosworld.org, OS4Depot's software, so the
# same header format) want the platform in the name too, and "-v11"
# marks the x86_64 ABIv11 build. Their form is index.php?function=submit,
# no account and no captcha; a passphrase set on our own uploads is what
# lets a later replace go through without the previous uploader's nod,
# and its value lives in SECRETS, never here.
#
# AROS on the Raspberry Pi (aarch64) has a third archive from 0.42. Its
# entries are new ones, named as BebboSSH's: edgesnap.aarch64-aros.lha,
# filed on Aminet under i386-aros like the x86_64 one (no aarch64 token
# there either), and a new submission on the AROS Archives.
#
# The 32-bit AROS (i386, ABI v0, as on AROS One x86) has a fourth, added
# to 0.42 on its own (Michele, 2026-10-15; from 0.43 the four go out
# together): edgesnap.i386-aros.lha, on Aminet under its own token
# i386-aros, and new on the AROS Archives.
#
# From 0.61 two more, for the AROS of the current sources: x86_64 with
# ABIv1 (nightlies, AROS.games) and the Raspberry Pi's AROS built since
# 2026-11-24, whose struct Task lost a field, so the older aarch64 build
# crashes there. On the AROS Archives they are named as Amigram's are:
# edgesnap.x86_64-aros.lha (plain x86_64-aros is ABIv1 there, the older
# one carries -v11) and edgesnap-new.aarch64-aros.lha. Aminet's 30
# characters for the readme's name make them edgesnap.x86_64-aros-v1
# and edgesnap.aarch64-new there. From 0.62 on, the AROS Archives have
# them under the AROS snapshot they are for (AROS_SNAPSHOT below).
#
# Each channel gets its OWN directory on purpose. The archives are named
# the same for all three, and on macOS's case-insensitive filesystem two
# artefacts that differ only in name case in one directory silently
# overwrite each other - that is how a sibling project once shipped an
# OS4 binary inside its OS3 archive.

import hashlib
import os
import re
import shutil
import sys
import textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(ROOT, "include", "edgesnap_version.h")) as source:
    PRODUCT_VERSION = re.search(r'^#define ES_VERSION\s+"([^"]+)"',
                                source.read(), re.M).group(1)
with open(os.path.join(ROOT, "library", "aros", "edgesnap.conf")) as source:
    LIBRARY_VERSION = re.search(r'^version\s+(\d+\.\d+)',
                                source.read(), re.M).group(1)
VERSION = sys.argv[1] if len(sys.argv) > 1 else PRODUCT_VERSION
ARCHIVE = os.path.join(ROOT, "build", "EdgeSnap-%s.lha" % VERSION)
ARCHIVE_AROS = os.path.join(ROOT, "build", "EdgeSnap-%s-AROS64.lha" % VERSION)
ARCHIVE_ARM = os.path.join(ROOT, "build", "EdgeSnap-%s-AROS-aarch64.lha" % VERSION)
ARCHIVE_I386 = os.path.join(ROOT, "build", "EdgeSnap-%s-AROS-i386.lha" % VERSION)
ARCHIVE_X64V1 = os.path.join(ROOT, "build", "EdgeSnap-%s-AROS64-v1.lha" % VERSION)
ARCHIVE_ARMNEW = os.path.join(ROOT, "build",
                              "EdgeSnap-%s-AROS-aarch64-new.lha" % VERSION)
# From the second AROS release on, the previous archive is named here so
# the old entry does not survive beside the new one. None for the first.
AROS_REPLACES_AMINET = "util/cdity/edgesnap.x86_64-aros.lha"  # 0.41, checked 2026-10-10
AROS_REPLACES_ARCHIVES = "utility/workbench/edgesnap.x86_64-aros-v11.lha"
# The AROS Archives give a replaced file a NEW id: the 0.4 upload replaced
# 3393 and became 3441, the 0.41 one replaced 3441 and became 3464, the
# 0.42 one replaced 3464 and became 3497, the 0.43 one replaced 3497 and
# became 3532, the 0.5 one replaced 3532 and became 3549, the 0.51 one
# replaced 3549 and became 3564, the 0.52 one replaced 3564 and became
# 3602, the 0.53 one replaced 3602 and became 3610, the 0.54 one
# replaced 3610 and became 3628, the 0.55 one replaced 3628 and became
# 3653. Before each release, read them off
# the entries' pages (the fileid= in their links) and set them here.
AROS_ARCHIVES_FILEID = 3727  # x86_64, 0.62, checked 2026-12-30
# The aarch64 entry, new in 0.42, replaced from 0.43 on.
AROS_ARCHIVES_FILEID_ARM = 3728  # aarch64, 0.62, checked 2026-12-30
AROS_REPLACES_ARCHIVES_ARM = "utility/workbench/edgesnap.aarch64-aros.lha"
# The i386 entry, added to 0.42 on 2026-10-15, replaced from 0.43 on.
AROS_ARCHIVES_FILEID_I386 = 3729  # i386, 0.62, checked 2026-12-30
AROS_REPLACES_ARCHIVES_I386 = "utility/workbench/edgesnap.i386-aros.lha"
# The two ABIv1 entries, new in 0.61. Since 2026-12-20 the AROS Archives
# want the named AROS snapshot in the suffix of ABIv1 software
# (x86_64-aros-202612) and the snapshots it runs on under Requirements,
# so since 0.62 they carry it in their names. Set the
# snapshot here when the builds are tried on a newer one; the paths
# below are always those of the entries now on the site.
AROS_SNAPSHOT = "202612"  # 2026.12: AROS.games 2.0 BETA, piAROS 0.6
AROS_ARCHIVES_X64V1 = "edgesnap.x86_64-aros-%s" % AROS_SNAPSHOT
AROS_ARCHIVES_ARMNEW = "edgesnap.aarch64-aros-%s" % AROS_SNAPSHOT
AROS_REPLACES_ARCHIVES_X64V1 = "utility/workbench/edgesnap.x86_64-aros-202612.lha"
AROS_REPLACES_ARCHIVES_ARMNEW = "utility/workbench/edgesnap.aarch64-aros-202612.lha"
AROS_ARCHIVES_FILEID_X64V1 = 3730  # x86_64 ABIv1, 0.62, checked 2026-12-30
AROS_ARCHIVES_FILEID_ARMNEW = 3731  # aarch64 from 2026-11-24, 0.62, checked 2026-12-30
# What the AROS Archives script sends for THIS release, archive and the
# tail of the submit URL ("&replace=<FileID>&mode=go" replaces an entry,
# "&mode=go" alone makes a new one). 0.63 sends all five.
AROS_ARCHIVES_SEND = [
    ("edgesnap.x86_64-aros-v11.lha",
     "&replace=%d&mode=go" % AROS_ARCHIVES_FILEID),
    ("edgesnap.aarch64-aros.lha",
     "&replace=%d&mode=go" % AROS_ARCHIVES_FILEID_ARM),
    ("edgesnap.i386-aros.lha",
     "&replace=%d&mode=go" % AROS_ARCHIVES_FILEID_I386),
    (AROS_ARCHIVES_X64V1 + ".lha",
     "&replace=%d&mode=go" % AROS_ARCHIVES_FILEID_X64V1),
    (AROS_ARCHIVES_ARMNEW + ".lha",
     "&replace=%d&mode=go" % AROS_ARCHIVES_FILEID_ARMNEW),
]
OUT = os.path.join(ROOT, "build", "channels")

AUTHOR = "Michele Dipace <michele.dipace@kaffeine.net>"
EMAIL = "michele.dipace@kaffeine.net"
URL = "https://github.com/kaffeine1/edgesnap"

# Voluntary support, in one place: a line at the end of every readme,
# and the donateurl: key that OS4Depot and The AROS Archives turn into a
# Donate button (the same key, f_donateurl, in their web forms). Aminet
# and MorphOS-Storage have no such field and get only the line. The
# preferences editor carries the same links (prefs/support.h). The
# readme line names both; donateurl takes one address, and that is
# Ko-fi, since a Donate button reads as a one-time contribution.
SUPPORT_URL = "https://www.patreon.com/c/kaffeine1"
SUPPORT_TEXT = ("Support my work on Patreon. Contributions are voluntary; "
                "no subscription is required to use this software.")
KOFI_URL = "https://ko-fi.com/kaffeine1"
KOFI_TEXT = ("If you prefer a one-time contribution, you can support my "
             "work on Ko-fi.")

# Aminet caps Short at 40 characters, and it must not name the file, the
# version or the platform.
SHORT = "Tile windows by dragging them to an edge"

# ------------------------------------------------------------ the body
#
# One text for all five channels. Plain ASCII, wrapped below, no markup:
# these are read in a terminal, an AmigaGuide viewer, or a web page that
# does no formatting of its own.

BODY = [
    ("WHAT IS NEW IN %s" % VERSION, """
0.63 is a release for AROS only; on AmigaOS 4 and MorphOS 0.6 is still
the current version.

On AROS the preferences window is now part of EdgeSnap itself: Show in
Exchange, the popkey, or starting EdgeSnap again open it, and Hide or its
close gadget close it. SYS:Prefs/EdgeSnap is no longer needed, and the
installer removes the copy an older version put there. Your settings are
kept. The logo is now in the About window, not beside the buttons.
EdgeSnapPrefs OFFSCREEN in a script becomes EdgeSnap OFFSCREEN.

EdgeSnap 0.63 is also in contrib, the programs built along with AROS.

Since 0.62, also for AROS only: on some recent builds of the Raspberry
Pi's AROS (I saw it on one of 13 December 2026, and not on piAROS 0.6),
dragging a window to the left edge could freeze the whole system: an
error in AROS strikes when a window that sticks out of the screen is
redrawn, and EdgeSnap's glide into place redrew it many times. On AROS,
EdgeSnap now puts a window that sticks out into place in one step; a
window that is wholly on the screen still glides. If you have 0.61 on a
Raspberry Pi, please update.

Also since 0.62: the commodity has its engine built in, and nothing goes
into LIBS: any more (a library an older version put there is left alone).
The settings are saved as an IFF preferences file, as AROS keeps its own;
a plain text file is read as before, but an older EdgeSnap is not made
for the new file. CX_PRIORITY, in the icon's tooltypes or on the command
line, sets the commodity's priority.

Since 0.61 there are two more archives, for the AROS of the current
sources: x86_64 with ABIv1 (nightly builds, AROS.games) and the Raspberry
Pi's AROS built on 24 November 2026 or later. EdgeSnap can also live in a
drawer of its own, as AROS's package manager (apkg, PkgManager) installs
it.

Since 0.6, the preferences window and the commodity speak Italian, German,
French and Spanish when the system does, as set in the Locale
preferences, and English otherwise. The installer puts one catalog per
language into LOCALE:Catalogs, on MorphOS into MOSSYS:Locale/Catalogs.
Corrections from people who speak these languages are welcome. The
commodity's description in Exchange is no longer cut off. Snapping
works as in 0.56, and edgesnap.library is still 2.28.

Since 0.56, a notification on screen no longer takes room from the
windows: on MorphOS a MagicBeacon notification in a corner of the top
edge looked like a short dock, and a window snapped while it was there
came out shorter. edgesnap.library 2.28 never takes the windows of the
notification server, MagicBeacon on MorphOS and Ringhio on AmigaOS 4,
for a dock. On AmigaOS 4 the installer puts the commodity into
SYS:Utilities/Commodities and asks whether it starts from S:User-Startup
or from Workbench's start list; a copy left in C: by an older version is
stopped and removed.

Since 0.55, on MorphOS, Expose (Amiga-Tab) shows EdgeSnap with its own
icon; on MorphOS and AROS the preferences window shows its icon when
iconified, and on a screen under 720 lines its pages scroll and the
window fits. edgesnap.library has an SDK, in an archive of its own on
Aminet (dev/misc): the headers, autodocs, the .fd and a small layout
client for the three systems as an example.

Since 0.54, Docks, Margins and the system's "Windows can move
off-screen" have a page of their own in the preferences, Screen, so the
window fits a screen 768 pixels high.

Since 0.53, on AmigaOS 4 without compositing and with windows dragged
with their contents, EdgeSnap shows no preview frame, and the window
still snaps: the moving window carried the frame's pixels along, and
the frame left horizontal lines on the windows until a window could
not be read. The preferences window says so under "Show the preview
frame". With compositing on, or windows dragged as an outline, the
frame is there as before.

Since 0.52, on AmigaOS 4, closing one of two windows side by side with
its close gadget, which sits beside the seam, no longer freezes the
system: EdgeSnap asked Intuition to move the seam's handle in front of
that window just as it was going. edgesnap.library 2.27 also tells
apart a window opened where one was just closed, so an exclusion, a
layout group or a seam no longer passes to the new window. The
preferences have a Project menu with About... and Support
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

Version 0.5 made every hotkey changeable on a
Hotkeys page of the preferences and added an ARexx port, EDGESNAP, so
a script, a dock button or a file manager can do what the hotkeys do.
Both are under USING IT below.
"""),
    ("WHAT IT IS", """
EdgeSnap gives AmigaOS 4.x, MorphOS and AROS (x86_64, aarch64 and i386)
the window snapping that Windows and macOS users reach for without thinking. Drag a window against a
screen edge or corner and it glides into that half or quarter of the
screen. A frame shows where it will land before you let go.

Two windows that end up side by side share a seam, and that seam can be
dragged: both windows are resized together, so half and half becomes
sixty and forty. Docks and panels are detected and never covered.

It installs as a commodity that starts with the system, so the behaviour
is simply there. Nobody has to launch anything.
"""),
    ("THIS IS A BETA", """
Version %s is still a beta. I tried these builds under emulation: on AROS
One x64 1.3, AROS One x86, piAROS 0.6 and the Raspberry Pi's AROS of
August 2026, updating 0.62, and on AROS.games 2.0 BETA from the live CD,
without installing. 0.6 was tried on a PowerMac G5 with MorphOS 3.21, and
under emulation on AmigaOS 4.1 Final Edition Update 3 and AROS One 1.3.

The interface below 1.0 is not frozen. If EdgeSnap covers your dock,
misses your seam or draws something odd, please include the system,
version banner, steps and a screenshot in your report.

Report it here, or to the address at the top of this file:

  %s/issues
""" % (VERSION, URL)),
    ("INSTALLING", """
Unpack the archive and double-click Install. It recognises the system,
proposes the matching build, and asks before doing anything. On AmigaOS 4
and MorphOS the preferences window goes to SYS:Prefs/ and the library to
LIBS:; on AROS both are inside the commodity. On MorphOS the commodity
goes to C: with a line in S:User-Startup. On AmigaOS 4 it goes
to SYS:Utilities/Commodities, and the installer asks whether it starts
from S:User-Startup or from Workbench's start list (SYS:Prefs/WBStartup);
a copy left in C: by an older version is removed. On AROS it goes to
SYS:WBStartup with its icon. On the Raspberry Pi and on 32-bit AROS, and
on any AROS whose own Installer cannot copy files, Install does all of
this by itself after one question. Updating is just installing again: the
running copy is stopped and replaced, with no reboot.
"""),
    ("USING IT", """
  - Drag a window's title bar until the POINTER touches an edge or a
    corner, then release.
  - Grab the seam between two tiled windows (the pointer becomes a
    double arrow) and drag it to re-balance them.
  - Drag a snapped window away from the edges and it gets back the
    size it had before.
  - ctrl alt cursor left/right/up snap the active window,
    ctrl alt cursor down puts it back where it was, ctrl alt c puts
    it in the middle at the size it has, and ctrl alt z opens a
    selector under the pointer with all of that on nine cells.
  - Every hotkey can be changed on the Hotkeys page of the preferences,
    in the icon's tooltypes or from the Shell, and the four quarters
    and opening the preferences can be given keys there too.
  - The ARexx port EDGESNAP lets a script, a dock button or a file
    manager do what the hotkeys do: rx "ADDRESS EDGESNAP 'SNAP LEFT'".
  - "Push against an edge" in the preferences sets how far pushing a
    window held at an edge counts as reaching it; 0 turns that off.
  - Settings live in SYS:Prefs/EdgeSnap on AmigaOS 4 (ReAction) and
    MorphOS (MUI). On AROS the window (Zune) is part of the commodity:
    Show in Exchange opens it, and so does starting EdgeSnap again.
    EdgeSnap follows changes at once, without being restarted.
  - The preferences and the commodity follow the language set in the
    Locale preferences: Italian, German, French, Spanish or English.
  - Exchange enables, disables or removes it, as with any commodity.
  - EdgeSnap QUIT stops it from a Shell or a script.
"""),
    ("FOR PROGRAMMERS", """
On AmigaOS 4 and MorphOS the behaviour lives in edgesnap.library, not in
the commodity: the commodity is a client of it like any other program can
be. On AROS the commodity has the same engine built in and nothing goes
into LIBS:; the library is there for the programs that want it, with
esnaptest, in an archive of its own on the project's page
(EdgeSnap-library-%s-AROS.lha).

Through the library another program can place a window in a zone or in any rectangle, find and move
the seam between two tiled windows, list the windows with their state,
follow their changes and lay out several windows in one call.

Since 2.10 the library also serves tiling window managers: one client
owns the interactive drag and any number own their layouts, work areas
keep an identity across a screen mode change, and a layout group can
keep every other program, the commodity's drag included, off its
windows. Since 2.20 a group can also keep gaps between its windows and
margins from the edges of the screen. Since 2.24 a tiler can list the
seams between the windows of a group and move each one by a token that
names its windows, and a seam dragged between them keeps the group's
gap. The esnaptest client, beside the library, exercises the whole API on
every system.

The library says %s while EdgeSnap says %s, and that is not a mistake:
a library's version is its interface, not its product. While EdgeSnap is
below 1.0 treat that interface as not frozen: methods are only ever
appended, never moved or removed, but names and arguments may still
change.
""" % (LIBRARY_VERSION, LIBRARY_VERSION, VERSION)),
    ("THANKS", """
The icons are by Carlo Spadoni, who drew them for EdgeSnap and let me
ship them with it. The testers on the AROSWorld forum found the black
areas in Wanderer's drawers, the colour left along the seam and the
traces of the preview frame on one graphics driver, each with a video
or a log that made the cause findable. A MorphOS user asked for the old
size back when a snapped window is dragged away, the hotkeys came from
a conflict found on real MorphOS hardware, the author of a tiling
window manager asked for the seams of a group, and an AmigaOS 4
developer reported the snap that edge resistance set off.
"""),
    ("LICENCE AND SOURCE", """
MIT. The full text is in the LICENSE file inside the archive.

The source of this version, with the design notes:
%s/tree/v%s

%s
%s

%s
%s
""" % (URL, VERSION, SUPPORT_TEXT, SUPPORT_URL, KOFI_TEXT, KOFI_URL)),
]


def wrap(text, width=76):
    out = []
    for para in text.strip("\n").split("\n\n"):
        lines = para.split("\n")
        if lines[0].lstrip().startswith("-"):
            out.extend(lines)          # a hand-laid list: leave it alone
        else:
            # No breaks at hyphens: "Pi-Top" must not become "Pi-" and "Top".
            out.extend(textwrap.wrap(" ".join(l.strip() for l in lines),
                                     width=width,
                                     break_on_hyphens=False) or [""])
        out.append("")
    return out


def body_lines():
    out = []
    for title, text in BODY:
        out.append(title)
        out.append("")
        out.extend(wrap(text))
    while out and out[-1] == "":
        out.pop()
    return out


def aminet_readme():
    head = [
        "Short:        %s" % SHORT,
        "Uploader:     %s (Michele Dipace)" % EMAIL,
        "Author:       %s" % AUTHOR,
        "Type:         util/cdity",
        "Version:      %s" % VERSION,
        # The wiki: "You can list several architectures, separated by
        # semicolons." One archive, one entry, both systems' icons.
        "Architecture: ppc-amigaos >= 4.0.0; ppc-morphos",
        # No Distribution: field. Its only legal values are restrictions,
        # and omitting it is what says "distribute freely". There is no
        # License: field on Aminet; MIT is stated in the body.
        #
        # From the second release on this is not optional: without it
        # the old entry survives beside the new one, and OS4Depot fails
        # validation SILENTLY when it is missing.
        "Replaces:     util/cdity/edgesnap.lha",
        "",
    ]
    return head + body_lines()


def os4depot_readme():
    # No padding after the colons. That is the shape OS4Depot's processor
    # has actually accepted; its validation failures are silent, so this
    # is not the place to improvise formatting.
    head = [
        "name:EdgeSnap",
        "description:Tile windows by dragging them to an edge",
        "version:%s" % VERSION,
        "author:Michele Dipace",
        "submitter:Michele Dipace",
        "email:%s" % EMAIL,
        "url:%s" % URL,
        "donateurl:%s" % KOFI_URL,
        "category:utility/workbench",
        "requirements:AmigaOS 4.1",
        # Their enum has no MIT: Other is the honest slot, and the real
        # licence is named in the body and shipped in the archive.
        "license:Other",
        "replaces:utility/workbench/edgesnap.lha",
        "distribute:yes",
        "minosversion:4.0",
        "hend:",
        "",
    ]
    return head + body_lines()


def morphos_readme():
    # The form wants a readme to display; the Aminet one reads well and
    # keeps the three channels saying the same thing.
    return aminet_readme()


def which_arm(new):
    return [
        "WHICH ARM PACKAGE? In a Shell, type: Version exec.library FULL",
        "The date in brackets is the day the system was built, for example",
        "(12/13/26) for 13 December 2026. Built before 24 November 2026: take",
        "edgesnap.aarch64-aros.lha. On that day or later:",
        "%s. AROS changed a system structure" % new,
        "on that day, and a program built for one side crashes on the other.",
        "",
    ]


AROS_NOTE = [
    "This is the AROS x86_64 build (ABIv11, as on AROS One x64). Aminet",
    "has no token for it, so it is filed under i386-aros: it does not run",
    "on i386 AROS. AROS x86_64 with ABIv1 (nightly builds, AROS.games) has",
    "edgesnap.x86_64-aros-v1.lha, AROS on the Raspberry Pi",
    "edgesnap.aarch64-aros.lha or edgesnap.aarch64-new.lha, the 32-bit",
    "AROS edgesnap.i386-aros.lha; AmigaOS 4 and MorphOS edgesnap.lha.",
    "",
]

AROS_ARCHIVES_NOTE = [
    "This is the AROS x86_64 build (ABIv11, as on AROS One x64); it does",
    "not run on i386 AROS. AROS x86_64 with ABIv1 has",
    "%s.lha, AROS on the Raspberry Pi" % AROS_ARCHIVES_X64V1,
    "edgesnap.aarch64-aros.lha or %s.lha," % AROS_ARCHIVES_ARMNEW,
    "and the 32-bit AROS edgesnap.i386-aros.lha. AmigaOS 4 and MorphOS",
    "have their own archive, on Aminet, OS4Depot and MorphOS-Storage.",
    "",
]

ARM_NOTE = [
    "This is the AROS aarch64 build for the native AROS on the Raspberry",
    "Pi built before 24 November 2026; for a newer one, take",
    "edgesnap.aarch64-new.lha. Aminet has no token for it, so it is filed",
    "under i386-aros, where it does not run. AROS x86_64 has",
    "edgesnap.x86_64-aros.lha (ABIv11) and edgesnap.x86_64-aros-v1.lha,",
    "AROS i386 edgesnap.i386-aros.lha, AmigaOS 4 and MorphOS edgesnap.lha.",
    "The AROS images for the Raspberry Pi I tried have no LhA command: if",
    "yours has none, unpack the archive on another computer and copy the",
    "EdgeSnap drawer to the card.",
    "",
] + which_arm("edgesnap.aarch64-new.lha")

ARM_ARCHIVES_NOTE = [
    "This is the AROS aarch64 build for the native AROS on the Raspberry",
    "Pi built before 24 November 2026; for a newer one, take",
    "%s.lha. AROS x86_64 has" % AROS_ARCHIVES_ARMNEW,
    "edgesnap.x86_64-aros-v11.lha (ABIv11) and",
    "%s.lha (ABIv1), AROS i386" % AROS_ARCHIVES_X64V1,
    "edgesnap.i386-aros.lha; AmigaOS 4 and MorphOS have their own archive,",
    "on Aminet, OS4Depot and MorphOS-Storage.",
    "The AROS images for the Raspberry Pi I tried have no LhA command: if",
    "yours has none, unpack the archive on another computer and copy the",
    "EdgeSnap drawer to the card.",
    "",
] + which_arm(AROS_ARCHIVES_ARMNEW + ".lha")

I386_NOTE = [
    "This is the AROS i386 build, for the 32-bit AROS with ABI v0, as on",
    "AROS One x86; I tried it there. It does not run on AROS x86_64 or on",
    "the Raspberry Pi, which have edgesnap.x86_64-aros.lha and",
    "edgesnap.aarch64-aros.lha; AmigaOS 4 and MorphOS have edgesnap.lha.",
    "",
]

I386_ARCHIVES_NOTE = [
    "This is the AROS i386 build, for the 32-bit AROS with ABI v0, as on",
    "AROS One x86; I tried it there. AROS x86_64 has",
    "edgesnap.x86_64-aros-v11.lha (ABIv11) and",
    "%s.lha (ABIv1), the Raspberry Pi" % AROS_ARCHIVES_X64V1,
    "edgesnap.aarch64-aros.lha and %s.lha;" % AROS_ARCHIVES_ARMNEW,
    "AmigaOS 4 and MorphOS have their own archive, on Aminet, OS4Depot and",
    "MorphOS-Storage.",
    "",
]


X64V1_NOTE = [
    "This is the AROS x86_64 build for ABIv1, the AROS of the current",
    "sources (nightly builds, AROS.games). Aminet has no token for it, so",
    "it is filed under i386-aros: it does not run on i386 AROS. AROS One",
    "x64 (ABIv11) has edgesnap.x86_64-aros.lha, the Raspberry Pi",
    "edgesnap.aarch64-aros.lha or edgesnap.aarch64-new.lha, the 32-bit",
    "AROS edgesnap.i386-aros.lha; AmigaOS 4 and MorphOS edgesnap.lha.",
    "",
]

X64V1_ARCHIVES_NOTE = [
    "This is the AROS x86_64 build for ABIv1, the AROS of the current",
    "sources (nightly builds, AROS.games). AROS One x64 (ABIv11) has",
    "edgesnap.x86_64-aros-v11.lha here, the Raspberry Pi",
    "%s.lha, or edgesnap.aarch64-aros.lha if" % AROS_ARCHIVES_ARMNEW,
    "its AROS was built before 24 November 2026, the 32-bit AROS",
    "edgesnap.i386-aros.lha; AmigaOS 4 and MorphOS have their own archive,",
    "on Aminet, OS4Depot and MorphOS-Storage.",
    "",
]

ARMNEW_NOTE = [
    "This is the AROS aarch64 build for the native AROS on the Raspberry",
    "Pi built on 24 November 2026 or later; for an older one, take",
    "edgesnap.aarch64-aros.lha. Aminet has no token for it, so it is",
    "filed under i386-aros, where it does not run.",
    "",
] + which_arm("edgesnap.aarch64-new.lha")

ARMNEW_ARCHIVES_NOTE = [
    "This is the AROS aarch64 build for the native AROS on the Raspberry",
    "Pi built on 24 November 2026 or later; for an older one, take",
    "edgesnap.aarch64-aros.lha.",
    "",
] + which_arm(AROS_ARCHIVES_ARMNEW + ".lha")


def aminet_x64v1_readme():
    head = [
        "Short:        %s" % SHORT,
        "Uploader:     %s (Michele Dipace)" % EMAIL,
        "Author:       %s" % AUTHOR,
        "Type:         util/cdity",
        "Version:      %s" % VERSION,
        "Architecture: i386-aros",
        "Replaces:     util/cdity/edgesnap.x86_64-aros-v1.lha",
        "",
    ]
    return head + X64V1_NOTE + body_lines()


def arosarchives_x64v1_readme():
    head = [
        "name:EdgeSnap",
        "description:Tile windows by dragging them to an edge",
        "version:%s" % VERSION,
        "author:Michele Dipace",
        "submitter:Michele Dipace",
        "email:%s" % EMAIL,
        "url:%s" % URL,
        "donateurl:%s" % KOFI_URL,
        "category:utility/workbench",
        "requirements:AROS x86_64 ABIv1 2026.12 snapshot",
        "license:Other",
    ]
    if AROS_REPLACES_ARCHIVES_X64V1:
        head.append("replaces:%s" % AROS_REPLACES_ARCHIVES_X64V1)
    head += ["distribute:yes", "hend:", ""]
    return head + X64V1_ARCHIVES_NOTE + body_lines()


def aminet_armnew_readme():
    head = [
        "Short:        %s" % SHORT,
        "Uploader:     %s (Michele Dipace)" % EMAIL,
        "Author:       %s" % AUTHOR,
        "Type:         util/cdity",
        "Version:      %s" % VERSION,
        "Architecture: i386-aros",
        "Replaces:     util/cdity/edgesnap.aarch64-new.lha",
        "",
    ]
    return head + ARMNEW_NOTE + body_lines()


def arosarchives_armnew_readme():
    head = [
        "name:EdgeSnap",
        "description:Tile windows by dragging them to an edge",
        "version:%s" % VERSION,
        "author:Michele Dipace",
        "submitter:Michele Dipace",
        "email:%s" % EMAIL,
        "url:%s" % URL,
        "donateurl:%s" % KOFI_URL,
        "category:utility/workbench",
        "requirements:AROS aarch64 ABIv1 2026.12 snapshot, not older ones",
        "license:Other",
    ]
    if AROS_REPLACES_ARCHIVES_ARMNEW:
        head.append("replaces:%s" % AROS_REPLACES_ARCHIVES_ARMNEW)
    head += ["distribute:yes", "hend:", ""]
    return head + ARMNEW_ARCHIVES_NOTE + body_lines()


def aminet_aros_readme():
    head = [
        "Short:        %s" % SHORT,
        "Uploader:     %s (Michele Dipace)" % EMAIL,
        "Author:       %s" % AUTHOR,
        "Type:         util/cdity",
        "Version:      %s" % VERSION,
        "Architecture: i386-aros",
    ]
    if AROS_REPLACES_AMINET:
        head.append("Replaces:     %s" % AROS_REPLACES_AMINET)
    head.append("")
    return head + AROS_NOTE + body_lines()


def arosarchives_readme():
    head = [
        "name:EdgeSnap",
        "description:Tile windows by dragging them to an edge",
        "version:%s" % VERSION,
        "author:Michele Dipace",
        "submitter:Michele Dipace",
        "email:%s" % EMAIL,
        "url:%s" % URL,
        "donateurl:%s" % KOFI_URL,
        # Present in the public submit form checked on 2026-09-06.
        "category:utility/workbench",
        "requirements:AROS x86_64 ABIv11 (AROS One x64)",
        "license:Other",
    ]
    if AROS_REPLACES_ARCHIVES:
        head.append("replaces:%s" % AROS_REPLACES_ARCHIVES)
    head += ["distribute:yes", "hend:", ""]
    return head + AROS_ARCHIVES_NOTE + body_lines()


def aminet_arm_readme():
    # Replaces, as the other two archives have it. Without one, from the
    # second upload of the same name on, Aminet gave the package its page
    # and lost its file: 404 for the archive and the readme alike, with
    # 0.43 and twice with 0.5 (in a batch of four and sent alone), while
    # the main and x86_64 archives, each naming itself in Replaces, came
    # through every time (2026-10-26).
    head = [
        "Short:        %s" % SHORT,
        "Uploader:     %s (Michele Dipace)" % EMAIL,
        "Author:       %s" % AUTHOR,
        "Type:         util/cdity",
        "Version:      %s" % VERSION,
        "Architecture: i386-aros",
        "Replaces:     util/cdity/edgesnap.aarch64-aros.lha",
        "",
    ]
    return head + ARM_NOTE + body_lines()


def arosarchives_arm_readme():
    head = [
        "name:EdgeSnap",
        "description:Tile windows by dragging them to an edge",
        "version:%s" % VERSION,
        "author:Michele Dipace",
        "submitter:Michele Dipace",
        "email:%s" % EMAIL,
        "url:%s" % URL,
        "donateurl:%s" % KOFI_URL,
        "category:utility/workbench",
        "requirements:AROS aarch64 before 2026-11-24, not the 2026.12 snapshot",
        "license:Other",
    ]
    if AROS_REPLACES_ARCHIVES_ARM:
        head.append("replaces:%s" % AROS_REPLACES_ARCHIVES_ARM)
    head += ["distribute:yes", "hend:", ""]
    return head + ARM_ARCHIVES_NOTE + body_lines()


def aminet_i386_readme():
    # Aminet's own i386-aros. Replaces naming itself, as for aarch64 (see
    # there: without it the file was lost on the second upload).
    head = [
        "Short:        %s" % SHORT,
        "Uploader:     %s (Michele Dipace)" % EMAIL,
        "Author:       %s" % AUTHOR,
        "Type:         util/cdity",
        "Version:      %s" % VERSION,
        "Architecture: i386-aros",
        "Replaces:     util/cdity/edgesnap.i386-aros.lha",
        "",
    ]
    return head + I386_NOTE + body_lines()


def arosarchives_i386_readme():
    head = [
        "name:EdgeSnap",
        "description:Tile windows by dragging them to an edge",
        "version:%s" % VERSION,
        "author:Michele Dipace",
        "submitter:Michele Dipace",
        "email:%s" % EMAIL,
        "url:%s" % URL,
        "donateurl:%s" % KOFI_URL,
        "category:utility/workbench",
        "requirements:AROS i386 ABI v0 (AROS One x86)",
        "license:Other",
    ]
    if AROS_REPLACES_ARCHIVES_I386:
        head.append("replaces:%s" % AROS_REPLACES_ARCHIVES_I386)
    head += ["distribute:yes", "hend:", ""]
    return head + I386_ARCHIVES_NOTE + body_lines()


# ------------------------------------------- the two channels done by hand
#
# Both used to be written by hand into build/channels, which this script
# empties on every run: the 0.4 ones were gone by the next release. Now
# they are made here, with the archives they go with.

# Michele runs this one: it asks for the passphrase itself, and the agent
# never types a passphrase anywhere.
AROS_ARCHIVES_SCRIPT = r'''#!/bin/bash
# EdgeSnap @@VERSION@@ to The AROS Archives: the archives below, each
# either replacing its previous entry ("Replace file", &replace=<FileID>)
# or making a new one (&mode=go alone). ONLY=<archive name> sends that
# one alone. The passphrase
# (telegram-amiga SECRETS, entry for EdgeSnap's AROS Archives) is asked of
# you, never shown and never written to disk; curl reads it from stdin, so
# it does not appear among the process arguments either. The site's answer
# page prints it back in clear, which is why this script prints only OK or
# ERRORE.
#   bash publish-arosarchives-@@VERSION@@.sh          send it
#   DRY=1 bash publish-arosarchives-@@VERSION@@.sh    show the fields, send nothing
set -u
cd "$(dirname "$0")/arosarchives" || exit 1
BASE='https://archives.arosworld.org/index.php?function=submit'

field() { sed -n "s/^$1://p" "$2" | head -1; }
body() { sed '1,/^hend:$/d' "$1"; }

if [ -z "${DRY:-}" ]; then
    printf 'Passphrase AROS Archives di EdgeSnap (non viene mostrata): '
    IFS= read -r -s PASS
    echo
    [ -n "$PASS" ] || { echo "passphrase vuota: niente invio"; exit 1; }
fi

send() { # $1 = archive, $2 = URL tail
    lha=$1
    [ -z "${ONLY:-}" ] || [ "$ONLY" = "$lha" ] || return 0
    readme="${lha%.lha}_lha.readme"
    [ -f "$lha" ] && [ -f "$readme" ] || { echo "ERRORE  manca $lha o $readme"; return; }
    if [ -n "${DRY:-}" ]; then
        echo "== $lha -> $BASE$2"
        for k in name description version author submitter email url donateurl category replaces requirements license; do
            printf '   f_%-13s %s\n' "$k" "$(field $k "$readme")"
        done
        echo "   f_text         $(body "$readme" | wc -l | tr -d ' ') righe, $(body "$readme" | wc -c | tr -d ' ') byte"
        echo "   f_userfile     $(stat -f %z "$lha") byte, md5 $(md5 -q "$lha")"
        return
    fi
    out=$(mktemp)
    printf '%s' "$PASS" | curl -sS -L -o "$out" "$BASE$2" \
        --form-string "f_name=$(field name "$readme")" \
        --form-string "f_description=$(field description "$readme")" \
        --form-string "f_version=$(field version "$readme")" \
        --form-string "f_author=$(field author "$readme")" \
        --form-string "f_submitter=$(field submitter "$readme")" \
        --form-string "f_email=$(field email "$readme")" \
        --form-string "f_url=$(field url "$readme")" \
        --form-string "f_donateurl=$(field donateurl "$readme")" \
        --form-string "f_category=$(field category "$readme")" \
        --form-string "f_replaces=$(field replaces "$readme")" \
        --form-string "f_requirements=$(field requirements "$readme")" \
        --form-string "f_license=$(field license "$readme")" \
        --form-string "f_distributesubm=selected" \
        --form-string "f_distribute=on" \
        -F "f_passphrase=<-" \
        --form-string "f_text=$(body "$readme")" \
        --form-string "f_submit_go=Submit" \
        -F "f_userfile=@$lha;type=application/octet-stream"
    if grep -qi 'as soon as possible' "$out"; then
        echo "OK      $lha"
        rm -f "$out"
    else
        echo "ERRORE  $lha: risposta del sito in $out"
        echo "        (contiene la passphrase in chiaro: cancellalo dopo averlo letto)"
    fi
}

@@SENDS@@
unset PASS
echo "Coda: https://archives.arosworld.org/index.php?function=uploads"
'''

# The short description stays; the line of news changes with every
# release, like the body above.
MORPHOS_STORAGE_SHORT = """Window snapping for MorphOS, AmigaOS 4 and AROS: drag a window against a
screen edge or corner and it glides into that half or quarter of the
screen. Two windows side by side share a seam that can be dragged to
re-balance them. It installs as a commodity that starts with the system.
MIT licence."""
MORPHOS_STORAGE_NEW = ("New in %s: the preferences window and the "
                       "commodity speak Italian, German, French and "
                       "Spanish when the system does, as set in the "
                       "Locale preferences; the installer puts the "
                       "catalogs into MOSSYS:Locale/Catalogs. The "
                       "preferences window also shows the EdgeSnap logo "
                       "beside its buttons. Snapping works as in 0.56, "
                       "and the library is still %s."
                       % (VERSION, LIBRARY_VERSION))


def arosarchives_script():
    sends = "\n".join("send %s '%s'" % (lha, tail)
                      for lha, tail in AROS_ARCHIVES_SEND)
    return (AROS_ARCHIVES_SCRIPT.replace("@@VERSION@@", VERSION)
            .replace("@@SENDS@@", sends))


def morphos_storage_form():
    data = open(ARCHIVE, "rb").read()
    return [
        "MorphOS-Storage, EdgeSnap %s: cosa mettere nel form" % VERSION,
        "(https://www.morphos-storage.net/?page=submit, categoria "
        "Ambient/Commodities)",
        "",
        "Nome:        Michele Dipace",
        "Email:       %s" % EMAIL,
        "Homepage:    %s" % URL,
        "Software:    EdgeSnap",
        "Versione:    %s" % VERSION,
        "Archivio:    build/channels/morphos-storage/edgesnap.lha",
        "             (%d byte, md5 %s)" % (len(data),
                                            hashlib.md5(data).hexdigest()),
        "Readme:      build/channels/morphos-storage/edgesnap.readme",
        "Screenshot:  facoltativo, docs/screenshots/prefs-morphos.png",
        "",
        "Descrizione (corta):",
    ] + MORPHOS_STORAGE_SHORT.split("\n") + [
        "",
        "Novita' (facoltative, le porta comunque il readme):",
    ] + textwrap.wrap(MORPHOS_STORAGE_NEW, width=74)


def write(path, lines):
    # LF only, no trailing blanks, exactly what the channels ask for.
    with open(path, "w", newline="\n") as fh:
        fh.write("\n".join(lines).rstrip("\n") + "\n")


def check(path, label, problems, name_max=30):
    raw = open(path, "rb").read()
    if b"\r" in raw:
        problems.append("%s: contains CR (must be LF only)" % label)
    for n, line in enumerate(raw.decode("ascii", "replace").split("\n"), 1):
        if len(line) > 78:
            problems.append("%s:%d: %d columns (max 78)" % (label, n, len(line)))
    try:
        raw.decode("ascii")
    except UnicodeDecodeError:
        problems.append("%s: not plain ASCII" % label)
    name = os.path.basename(path)
    if name_max is not None and len(name) > name_max:
        problems.append("%s: filename is %d characters (max %d)" %
                        (label, len(name), name_max))


def main():
    if VERSION != PRODUCT_VERSION:
        print("ERROR: requested %s but the product header says %s" %
              (VERSION, PRODUCT_VERSION), file=sys.stderr)
        return 1
    for archive in (ARCHIVE, ARCHIVE_AROS, ARCHIVE_ARM, ARCHIVE_I386,
                    ARCHIVE_X64V1, ARCHIVE_ARMNEW):
        if not os.path.exists(archive):
            print("ERROR: %s missing - run scripts/make-release.sh first" %
                  archive, file=sys.stderr)
            return 1
    if len(SHORT) > 40:
        print("ERROR: Short is %d characters, Aminet allows 40" % len(SHORT),
              file=sys.stderr)
        return 1

    shutil.rmtree(OUT, ignore_errors=True)
    channels = [
        ("aminet", ARCHIVE, "edgesnap.lha", "edgesnap.readme", aminet_readme()),
        ("os4depot", ARCHIVE, "edgesnap.lha", "edgesnap_lha.readme", os4depot_readme()),
        ("morphos-storage", ARCHIVE, "edgesnap.lha", "edgesnap.readme", morphos_readme()),
        ("aminet-aros", ARCHIVE_AROS, "edgesnap.x86_64-aros.lha",
         "edgesnap.x86_64-aros.readme", aminet_aros_readme()),
        ("arosarchives", ARCHIVE_AROS, "edgesnap.x86_64-aros-v11.lha",
         "edgesnap.x86_64-aros-v11_lha.readme", arosarchives_readme()),
        ("aminet-aarch64", ARCHIVE_ARM, "edgesnap.aarch64-aros.lha",
         "edgesnap.aarch64-aros.readme", aminet_arm_readme()),
        # beside the x86_64 one: the publishing script sends both
        ("arosarchives", ARCHIVE_ARM, "edgesnap.aarch64-aros.lha",
         "edgesnap.aarch64-aros_lha.readme", arosarchives_arm_readme()),
        ("aminet-i386", ARCHIVE_I386, "edgesnap.i386-aros.lha",
         "edgesnap.i386-aros.readme", aminet_i386_readme()),
        ("arosarchives", ARCHIVE_I386, "edgesnap.i386-aros.lha",
         "edgesnap.i386-aros_lha.readme", arosarchives_i386_readme()),
        ("aminet-x64v1", ARCHIVE_X64V1, "edgesnap.x86_64-aros-v1.lha",
         "edgesnap.x86_64-aros-v1.readme", aminet_x64v1_readme()),
        ("arosarchives", ARCHIVE_X64V1, AROS_ARCHIVES_X64V1 + ".lha",
         AROS_ARCHIVES_X64V1 + "_lha.readme", arosarchives_x64v1_readme()),
        ("aminet-armnew", ARCHIVE_ARMNEW, "edgesnap.aarch64-new.lha",
         "edgesnap.aarch64-new.readme", aminet_armnew_readme()),
        ("arosarchives", ARCHIVE_ARMNEW, AROS_ARCHIVES_ARMNEW + ".lha",
         AROS_ARCHIVES_ARMNEW + "_lha.readme", arosarchives_armnew_readme()),
    ]
    problems = []

    for name, archive, lha, readme, lines in channels:
        d = os.path.join(OUT, name)
        os.makedirs(d, exist_ok=True)
        shutil.copy2(archive, os.path.join(d, lha))
        rp = os.path.join(d, readme)
        write(rp, lines)
        # The 30-character name is Aminet's rule; the AROS Archives run
        # OS4Depot's software and take the longer _lha.readme names.
        check(rp, "%s/%s" % (name, readme), problems,
              name_max=None if name == "arosarchives" else 30)
        print("%-16s %s + %s" % (name, lha, readme))

    script = os.path.join(OUT, "publish-arosarchives-%s.sh" % VERSION)
    with open(script, "w", newline="\n") as fh:
        fh.write(arosarchives_script())
    os.chmod(script, 0o755)
    form = os.path.join(OUT, "morphos-storage",
                        "MORPHOS-STORAGE-%s.txt" % VERSION)
    write(form, morphos_storage_form())
    check(form, "morphos-storage/" + os.path.basename(form), problems,
          name_max=None)
    print("by hand          %s (%s), %s" %
          (os.path.relpath(script, ROOT),
           ", ".join("%s %s" % (lha, tail) for lha, tail in AROS_ARCHIVES_SEND),
           os.path.relpath(form, ROOT)))

    print()
    for archive in (ARCHIVE, ARCHIVE_AROS, ARCHIVE_ARM, ARCHIVE_I386,
                    ARCHIVE_X64V1, ARCHIVE_ARMNEW):
        if os.path.exists(archive):
            digest = hashlib.md5(open(archive, "rb").read()).hexdigest()
            print("%s md5: %s  (%d bytes)" % (os.path.basename(archive), digest,
                                              os.path.getsize(archive)))
    if problems:
        print("\nPROBLEMS:", file=sys.stderr)
        for p in problems:
            print("  " + p, file=sys.stderr)
        return 1
    print("readmes: LF only, ASCII, <= 78 columns, names <= 30 characters")
    return 0


if __name__ == "__main__":
    sys.exit(main())
