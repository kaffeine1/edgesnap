/*
 * Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net>
 * SPDX-License-Identifier: MIT
 *
 * EdgeSnap preferences for MorphOS - a MUI window.
 *
 * The twin of prefs/os4/edgesnap_prefs.c, and deliberately so: both
 * walk es_settings(), the table in core/config.c that describes the
 * vocabulary, and turn each entry into the widget its kind calls for -
 * here a slider for a number, a checkmark for a flag, a cycle for a
 * choice, a row of checkmarks for the zone mask. Adding a setting to
 * the table puts it in both windows without either being touched.
 *
 * Save writes ENVARC: and ENV:, Use writes ENV: only, Cancel writes
 * nothing - the three buttons every Amiga preferences program has. The
 * running EdgeSnap watches ENV: and reconfigures itself, so there is
 * no protocol between this program and the commodity at all.
 *
 * One row is not EdgeSnap's: "Windows can move off-screen" is the
 * system's own setting, the one IControl offers, kept in IControl's
 * file (prefs/offscreen_sys.c). It is here because a drag only snaps
 * where the pointer can reach the edge, and with that setting off a
 * dragged window stops at the edge and holds the pointer back. It sits
 * in a section named after the system, so that nobody takes it for one
 * of ours, and the system takes it up at once.
 *
 * From a Shell, and from the installer:
 *   EdgeSnapPrefs OFFSCREEN QUERY|ON|OFF
 * asks or sets that one thing without opening the window. QUERY
 * returns 0 for on and 5 for off; every form returns 10 when the
 * system's file is not one this program understands.
 */

#include <string.h>

#include <exec/types.h>
#include <libraries/mui.h>
#include <libraries/commodities.h>
#include <dos/dos.h>

#include <clib/alib_protos.h>   /* DoMethod                             */
#include <libraries/iffparse.h> /* MAKE_ID, for the window's saved id   */
#include <libraries/gadtools.h> /* struct NewMenu, for the Project menu */

#include <workbench/workbench.h>   /* struct DiskObject, the window's icon */

#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/intuition.h>
#include <proto/muimaster.h>
#include <proto/icon.h>

#include "config.h"
#include "prefs_io.h"
#include "offscreen_sys.h"
#include "support.h"
#include "es_locale.h"
#define ES_LOGO_WANT_PLANAR
#if defined(__MORPHOS__)
#define ES_LOGO_WANT_ARGB
#include <mui/Rawimage_mcc.h>
#elif defined(__AROS__)
#define ES_LOGO_WANT_ARGB
#endif
#include "es_logo.h"
#include "edgesnap_version.h"
#include "edgesnap.h"

static const char es_version_cookie[] __attribute__((used)) =
    "$VER: EdgeSnapPrefs " ES_VERSION " (" ES_VERSION_DATE ") Michele Dipace";

#define ES_MAX_SETTINGS 48
#define ES_ZONE_COUNT   7
/* Six columns is three zones per row, a zone being a checkmark and its
 * label. The labels are short ("Top left", "Bottom right"), so three
 * sit comfortably and the block is two rows deep instead of one very
 * wide one. */
#define ES_ZONE_COLS    6

/* The zones in the order a person reads them, not the order the bits
 * happen to sit in. Kept identical to the AmigaOS 4 window. */
static const int es_zone_order[ES_ZONE_COUNT] = {
    ES_ZONE_LEFT, ES_ZONE_RIGHT,
    ES_ZONE_TOP_LEFT, ES_ZONE_TOP_RIGHT,
    ES_ZONE_BOTTOM_LEFT, ES_ZONE_BOTTOM_RIGHT,
    ES_ZONE_MAX
};

static const char *const es_zone_label[ES_ZONE_COUNT] = {
    ES_N("Left"), ES_N("Right"), ES_N("Top left"), ES_N("Top right"),
    ES_N("Bottom left"), ES_N("Bottom right"), ES_N("Maximize")
};

enum {
    ES_ID_SAVE = 1,
    ES_ID_USE,
    ES_ID_CANCEL,
    ES_ID_SHOW,
    ES_ID_ABOUT,
    ES_ID_SUPPORT
};

/* The Project menu. MUI hands an item's user data back from
 * MUIM_Application_NewInput as if a button had returned it. */
static struct NewMenu es_menu[] = {
    { NM_TITLE, (STRPTR)ES_N("Project"),                 NULL, 0, 0, NULL },
    { NM_ITEM,  (STRPTR)ES_N("About..."),                (STRPTR)"?", 0, 0,
                (APTR)ES_ID_ABOUT },
    { NM_ITEM,  (STRPTR)ES_N("Support development..."),  NULL, 0, 0,
                (APTR)ES_ID_SUPPORT },
    { NM_ITEM,  NM_BARLABEL,                       NULL, 0, 0, NULL },
    { NM_ITEM,  (STRPTR)ES_N("Quit"),                    (STRPTR)"Q", 0, 0,
                (APTR)MUIV_Application_ReturnID_Quit },
    { NM_END,   NULL,                              NULL, 0, 0, NULL }
};

struct ESPrefsGui {
    ESConfig cfg;
    ESHotkeys keys;
    Object *pages;
    char *page_name[ES_MAX_SETTINGS + 1];
    int hotkey_page;
    Object *app;
    Object *win;
    Object *offscreen;      /* the system's setting, not ours        */
    int off_was;            /* as the window found it: 1, 0, or -1   */
                            /* for a file this program cannot read   */
    Object *field[ES_MAX_SETTINGS];
    Object *zone[ES_ZONE_COUNT];
    /* MUI keeps the pointer we hand it, it does not copy the text, so
     * the labels have to outlive the call that builds them. The table's
     * own labels have no colon: they also feed the AmigaGuide manual,
     * where "Edge distance: - Distance from..." would read badly. The
     * style guide wants one here, so the window adds it. */
    char label[ES_MAX_SETTINGS][64];
    int scroll;             /* a short screen: the pages scroll      */
};

