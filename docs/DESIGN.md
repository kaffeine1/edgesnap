# EdgeSnap design

**Author:** Michele Dipace <michele.dipace@kaffeine.net>
**License:** MIT

Windows/macOS-style edge snapping for AmigaOS 4.x, MorphOS and AROS
(x86_64, aarch64, i386), in C89, with no system patches. AmigaOS 3.x on
the 68k has its own repository, EdgeSnap classic, which takes the
engine and the library from here. The design target is a shared library
good enough to be proposed to the maintainers of these systems. Nobody
has adopted it so far.

## What came before

Window snapping is not new on the Amiga, and the closest prior art is
**GoSnap**, a commodity for AmigaOS 3.1.4 and later that snaps a window
dragged to an edge or a corner of the screen. **ZapperNG** and
**WinAction** belong in the same conversation, arranging windows from
hotkeys.

EdgeSnap starts from a different place - AmigaOS 4.x and MorphOS, with
their compositing, docks, ReAction and MUI - and makes a different bet,
in three ways.

**The gesture is the drag.** You throw a window at an edge and it
fills that half or quarter, with a frame showing where it will land
before you let go - the thing Windows and macOS users reach for
without thinking. The hotkeys are still there for people who prefer
them, and they take the same road through the library.

**The seam is live.** Once two windows share an edge, that edge can be
dragged, and both are resized together. A pair of tiled windows stops
being two independent placements and becomes a layout.

**The behaviour is a library, not a program.** `edgesnap.library` is
the deliverable; the commodity is a client of it, and any other
program can ask for a window to be placed the same way. A hotkey tool
cannot be reused by anything else - this can.

Where EdgeSnap should be honest: none of the above makes it better for
someone who is happy pressing a key. It is more code, more state, and
more that can go wrong in a drag than in a keystroke.

## Architectural mission

`edgesnap.library` is the product boundary. The commodity and any future
preferences GUI are clients of the library and reference frontends. They must
not contain a second, private snapping engine.

The library must make the useful behavior available to other software while
remaining safe to run as a normal third-party component:

- no `SetFunction()` patches or replacement of system vectors;
- no assumptions that an application cooperates through IDCMP;
- no Intuition calls from input.device context;
- no undocumented dependence on one OS's private window-manager behavior;
- no public API commitment until ownership, errors, versioning, and ABI are
  written down and tested on both targets.

The word **adoptable** means "small, documented, native, conservative, and
reviewable by OS maintainers". It does not mean that EdgeSnap may modify or
silently replace Workbench, Ambient, Intuition, or the system window manager.

## Deliverable shape

Third parties cannot extend Intuition, but the standard extension pattern
is a shared library in `LIBS:` plus a commodity:

- **`edgesnap.library`** - the engine (input handler, engine task, snap
  registry) and the public API for third parties (programmatic snap,
  per-window opt-out, state queries). Its public surface must remain small and
  versioned; platform-specific implementation details stay private.
- **Commodity controller** - Exchange presence, hotkeys, prefs loading; a
  thin executable that opens the library and starts the engine.
- **Prefs** - `ENV(ARC):EdgeSnap.prefs` + Shell arguments first, native
  GUIs later (ReAction on OS4, MUI on MorphOS). One KEY=VALUE parser in
  the portable core (`core/config.c`) serves every source, because on
  Amiga they share a shape: env-file lines, tooltypes and Shell
  arguments. Vocabulary: ZONES, EDGEPX, CORNERDIV, DRAGMINPX, PREVIEW,
  PANELDETECT, PANELMARGIN, MARGIN{LEFT,TOP,RIGHT,BOTTOM}, BYPASSQUAL.
  Rules that are contract, not convenience: an unknown key
  (ES_ERR_UNSUPPORTED) is told apart from a bad value (ES_ERR_BAD_ARGS);
  a rejected line leaves the setting untouched and never aborts the
  load, so a truncated prefs file cannot leave the user without
  snapping; a typo inside a list value (ZONES=left,rihgt) fails the
  whole value instead of silently disabling half the zones.

## Why a library, and not just a commodity

A fair question, and this phase used to invite it by calling itself a
"library kernel". Two words, two problems. On these systems the kernel is
the system's own, not a third party's state machine, so the word claims a
place in the machine that EdgeSnap does not have and must never take. And
everything phase 1 delivers - state machine, snap registry, restore, error
model, host-tested header contract - is portable C that a single executable
could just as well contain, so the word "library" promised a component the
phase does not build. It is now called what it is: the portable core.
Testability and one-engine-behind-two-frontends come from the portable core
in `core/`, not from the shared library, and this repo proves it against
itself: both preferences programs link `core/config.c` statically and never
open `edgesnap.library`. Those are therefore not arguments for the library,
and should not be offered as such.

The case for the library form rests on two things:

1. **The state is about the desktop, not about the program.** Where a
   window sat before it was snapped, and which two windows share a seam,
   are facts about the whole screen. Fused into one commodity, only that
   commodity can restore a window or answer "is this one snapped?", and a
   second program that moved windows would keep a second registry with its
   own idea of where things were before - whichever restores first wins,
   and the user's window lands somewhere it never was. A shared library is
   how these systems give such state exactly one owner. It is why
   `commodities.library` exists instead of every program keeping its own
   input-handler bookkeeping.

2. **On these systems, a system service is a library.** The stated goal is
   that the OS4 and MorphOS maintainers could adopt this. Adoption means
   the code is already in the shape they would take. Fused into a
   commodity it would have to be pulled apart first, by them - which is
   the same as not being adoptable.

The cost, stated plainly: a published library is a promise not to break its
ABI, and today its only clients are the reference commodity and
`esnaptest`. The third-party benefit is potential, not realised. If the API
still has no outside client by 1.0, the honest reading is that reason 1
alone did not require a shared library and the split was made too early.

## Architectural rule #1: input handler != logic

The only clean, portable way to see events before Intuition is a
commodities `CxCustom` object: the commodities input handler chain runs at
priority 56, above Intuition's 50, on both OSes. But that code runs in the
input.device task: calling Intuition from there (windows, ChangeWindowBox,
even LockIBase) is the classic deadlock recipe. So:

```
input.device -> CxCustom handler -> counters + Signal() -> engine task
                (copy event facts only)                    (all the logic)
```

There is one deliberate exception, on AROS (`spike_pf_drop_now` in
`commodity/edgesnap_cx.c`, described under 0.3 below): on the button
release the handler takes the XOR preview frame down itself, ahead of
Intuition, which in AROS's outline drag moves the window on that very
event. A frame taken down from the task after the move inverts pixels
the move has just repainted. Under `Forbid` the masked path reads and
writes the frame's strips on the screen's `RastPort` with
`ReadPixelArray` and `WritePixelArray`, and the plain fallback fills
them with `RectFill` in `COMPLEMENT` mode; the buffers stay for the
task to free. It is the only exception to this rule, and it may go if I
find a way to take the frame down from the task without the artefact.

## Drag detection (no patches)

`IDCMP_CHANGEWINDOW` only reaches the owning app, and `SetFunction()` on
Intuition is out (fragile, unsupported on OS4, incompatible with
interfaces). Heuristic instead:

1. On LMB-down note the candidate (active window after the click).
2. While LMB is held, compare mouse deltas with the window's
   LeftEdge/TopEdge under `LockIBase()`: if the window follows the
   pointer, Intuition is dragging it.
3. Zones trigger on the **pointer position** (like Windows), not on window
   edges - also compatible with OS4.1 offscreen dragging.
4. On release inside a zone: snap. A configurable qualifier (e.g. Alt)
   bypasses.

## Snap engine

- Geometry: side edges = halves, corners = quarters, top = maximize (all
  configurable). Usable area = screen minus `BarHeight` minus dock/panel
  strips minus per-side configurable margins (there is no work-area API
  on Amiga systems).
- Corners and the top edge (library 2.19, 2026-09-28): a corner is the
  corner itself, not a band along the side edge. Until then a quarter
  of the usable height at each end of a side edge counted as corner,
  so half of every side edge was corner, and a window dragged sideways
  by a title bar in the upper part of the screen, which is how most
  windows are dragged, landed in a quarter when a half was meant. The
  screen's edges stop the pointer, so the corner itself is the easiest
  target there is: throw the pointer into it. The same reasoning moves
  the top edge to the screen's own title bar: a window whose title bar
  sits at the top of the usable area is grabbed within the edge
  distance of it, and was in the maximize zone the moment it moved.
  `CORNERDIV` 2 to 16 still gives the bands, and with them a top edge
  that reaches the edge distance into the screen; 0 and 1 are the
  corner itself, and 0 is the default. An older library refuses 0 and
  1 along with every other setting of the call, so the commodity sends
  it the old 4 instead. Where a window may not leave the screen
  (MorphOS as delivered) the corner is reached by the push of library
  2.7 (below), and a bottom corner needs it on both axes at once, which
  holds under a real hand from 2.21 (below).
- Dock awareness (macOS-style, added 2026-08-26, field-tuned on real
  MorphOS the same day): edge strips reserved by panel-like windows are
  auto-subtracted from the usable area. Detection is split per the
  architecture: the glue filters (no drag bar/size gadget, not ours -
  borderless deliberately NOT required, backdrop allowed from 2.23:
  see below), the host-tested core
  policy classifies. A panel is a thin (<= dimension/4), long-enough
  (>= 15% of the edge, or for a strip standing along a side edge at
  least twice as tall as it is wide, from 2.22: see below) strip
  living in the OUTER BAND of the screen
  (gap from its nearest edge <= dimension/4): docks float and users
  raise them, so anywhere in the outer band counts, and the reservation
  runs from the screen edge to the panel's far side, gap included,
  plus ES_PANEL_MARGIN_PX (8) of breathing room so snapped windows
  never sit glued to the dock. Deepest panel per edge wins.
  **Validated**: floating and raised bottom-center dock on real MorphOS.
  **Open validation tasks**: real AmiDock shapes on OS4; auto-hiding
  docks (the area should breathe with them). Diagnostic: the spike's
  ctrl alt d window dump prints every window with its policy verdict.
- One `ChangeWindowBox()` (atomic move+resize, V36+, async). Honor
  Min/Max window limits; clamped rects stay anchored to the zone's outer
  edge. Non-resizable windows: move only, or skip (configurable).
- Snap registry: the box a window had before its first snap, kept
  across re-snaps, and the box the snap gave it. The restore hotkey
  puts the first one back, and from library 2.24 a drag does too: a
  snapped window dragged by its title bar and let go outside every zone
  gets that size back under the pointer, which keeps its share of the
  title bar's width, as Windows does with a maximised window (see "A
  snapped window dragged away" under 0.4). Window pointers are NEVER
  trusted: re-validate by walking the screen/window lists under
  `LockIBase()` before every touch; under the lock only read, release
  it before calling Intuition. If the app moves/resizes the window
  itself, its snap state decays.

## Zone preview (Aero-style)

