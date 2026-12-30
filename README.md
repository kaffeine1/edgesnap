# EdgeSnap

**Author:** Michele Dipace <michele.dipace@kaffeine.net>
**License:** MIT (see [LICENSE](LICENSE))

Windows/macOS-style window snapping for AmigaOS 4.x, MorphOS and AROS
(x86_64, aarch64 and i386). Drag a window by its title bar until the
pointer touches a screen edge or corner: a frame shows where it will
land, and letting go fills that half or quarter of the screen. Docks
are kept clear, two windows side by side share a seam that resizes
both, and hotkeys and an ARexx port do the same from the keyboard and
from scripts.

Written in C89. No system patches: a commodity input handler plus public
Intuition calls only. The behaviour lives in `edgesnap.library`, and the
commodity is its first client: any program can open the library and ask
for the same things. I would like the library to be good enough for the
maintainers of these systems to adopt; nobody has adopted it so far.

![The preferences window on MorphOS: the Snapping page with zones, sensitivity and the preview frame, beside the Screen and Hotkeys tabs](docs/screenshots/prefs-morphos.png)

*The preferences window of 0.54 on MorphOS (MUI), on a Power Mac G5.
Docks, margins and the system's off-screen setting are on the Screen
page, the keys on Hotkeys. On AmigaOS 4 it is ReAction, on AROS Zune,
all built from one table of settings.*

## AmigaOS 3.x on the 68k