struct Library *MUIMasterBase;
struct Library *CxBase;
#ifdef __AROS__
/* MorphOS's startup opens Intuition for us; AROS's inline stubs want
 * the base by name and nothing provides it, so it is ours to open. */
struct IntuitionBase *IntuitionBase;
#endif

/* ------------------------------------------------------ the widgets */

/*
 * A cycle gadget wants a plain char ** it can keep; the table hands
 * out const char *const *. Copying the pointers into a small array of
 * the right type is honest and costs nothing - the strings themselves
 * are literals that outlive the window.
 */
static char *es_cycle_entries[8];

static char **es_choices(const char *const *choices)
{
    int n = 0;

    while (choices[n] != 0 && n < 7) {
        es_cycle_entries[n] = (char *)es_tr(choices[n]);
        n++;
    }
    es_cycle_entries[n] = 0;
    return es_cycle_entries;
}

static Object *es_widget(struct ESPrefsGui *gui, const ESSetting *s,
                         int index)
{
    int value = es_setting_value(&gui->cfg, index);

    switch (s->kind) {
    case ES_SET_BOOL:
        {
            Object *o = MUI_MakeObject(MUIO_Checkmark, NULL);

            if (o != NULL) {
                set(o, MUIA_Selected, value ? TRUE : FALSE);
                set(o, MUIA_CycleChain, 1);
            }
            return o;
        }
    case ES_SET_CHOICE:
        {
            Object *o = MUI_MakeObject(MUIO_Cycle, NULL,
                                       es_choices(s->choices));

            if (o != NULL) {
                set(o, MUIA_Cycle_Active, value);
                set(o, MUIA_CycleChain, 1);
            }
            return o;
        }
    case ES_SET_KEY:
        return StringObject,
            StringFrame,
            MUIA_String_Contents, (ESTagData)es_setting_text(&gui->keys, index),
            MUIA_String_MaxLen, ES_HOTKEY_SIZE,
            MUIA_CycleChain, 1,
        End;
    case ES_SET_ZONES:
        return NULL;    /* built by es_zone_group() */
    default:
        return SliderObject,
            MUIA_Numeric_Min, s->min,
            MUIA_Numeric_Max, s->max,
            MUIA_Numeric_Value, value,
            MUIA_CycleChain, 1,
        End;
    }
}

/* The zone mask gets a row of checkmarks rather than a cryptic number. */
static Object *es_zone_group(struct ESPrefsGui *gui)
{
    struct TagItem tags[5 + ES_ZONE_COUNT * 2 + ES_ZONE_COLS + 1];
    int n = 0;
    int cells = 0;
    int i;

    /*
     * A grid, not one long row. As a single horizontal group the seven
     * zones set a minimum width the window could never go below, which
     * is what stopped it from being resized (reported by a MorphOS user
     * against 0.1). Each pair is checkmark then label, so the label
     * sits on the right where the style guide wants it.
     */
    tags[n].ti_Tag = MUIA_Group_Columns;
    tags[n++].ti_Data = ES_ZONE_COLS;
    /*
     * No horizontal weight: a column group hands extra width to the
     * columns that hold something elastic, and the padding rectangles
     * sit in the last four columns only - so "Top left" and "Bottom
     * right" followed the window's right edge while the others stayed
     * put (seen on MorphOS). At weight zero the grid keeps its natural
     * width, and the empty space placed AFTER it below takes the slack.
     */
    tags[n].ti_Tag = MUIA_HorizWeight;
    tags[n++].ti_Data = 0;
    /* Packed left is right; packed TIGHT is not. Room between the
     * columns, so a box and the next label are not one lump. */
    tags[n].ti_Tag = MUIA_Group_HorizSpacing;
    tags[n++].ti_Data = 16;
    tags[n].ti_Tag = MUIA_Group_VertSpacing;
    tags[n++].ti_Data = 4;
    for (i = 0; i < ES_ZONE_COUNT; i++) {
        int zone = es_zone_order[i];
        int on = (gui->cfg.engine.zones_mask & ES_ZONEBIT(zone)) != 0;
        Object *check = MUI_MakeObject(MUIO_Checkmark, NULL);
        Object *label = LLabel((char *)es_tr(es_zone_label[i]));

        gui->zone[i] = check;
        if (check == NULL) {
            continue;
        }
        set(check, MUIA_Selected, on ? TRUE : FALSE);
        set(check, MUIA_CycleChain, 1);
        tags[n].ti_Tag = MUIA_Group_Child;
        tags[n++].ti_Data = (ESTagData)check;
        cells++;
        if (label != NULL) {
            tags[n].ti_Tag = MUIA_Group_Child;
            tags[n++].ti_Data = (ESTagData)label;
            cells++;
        }
    }
    /*
     * A column group wants whole rows: seven zones are fourteen cells,
     * which does not divide by six. Fill the remainder with empty space
     * rather than leaving MUI to make sense of half a row.
     */
    while ((cells % ES_ZONE_COLS) != 0) {
        Object *gap = MUI_NewObject(MUIC_Rectangle, TAG_DONE);

        if (gap == NULL) {
            break;
        }
        tags[n].ti_Tag = MUIA_Group_Child;
        tags[n++].ti_Data = (ESTagData)gap;
        cells++;
    }
    tags[n].ti_Tag = TAG_DONE;
    tags[n].ti_Data = 0;
    {
        Object *grid = MUI_NewObjectA(MUIC_Group, tags);
        Object *slack = MUI_NewObject(MUIC_Rectangle, TAG_DONE);

        if (grid == NULL || slack == NULL) {
            return grid;
        }
        return MUI_NewObject(MUIC_Group,
                             MUIA_Group_Horiz, TRUE,
                             MUIA_Group_Child, (ESTagData)grid,
                             MUIA_Group_Child, (ESTagData)slack,
                             TAG_DONE);
    }
}