Borderless translucent window on the target geometry while dragging in a
zone, moved with ChangeWindowBox, placed just under the dragged window
with `MoveWindowInFrontOf()`. OS4: `WA_Opaqueness` (needs compositing).
MorphOS: verify the equivalent tag in the SDK. Mandatory fallback for
non-composited screens: XOR rubber-band frame on the screen rastport.
*Status 2026-08-30: the XOR fallback is retired on OS4. The frame is
solid strips in the accent colour drawn on the screen's RastPort, with
the pixels underneath saved with ReadPixelArray and put back with
WritePixelArray, because COMPLEMENT inverted a picture backdrop into a
different colour per pixel and could not be repaired once something
painted over it. MorphOS keeps its borderless windows.*

## The divider ("internal cursor" after snapping)

Option A (v1): when two windows are snapped to adjacent zones, open a
6-8 px borderless **gutter window** over the seam. It is ours: it gets
IDCMP, we set a resize pointer on it (`SetWindowPointer()`), dragging it
live-resizes both windows of the pair. No event stealing. Depth handling:
stay-on-top plus auto-hide when other windows overlap the seam. Could be
rendered as a small Windows-11-style pill.

Option B: virtual gutter in the input handler that swallows LMB over the
seam. No extra window, but stealing clicks is fragile and changing other
apps' pointers is muddy ground.

The gutter also normalizes border-resize behavior, which differs between
OSes and apps (classic Intuition resizes only via the size gadget).

## Public API sketch (C89)

```c
LONG  ESnap_SnapWindow(struct Window *win, ULONG zone);
LONG  ESnap_Unsnap(struct Window *win);
ULONG ESnap_QueryWindow(struct Window *win);
LONG  ESnap_ExcludeWindow(struct Window *win, BOOL on);
LONG  ESnap_SetOptions(struct TagItem *tags);
LONG  ESnap_Enable(BOOL on);
```

This is a direction sketch, not a frozen ABI. Before the first public library
release, document for every entry point:

- library/API version and capability discovery;
- caller ownership and lifetime of windows, tags, options, and returned data;
- error values and the distinction between unsupported, rejected, and stale
  windows;
- reentrancy and task/context restrictions;
- behavior when an application changes geometry independently;
- binary compatibility rules for future structure and tag extensions.

Prefer `_TagList` cores with per-platform varargs glue. Do not expose internal
engine structs or make callers depend on private OS implementation details.

The current draft of this contract lives in `include/edgesnap.h`
(platform-facing, struct Window * signatures) and
`include/edgesnap_types.h` (portable constants: zones, errors,
capabilities - the single source of truth shared with the host-tested
core).

## Packaging

Shared C89 core (host-testable, zero Amiga includes) + per-OS library
skeleton: OS4 uses the interface system (`struct Interface`), MorphOS the
classic LVO jump table with ABI gates, AROS a library generated by
genmodule from `library/aros/edgesnap.conf`. The same semantic API is
exposed on every system even where the ABI glue is different.

```
core/       pure C89: zones, engine, registry, docks, seams, config
include/    public headers, plus aros/, interfaces/, ppcinline/
library/    edgesnap_body.c, wrapped by os4/, morphos/, aros/
commodity/  the commodity, one source for every system
prefs/      os4/ (ReAction), morphos/ (MUI and Zune), shared I/O
installer/  Install (Installer script), Install-aros (Shell script)
tools/      esnaptest, settings_guide
```

## Risks / edge cases

- Prior art: check Aminet (`util/cdity`), OS4Depot, MorphOS-Files before
  building; check recent MorphOS release notes for built-in overlap, and
  screen-edge actions (screen switching) that may conflict with edge
  zones.
- Multiple / draggable screens: operate on the screen containing the
  pointer; public screens only by default (never games).
- Virtual screens with autoscroll: edge zones get weird - out of scope for
  v1, documented.
- Apps hostile to external resizing (fixed size increments, terminals):
  imperfect result accepted; the API opt-out is the escape valve.
- Race with Intuition's own drop handling on release (spike question): if
  real, commit the snap deferred via timer.device. Not seen for the snap
  (2026-08-11, below). The drag restore of 2.24 waits for the drop
  explicitly (see 0.4).

## Spike findings