The classic Amiga has its own repository,
[EdgeSnap classic](https://github.com/kaffeine1/edgesnap-classic): the
same engine and library for AmigaOS 3.1 and later on any 68000 or
later, with or without a graphics card, with preferences in GadTools.
It follows this repository release by release, and its package is on
Aminet as `util/cdity/edgesnap.m68k-amigaos.lha`.

<!-- patreon-support:start -->
## Support development

EdgeSnap remains free and open source. You can [support my development work on Patreon](https://www.patreon.com/c/kaffeine1) to help fund testing, documentation and time spent improving it. No subscription is required to use the software, and public code, releases and articles remain available to everyone.

If you prefer a one-time contribution, you can [support my work on Ko-fi](https://ko-fi.com/kaffeine1).
<!-- patreon-support:end -->

## What it does

- drag a window so the **pointer** touches an edge or a corner: the
  frame previews the half, the quarter or the whole usable screen, and
  letting go snaps the window there;
- docks and panels, such as AmiDock and Ambient's panels, are detected
  and never covered;
- two windows side by side share their edge: press the seam and drag
  it, and both are resized;
- a snapped window dragged away from the edges gets its old size back,
  under the pointer;
- where windows may not leave the screen, pushing the mouse on against
  the edge brings the frame up ("Push against an edge", `PUSHPX`, 0
  turns it off);
- hotkeys, each of which can be changed on the Hotkeys page of the
  preferences: `ctrl alt` with the cursor keys for left, right,
  maximize and restore, `ctrl alt c` for the window's own size in the
  middle of the screen, `ctrl alt z` for a selector under the pointer,
  nine cells that are the map of the screen;
- an ARexx port, `EDGESNAP`: `SNAP`, `RESTORE`, `QUERY`, `SELECT`,
  `PREFS`, `ENABLE`, `DISABLE`, `VERSION`, `HELP` and `QUIT`, on the
  active window or on one named by a `TITLE` pattern;
- it is a commodity: it starts with the system, and Exchange enables,
  disables or removes it like any other;
- a preferences window, native on each system: in `SYS:Prefs` on
  AmigaOS 4 and MorphOS, inside the commodity on AROS, where Exchange's
  Show or starting EdgeSnap again opens it; the same settings work as
  icon tooltypes, in `ENVARC:EdgeSnap.prefs` and on the command line
  (`EdgeSnap ZONES=halves EDGEPX=24`).

## Installing

The packages are on Aminet (`util/cdity`), OS4Depot, MorphOS-Storage,
the AROS Archives and the
[Releases](https://github.com/kaffeine1/edgesnap/releases) page:
`EdgeSnap-<version>.lha` for AmigaOS 4 and MorphOS, and one archive for
each AROS processor.

Unpack it and double-click Install. The installer recognises the
system and asks before doing anything. On AmigaOS 4 and MorphOS it puts
the preferences in `SYS:Prefs` and the library in `LIBS:`; on AROS both
are inside the commodity. On MorphOS the commodity goes to `C:` with one
line in `S:User-Startup`. On AmigaOS 4 it goes to
`SYS:Utilities/Commodities`, and the installer asks whether it starts
from `S:User-Startup` or from Workbench's start list
(`SYS:Prefs/WBStartup`). On AROS it goes to `SYS:WBStartup` with its
icon. On AROS for the Raspberry Pi and on 32-bit AROS, whose Installer
copies nothing, Install does the work itself.

Updating is installing again: the running copy is stopped and the new
library takes over without a reboot. `EdgeSnap.guide` in the package
explains the rest.

## Status

**0.63 (2026-12-30)** is the current release for AROS, **0.6
(2026-12-13)** for AmigaOS 4 and MorphOS; `edgesnap.library` is 2.28.
0.63 makes the preferences window part of the commodity on AROS:
Exchange's Show, the popkey or starting EdgeSnap again open it. Up to
0.62 it was a program of its own in `SYS:Prefs`, as it still is on
AmigaOS 4 and MorphOS. The logo is in its About window there, not beside
the buttons. The same version is in AROS's
[contrib](https://github.com/aros-development-team/contrib/tree/master/workbench/commodities/EdgeSnap).
0.62 stops a freeze on some recent builds of the Raspberry Pi's AROS when
a window was dragged to the left edge, builds the engine into the AROS
commodity, so that nothing goes into `LIBS:` there, and saves the AROS
settings as an IFF preferences file. 0.61 added two AROS archives, for
x86_64 with ABIv1 (the current nightlies, AROS.games) and for the
Raspberry Pi's AROS built on 2026-11-24 or later, and packages for
AROS's package manager (apkg, PkgManager).
It is a beta, complete in what it does. Since 0.6 the preferences window
and the commodity speak Italian, German, French and Spanish when the
system does, and English otherwise; the installer puts the catalogs
into `LOCALE:Catalogs`, on MorphOS into `MOSSYS:Locale/Catalogs`.
Snapping works as in 0.56.
What each release changed is on the
[Releases](https://github.com/kaffeine1/edgesnap/releases) page.

## Prior art

On the Amiga the closest piece of prior art is **GoSnap**, a commodity
for AmigaOS 3.1.4 and later that snaps a window dragged to an edge or
a corner of the screen. **ZapperNG** and **WinAction** arrange windows
from hotkeys. EdgeSnap has hotkeys too, but starts from the drag, and
puts the behaviour in a library other programs can call.

## For programmers

`edgesnap.library` places windows, says where a zone is, and finds and
moves the seam between two tiled windows. Since 2.10 it also serves
tiling window managers: client roles, work areas, layout groups with
gaps and margins, and the seams of a group named by tokens. The public
header is [include/edgesnap.h](include/edgesnap.h); every call says
from which revision it exists. Until 1.0 the interface is not frozen:
calls are only appended, but names and arguments may still change.

The SDK is an archive of its own, `EdgeSnap-SDK-<library version>.lha`,
made by [scripts/make-sdk.sh](scripts/make-sdk.sh): the headers, the
interface, inline and proto headers of each system, the `.fd`, the
autodoc ([docs/autodocs/edgesnap.doc](docs/autodocs/edgesnap.doc)) and
[examples/sidebyside.c](examples/sidebyside.c), a small layout client
in one source for the three systems, built for each of them.

`esnaptest` ([tools/esnaptest.c](tools/esnaptest.c)) is a test client
that drives the whole API: in the `os4` and `mos` drawers of the
package, and on AROS in the library's own archive,
`EdgeSnap-library-<library version>-AROS.lha`
([scripts/make-aros-library.sh](scripts/make-aros-library.sh)).
[docs/DESIGN.md](docs/DESIGN.md) is the design: why a commodity and a
library, the input-handler rule, what each system taught me, and the
road to 1.0.

## Building

- Host tests, with any C compiler: `make -f Makefile.host test`.
- AmigaOS 4 and MorphOS: `scripts/build-os4.sh` and
  `scripts/build-morphos.sh`, in the cross-compiler containers
  (`colima start` first); the library, the preferences and the test
  client have their own `build-os4lib.sh`, `build-os4prefs.sh` and so
  on.
- AROS: `scripts/build-aros.sh` (x86_64, on a hosted AROS build
  machine, because a binary linked on the Mac does not start),
  `build-aros-aarch64.sh` (with `new`, for the Raspberry Pi's AROS of
  2026-11-24 or later), `build-aros-x64-v1.sh` (x86_64 ABIv1, in the
  Docker volume of an AROS master build) and `build-aros-i386.sh`.
  `scripts/package-apkg.sh` makes the packages for apkg from the
  release archives.
- `scripts/build-all.sh` rebuilds every lane from clean, and
  `scripts/make-release.sh` checks the versions and packs the archives.

For a quick test in the AmigaOS 4 VM, `scripts/make-test-iso.sh` builds
an ISO and `scripts/os4-cd.sh insert` puts it in the running VM's CD
drive. The ISO has no protection bits, so a program copied from it
needs `Protect +e`.

## Layout

- `core/`: pure C89, zero Amiga dependencies, unit-tested on the host:
  zone geometry, the drag and snap engine, the snap registry, docks,
  seams, configuration
- `include/`: the public headers, with `aros/`, `interfaces/` and
  `ppcinline/` for each system's callers
- `library/edgesnap_body.c`: the one implementation behind the public
  API; `library/os4`, `library/morphos` and `library/aros` wrap it as
  each system's library
- `commodity/edgesnap_cx.c`: the commodity, one source for every
  system: input in, preview frame and seam drawn, nothing decided
- `prefs/`: the preferences windows (`os4/` in ReAction, `morphos/` in
  MUI and Zune) and what they share
- `installer/`: `Install`, the Installer script for every system, and
  `Install-aros`, the Shell script for the AROS systems without a
  working Installer
- `tools/`: `esnaptest`, and `settings_guide`, which writes the guide's
  page of settings from the table in `core/config.c`
- `packaging/EdgeSnap.guide.in`: the manual
- `scripts/`: build, package, icons, channel readmes, test VMs

## Platform notes

- The CxCustom input handler runs in the input.device context: it only
  bumps counters and `Signal()`s the main task. All Intuition calls
  happen in the main task. Under `LockIBase()` we only read; the lock is
  dropped before any Intuition call, and a stored window pointer is
  never used without checking it against the screen's window list.
- MorphOS: commodities call a custom action through the 68k ABI, so the
  handler sits behind an `EmulLibEntry` gate; `-noixemul` is mandatory;
  the PPC stack is sized with `__stack`.
- AmigaOS 4: built with `__USE_INLINE__` and explicit `GetInterface()`
  for intuition and commodities.
- AROS: the commodity has the engine linked in (`STATIC=0` builds it as
  a client of the library instead). The library is generated from `library/aros/edgesnap.conf` with
  genmodule. On aarch64 it needs `-ffixed-x18 -fno-common`
  (`Makefile.aros-aarch64` says why).

## Thanks

- **Carlo Spadoni** drew the commodity and preferences icons, one set
  for each system. His pictures are shipped as he drew them:
  `scripts/make-aros-icons.py` and `scripts/make-system-icons.py` only
  add the type, the stack and the tooltypes.
- The testers on the AROSWorld forum found the black areas in Wanderer's
  drawers, the colour left along the seam and the traces of the preview
  frame on the NVIDIA Nouveau driver, each with a video or a log that
  made the cause findable.

## Reports

Problems go to
[this repository's issues](https://github.com/kaffeine1/edgesnap/issues):
please say the system, its version and what you did. For the 68k build,
use [EdgeSnap classic's issues](https://github.com/kaffeine1/edgesnap-classic/issues).