/*
 * The settings group. Two columns - label, widget - and the children
 * are handed to MUI_NewObjectA as a tag array because how many there
 * are is the table's business, not this file's.
 */
/* The table's label with a colon, in storage that lives as long as the
 * window does. */
static const char *es_label(struct ESPrefsGui *gui, int index,
                            const char *text)
{
    char *out = gui->label[index];
    int n = 0;

    while (text[n] != '\0' && n < 62) {
        out[n] = text[n];
        n++;
    }
    out[n++] = ':';
    out[n] = '\0';
    return out;
}

/* Same group as the previous row? The table keeps a section's settings
 * together, so a change of string is a change of section. */
static int es_same_group(const char *a, const char *b)
{
    while (*a != '\0' && *a == *b) {
        a++;
        b++;
    }
    return *a == *b;
}

/*
 * A checkmark left aligned in its column. On its own MUI centres it in
 * the cell, so it floats away from the sliders underneath; followed by
 * empty space it sits at the left edge of the widget column, in line
 * with them.
 */
static Object *es_left_aligned(Object *o)
{
    Object *gap = MUI_NewObject(MUIC_Rectangle, TAG_DONE);

    if (o == NULL || gap == NULL) {
        return o;
    }
    return MUI_NewObject(MUIC_Group,
                         MUIA_Group_Horiz, TRUE,
                         MUIA_Group_Child, (ESTagData)o,
                         MUIA_Group_Child, (ESTagData)gap,
                         TAG_DONE);
}

/* One framed section, rows [first..last] of the table. */
static Object *es_section(struct ESPrefsGui *gui, const ESSetting *t,
                          int first, int last)
{
    struct TagItem tags[4 + ES_MAX_SETTINGS * 2 + 1];
    int n = 0;
    int i;

    /*
     * No MUIA_FrameTitle. The frame draws its title where it likes,
     * through the top line, and nothing moves it up: on MorphOS the
     * words sat on the line in some sections and beside it in others,
     * and a group background did not settle it. So the title is a bold
     * text ABOVE the framed group (see the wrapper below), which cannot
     * be on the line by construction and reads the same in every
     * section.
     */
    tags[n].ti_Tag = MUIA_Frame;
    tags[n++].ti_Data = MUIV_Frame_Group;
    tags[n].ti_Tag = MUIA_Background;
    tags[n++].ti_Data = MUII_GroupBack;
    tags[n].ti_Tag = MUIA_Group_Columns;
    tags[n++].ti_Data = 2;

    for (i = first; i <= last; i++) {
        Object *widget;
        Object *label;

        if (t[i].kind == ES_SET_ZONES) {
            widget = es_zone_group(gui);
        } else {
            widget = es_widget(gui, &t[i], i);
        }
        gui->field[i] = widget;
        if (widget != NULL) {
            set(widget, MUIA_ShortHelp, (ESTagData)es_tr(t[i].help));
        }
        if (widget == NULL) {
            continue;
        }
        /*
         * Inside a section every row reads "label: widget", so a
         * checkmark keeps that shape too: its label on the right would
         * break the column the sliders line up in. The zone GRID is the
         * exception and keeps its labels beside the boxes, because
         * there the pairs ARE the layout.
         */
        if (t[i].kind == ES_SET_BOOL) {
            widget = es_left_aligned(widget);
        }
        label = (t[i].kind == ES_SET_BOOL)
            ? Label1((char *)es_label(gui, i, es_tr(t[i].label)))
            : Label2((char *)es_label(gui, i, es_tr(t[i].label)));
        if (label != NULL) {
            tags[n].ti_Tag = MUIA_Group_Child;
            tags[n++].ti_Data = (ESTagData)label;
        }
        tags[n].ti_Tag = MUIA_Group_Child;
        tags[n++].ti_Data = (ESTagData)widget;
    }
    tags[n].ti_Tag = TAG_DONE;
    tags[n].ti_Data = 0;
    {
        Object *body = MUI_NewObjectA(MUIC_Group, tags);
        Object *title = MUI_NewObject(MUIC_Text,
                                      MUIA_Text_Contents, (ESTagData)es_tr(t[first].group),
                                      MUIA_Text_PreParse, (ESTagData)"\33b",
                                      TAG_DONE);

        if (body == NULL || title == NULL) {
            return body;
        }
        return MUI_NewObject(MUIC_Group,
                             MUIA_Group_Child, (ESTagData)title,
                             MUIA_Group_Child, (ESTagData)body,
                             TAG_DONE);
    }
}

/*
 * The window is one framed section per group, in table order. Four
 * margins under a "Margins" title read better than four labels each
 * repeating the word, which is what a MorphOS user pointed out about
 * 0.1, and the sections come from the shared table so the AmigaOS 4
 * window and the manual show the same ones.
 */
static Object *es_settings_group(struct ESPrefsGui *gui,
                                  const ESSetting *t, int first, int last)
{
    struct TagItem tags[ES_MAX_SETTINGS + 2];
    int n = 0;
    int i;

    for (i = first + 1; i <= last + 1; i++) {
        Object *sect;

        if (i <= last && es_same_group(t[i].group, t[first].group)) {
            continue;
        }
        sect = es_section(gui, t, first, i - 1);
        if (sect != NULL) {
            tags[n].ti_Tag = MUIA_Group_Child;
            tags[n++].ti_Data = (ESTagData)sect;
        }
        first = i;
    }
    tags[n].ti_Tag = TAG_DONE;
    tags[n].ti_Data = 0;
    return MUI_NewObjectA(MUIC_Group, tags);
}