- 2026-08-11, OS4 QEMU (pegasos2/sm501): **phase 0 validated** - the drag
  heuristic fires reliably and the snapped geometry sticks after release
  (no race with Intuition's drop handling observed).
- 2026-08-26, real MorphOS hardware: **phase 0 validated on the second
  target** - drag detection, snapping AND the outline preview all work.
  The MorphOS-specific EmulLibEntry gate for the CxCustom action is
  thereby proven correct.
- Zone preview implemented as an outline frame. MorphOS: four thin
  borderless non-activating windows (validated on real hardware). OS4:
  the window approach failed in the field and the frame is drawn as XOR
  (COMPLEMENT) rectangles straight on the screen's RastPort - the same
  technique Intuition uses for its own drag feedback - with the public
  screen kept locked between draw and erase. Validated closed-loop on
  OS4 QEMU (monitor-driven drags + screendumps). Translucent fill stays
  a compositing-only upgrade for real hardware.
  *Superseded 2026-08-30: XOR retired on OS4, see "The preview frame"
  below - solid accent strips over saved pixels. The seam handle is a
  separate story: invisible until the pointer comes near (2026-09-01).*
- **Two OS4 field lessons (2026-08-26, closed-loop debugging session)**
  that are binding for the library phase:
  1. *The engine must never block on I/O.* The OS4 console handler
     freezes writers while their window is being dragged: a printf to
     the shell the spike was launched from blocked the engine task
     mid-drag (stale zones, no preview, and the original FILLPEN
     "invisible frame" report was largely this). Engine-path logging now
     goes through an in-memory buffer flushed only when no drag is in
     flight.
  2. *Opening windows during an OS4 ghost-drag is unreliable* -
     OpenWindow can stall until release. Hence the XOR frame on OS4; a
     capability probe can pick the nicer window/alpha frame where safe.
  Debugging note: a half-dead previous instance left commodities in a
  state where a fresh CxBroker() hung pre-banner; a clean reboot cleared
  it. The banner now prints its build date/time so the running binary
  is never ambiguous again.
- **Restart hang - root cause found and fixed (2026-08-26)**. The
  commodity set `g_shared.engine_task` at startup and NEVER cleared it.
  Our CxCustom action runs in input.device context, so an event already
  in flight through it while the tree was being deleted would
  `Signal()` a task that was dying - and on OS4 the code containing the
  action is unloaded when the process exits, so a late call could jump
  into freed memory. Corrupted Exec/commodities state is exactly what
  the symptom looked like from outside: the mouse kept working, but
  every later `CxBroker()` hung, so no commodity could start again
  until a reboot.

  The fix is a **shutdown protocol**, and the library inherits it:
  1. deactivate the broker, so no new event enters our tree;
  2. disarm the action and drop the task pointer WHILE STILL ALIVE, so
     an in-flight call becomes a no-op and can never signal a dying
     task (the action reads the pointer once into a local, and bails
     out early on a volatile `armed` flag);
  3. `Delay(2)` - let an in-flight call return before our code can be
     unloaded;
  4. only then delete the objects, drain and delete the port, free the
     signal and close the libraries.

  Verified in-VM on OS4 with the fixed build: 8 plain start/stop cycles,
  then a kill **during a drag with the preview frame on screen** (fired
  by a delayed `Break` from a script, see below) - clean "shutting
  down", no leftover frame, and the next instance started immediately.
  A duplicate instance is still refused properly. Honest caveat: the
  original wedge was never reproduced on demand, so this is a defect
  fixed by inspection and stress-tested, not a defect caught in the act.

- **Field lesson - you cannot Ctrl-C during a drag.** The OS4 console
  freezes while its own window is being dragged, so a Ctrl-C typed then
  is simply lost: the program keeps running and snaps on release. To
  test (or to quit) mid-drag, the signal must come from outside the
  console: `Break <cli> C` from a script, or Exchange. Useful shape for
  automated tests:
  `Echo >RAM:k "Wait 9"` + `Echo >>RAM:k "Break <cli> C"` +
  `Run >NIL: Execute RAM:k`, then start the drag.

## The preview frame on AmigaOS 4

Two facts about that system decide how the frame is drawn, and both
were measured rather than assumed.

**While Intuition drags a window, another program's window operations
do not take effect until the button is released.** Opening a window,
moving one, bringing one to front - all of it waits. So the four-bar
frame MorphOS uses cannot work here: measured on 2026-08-29, the bars
are placed correctly (the log says where) and stay invisible for the
whole drag, even over empty desktop where nothing could cover them.
The same four bars appear instantly when the frame is put up outside a
drag, which is what makes this conclusive rather than a guess.

So on AmigaOS 4 the frame is drawn straight onto the screen's
RastPort, which bypasses layers.

**And the colour has to be chosen before the drag starts.** The first
version drew in COMPLEMENT, the way Intuition draws its own feedback:
no colour to choose, works over anything. It also inverts whatever is
underneath, so over a picture backdrop the frame came out a different
colour on every pixel - reported from the field as "the colour is not
uniform" - and it cannot be repaired when something paints over it,
because drawing it a second time erases it. That was the other half of
the same report: "the frame breaks up".

The frame now saves the pixels under its four strips, fills them with
one solid accent colour, and puts the pixels back when it goes. A
solid fill can be repeated, so the frame is refilled on every engine
step and anything that painted over it is covered again at once.

The catch, and it cost an afternoon: **ObtainBestPen fails during a
drag**. The fallback was FILLPEN, which on the OS4 theme is a grey
almost identical to the Workbench background, so the frame was drawn
and was invisible - indistinguishable from not being drawn at all, and
it sent the investigation after the wrong suspect twice. The screen and
the pen are taken once, at startup, and kept.

What this still cannot do: if the content under a strip changed while
the frame was up, the pixels put back are the old ones. In practice the
snap that follows repaints everything, and a drag that ends in no zone
never had the frame up over the moving window - verified both ways.

## The divider: status

Implemented across the three layers, and now confirmed end to end.

- `core/gutter.c` finds the seam between two snapped windows (from
  2.24 also between the windows of a layout group, across the gap
  they keep: see below) and works out what dragging it does to both.
  Host-tested (7 scenarios: vertical and horizontal seams, clamping so
  neither window can be squeezed away, pairs that only touch by
  accident, a lone window).
- The library exposes it as API generation 2: `ESnap_QueryDivider` and
  `ESnap_MoveDivider`, with `ES_CAP_GUTTER` in the capability mask.
- The commodity puts an invisible strip on the seam and reports drags
  to the library - it never resizes anything itself.

**Proven in-VM on AmigaOS 4**: two windows snapped left and right, the
seam found (`divider rc=0 present=1 956,33 8x959`), the strip grabbed,
and dragging it 240 px moved the seam to 1071 with both windows
resized - a 56/44 split from a 50/50 one. Releasing re-asks and the
strip follows. Three things had to be got right first, and each was a
real defect found by driving the VM from the host:

**A query must not destroy what it cannot verify.** `QueryDivider`
checked the remembered pair against the live windows and *forgot* the
entries when they did not match. But `ChangeWindowBox()` places a
window asynchronously, so a query made right after a snap sees the
window still at its old size - a mismatch that lasts a few
milliseconds. The pair was deleted on that transient, permanently, and
the seam then never appeared at all (`present=0`, always). Now only a
window that is *gone* is forgotten; a geometry mismatch just means "no
seam right now", re-checked next time. The commodity also waits a fifth
of a second after a snap before asking, so the common case does not
even see the mismatch.

**The strip must never draw.** A visible bar between two tiled windows
is not what macOS or Windows show, and worse, it does not clean up
after itself: painting the strip and then closing the window left a
blue line behind, because the console windows underneath do not repaint
what our layer had covered. That is exactly the "line that stays and
never goes away" reported from MorphOS. The strip is now opened with
`WA_BackFill, LAYERS_NOBACKFILL` and nothing is ever rendered into it,
so what shows through is the two window edges that were already there.
The feedback during a drag is the windows resizing live.

**The pointer is a property of the ACTIVE window.** `WA_PointerType`
(V53) with `POINTERTYPE_EASTWESTRESIZE` gives the double arrow, and
MorphOS has the same pointers under axis names
(`POINTERTYPE_HORIZONTALRESIZE`). But Intuition shows the pointer of
the window that is active, not the one under the mouse: hovering the
seam shows the ordinary arrow, and the double arrow appears the moment
the strip is grabbed. There is no way around that without stealing
focus on hover, which would send the user's typing to an invisible
8-pixel window.

A warning for anyone testing this: a bad pointer experiment poisons the
machine until it reboots. While probing whether `WA_PointerType` worked,
the pointer went invisible **system-wide** and stayed invisible across
restarts of the program - which made the next three experiments read as
failures. It was the VM, not the code. Reboot before concluding
anything about pointers.

## The package: one icon to double-click

The release is a drawer with an **Install icon**. Double-clicking it
runs `installer/Install` under the Commodore Installer, which is what
users of these systems expect: a real installation GUI, in the system's
own language, with the novice/intermediate/expert modes it provides for
free. Verified end-to-end on AmigaOS 4 (VM): double-click, "EdgeSnap is
installed", and the files land where they belong.

The script recognises the system (`(exists "MOSSYS:")` = MorphOS) and
pre-selects the matching build in an `(askchoice)` - detection assists,
the user decides. It then uses `(copylib)` for the library, `(copyfiles)`
for the commodity, and `(startup)` for the boot line, which maintains
its own `;BEGIN EdgeSnap` / `;END EdgeSnap` block so re-installing
replaces the line instead of adding a second one.

Two things learned by watching it run:

- **Rock Ridge is not optional.** Built as plain ISO9660 the names come
  out mangled to uppercase 8.3 - and `EdgeSnap.prefs`, with two dots,
  disappeared from the disc entirely. The ISO scripts now use
  `mkisofs -r -J`.
- **`(copylib)` keeps a library of EQUAL version**, so a rebuilt
  library with the same version.revision is silently not installed. The
  revision must be bumped for every release that is meant to replace an
  earlier one.
- Everything visible in the drawer needs an `.info`, or Workbench shows
  an empty window; `scripts/make-icon.py` now emits tool icons and
  project icons (a script needs a project icon whose default tool is
  the program that runs it - `Installer` here).
- **A file copied off a CD arrives read-only.** CDFS hands out its own
  protection bits - `----r-e-`, no write and no delete - and both
  `(copyfiles)` and `(copylib)` preserve them, so the installation
  worked exactly once and then refused for ever with *"Unable to delete
  a file or drawer -- it was delete protected"*. The script now clears
  the protection of what is already installed before replacing it, and
  sets `+rwed` on everything it installs.

The script uses paths relative to itself, so from a Shell it wants the
package as the current directory: `CD <volume>:` then
`Installer Install`. Double-clicking the icon does that for you.

### "It says it installed into the drawer I ran it from"

A MorphOS user reported this against 0.1, and it survived two fixes, so
here is the state of it rather than a third guess.

Nothing in the script installs into the drawer it was launched from.
Every destination is absolute - `LIBS:`, `C:`, `SYS:Prefs`, `ENVARC:` -
and the startup line is `Run >NIL: C:EdgeSnap`. What was missing was
`@default-dest`, which the Installer defaults to the drawer holding the
script and then names in a closing message of its own; we suppress that
message with `(quiet)`, but an implementation free to ignore `(quiet)`
will announce that EdgeSnap "is in RAM:" to anyone who unpacked the
archive there. Setting it to `SYS:` fixed the wording on AmigaOS 4.

On MorphOS the impression remains, so it comes from that Installer's own
presentation rather than from anything the script says. Our closing
panel now lists the four places the installation touched and states that
the launch drawer can be deleted, which is as far as a script can go.

What would make this a real defect instead of a cosmetic one is the
files not arriving: `LIBS:edgesnap.library` and `C:EdgeSnap` after an
install is the check that tells the two apart. Note that the commodity
opens the library by name, so anyone who has seen EdgeSnap run at all
has it in `LIBS:`.

### Why it does not reboot, and what it does instead

The obvious way to make an update take effect is to restart the machine,
and the Installer language appears to offer `(reboot)`. It does not work
here: the AmigaOS 4 Installer is **Hyperion's 53.12**, but it reports
`@installer-version` = 0x2B0001, i.e. **language level 43.1**, and
executing `(reboot)` fails with *"Interpreter: Executing non-function"*.
A version guard cannot help - the version it reports is the one without
the function. So an installer on this system cannot restart the machine
at all.

That turned out to be the better answer anyway, because a reboot was
only ever a way to shake the previous version out of memory. What
actually blocks an update is the **running commodity**, which holds the
old `edgesnap.library` open so that replacing the file changes nothing
until something expunges it. The installer therefore ends by doing that
work itself:

    (if (= #update 1) ( (run "C:EdgeSnap QUIT") (run "C:Wait >NIL: 2") ))
    (run "C:Avail >NIL: FLUSH")
    ... (askbool "Start it now?") -> (run "Run >NIL: C:EdgeSnap")

so the user neither reboots nor ever meets the words "Avail FLUSH".

`QUIT` is a verb, not a setting. It works through the commodity system's
own mechanism: the broker registers `NBU_UNIQUE | NBU_NOTIFY`, so a
second instance is refused and the first is told (`CXCMD_UNIQUE`) that
somebody tried. The tempting reading of that message - "a second launch
stops the first" - is a trap, and the test machine demonstrated it
immediately: its `S:User-Startup` had a duplicate start line left over
from an older install, the two instances cancelled each other out, and
nothing was running after boot. The notification says only *that*
somebody knocked, never *why*.

So the asking instance leaves a note first - `ENV:EdgeSnap.quit` - and
the running one stops only if it finds it (and deletes it). A plain
second launch is refused as before and the running instance carries on.
Verified on AmigaOS 4:

    C:EdgeSnap        -> CxBroker failed (2) - already running
    C:EdgeSnap QUIT   -> asked the running EdgeSnap to quit
    C:EdgeSnap QUIT   -> EdgeSnap was not running

The AROS builds (`ES_QUIT_BROKER`, set only in the AROS Makefiles) need
no note. AROS's commodities.library has `BrokerCommand()` in its public
interface, so `QUIT` names the broker and hands it `CXCMD_KILL`, the
message Exchange sends when the user removes a commodity there, and
never registers a broker of its own. Nothing is written to `ENV:`. The
three lines above read the same, and a plain second launch is still
refused. Verified on AROS x86_64 (ABIv1).

## Deployment: always-on without user intervention

A commodity has to run, but the user must never start it. On AmigaOS 4
and MorphOS the installer puts `edgesnap.library` in `LIBS:`, the
commodity in `C:` and a `Run >NIL: C:EdgeSnap` line in
`S:User-Startup`, inside the Installer's own `;BEGIN EdgeSnap` block.
`S:User-Startup` was chosen over `SYS:WBStartup` because the OS4 test
machine had no WBStartup drawer at all.

On AROS a Run from `S:User-Startup` opens a console window for the new
process and keeps it on screen whatever the redirections, so there the
commodity goes to `SYS:WBStartup` with its icon and Wanderer starts it.

A Workbench start means no console: the commodity sees `argc == 0`,
takes its settings from the tooltypes and prints nothing.

Nothing goes to `LIBS:` on AROS. The commodity there has the engine
linked in (`ES_STATIC_CORE`), so the package is a drawer that runs from
wherever it is put: the tooltypes come from the icon beside the
commodity, the preferences window is part of the program (see below),
and the catalogs are found in `PROGDIR:Catalogs`. An `edgesnap.library` left in `LIBS:` by a version
up to 0.61 is not touched, because another program may be using it. The
library for AROS is an optional archive of its own, for programs that
want the API: `scripts/make-aros-library.sh` packs it with `esnaptest`,
one drawer per processor and ABI, each with a `libraries/` drawer that
`Assign LIBS: libraries ADD` makes visible.

## One installer for every target

Done since the first package (2026-08-28): one `installer/Install`
for every system, described in "The package: one icon to double-click"
above. It detects the system and pre-selects it in an `(askchoice)`,
installs the library with `(copylib)` and the boot line with
`(startup)`, both on AmigaOS 4 and MorphOS only. Whether the archive
holds a build for the system chosen is decided by the commodity, the
one file every system has.

AROS needs a step in front of it. Its Installer looks for the script in
its own icon's tooltypes, so in the AROS archives the Install icon runs
`installer/Install-aros` through IconX, and that Shell script starts
the Installer with `Install.script`. The Installer AROS built for
itself up to 43.3, still on the Raspberry Pi image and on AROS One x86,
copies nothing (`copyfiles`, `copylib` and `protect` are
unimplemented): with that one, and always on aarch64, `Install-aros`
installs the same files itself. AROS One's InstallerLG and the later
Installer 44.10 get the script.

## The drawer for AROS contrib

`scripts/make-contrib.sh` composes the directory that would go into the
AROS contrib repository, as `workbench/commodities/EdgeSnap`: the C files
that `packaging/contrib/mmakefile.src` names, the headers they include,
the translations, the icons and the guide with an installation page of its
own. Nothing is maintained twice: a fix is made here and the directory is
composed again. The translations are the only sources that change on the
way, because AROS builds the catalogs with FlexCat, which wants a version
line and copies the bytes as they are (ours are UTF-8, the catalogs
Latin-1). The strings come out the same as those of `scripts/catalog.py`,
less the few that are equal to the English.

AROS's build puts everything in `Extras/Utilities/Workbench/EdgeSnap`,
one drawer that works where it is: no library, no installer, nothing
outside it. The metatarget is `contrib-workbench-edgesnap`, hooked to
`contrib-workbench` from its own mmakefile, so no other file of contrib
changes. The location is a proposal, for the AROS team to confirm.

## Roadmap

- **Phase 0, spike:** drag detection and `ChangeWindowBox()` on a
  foreign window, validated on AmigaOS 4 (2026-08-11) and real MorphOS
  hardware (2026-08-26). Done.
- **Phase 1, portable core:** state machine, snap registry, restore,
  errors and capabilities, host-tested under `-std=c89 -pedantic
  -Werror`. Done (2026-08-26).
- **Phase 2, reference commodity:** drag and hotkeys on one snap path
  through the core, settings from file, arguments and tooltypes, native
  preferences windows. Done.
- **Phase 3, drag-to-edge preview:** the frame on each system (see the
  sections on the preview above). Done.
- **Phase 4, native integration:** the library on all three systems
  (OS4 interfaces, MorphOS jump table, AROS genmodule), the commodity
  as its client, `esnaptest` as an outside client. Done. Locale
  catalogs since 0.6: the preferences window and the commodity look
  their texts up by the English text (`ES_T()` in `prefs/es_locale.h`),
  `scripts/catalog.py` keeps `catalogs/edgesnap.cd`, the `.ct` files
  and `prefs/es_strings.h` in step with the sources and writes the
  catalogs, the same file for every system. Italian, German, French
  and Spanish.
- **Phase 5a, one installer:** done (see above).
- **Phase 5, upstream proposal:** releases on Aminet, OS4Depot,
  MorphOS-Storage and the AROS Archives. Still to come: the
  ABI freeze, an SDK archive with autodocs, and the review package for
  the maintainers. Adoption is their decision.

## Release stages toward 1.0

Where the work goes after the 0.1 beta. This list came out of a
reviewer's analysis (2026-08-31) plus the first field reports; items
marked *verified* were checked against the code rather than taken on
trust, and one of the reviewer's points is corrected below where the
code says otherwise.

### 0.2 - what the field reported

*Shipped 2026-09-02, library 2.4. Everything below landed.*

- **The AmigaOS 4 defect still open from the 0.1 video**: a drag that
  reaches a zone shows the preview but does not complete the snap, and
  leaves frame segments on the desktop. Ask for `ctrl alt d` output
  before guessing - it prints every window taken for a panel and the
  insets reserved, which is exactly what is in doubt on a desktop
  covered in docks.
- **Remove the fixed panel-scan limit.** *Verified*: `ESB_PANEL_SCAN_MAX`
  is 16. The walk does cover every window - it stops *collecting* after
  16 candidates, not after 16 windows - but on a dock-heavy desktop the
  docks past the sixteenth are invisible and reserve nothing. Accumulate
  the insets while walking instead of filling an array first: no limit,
  no allocation, less code.
- **Guard the usable area.** *Verified*: the width and height are
  computed as `scr->Width - ins.l - ins.r` and friends with nothing
  checking the result is positive. Enough recognised panels, or large
  enough margins, and the usable rect goes degenerate - and every zone
  derived from it with it.
- **One validation table for both entry points.** The preferences parser
  bounds margins at 2000; the public tag path still accepts any positive
  value. The two should not disagree about what is legal.
- **Reconsider `ES_PANEL_MIN_LEN_PCT` (15).** A window that is thin and
  as long as 15% of an edge is taken for a panel. On a crowded desktop
  that is not only a capacity question but a false-positive one: an
  ordinary window classified as a dock eats the usable area.

### 0.3 - AROS x86_64, as the stress test of the ABI

A request from AROS users, taken on for a reason that goes beyond the
request: a third platform is the best test the ABI can get before it is
frozen. The assumptions hidden in the API - `struct Window *` as
identity, geometry in `LONG`, pointers carried in tag data - only show
themselves where pointers are 64 bits wide. Finding them now costs a
fraction of finding them after 1.0, and "runs on three systems" weighs
more with a maintainer than "runs on two".

**x86_64 only.** The 32-bit AROS is being wound down according to the
people who asked, and a lane nobody will run is a lane that rots. Not a
judgement on i386 AROS, a decision not to spend time there. (Reversed
in 0.42, when it cost almost nothing: see "AROS i386, ABI v0" below.)

In stages, each one useful on its own:

1. **64-bit cleanliness first** (2026-09-02: thirteen places, twelve in
   the MUI preferences, put a pointer into a `ULONG` as tag data; on
   x86_64 that truncates). `IPTR` throughout. Worth doing regardless.
2. **Commodity with the core linked statically, plus the preferences
   on Zune** - no shared library yet. The fastest first milestone, and
   a live demonstration of the point made under "Why a library": the
   value is in the portable core, the library is the shipping form.
3. **The AROS library glue**, a third implementation of the same ABI,
   only once the commodity holds up.

Build and test on the hosted bench with the TRUNK toolchain: an x86_64
AROS binary cross-built on the Mac links and then dies before `main`
(a lesson from a sibling project, recorded there). The port needs a
tester on a real installation, or it degrades in silence like every
lane nobody runs.

**Where it stands (2026-09-05).** All three stages run on AROS One
x86_64 under emulation: snapping from the hotkeys and from a drag, the
preview frame, the seams with their handle, the preferences on Zune,
and since 2026-09-05 a real `edgesnap.library` (2.4, the same vectors
in the same order as the MorphOS `.fd`) with the commodity as its
client. The AROS library is generated from `library/aros/edgesnap.conf`
by AROS's own genmodule: the node, the jump table, the `.fd` and the
client headers under `include/aros/` all come from that one list of
vectors, and only the vector bodies are written by hand. First
feedback from real hardware and from VirtualBox arrived the same week
(see the preview frame below). What the lane taught, and most of it
turned out to be portable rather than AROS-specific:

- **A drag is evidence, not a moved window.** AROS drags a window as an
  outline; the window box does not change until the button is
  released, so "the window moved while the pointer moved" never became
  true. The engine now also accepts a press on the drag bar plus
  pointer travel. And the pressed window becomes the active one a beat
  after the press, so the first facts still name the old window: the
  engine keeps the position where the button went down and judges the
  bar from there, not from wherever the pointer is when the right
  window is first seen.
- **Motion is not always RAWMOUSE.** A USB tablet reports every move as
  `IECLASS_NEWPOINTERPOS`. The input handler counts those too; the
  engine reads the pointer from the screen, so that is all it needs.
- **Every window keeps its own limits.** Filling what the opposite side
  does not use, and dragging a seam, both ignored `MinWidth` and
  `MaxWidth`. Intuition then clamped the window to a box other than
  the one recorded, and a recorded box that does not match the real
  one reads as "the user moved it", which kills the seam. Both paths
  now honour the limits of every window involved; the bug was there on
  all three systems, it only showed on a window with a wide minimum.
- **The preview frame, one technique per system.** MorphOS moves
  windows solid and the frame is four borderless windows. AmigaOS 4
  drags a ghost and keeps the layers locked, so the frame is painted
  over saved pixels and repainted on every step. AROS drags an outline
  drawn in COMPLEMENT on the screen itself, and a solid frame and that
  outline erase each other wherever they cross: there the frame is an
  XOR too, with a mask made per pixel as "what is there" XOR "the
  accent", so it shows in the accent colour and still composes with the
  outline in any order. It comes down inside the input handler on the
  release, ahead of Intuition, which moves the window on that very
  event. A frame taken down after that inverts pixels the move has just
  repainted.
- **A silent exit is a defect in itself.** The frame did not show for a
  reason that never reached the log; once the exit spoke, the cause
  took one try to find.
- **Wanderer needs fresh damage after a resize.** Its icon list treats a
  size change as `UPDATE_RESIZE` and redraws only newly gained areas. Zune
  can therefore clear layer damage from an older area without painting it,
  leaving that area black even though `LAYERREFRESH` was raised and cleared.
  The AROS-only placement path now waits for the requested box to remain
  stable and for refresh activity to become quiet. It then opens and closes
  an unpainted borderless `SIMPLE_REFRESH` window over the visible drawer
  box with `LAYERS_NOBACKFILL`. Closing that cover creates fresh damage at a
  steady size, so Zune takes the full damage redraw path. The workaround is
  restricted to windows owned by the Wanderer task; applying it to consoles
  would expose their separate failure to repaint uncovered pixels. Ten
  repeated left/right placements in AROS One, including drawers starting
  beyond either screen edge, finished without a black 40 by 40 pixel area.
  The proper system-side fix remains in Wanderer's icon list: its resize
  update must also honor existing layer damage in the old area.

**2.7, a pointer that may not leave the screen (2026-09-08).** MorphOS
as delivered keeps a dragged window inside the screen, and Intuition
then pins the pointer where it grabbed the title bar: the pointer never
touches the edge, so nothing snapped without Control held. AROS has the
same switch (IControl, "offscreen move", on by default; with it off
`rom/intuition/windowclasses.c` sizes the mouse bounds so the pointer
cannot move either); AmigaOS 4 lets a window leave the screen. Changing
the preference from a commodity was not an option, it is the user's and
the call is private. Instead the input handler now sums the mouse's own
travel, `ESnap_FeedMotion` (appended, 2.7) hands it to the library
before every `ESnap_FeedInput`, and the engine treats a pointer that
stands still while the travel keeps pushing against an edge the window
is flush with as being on that edge, after `push_px` (24) of it. A
frontend that never calls FeedMotion gets the 2.6 behaviour; the guide
still names the switch for whoever prefers it.

**The system's own setting, from EdgeSnap's preferences (0.41,
2026-10-01).** The push answers, but a window that may go past the edge
answers better: the zones need two pushes at once for a bottom corner,
and on real hardware a push could flicker (until 2.21, below). So the
preferences program on
all three systems now shows the system's setting, in a section named
after the system so that nobody takes it for one of ours, and writes
it where the system keeps it, that one bit and nothing else of the
user's file (`core/offscreen.c`, host-tested against files the systems
wrote; `prefs/offscreen_sys.c` around it):

- MorphOS: `ENV:Sys/icontrol.conf`, a text file whose first line is
  `Flags=0x...`; IControl's "allow positioning beyond the screen
  limits" is 0x4000. Not in the SDK: read off two files a user saved
  with the choice either way, one digit apart. MorphOS does not install
  the file; a machine where IControl was never saved runs on built-in
  defaults, and gets what 3.20's IControl writes from them (captured in
  the VM by moving the file aside and saving). MorphOS watches the
  file: written from outside, it takes effect at once (window dragged
  to the left edge: stopped at 0 with the bit clear, went on to -210
  with it set, no restart).
- AROS: `ENV:SYS/icontrol.prefs`, IFF with an ICTL chunk;
  `ICF_OFFSCREENLAYERS` is bit 28 of `ic_Flags` (bit 15 there is 3D
  menus). The chunk is `sizeof(struct IControlPrefs)`, 36 bytes on
  x86_64 where the structure is padded, and the editor loads no other
  size. On as delivered; also taken up at once.
- AmigaOS 4: `ENV:Sys/gui.prefs`, the GUI editor's file: one "GUI "
  chunk with struct GUIPrefs (7484 bytes on 4.1 Final Edition) and the
  IControl chunk AmigaOS 4 keeps in the same file; off-screen dragging
  is `GF_SCREENOFFSDRAGGING`, 0x20 of `gp_ScreenFlags`. On as
  delivered, but a user of the first releases had it off and could not
  use EdgeSnap until they found it (that was before the push). IPrefs
  applies the file when it is written. The SDK says that only IPrefs
  may set GUI attributes globally, so EdgeSnap writes the file and
  never calls SetGUIAttrs; a machine without the file is not written
  for, since it holds the system's whole look. Every GUI chunk gets the
  bit, so that no screen keeps the other answer.

Changing the user's preference from the commodity is still not done.
What changed is who asks: the box in the preferences window, at the
user's hand, and the first installation on MorphOS, which chooses it
once and says so on a page of its own. An update never touches it:
whoever turned it back meant it. The push stays for whoever does.

**2.21, the push under a real hand (2026-10-06).** The push of 2.7 was
right under emulation and wrong under a hand. On real MorphOS hardware,
with the setting off and the corners as they come, the window stopped
at the edge and no frame came. The mouse's travel did arrive (the
ctrl alt d dump counted 949 RAWMOUSE events and no absolute ones); the
engine threw it away. It started an axis over at every motion step
without travel on that axis, and a hand mixes the two axes all the
time, so the count went back to nothing long before it reached 24.
Emulation sends clean steps, one axis at a time, which is why it never
showed. Now, per axis (`es_push_axis()` in `core/engine.c`):