/*
 * The system's own setting, in a section of its own named after the
 * system. A file this program cannot read leaves the box greyed out
 * rather than guessing what the system would make of a rewritten one.
 */
static Object *es_offscreen_group(struct ESPrefsGui *gui)
{
    static char label[64];
    /* As bubble help, not as text in the window: two more lines made
     * the window 735 pixels tall, on AROS One's 768. */
    const char *help =
        ES_T("The system's own setting, the same one IControl has.\n"
             "Without it a dragged window stops at the edge of the screen,\n"
             "and holds the pointer back with it.");
    Object *check = MUI_MakeObject(MUIO_Checkmark, NULL);
    Object *body;
    Object *title;

    {
        const char *text = ES_T("Windows can move off-screen");
        int n = 0;

        while (text[n] != '\0' && n < 62) {
            label[n] = text[n];
            n++;
        }
        label[n++] = ':';
        label[n] = '\0';
    }
    gui->offscreen = check;
    if (check == NULL) {
        return MUI_NewObject(MUIC_Rectangle, TAG_DONE);
    }
    set(check, MUIA_Selected, gui->off_was == 1 ? TRUE : FALSE);
    set(check, MUIA_CycleChain, 1);
    set(check, MUIA_ShortHelp, (ESTagData)help);
    if (gui->off_was < 0) {
        set(check, MUIA_Disabled, TRUE);
    }
    body = MUI_NewObject(MUIC_Group,
                         MUIA_Frame, MUIV_Frame_Group,
                         MUIA_Background, MUII_GroupBack,
                         MUIA_Group_Columns, 2,
                         MUIA_Group_Child, (ESTagData)Label1(label),
                         MUIA_Group_Child, (ESTagData)es_left_aligned(check),
                         TAG_DONE);
    title = MUI_NewObject(MUIC_Text,
                          MUIA_Text_Contents, (ESTagData)eso_system(),
                          MUIA_Text_PreParse, (ESTagData)"\33b",
                          TAG_DONE);
    if (body == NULL || title == NULL) {
        return body != NULL ? body : MUI_NewObject(MUIC_Rectangle, TAG_DONE);
    }
    return MUI_NewObject(MUIC_Group,
                         MUIA_Group_Child, (ESTagData)title,
                         MUIA_Group_Child, (ESTagData)body,
                         TAG_DONE);
}

/* Both page titles and their sections come from the settings table.
 * The system's off-screen setting follows the Screen page's last group.
 * Docks and margins have that page to themselves since 0.54: with them
 * on the Snapping page the window was taller than a 768-line screen
 * with a larger font, and Save, Use and Cancel fell off the bottom
 * (a Pi-Top at 1366x768, 2026-11-13). */
/*
 * A screen too short for the window as it is. The tallest page makes
 * the window 547 to 630 pixels tall, by system and theme, and a screen
 * of 640x480, 800x600 or a PAL 576 lines cannot hold that: Save, Use
 * and Cancel went off the bottom. On such a screen every page scrolls
 * instead, and the window can be as short as the screen; anywhere else
 * the window stays as it was, with no scroll bar in sight.
 */
#ifndef ES_SHORT_SCREEN
#define ES_SHORT_SCREEN 720
#endif

static int es_short_screen(void)
{
    struct Screen *scr = LockPubScreen(NULL);
    int h;

    if (scr == NULL) {
        return 0;
    }
    h = scr->Height;
    UnlockPubScreen(NULL, scr);
    return h < ES_SHORT_SCREEN;
}

/* The page in a group that scrolls up and down, or NULL. A group that
 * cannot be made disposes of the children it was given, so on NULL the
 * page is gone either way. */
static Object *es_scrolling(Object *page)
{
    Object *virt;

    virt = MUI_NewObject(MUIC_Virtgroup,
                         MUIA_Group_Child, (ESTagData)page,
                         TAG_DONE);
    if (virt == NULL) {
        return NULL;
    }
    return MUI_NewObject(MUIC_Scrollgroup,
                         MUIA_Scrollgroup_FreeHoriz, FALSE,
                         MUIA_Scrollgroup_Contents, (ESTagData)virt,
                         TAG_DONE);
}