- a step without travel on the axis changes nothing; only the pointer
  moving on the axis, which means it is free, starts over;
- travel towards a side the window is not flush with builds nothing;
- until the wall is reached, travel on the other axis wears the count
  down by half of itself: a drift riding along a push never adds up to
  a wall, so no corner by accident, while a push into a corner steeper
  than one in two gets there;
- once at the wall the axis stays there until the pointer is free or
  has pushed back half the way, so the zone no longer comes and goes
  under a shaking hand.

The host tests replay the hand: horizontal steps alternating with
vertical-only ones, a drift of one in three and one in nine under a
push, a shake at the wall, a diagonal into a corner. The 2.20 engine
fails exactly those. On the same machine with 2.21 the frame came up
regularly, the title bar grabbed far from its end, and a bottom corner
came straight from a diagonal push. No vector changes; the revision
moves because the behaviour does.

**2.22, docks down the side (2026-10-08).** A user wrote that vertical
docks were not detected, and that margins set by hand were the way
round it. The ctrl alt d dump of the author's own MorphOS machine
already showed it: an Ambient panel of three icons down the right
edge, 48x156 at 1872,205 on a 1920x1080 screen, marked no-reserve.
156 lines are 14.4% of 1080, under the 15% of its edge a panel had to
cover, a rule meant to keep corner widgets out. A dock is made of
icons, and icons keep their size on any screen, so the share was the
wrong yardstick for it, and the larger the screen the more docks it
missed. A strip standing along a side edge now counts as a bar also
when it is at least twice as tall as it is wide (`ES_PANEL_MIN_ASPECT`
in `core/panels.h`); one icon with its handle, or anything less than
twice as tall, still does not. A strip lying along the top or the
bottom keeps the share alone: thin and long is also the shape of a
tooltip, a label or a notification, and those run across the screen,
not down it. The price is that a short dock lying along the bottom,
three icons or so, is still missed; nobody has reported one. The host
tests carry the field case and fail on 2.21. No vector changes; the
revision moves because the behaviour does.

**2.23, panels kept at the back (2026-10-08).** The user who reported
the vertical docks then sent a dump, and it told another story: their
dock down the right edge, 48x540 at 1630,23 on a 1680x1050 screen,
said "skip:flags". It was long enough for any rule; it never reached
one. Its flags carried WFLG_BACKDROP: Ambient can keep a panel behind
the windows, and the glue refused every backdrop window before
looking at its shape, a filter there since the first dock code with no
field case behind it, meant for the desktop's own backdrop window. That
window covers the whole screen (Ambient 0,24 1680x1026, the Workbench
on AmigaOS 4, Wanderer on AROS) and fails the thickness rule anyway, so
the glue now refuses only a drag bar or a size gadget, in the usable
area, in ESWI_PANEL and in the commodity's dump alike. A second
preview has to be 2.23, not a second 2.22: the Installer's copylib
replaces only an older library. No vector changes.

**AROS aarch64, the Raspberry Pi (2026-10-10).** The third AROS lane
asked nothing of the code. The same sources and the same
`library/aros/edgesnap.conf` build on the bench with the aarch64-aros
cross toolchain (GCC 6.5.0), whose driver already knows the raspi
SDK and whose collect-aros marks the binaries as AROS ones, so the
link needs none of the x86_64 lane's objcopy and OS/ABI byte. Two
compiler flags are the platform's: `-ffixed-x18`, because x18 belongs
to the system, and `-fno-common`, because the loader refuses COMMON
symbols and GCC 6 makes a tentative definition COMMON. Plain `char` is
unsigned there, as on PowerPC, and the core already reads characters as
`unsigned char` (the host tests pass with `-funsigned-char`). On a
Raspberry Pi 400 the first build ran whole: library, commodity from
WBStartup, preferences, `esnaptest` to the end, snapping by hotkey and
by drag. It ships as an archive of its own, and `Install` tells the two
AROS processors apart by exec.library's version string
("exec.library raspi-aarch64 51.9"), stopping with an explanation when
the archive holds the other processor's build.

**Installing on AROS without the Installer (2026-10-10).** The Pi 400's
image carries AROS's own Installer, 43.3 of 2004: `copyfiles`,
`copylib` and `protect` are each an "Unimplemented command" in it, and
it hands a variable's value on with its first and last characters cut
off, so the archive guard read "arch64/edgesnap.librar" and aborted.
The research of August ("AROS ships InstallerLG") holds for AROS One,
which has InstallerLG 44.10, and for the AROS builds of October, which
have an Installer 44.10, not for the images before them. `Install` in
the AROS archives, a Shell script run by IconX, therefore installs
EdgeSnap itself: on aarch64 always (one way, the one tried on the
Pi 400), on x86_64 when the Installer it finds carries those words. It
puts the same files in the same places as `Install.script` on AROS,
after one requester. Three rules of the AROS Shell shaped it: a command
receives at most 256 characters of arguments (a longer requester text
failed, and the script ended with nothing on screen), a variable name
is letters and digits only, and a command failing at 10 or more ends
the script unless FailAt says otherwise. `make-release.sh` measures
the arguments of every line.

**AROS i386, ABI v0 (2026-10-15).** The decision of 0.3, x86_64 only,
fell to a reason it did not have then: the tools were already there.
The alt-abiv0 cross compiler (GCC 6.5.0, built for macOS) and AROS One
x86's SDK, on the Mac for a sibling project, build the same sources as
the other AROS lanes with no change to the code; 32-bit pointers were
never the question, 64-bit ones were. The compiler's default sysroot,
a build of alt-abiv0, lacks libexec, libdos and the rest, so
`Makefile.aros-i386` names the SDK with `--sysroot`; genmodule is the
alt-abiv0 one, built for macOS, and its headers are the SDK's. On AROS
One x86 under emulation `esnaptest` ran to the end, hotkeys and the
preferences worked, `Install` installed it and EdgeSnap came up from
WBStartup after a reboot. AROS One x86 has InstallerLG in C: but the
43.3 Installer in SYS:Utilities, so on i386, as on aarch64, `Install`
always installs by itself; `Avail FLUSH` works there. The archive
joined 0.42 on its own, and from 0.43 the four go out together.

**Where 0.3 stands (2026-09-06).** The prepared release includes the
AROS x86_64 ABIv11 lane, library API 2.6 on all three systems, the
window-size and drag-press fixes, Wanderer repaint handling and the
AROS seam redraw fix. A fresh AROS One 1.3 installation with DualPNG
icons passed ten left/right hotkey pairs and ten drag pairs, including
overlap and off-screen starts, without a persistent black 40 by 40
pixel area; an uncover-only control passed too. The requested current
AROS trunk paths are unchanged from the May checkout. AmigaOS 4.1 and
MorphOS 3.20 passed the native upgrade, gestures, seam/pair-fill, live
preferences, complete API 2.5/2.6 client and automatic-startup checks
under emulation. The PPC hotkey path now waits for the window change
before synchronizing the seam. Two things stay open: the real-hardware
AROS report, which these results do not explain, and stale pixels in
the unpainted seam handle of AmigaOS 4 and MorphOS after an overlapping
window closes, also reproduced with the original 0.2 and seen on real
hardware and in both VMs by the author (2026-09-07). A third, reported
on 2026-09-07 from VirtualBox on the NVIDIA Nouveau driver, where the
log said "pixel reads not trusted": thin traces of the preview frame
stayed on the desktop after every drag. The cause was in the fallback
itself: after the first pass had painted the accent and the read-back
had failed, "taking the accent off" wrote back what the driver had
returned, which on such a driver is garbage, and the plain inversion
then went on and off over pixels already ruined. The fix probes the
reads before anything irreversible is written: a strip is inverted,
read, inverted back and read again, and only reads that are each
other's inverse in every colour byte are trusted; otherwise the frame
and the seam line use nothing but COMPLEMENT, which the second pass
undoes bit for bit. Verified in the VM on both paths (the plain one
forced with EDGESNAP_FRAME_PLAIN in ENV, a test hook); the driver that
showed it has not confirmed yet. No release has been published as part
of this verification.

### 0.4 - candidates

- **The seam handle gives its damage back (done, 2026-09-09).** The
  handle is a window that paints nothing: whatever covered it and went
  away left ITS pixels in our layer, and with `WFLG_NOCAREREFRESH` the
  refresh message never came, so they stayed for as long as the pair
  existed. It now takes `IDCMP_REFRESHWINDOW`, acknowledges the damage
  and closes and reopens itself, which hands the strip back to the two
  windows underneath: they own those pixels and repaint them. Never
  during a drag, because closing a window under a held button froze
  AROS once. Verified in the AmigaOS 4 and MorphOS VMs, zero pixels
  changed by a cover and uncover, and on real MorphOS hardware.

- **A width cycle on the side hotkeys (done, 2026-09-09).** Asking for
  the same side again gives two thirds, then one third, then a half:
  the cheapest way to reach a third without inventing zones, gestures
  or a popup, and what Magnet and Rectangle taught their users to
  expect. It lives in the geometry (`es_zone_rect_step`) and in the
  registry, which now remembers which step a window took; the drag path
  never cycles, because a drag to the edge it already occupies means
  "put it back", not "narrow it". A cycled width is the user's explicit
  choice, so the pair fill leaves it alone. `CYCLESIZES` switches it off.
  The library revision moved to 8 with it: the behaviour of an existing
  call changed, and the first test on real hardware failed only because
  the old library was still resident and nothing said so. A library
  whose behaviour moves must say a different number.

- **The centre, on a hotkey (done, 2026-09-17).** `ctrl alt c` puts the
  active window in the middle of the usable area at the size it has.
  Nothing in the word says how big a window should be, so the centre
  invents no size: it keeps the window's own, cuts it down when it is
  larger than the area, and lets the window's own limits win over both,
  which is how a window that cannot be that narrow ends up centred and
  sticking out. It is a zone (`ES_ZONE_CENTRE`) and not a special case
  in the commodity, so the registry puts it back like any other snap and
  a client can ask for it; the width cycle and the pair fill both step
  aside, because the middle is not an edge: there is no "the same side
  again" to cycle with and no opposite number to share with. Library
  revision 9: SnapWindow now takes a value an older library refuses, and
  a machine must be able to say which of the two it is running.