static Object *es_settings_pages(struct ESPrefsGui *gui)
{
    struct TagItem tags[ES_MAX_SETTINGS + 2];
    const ESSetting *t;
    int count, first = 0, pages = 0, n = 0, i;

    t = es_settings(&count);
    if (count > ES_MAX_SETTINGS) {
        return NULL;
    }
    tags[n].ti_Tag = MUIA_Register_Titles;
    tags[n++].ti_Data = (ESTagData)gui->page_name;
    for (i = 1; i <= count; i++) {
        Object *body;
        int screen;

        if (i < count && es_same_group(t[i].page, t[first].page)) {
            continue;
        }
        screen = es_same_group(t[first].page, "Screen");
        body = es_settings_group(gui, t, first, i - 1);
        /*
         * Every page ends in empty space that takes what is left over:
         * the pages share the height of the tallest, and a shorter one
         * without it was centred, with a gap above its first section
         * (seen on MorphOS, 2026-10-20). The Screen page also carries
         * the system's own setting, after its last group.
         */
        if (body != NULL) {
            body = MUI_NewObject(MUIC_Group,
                                 MUIA_Group_Child, (ESTagData)body,
                                 screen ? MUIA_Group_Child : TAG_IGNORE,
                                     screen ?
                                     (ESTagData)es_offscreen_group(gui) : 0,
                                 MUIA_Group_Child,
                                     (ESTagData)MUI_NewObject(MUIC_Rectangle,
                                                              TAG_DONE),
                                 TAG_DONE);
        }
        if (body != NULL && gui->scroll) {
            body = es_scrolling(body);
        }
        if (body == NULL) {
            /* the pages built so far belong to no Register yet */
            while (--n > 0) {
                MUI_DisposeObject((Object *)tags[n].ti_Data);
            }
            return NULL;
        }
        gui->page_name[pages] = (char *)es_tr(t[first].page);
        if (es_same_group(t[first].page, "Hotkeys")) {
            gui->hotkey_page = pages;
        }
        pages++;
        tags[n].ti_Tag = MUIA_Group_Child;
        tags[n++].ti_Data = (ESTagData)body;
        first = i;
    }
    gui->page_name[pages] = NULL;
    tags[n].ti_Tag = TAG_DONE;
    tags[n].ti_Data = 0;
    gui->pages = MUI_NewObjectA(MUIC_Register, tags);
    return gui->pages;
}

/*
 * The logo, bottom left beside the buttons, built into the program:
 * nothing to install and nothing to find at run time. On MorphOS the
 * system's Rawimage.mcc draws it in full colour with its alpha, from the
 * same ARGB pixels AmigaOS 4 uses, and on AROS Zune's Pixmap.mui does;
 * the Bodychunk, colour 0 transparent and fifteen greys, has hard
 * stair-stepped edges. A system without either class gets the
 * Bodychunk, which MUI and Zune draw and remap on a screen with few
 * colours. NULL is fine: the row goes without.
 */
#if defined(__MORPHOS__)
/* struct MUI_RawimageData is four ULONGs and then the pixels; the class
 * reads them while the window is open, so the block lives as long as
 * the program. */
static ULONG es_logo_raw[4 + ES_LOGO_W * ES_LOGO_H];
#elif defined(__AROS__)
#ifndef MUIC_Pixmap
#define MUIC_Pixmap "Pixmap.mui"
#endif
#ifndef MUIA_Pixmap_Data
#define MUIA_Pixmap_Data   (MUIB_MUI | 0x00429ea0)
#define MUIA_Pixmap_Format (MUIB_MUI | 0x0042ab14)
#define MUIA_Pixmap_Width  (MUIB_MUI | 0x0042ccb8)
#define MUIA_Pixmap_Height (MUIB_MUI | 0x004288be)
#endif
#ifndef MUIV_Pixmap_Format_ARGB32
#define MUIV_Pixmap_Format_ARGB32 2
#endif
/* Pixmap.mui takes ARGB32 as the bytes alpha, red, green, blue, whatever
 * the processor's byte order; it draws from them, not from a copy, so
 * they live as long as the program. */
static UBYTE es_logo_raw[ES_LOGO_W * ES_LOGO_H * 4];
#endif

static Object *es_logo_object(void)
{
#ifdef __MORPHOS__
    struct MUI_RawimageData *ri = (struct MUI_RawimageData *)es_logo_raw;
    Object *raw;

    ri->ri_Width = ES_LOGO_W;
    ri->ri_Height = ES_LOGO_H;
    ri->ri_Format = RAWIMAGE_FORMAT_RAW_ARGB_ID;
    ri->ri_Size = sizeof(es_logo_argb);
    memcpy(ri->ri_Data, es_logo_argb, sizeof(es_logo_argb));
    raw = MUI_NewObject(MUIC_Rawimage,
                        MUIA_Rawimage_Data, (ESTagData)ri,
                        MUIA_FixWidth, ES_LOGO_W,
                        MUIA_FixHeight, ES_LOGO_H,
                        TAG_DONE);
    if (raw != NULL)
        return raw;
#elif defined(__AROS__)
    Object *raw;
    ULONG i;

    for (i = 0; i < ES_LOGO_W * ES_LOGO_H; i++) {
        es_logo_raw[i * 4 + 0] = (UBYTE)(es_logo_argb[i] >> 24);
        es_logo_raw[i * 4 + 1] = (UBYTE)(es_logo_argb[i] >> 16);
        es_logo_raw[i * 4 + 2] = (UBYTE)(es_logo_argb[i] >> 8);
        es_logo_raw[i * 4 + 3] = (UBYTE)es_logo_argb[i];
    }
    raw = MUI_NewObject(MUIC_Pixmap,
                        MUIA_Pixmap_Width, ES_LOGO_W,
                        MUIA_Pixmap_Height, ES_LOGO_H,
                        MUIA_Pixmap_Format, MUIV_Pixmap_Format_ARGB32,
                        MUIA_Pixmap_Data, (ESTagData)es_logo_raw,
                        MUIA_FixWidth, ES_LOGO_W,
                        MUIA_FixHeight, ES_LOGO_H,
                        TAG_DONE);
    if (raw != NULL)
        return raw;
#endif
    return MUI_NewObject(MUIC_Bodychunk,
                         MUIA_Bodychunk_Body, (ESTagData)es_logo_body,
                         MUIA_Bodychunk_Compression, 0,
                         MUIA_Bodychunk_Depth, ES_LOGO_DEPTH,
                         MUIA_Bodychunk_Masking, 0,
                         MUIA_Bitmap_Width, ES_LOGO_W,
                         MUIA_Bitmap_Height, ES_LOGO_H,
                         MUIA_Bitmap_SourceColors, (ESTagData)es_logo_colors,
                         MUIA_Bitmap_Transparent, 0,
                         MUIA_FixWidth, ES_LOGO_W,
                         MUIA_FixHeight, ES_LOGO_H,
                         TAG_DONE);
}