- **A selector on a hotkey (first cut done, 2026-09-18).** The macOS
  tiling menu a tester posted (2026-09-06) puts the choices in front
  of the pointer. `ctrl alt z` opens a palette under the pointer (it
  was `ctrl alt space` until real MorphOS hardware showed that
  combination taken: MorphOS switches keymaps on it when more than one
  is set up, and got the first press every time; z as in Windows'
  Win+Z, which opens the same kind of picker)
  that is the map of the screen: nine cells in three rows, each where
  the window would go, the corners in the corners, the halves at the
  sides, maximise at the top in the middle (the top edge maximises in
  a drag too), the centre in the middle and "put it back" at the
  bottom, under it, where the cursor-down hotkey lives. Each cell
  shows a miniature of its zone drawn by the same geometry that places
  the window, so the picture cannot lie. Mouse or cursor keys and
  Return; Esc, the right button, the hotkey again or any other window
  taking the keyboard closes it. Plain Intuition and graphics.library,
  so it is one window on all three systems and no toolkit is involved;
  the choice goes through the calls the hotkeys use, and the window it
  acts on is held by serial, because a window may go away while the
  palette is up and the library is the one that knows. A choice is
  taken on the button's release, never on its press: closing a window
  under a held button froze AROS once. What is not in it yet: the
  arrangements that place several windows at once, `PlaceWindowsA`
  already has them, the palette does not; a second row for them is the
  natural next step once the first one has been used for a while.

- **Animated snap (done, library 2.13, 2026-09-21; on by default from
  2.15, 2026-09-23, after the real-hardware judgement).** `ANIMATE` in
  the settings table and `ES_OPT_Animate` for a client that wants to
  set it. On a real MorphOS machine the first cut showed two things the
  emulator had hidden: a window that grew jumped instead of gliding,
  because a ChangeWindowBox that arrives while the previous one is
  pending can be folded into it, and eight boxes felt slow, because
  each waits for the application's redraw. So 2.14 waits for Intuition
  to take every box and uses three to five of them, and with that the
  glide was judged good enough to be the default. 2.17 waits longer
  for the first box of every glide, because the first programmatic
  resize after MorphOS has started is slow and was being folded. A
  heavy application window (a large MUI window, 2026-09-25) can still
  jump at its first snap, while it builds its layout for a new size,
  and glide from then on: left that way on purpose, since waiting for
  it would show a pause before the motion, and a jump is the honest
  answer to an expensive redraw. The
  shape lives in `core/zones.c` so the host tests can hold it: four to
  eight boxes, eased out, a whole glide inside a fifth of a second,
  and `es_glide_steps()` returns 0 for a move too short to read as
  motion or a window too large to redraw that many times. The library
  takes it only for a snap and for putting a window back: a client
  that places windows wants them placed, not shown moving. A covered
  window is raised before it glides, and the last box on the way is
  what the AROS repaint dance is told about, since after a glide the
  window is no longer where it started. On AROS a window that sticks
  out of the screen, or is going to, does not glide (2026-12-22): on
  AArch64 a frame redrawn at a negative origin brings input.device
  down (graphics.library passes the source offset as a WORD, the
  cybergraphics hooks read a LONG), and a drag to the left edge ends
  exactly there. For the same reason `esb_change_box()` moves such a
  window onto the screen before it changes its size. So on AROS a
  dragged snap usually jumps, while hotkeys and restores glide. The
  rule can go once the AROS releases in use carry the fix. What remains is the
  measurement the entry below asked for: on emulation it looks right,
  and emulation is not where the redraw cost lives.
  The original entry, kept because the reasoning still stands:
  the window glides into its zone
  instead of jumping. Recorded here so it is neither forgotten nor
  promised. It arrived sideways: someone on Discord (2026-08-30) asked
  for wobbly windows, which is out of scope (below), but the wish under
  the joke is that the desktop feel alive, and that part is reachable.
  It is within our powers because it is repeated ChangeWindowBox and
  intercepts nobody's rendering. The open question is cost: every step
  forces the application to redraw itself, so on real hardware with a
  large window it may well look worse than the honest jump. Measure
  before offering it, and ship it switched off unless it is clearly
  better.
  Behind a setting that ships switched off - one row in the shared
  settings table, so both preference windows and the manual get it for
  free - and measured on real hardware, because in emulation the redraw
  cost is not the real one.

- **A snapped window dragged away gets its size back (done, library
  2.24, 2026-10-19).** A MorphOS user asked for it, expecting it from
  Windows: a maximised window pulled down by its title bar comes back
  at its old size, under the pointer. The snap registry was meant for
  this from the start and it was never built: up to 2.23 a release
  outside every zone did nothing, and the restore hotkey then refused
  the entry, the window having moved beyond the slack, so the old size
  was lost. Now a window drag let go outside every zone, a zone
  switched off in `ZONES` included, gives the window the box it had
  before its first snap, under the pointer:
  the pointer keeps its share of the bar's width and its depth into
  the bar, and the box is kept inside the usable area, docks, margins
  and the window's own limits included.

  It happens at the release, not during the drag as on Windows:
  AmigaOS 4 holds another program's window operations until the button
  is up (see "The preview frame on AmigaOS 4"), and AROS drags an
  outline and moves the window only then. The engine reports the
  gesture and nothing more, `do_drop` from `es_engine_release` with the
  box and pointer the drag began from, its threshold, a box and pointer
  locating the grab, and the last motion's pointer; the registry decides
  and consumes the entry (`es_registry_drag_out`); the box is
  `es_unsnap_rect`, next to
  `es_centre_rect`; the library body does what needs the system.

  The conditions: the window was snapped to a zone (halves, quarters,
  maximise, centre, a cycled width; never a client's placement,
  `ES_ZONE_RECT`); it had the snapped size when the drag began and
  still has it after the drop; the pointer at the decision is at least
  `DRAGMINPX` from its start in either axis; it is not excluded, and it
  is in no layout group, locked or not; the bypass key is not held as
  the button comes up; and `DRAGRESTORE` is on, as it comes.
  A refusal leaves the registry as it was. A drag brought back within
  the pointer threshold does nothing and keeps its entry; the restore
  hotkey retains its own geometry check. I use the engine's threshold
  here, 4 pixels as it comes, not the registry's 16-pixel allowance for
  rounded sizes. A 5-pixel pull of a maximised window therefore restores
  it, while a 3-pixel pull never becomes a drag. The registry compares
  only the starting and final sizes with the snapped size, with that
  same rounding allowance, not their positions. So a snapped window
  moved once with the bypass key held, or while the setting was off,
  gets its old size at its next plain drag; I think that is right.

  The press carries the box of the window that was active at it
  (`es_engine_press_on`). On AmigaOS 4 and MorphOS a window pulled down
  fast can stand 30 pixels lower at the first motion than at the press,
  and judged from that box a press on its title bar looked like a press
  below it: the drag still started, the window having moved, but not
  as a drag by the bar. Where the pressed window becomes active a beat
  after the press (AROS) the press names the window before it, and the
  engine judges as it always did.

  From 2.25 I also accept a drag whose window moved from where it was
  first seen while the pointer was dragged, even if the press was
  judged off the bar. The press is sampled when the task handles it,
  and a pointer ahead of a lagging window, or a window activated late,
  can make that judgement wrong. For this case I take the grab from
  the latest motion's box and pointer, sampled together: the lag is
  smallest as the pointer slows before the release. I keep the start
  box separate (`drop_start`) for the wait, the size check and the
  placement decision. I keep the gesture's starting pointer separate
  from this later grab too: it is the `base_mx/my` the engine used to
  recognise the drag, or the first motion's pointer if the press was
  unknown. Measuring from the latest grab would lose that travel.
  AROS's outline drag still uses the bar press and its original grab.
  A body drag or a right/bottom resize that never moves the box offers
  no drop. A left/top resize can offer one, but the registry refuses
  its changed size and keeps the entry.

  Snapping does not change: the host tests drive the same drags, live
  and outline, into every kind of zone and into none, through both
  kinds of press, and compare every action.

  When a full-height window is kept on screen, its box may never move
  down, however far the pointer travels. If the box is still within
  the drag threshold of its start while the pointer is not, I place
  the restored window under the pointer read in the same sample as
  that live box. Where the box did follow the drag, I keep its grab
  offset instead: a pointer read after release can have gone anywhere
  a fling took it, but the box stays where the drag left it.

  The decision needs the window where the drop left it, so the library
  waits for it, in the caller's task and holding no lock: it looks at
  the window until it has left the box the drag began from, ten ticks
  at most. In the AROS sources the drag bar answers the release with
  `GMR_NOREUSE` (`rom/intuition/windowclasses.c`), `GM_GOINACTIVE`
  follows in the same event (`inputhandler_support.c`), and the drag
  bar's `GM_GOINACTIVE` makes the outline's final `MoveWindow`, which
  `DoASyncAction` runs at once when called from the input.device task
  (`movewindow.c`, `inputhandler_actions.c`): the drop has landed
  before our task, at priority 0, runs. A `ChangeWindowBox` of ours is
  queued, and the queue is not handled while a drag or size gadget is
  active (`HandleIntuiActions`), so nothing we ask for can be overtaken
  by the drop. The wait is for AmigaOS 4 in its ghost and outline
  modes, whose drop cannot be seen from outside, and for an AROS on
  several cores. A window whose box never moves waits the whole fifth
  of a second; the pointer's travel then decides whether it restores.
  A drag put back within the pointer threshold is left alone. The
  restore glides as the restore hotkey does, `ANIMATE` and all, and
  raises nothing: a drag never changes depth on the Amiga.

  No vector: one tag, `ES_OPT_DragRestore`, and one row in the settings
  table, from which the preference windows and the manual take it. The
  report of `ESnap_FeedInput` does not grow, so it does not say that a
  window got its size back; `ESnap_QueryWindow` answers `ES_ZONE_NONE`
  for it afterwards. The host tests are in `core/zones_test.c`
  (`es_unsnap_rect`), `core/registry_test.c` (`es_registry_drag_out`)
  and `core/engine_test.c` (`do_drop`, `es_engine_press_on`);
  `esnaptest D` and `DL` give a window to drag away by hand or by a
  script.

### 0.5

- **Keys the user can change.** On real MorphOS hardware the keymap
  switch took `ctrl alt space`, the selector's first key, before it
  could reach EdgeSnap. I changed the default to `ctrl alt z`, but
  another fixed key would only postpone the same problem. Each action
  now takes an Exchange input description from the preferences file,
  Shell arguments or icon tooltypes, with the current eight keys as
  defaults. `none`, `off` or an empty window field leaves a key unset.
  The portable parser checks length, printable ASCII and surrounding
  quotes; `ParseIX` judges the system's syntax. The windows refuse a
  bad description or two actions with the same parsed key, and the
  commodity skips and reports either, so one bad key cannot stop it.
  The judge is not the same everywhere: AmigaOS 4 and MorphOS refuse
  `ctrl alt nonsense`, while AROS's `ParseIX` takes the first letter
  of a word it does not know and reads it as `ctrl alt n`
  (`workbench/libs/commodities/parseix.c`). I leave that to the
  system: a key it accepts is a key it will deliver.

- **Frontend storage, the same vocabulary.** I keep the thirteen key
  buffers in `ESHotkeys`, outside `ESConfig`. The library copies an
  `ESConfig` onto the caller's stack in `esb_set_options`; putting the
  keys there would charge every client nearly a kilobyte of stack
  and string handling for something it never uses. `es_prefs_set`,
  `es_prefs_line` and `es_prefs_write` handle both structures;
  `es_config_set`, `es_config_line` and `es_config_write` keep their
  configuration-only vocabulary and output. The table has a text
  kind, `ES_SET_KEY`, with `es_setting_text` and
  `es_setting_apply_text`, alongside the integer accessors. Both doors
  use the parser's validation. No library change or revision.

- **Two pages from the table.** Two extra help lines had already made
  the Zune window 735 pixels tall on a 768-pixel AROS One screen.
  I give every table row a page as well as a group: Snapping and
  Hotkeys become a ReAction clicktab with a page group, or a MUI/Zune
  Register. The system's off-screen switch stays after the last group
  on Snapping; Save, Use and Cancel stay below the pages. The width
  cycle moves beside the side keys on Hotkeys. The manual takes the
  same page and group headings.

- **Corners and opening the preferences.** I give the four quarters
  direct key actions, unset as they come, through the existing
  `ESnap_SnapWindow` zones and the same after-snap path as the halves.
  Exchange's Show, `CX_POPKEY` (also `POPKEY`, unset by default) and
  the ARexx port's `PREFS` call one `spike_open_prefs(void)`. It checks
  that `SYS:Prefs/EdgeSnap` is there, which an asynchronous start could
  not report, and starts it through `SystemTags` with `SYS_Asynch`,
  NIL: for input and output and a 64 KB stack, without waiting.
  MUI's SingleTask/DoubleStart brings an existing window forward;
  ReAction publishes a named port and a second instance signals it
  under `Forbid`. Hide does nothing to another program's window.

  On AROS the window has been part of the commodity since the version
  after 0.62, asked for by an AROS developer when EdgeSnap was proposed
  for contrib: there Exchange's Show opens a commodity's own window.
  `prefs/morphos/edgesnap_prefs.c` is linked in with `ES_PREFS_BUILTIN`,
  behind the three calls of `prefs/prefs_window.h`. The window runs in a
  process of its own, not in the commodity's event loop. In the loop it
  worked until a gadget had the focus: pressing another window's title
  bar takes the focus away, Zune redraws the gadget, and AROS holds the
  layers from that press to the release, so the commodity's task waited
  through the whole drag and the window did not snap (x86_64, nightly of
  2026-12-15). Ctrl-F brings the window to the front, Ctrl-C closes it,
  and the process clears its own pointer under `Forbid` as the last thing
  it does, so the program never leaves before it. A message (About, a
  refused hotkey) is one more window of the application instead of
  `MUI_RequestA`, which would keep Exchange's Remove and the installer
  waiting for an answer.

- **An ARexx port, `EDGESNAP`.** The 1.0 stage asks for a second real
  client, and a port is the Amiga's own: a script, a dock button or a
  file manager can now do what the hotkeys do. `SNAP` (the zones by
  name, `CENTRE` included), `RESTORE`, `QUERY` (the zone as a word in
  RESULT), `SELECT`, `PREFS`, `ENABLE`, `DISABLE`, `VERSION`, `HELP`
  and `QUIT`, with a template each read by `ReadArgs`, as a Shell
  command reads its own. Without `TITLE` a command acts on the active
  window, which is the Shell's own when the line comes from one, so
  `TITLE` names another with an AmigaDOS pattern, screens from the
  front. Nothing new happens in the port: it calls what the hotkeys
  call, and the library checks the window as it does for them. The
  codes are ARexx's: 0, 5 for a refusal, 10 for a word it does not
  know; the secondary result stays 0 (below). Without
  rexxsyslib.library there is no port and nothing else changes. On
  MorphOS the system's rexxsyslib is a reimplementation without an
  interpreter: its `CreateRexxMsg()` leaves the message without the
  name `IsRexxMsg()` looks for, so that answered no for every command
  (VM, 2026-10-20). A message as long as a RexxMsg whose action is a
  command counts as one too. On AROS One the interpreter is
  `SYS:Rexxc/RX`, not in the Shell's path; its trace shows the codes
  (`+++ RC=10 +++`) but the variable RC came back empty, or holding
  the RESULT text, after every command to the port. Zune's own
  application ports answer the same way as this one
  (`workbench/libs/muimaster/classes/application.c`), so I take it as
  that interpreter's reading of the reply, not as ours to change; it
  is also why a refusal carries no number in the secondary result,
  which that interpreter read like a string.

- **Live keys without a gap in mouse input.** On a reload I remove
  and rebuild the key filters, leaving the broker and its CxCustom
  active so a button release cannot be lost during a drag. Removal
  uses commodities.library's serialisation with its input handler.
  Shell arguments and tooltypes are reapplied after the file just as
  at startup. The startup and reload messages list the keys in force,
  skipped keys as none. Closing the selector on its own hotkey still
  uses `HK_SELECT`, independent of the chosen key code. Host checks
  cover the vocabulary; the five target builds and runtime behaviour
  still need their own checks.

### After 0.5

**2.26, the push becomes a setting (2026-10-27).** A user on AmigaOS 4
with screen edge resistance set in the GUI preferences (GitHub issue
3, an X5000) asked for a way to lay a window against an edge without a
snap. The resistance holds the window at the edge for a while, so the
pointer stops where it has the title bar and the push of 2.7 counts
the mouse's travel: after 24 pixels of it the zone came up, though all
the user wanted was the window flush with the edge. The push was a
constant of the engine. It is now `PUSHPX`, "Push against an edge" in
Sensitivity, 0 to 200, 24 as it comes; 0 turns it off, and a window
then snaps only when the pointer itself reaches the edge, on AmigaOS 4
after the window has gone past the resistance. The library takes it
as `ES_OPT_PushPx` (2.26). An older library ignores the tag, as it
does any it does not know, and keeps 24; the commodity says so at
startup when the setting is not 24. Nothing reads the system's
resistance: the user chooses, as with the off-screen switch, and on
MorphOS as delivered, where windows may not leave the screen, 0 would
leave only the hotkeys, which the guide says. Checked in the AmigaOS
4.1 Final Edition VM, whose Workbench screen came with a resistance of
75 (`GUIA_OffScreenResistance`): with 24 the Shell stopped at the left
edge and snapped to the left half; with 0 it stayed flush and kept its
size; pushed on past the resistance it went over the edge, the pointer
reached it and it snapped. The preferences window shows the setting
and writes it.

**0.54, a third page (2026-11-14).** On a Pi-Top with piAROS at
1366x768 the Snapping page ran past the bottom of the screen, and Save,
Use and Cancel with it; in QEMU at 1024x768 the 0.53 window was 768
pixels tall and cut off. Docks, Margins and the system's off-screen
switch move to a page of their own, Screen, which every frontend builds
from the same table: a row's page decides where it goes, and the
system section follows the page named Screen. The window is between a
quarter and a third shorter: on AROS One at 1024x768 it went from 735
to 547 pixels, in QEMU with piAROS from 768 to 619, on AmigaOS 4 from
786 to 569 and on MorphOS from 838 to 630, with Hotkeys now the tallest
page. MUI remembers a window's size by its id, so a MorphOS window
opened before at the old size keeps it until it is made smaller.

**0.55, the icon Expose shows and the short screen (2026-11-28).** A
MorphOS user saw EdgeSnap in Expose (Amiga-Tab) with the default tool
icon. Expose 1.13 lists every running program, each with the icon of
its own file, and keeps what it learnt in `ENV:sys/ExposeDB.json`
(EdgeSnap is `APP:EdgeSnap` there; a MUI program goes by its base name). The
preferences, MUI and without `MUIA_Application_DiskObject`, showed
their icon all the same, from `SYS:Prefs/EdgeSnap.info`; the
commodity in `C:` had none beside it. With `mos/EdgeSnap.info` copied
to `C:EdgeSnap.info` by hand Expose showed it at once, nothing
restarted, and the installer now copies it on MorphOS as on AROS.
Started from the Shell the commodity reads no tooltypes, so the icon
changes nothing else. The preferences hand MUI their own icon too, for
iconification, found under the name they were started by.

On a screen under 720 lines the MUI window (547 to 630 pixels) cannot
fit, and there every page sits in a Scrollgroup and the window asks
for 90% of the screen's height, without its id on MorphOS, since a
size remembered on a taller screen won over that. On AmigaOS 4 the
same through `virtual.gadget` gave a window of 272x177 until it was
sized from `LayoutLimits()`, and then a click on a tab no longer
changed the page, handed to `page.gadget` directly or inside a layout;
the ReAction window stays as it was, 569 pixels, which an 800x600
screen still holds.

### 2.5 - what a tiling client asked for first