/* MUI_RequestA takes plain char * on MorphOS and CONST_STRPTR on AROS. */
#ifdef __AROS__
#define ES_REQ_TEXT(s) ((CONST_STRPTR)(s))
#else
#define ES_REQ_TEXT(s) ((char *)(s))
#endif

static void es_key_error(struct ESPrefsGui *gui, int bad, int duplicate,
                          const char *text)
{
    const ESSetting *t = es_settings(NULL);
    ESTagData args[3];
    const char *message;

    set(gui->pages, MUIA_Group_ActivePage, gui->hotkey_page);
    args[0] = (ESTagData)es_tr(t[bad].label);
    args[1] = (ESTagData)text;
    if (duplicate >= 0) {
        args[2] = (ESTagData)es_tr(t[duplicate].label);
        message = ES_T("The hotkey for %s:\n%s\n\nMatches %s. "
                       "Choose another key or leave it empty.");
    } else {
        message = ES_T("Invalid hotkey for %s:\n%s\n\nUse an input "
                       "description as Exchange writes it, or leave it "
                       "empty.");
    }
    MUI_RequestA(gui->app, gui->win, 0,
                 ES_REQ_TEXT(ES_T("EdgeSnap Preferences")), ES_REQ_TEXT(ES_T("_OK")),
                 ES_REQ_TEXT(message), (APTR)args);
    set(gui->win, MUIA_Window_ActiveObject, (ESTagData)gui->field[bad]);
}

/* ------------------------------------------------------- the menu */

static void es_about(struct ESPrefsGui *gui)
{
    MUI_RequestA(gui->app, gui->win, 0,
                 ES_REQ_TEXT(ES_T("About EdgeSnap Preferences")),
                 ES_REQ_TEXT(ES_T("_OK")),
                 ES_REQ_TEXT(esp_about_body()),
                 NULL);
}

/* The two links, each with a button that puts it on the clipboard. */
static void es_support(struct ESPrefsGui *gui)
{
    const char *url = NULL;

    switch (MUI_RequestA(gui->app, gui->win, 0,
                         ES_REQ_TEXT(ES_T("Support development")),
                         ES_REQ_TEXT(ES_T("Copy _Patreon link|Copy _Ko-fi link|"
                                          "C_lose")),
                         ES_REQ_TEXT(esp_support_body()), NULL)) {
    case 1: url = ESP_SUPPORT_URL; break;
    case 2: url = ESP_KOFI_URL; break;
    }
    if (url != NULL && !esp_clip_text(url)) {
        MUI_RequestA(gui->app, gui->win, 0,
                     ES_REQ_TEXT(ES_T("Support development")), ES_REQ_TEXT(ES_T("_OK")),
                     ES_REQ_TEXT(ES_T("The link could not be put on the "
                                      "clipboard.")),
                     NULL);
    }
}

/* ------------------------------------------------ back to the file */

static int es_collect(struct ESPrefsGui *gui)
{
    const ESSetting *t;
    int count = 0;
    int i;

    t = es_settings(&count);
    if (count > ES_MAX_SETTINGS) {
        count = ES_MAX_SETTINGS;
    }
    for (i = 0; i < count; i++) {
        ULONG value = 0;

        if (gui->field[i] == NULL) {
            continue;
        }
        switch (t[i].kind) {
        case ES_SET_BOOL:
            get(gui->field[i], MUIA_Selected, &value);
            es_setting_apply(&gui->cfg, i, value ? 1 : 0);
            break;
        case ES_SET_CHOICE:
            get(gui->field[i], MUIA_Cycle_Active, &value);
            es_setting_apply(&gui->cfg, i, (int)value);
            break;
        case ES_SET_KEY:
            {
                STRPTR text = NULL;

                get(gui->field[i], MUIA_String_Contents, &text);
                if (text == NULL ||
                    es_setting_apply_text(&gui->keys, i, (const char *)text)
                        != ES_OK) {
                    es_key_error(gui, i, -1, text != NULL ?
                                  (const char *)text : "");
                    return 0;
                }
            }
            break;
        case ES_SET_ZONES:
            {
                unsigned mask = 0;
                int z;

                for (z = 0; z < ES_ZONE_COUNT; z++) {
                    ULONG on = 0;

                    if (gui->zone[z] == NULL) {
                        continue;
                    }
                    get(gui->zone[z], MUIA_Selected, &on);
                    if (on) {
                        mask |= ES_ZONEBIT(es_zone_order[z]);
                    }
                }
                es_setting_apply(&gui->cfg, i, (int)mask);
            }
            break;
        default:
            get(gui->field[i], MUIA_Numeric_Value, &value);
            /* Out of range is simply refused and the setting keeps
             * what it had: the slider's range and the parser's are the
             * same one, so this cannot normally happen. */
            es_setting_apply(&gui->cfg, i, (int)value);
            break;
        }
    }
    {
        int bad, duplicate;

        if (!esp_validate_hotkeys(&gui->keys, &bad, &duplicate)) {
            es_key_error(gui, bad, duplicate, es_setting_text(&gui->keys, bad));
            return 0;
        }
    }
    return 1;
}

/*
 * The window's id is what makes it remember its place and size. Zune
 * puts a remembered window back at that size even when its contents
 * have grown since: after an update from 0.4, in the same session, the
 * window opened without its Save, Use and Cancel buttons (AROS One 1.3,
 * 2026-10-03). So on AROS there is no id, and the window always opens
 * whole. MUI on MorphOS sizes a window to its contents, so there it
 * keeps its id.
 */