The first client beyond the commodity announced itself on 2026-09-04: a
tiling policy for AROS x86_64, i3/Hyprland style, that would rather
build on the library than duplicate the Intuition plumbing. Its author
wrote the calls a tiler needs in the order it would use them (issue
#2), and the first three are appended as revision 2.5 on all three
systems:

- `ESnap_QueryWindows` and `ESnap_QueryGeneration`: the windows as the
  library sees them, with geometry, limits and flags, and a counter
  that moves when the picture has. The library sees no window open or
  close, it validates per call, so the counter is a hash of the window
  lists taken when asked; a signal-based notify can come later.
- `ESnap_PlaceWindow`: an arbitrary rectangle with the contract of
  `SnapWindow`, anchored to the edge of the rectangle that touches the
  usable area when the window's limits bite. `ES_ZONE_RECT` names what
  it places.
- `ESnap_PlaceWindowsA`: a whole layout in one call, one result per
  entry, ordered shrinking first and growing last. Ordered, not atomic:
  `ChangeWindowBox` is a request per window.

Window serials came next, as revision 2.6: every window the library
observes gets a number that is never reused, told apart at the same
address by its layer and retired when a full walk no longer finds it;
`ESnap_QueryWindowSerial` and `ESnap_FindWindow` are the two calls, and
the one case the library cannot see is written in the header. Groups
that keep state for a whole session need that identity before they
need anything else.

What follows in that list (work areas, groups, divider tokens, client
roles) is the section below, designed in the issue with a real client
on the other side.

Item 9, gaps and margins per group, came as revision 2.20
(2026-10-02). `ESnap_SetGroupOptionsA` keeps an inner gap and four
outer margins with the group, and `ES_PF_CELL` asks `PlaceWindow` and
`PlaceWindowsA` to take them off a cell: a side at the edge of the
usable area gives up the margin there, a side shared with another cell
half the gap, the odd pixel going to the right or bottom side. So the
tiler computes cells that tile the area exactly, and the room between
them is the library's to keep the same everywhere; a window's size
limits are fitted against the area less the margins, so one that has
to grow still keeps to its margin. The arithmetic is `es_cell_rect` in
`core/zones.c`, host-tested; esnaptest places its own window in a half
cell and finds it where it should be, on all three systems.

Item 6, divider tokens per group, came as revision 2.24 (2026-10-16).
`ESnap_QueryDividers` lists the seams between the windows of a group,
each with a token, its limits, the gap it keeps and the first window
of each side by serial; `ESnap_MoveDividerT` moves the seam a token
names, and only its windows; `ESnap_QueryDividerWindows` gives the
serials of all of them. A token names windows, not a line: the seam is
rebuilt from exactly those windows (`es_seam_by_refs` in
`core/gutter.c`), so a drag cannot slide over to a seam nobody
grabbed, and once they stop being that seam the token is retired and
its value never comes back. The seams are found from the boxes
EdgeSnap last put the windows in, not from where they stand, because
`ChangeWindowBox` is asynchronous and a tiler asks right after it
places; a window EdgeSnap asked to move in the last two seconds is
never taken for one moved by hand, whatever box it shows on its way.

The same revision makes true what the header has said since 2.20: up
to 2.23 a seam found its windows through the snap registry alone,
closed a gap of up to twelve pixels when dragged and was not found
across a wider one. Now `es_seams_find` finds a group's seams across
the group's gap and `es_gutter_apply` keeps it. Where the gap is wider
than the strip a frontend asks for, the strip is the gap itself: a
handle of ten pixels in the middle of a gap of twenty lit up under a
pointer it could not be grabbed by, and a press beside it went to
whatever lay behind the space (found in the AmigaOS 4 VM). The calls
of 2.2 and 2.3 take in the groups as well, on the front screen only;
they never offer a seam of a group locked for the caller, and
`MoveDividerAt` follows the seam `QueryDividerAt` last reported to its
task rather than whatever seam lies nearest the line. A seam's
position can lie outside its limits where a window's own size limits
kept it from filling its cell, so the commodity moves nothing on a
click without a drag, sends and draws the position clamped, handles a
seam only on the front screen, and passes the focus by the seam it
finds under the pointer after the release. The geometry is host-tested
in `core/gutter_test.c`, the token table and the walk that decides
whether a point of a seam is covered in `core/divtokens_test.c`;
esnaptest drives the three calls on windows of its own, and from a
second task, which a locked group refuses.

### Before the ABI freeze

Four structural changes. Each one moves a public signature, which is why
1.0 cannot come first.

1. **Per work area, not per Screen.** MorphOS 3.20 lets the Workbench
   screen span several displays, so `ESnap_QueryScreenArea(struct Screen
   *)` no longer describes one surface with four edges: the virtual
   screen's right edge is not the right edge of the monitor the window
   sits on, and a half-screen snap across two displays straddles the
   bezel, which is the opposite of what the user asked for. Screens,
   work areas and layout groups need identities the API can name.
   *The shape is in, library 2.11 (2026-09-18): `QueryWorkAreas` with
   an id per area that outlives the screen pointer (a public screen by
   its name, a private one by its address while open) and a monitor
   field. It reports one area per screen and monitor 0 until the
   library can tell displays apart; a client written against it needs
   only a bigger buffer on that day. The identity is what item 5 of the
   issue builds on. Telling displays apart is still open, and needs a
   machine that has more than one.*
   *Groups followed as library 2.12, the same day: `CreateGroup`,
   `DeleteGroup`, `GroupAddWindow`, `GroupRemoveWindow`, `QueryGroupOf`.
   A group is these windows, in this work area, owned by the layout
   client that made it, and membership is by serial, so a window that
   closed and another at its address are never confused. `ES_GF_LOCKED`
   is the coexistence rule the issue asked for: the owner snaps and
   places its own windows as usual, everyone else is refused, the
   commodity's drag included, and the generation moves when a drag
   reaches for a locked window, so the owner learns that the user
   wanted something and decides what. A group dies with its client.
   The names the issue mentioned are kept but do nothing yet, and gaps
   per group (item 9) are still to come.*
   *Gaps and margins per group (item 9) came as library 2.20
   (2026-10-02), and divider tokens per group (item 6) as 2.24
   (2026-10-16): both are in the 2.5 section above.*
2. **Divider tokens.** `QueryDivider` reports one global seam and
   `MoveDivider` takes only a position, then re-finds the first pair it
   can. With more than one work area that does not hold. A token must
   name one pair and become invalid when either window changes or goes.
   *Status 2026-09-01, library 2.3: a seam is a line and a layout may
   hold several; `QueryDividerAt` and `MoveDividerAt` (a seam named by
   its line) are APPENDED. The 2.2 `MoveDivider` vector keeps its
   arguments and its meaning, because the major version is the
   compatibility promise: a 2.x client works on every later 2.x. A
   first cut at the token idea, not the final one - the line is a name
   that survives a drag but not a re-layout.*
   *Done for the seams of a group, library 2.24 (2026-10-16):
   `QueryDividers` gives each of them a token, `MoveDividerT` moves
   the seam a token names and `QueryDividerWindows` names its windows
   (the 2.5 section above). The rule written here was too strict: a
   drag changes both windows, so a token that died with any change
   would not survive its own drag. A token names the windows on each
   side, survives every move it makes, and is retired once those
   windows are no longer that seam (one gone or out of the group, or
   another window of the group joined them across it). A window moved
   by hand keeps the token but makes `MoveDividerT` answer
   `ES_ERR_CHANGED` until the tiler places it again. The calls of 2.3,
   which name a seam by its line, stay for the commodity, which only
   drags what is under the pointer, and from 2.24 `MoveDividerAt`
   follows the seam `QueryDividerAt` last reported to its task.*
3. **Frontend ownership.** The engine, registry, configuration, ignore
   list and enable state are one global set: two frontends would
   overwrite each other, and any client at all can disable the service
   for everyone. Register one frontend that owns the interactive engine
   and leave SnapWindow / UnsnapWindow / QueryWindow open to every
   caller.
   *Done, library 2.10 (2026-09-18), on the shape the tiler's author
   sketched in issue #2: `RegisterClient` with two roles, `ES_CL_ENGINE`
   for one holder (a second asker gets `ES_ERR_IN_USE`) and
   `ES_CL_LAYOUT` for any number; `Enable` acts on the caller's role, so
   a tiler cannot switch the commodity off and the commodity cannot
   switch a tiler off; while an engine owner exists the input feed is
   taken from its task only. A caller that never registers keeps the
   2.2 meaning of `Enable`, because a client written before roles
   existed must not change meaning under it. A registration belongs to
   the task that made it and is dropped when that task is gone, the
   same validate-per-call rule windows follow, and ids are never
   reused. The commodity registers as the engine's owner at start.
   What is not decided yet is what a layout client's own switch does,
   because that is the groups' business (item 5 of the issue).*
4. **Exclusions that cannot be inherited.** *Verified, and the
   reviewer was right where I first said otherwise*: I had checked
   `IgnoreWindows`, which promises nothing, but `ExcludeWindow` DID say
   "the exclusion dies with the window" over a bare `struct Window *`
   array, which a reused address inherits. For 2.3 the promise is
   scaled down to what is true (held by address, dropped once the
   window is found gone, re-include before closing) and dead entries
   are swept whenever the list is touched. A form that cannot be
   inherited at all needs window identity the library does not have,
   and stays on this list.
   *Library 2.27 (2026-10-30): exclusions are held by serial, the
   identity of 2.6, and the engine retires the identity of every window
   that is gone with each input it is fed. The first try held them by
   serial alone and failed in the AmigaOS 4 VM exactly as 2.26 did: a
   window closed and another opened at once gets the same memory back,
   its address AND its layer, so the reuse the identity called rare is
   the normal case, and it took the closed one's serial. That hit the
   groups and the seam tokens too. With the look on every input, a
   window opened after the pointer has moved is told apart (esnaptest:
   B at A's very address, not excluded, snaps). What stays is a window
   opened in place of another with nothing in between, in practice a
   program reopening its own window; the header says so. Nothing short
   of Intuition can do better without patching it.*

### 1.0

The ABI frozen, and an SDK archive: headers, `.fd`, inlines, autodocs
and a worked example. A second real client is still needed: the ARexx
port of 0.5 belongs to the commodity, and `esnaptest` is a test tool.
The tiling window manager announced in issue #2 would be the first
program outside this repository to use the library.

*The autodocs are in (2026-11-27). Every function has an autodoc
block in `include/edgesnap.h`, the one place its contract was already
written, and four topics hold what is common to several: the rules
for every call (`--background--`), frontends, dividers and divider
tokens. `scripts/make-autodoc.py` lays them out as
`docs/autodocs/edgesnap.doc`, with each SYNOPSIS built from the `.fd`
and the prototype, so the registers in the document are the ones in
the jump table. `make -f Makefile.host test` fails when a function has
no block, when the AROS and MorphOS `.fd` disagree, or when the `.doc`
is behind the header.*

*The worked example and the archive followed (2026-11-28).
`examples/sidebyside.c` is a small layout client, one source for the
three systems: two windows of its own side by side as a group with a
gap, the seam moved by its token with the cursor keys, the layout done
again when a window was moved by hand. On MorphOS 3.21 it did all of
that and exited clean. `scripts/make-sdk.sh` packs
`EdgeSnap-SDK-<library version>.lha`: the headers, the per-system
interface, inline and proto headers, the `.fd`, the autodoc, and the
example with a build for each system. Before packing it builds the
example against the archive's own headers for MorphOS and AmigaOS 4,
so a header left out stops it. What 1.0 still needs is the second
real client outside this repository.*

Only then the maintainers, with three options open rather than one:
ship the package as an official commodity, take the portable core into
Intuition behind a system frontend, or adopt the library and its API.
Any of the three is EdgeSnap being adopted.

## Asked for, and out of scope

Kept so the reasoning is written down once instead of re-argued.

- **Wobbly / jelly windows** (Discord, 2026-08-30). Deforming a window as
  it moves means redrawing another application's rendered output every
  frame. That output belongs to its layer and its program; reaching it
  means patching Intuition's rendering path, which architectural rule #1
  forbids and which would make EdgeSnap unadoptable by exactly the
  maintainers phase 5 addresses. It is a window manager feature and it
  stays one. The OS4 field measurement settles the practical side
  independently: during a ghost-drag even OpenWindow can stall until
  release, so nothing of ours reaches the screen mid-drag anyway.

## Open decisions

1. Confirm the final library name (`edgesnap.library` is the current
   working name).
2. Define opaque/public window references versus direct `struct Window *`
   parameters before freezing the ABI.
   *Proposal (2026-08-26, pending ratification): keep `struct Window *`
   in the public signatures with validate-per-call semantics. It is the
   native idiom of every Intuition-facing API on both systems - exactly
   what "adoptable by OS maintainers" asks for - and an opaque handle
   would only add a resolve step for callers without removing the need
   to re-validate against the live window lists on every call. The two
   real hazards are handled explicitly: vanished windows return
   ES_ERR_STALE (validation under LockIBase, no dereference outside it),
   and pointer reuse is defused by the registry's restore rule (restore
   acts only if the window still sits on its snap geometry, else the
   state is dropped with ES_ERR_CHANGED - a mishap is bounded to
   "nothing happens", never "a stranger window moves"). The portable
   core is reference-agnostic (`void *` identity tokens), so flipping to
   opaque handles before the ABI freeze would touch only the platform
   facade if the review process demands it. Full contract text in
   `include/edgesnap.h`.*
3. Divider resizes the snapped pair or a single window only?
   *Decided: the pair.*
4. License and hosting. *Decided: MIT, on GitHub.*