#ifdef __AROS__
#define ES_WINDOW_ID TAG_IGNORE, (ESTagData)0
#else
#define ES_WINDOW_ID MUIA_Window_ID, MAKE_ID('E', 'S', 'P', 'R')
#endif
/* On a short screen no id at all: a size remembered from a taller
 * screen won over the height asked for (MorphOS 3.21, 2026-11-28), and
 * the window has to fit the screen it opens on. */
#define ES_WINDOW_ID_IF(short_screen) \
    (short_screen) ? TAG_IGNORE : MUIA_Window_ID, \
    (short_screen) ? 0 : (ESTagData)MAKE_ID('E', 'S', 'P', 'R')

/*
 * The system's setting as the box shows it: Use for this session, Save
 * for the next start too, even when only an earlier Use had changed it.
 * The system takes it up at once, and a file that already says so is
 * not written at all.
 */
static void es_store_offscreen(struct ESPrefsGui *gui, int permanent)
{
    ULONG on = 0;

    if (gui->offscreen == NULL || gui->off_was < 0) {
        return;
    }
    get(gui->offscreen, MUIA_Selected, &on);
    if (!eso_set(on ? 1 : 0, 1, permanent)) {
        MUI_RequestA(gui->app, gui->win, 0,
                     ES_REQ_TEXT(ES_T("EdgeSnap Preferences")),
                     ES_REQ_TEXT(ES_T("_OK")),
                     ES_REQ_TEXT(ES_T("\33c\"Windows can move off-screen\" "
                                      "could not be written:\nthe system's "
                                      "preferences file refused it.")),
                     NULL);
    }
}

/* ------------------------------------------------------------ icon */

struct Library *IconBase;

/*
 * The program's own icon, for MUI to show when the window is iconified
 * (without one MUI shows its own default). It is the icon beside the
 * program's file, under the name the program was started by: the
 * installers rename EdgeSnapPrefs to SYS:Prefs/EdgeSnap, so the name
 * is asked, not assumed. From a Shell the name is the command's; from
 * Workbench there is no Shell, and the task carries the file's name.
 */
static struct DiskObject *es_own_icon(void)
{
    char name[256];
    char path[264];
    const char *base = NULL;
    struct Task *me = FindTask(NULL);

    if (IconBase == NULL) {
        return NULL;
    }
    if (GetProgramName((STRPTR)name, sizeof(name)) && name[0] != '\0') {
        base = (const char *)FilePart((STRPTR)name);
    } else if (me->tc_Node.ln_Name != NULL) {
        base = (const char *)FilePart((STRPTR)me->tc_Node.ln_Name);
    }
    if (base == NULL || base[0] == '\0' || strlen(base) > 200) {
        return NULL;
    }
    strcpy(path, "PROGDIR:");
    strcat(path, base);
    return GetDiskObject((STRPTR)path);
}

/* ------------------------------------------------------------ main */

int main(int argc, char **argv)
{
    struct ESPrefsGui gui;
    struct DiskObject *icon = NULL;
    Object *logo;
    Object *save;
    Object *use;
    Object *cancel;
    ULONG signals = 0;
    ULONG id;
    int rc = RETURN_FAIL;
    int i;

    (void)es_version_cookie;
    if (eso_is_command(argc, argv)) {
        return eso_command(argc, argv);
    }
    for (i = 0; i < ES_MAX_SETTINGS; i++) {
        gui.field[i] = NULL;
    }
    gui.offscreen = NULL;
    gui.off_was = eso_query(0);
    if (gui.off_was >= 0 && eso_query(1) < 0) {
        gui.off_was = -1;      /* one of the two files is not ours to read */
    }
    for (i = 0; i < ES_ZONE_COUNT; i++) {
        gui.zone[i] = NULL;
    }
    esp_load(&gui.cfg, &gui.keys);

#ifdef __AROS__
    IntuitionBase = (struct IntuitionBase *)OpenLibrary("intuition.library", 36);
    if (IntuitionBase == NULL) {
        return RETURN_FAIL;
    }
#endif
    CxBase = OpenLibrary("commodities.library", 37);
    if (CxBase == NULL) {
#ifdef __AROS__
        CloseLibrary((struct Library *)IntuitionBase);
#endif
        return RETURN_FAIL;
    }
    MUIMasterBase = OpenLibrary(MUIMASTER_NAME, MUIMASTER_VMIN);
    if (MUIMasterBase == NULL) {
        CloseLibrary(CxBase);
        Printf((CONST_STRPTR)"EdgeSnapPrefs: muimaster.library %ld is needed\n",
               (LONG)MUIMASTER_VMIN);
#ifdef __AROS__
        CloseLibrary((struct Library *)IntuitionBase);
#endif
        return RETURN_FAIL;
    }

    /* Optional: without it the window works and iconifies with MUI's
     * own icon. */
    IconBase = OpenLibrary("icon.library", 36);
    icon = es_own_icon();
    /* Decided before the window is built: its height depends on it,
     * and the pages are built in the same call as the window. */
    gui.scroll = es_short_screen();

    /* From here on the texts are in the user's language; the catalog
     * stays open until the window is gone, MUI keeps the pointers. */
    es_locale_open();
    for (i = 0; es_menu[i].nm_Type != NM_END; i++) {
        if (es_menu[i].nm_Label != NM_BARLABEL) {
            es_menu[i].nm_Label = (STRPTR)es_tr((const char *)es_menu[i].nm_Label);
        }
    }
    logo = es_logo_object();
    save = SimpleButton(ES_T("_Save"));
    use = SimpleButton(ES_T("_Use"));
    cancel = SimpleButton(ES_T("_Cancel"));

    gui.app = ApplicationObject,
        MUIA_Application_Title,       "EdgeSnap",
        MUIA_Application_Version,     (ESTagData)es_version_cookie,
        MUIA_Application_Copyright,   "(c) 2026 Michele Dipace",
        MUIA_Application_Author,      "Michele Dipace",
        MUIA_Application_Description, (ESTagData)ES_T("Window snapping preferences"),
        MUIA_Application_Base,        "EDGESNAPPREFS",
        MUIA_Application_SingleTask,  TRUE,
        MUIA_Application_DiskObject,  (ESTagData)icon,
        MUIA_Application_Menustrip,
            MUI_MakeObject(MUIO_MenustripNM, (ESTagData)es_menu, 0),
        SubWindow, gui.win = WindowObject,
            MUIA_Window_Title, (ESTagData)ES_T("EdgeSnap Preferences"),
#ifdef __AROS__
            ES_WINDOW_ID,
#else
            ES_WINDOW_ID_IF(gui.scroll),
#endif
            /* scrolling pages ask for nothing: the window is made to
             * fit the screen instead */
            gui.scroll ? MUIA_Window_Height : TAG_IGNORE,
                (ESTagData)MUIV_Window_Height_Screen(90),
            WindowContents, VGroup,
                Child, es_settings_pages(&gui),
                Child, HGroup,
                    Child, logo != NULL ? logo : HSpace(0),
                    Child, VGroup,
                        Child, VSpace(0),
                        Child, HGroup,
                            MUIA_Group_SameWidth, TRUE,
                            Child, save,
                            Child, use,
                            Child, cancel,
                        End,
                        Child, VSpace(0),
                    End,
                End,
            End,
        End,
    End;

    if (gui.app == NULL) {
        Printf((CONST_STRPTR)"EdgeSnapPrefs: the window would not build\n");
        if (icon != NULL) {
            FreeDiskObject(icon);
        }
        if (IconBase != NULL) {
            CloseLibrary(IconBase);
        }
        CloseLibrary(MUIMasterBase);
        CloseLibrary(CxBase);
        es_locale_close();
#ifdef __AROS__
        CloseLibrary((struct Library *)IntuitionBase);
#endif
        return RETURN_FAIL;
    }

    DoMethod(gui.app, MUIM_Notify, MUIA_Application_DoubleStart, MUIV_EveryTime,
             (ESTagData)gui.app, 2, MUIM_Application_ReturnID, ES_ID_SHOW);
    DoMethod(gui.win, MUIM_Notify, MUIA_Window_CloseRequest, TRUE,
             (ESTagData)gui.app, 2, MUIM_Application_ReturnID,
             MUIV_Application_ReturnID_Quit);
    DoMethod(save, MUIM_Notify, MUIA_Pressed, FALSE,
             (ESTagData)gui.app, 2, MUIM_Application_ReturnID, ES_ID_SAVE);
    DoMethod(use, MUIM_Notify, MUIA_Pressed, FALSE,
             (ESTagData)gui.app, 2, MUIM_Application_ReturnID, ES_ID_USE);
    DoMethod(cancel, MUIM_Notify, MUIA_Pressed, FALSE,
             (ESTagData)gui.app, 2, MUIM_Application_ReturnID, ES_ID_CANCEL);

    set(gui.win, MUIA_Window_Open, TRUE);

    while ((LONG)(id = DoMethod(gui.app, MUIM_Application_NewInput,
                               &signals)) !=
               (LONG)MUIV_Application_ReturnID_Quit) {
        if (id == ES_ID_SHOW) {
            struct Window *window = NULL;

            set(gui.win, MUIA_Window_Open, TRUE);
            get(gui.win, MUIA_Window_Window, &window);
            if (window != NULL) {
                ScreenToFront(window->WScreen);
                WindowToFront(window);
                ActivateWindow(window);
            }
        }
        if (id == ES_ID_SAVE || id == ES_ID_USE) {
            int permanent = id == ES_ID_SAVE;

            if (es_collect(&gui)) {
                if (esp_store(&gui.cfg, &gui.keys, permanent)) {
                    es_store_offscreen(&gui, permanent);
                    rc = RETURN_OK;
                    break;
                }
                MUI_RequestA(gui.app, gui.win, 0,
                             ES_REQ_TEXT(ES_T("EdgeSnap Preferences")),
                             ES_REQ_TEXT(ES_T("_OK")),
                             ES_REQ_TEXT(ES_T("The preferences could not be "
                                              "written.")),
                             NULL);
            }
        }
        if (id == ES_ID_ABOUT) {
            es_about(&gui);
        }
        if (id == ES_ID_SUPPORT) {
            es_support(&gui);
        }
        if (id == ES_ID_CANCEL) {
            rc = RETURN_OK;
            break;
        }
        if (signals != 0) {
            signals = Wait(signals | SIGBREAKF_CTRL_C);
            if ((signals & SIGBREAKF_CTRL_C) != 0) {
                rc = RETURN_OK;
                break;
            }
        }
    }
    if ((LONG)id == (LONG)MUIV_Application_ReturnID_Quit) {
        rc = RETURN_OK;
    }

    set(gui.win, MUIA_Window_Open, FALSE);
    MUI_DisposeObject(gui.app);
    es_locale_close();
    /* MUI does not free an icon it was given: the program does, after. */
    if (icon != NULL) {
        FreeDiskObject(icon);
    }
    if (IconBase != NULL) {
        CloseLibrary(IconBase);
    }
    CloseLibrary(MUIMasterBase);
    CloseLibrary(CxBase);
#ifdef __AROS__
    CloseLibrary((struct Library *)IntuitionBase);
#endif
    return rc;
}
