/*
 * Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net>
 * SPDX-License-Identifier: MIT
 *
 * cxopt_test.c - executable specification of the commodity's own
 * options: which lines are CX_PRIORITY and what they set.
 */

#include <stdio.h>

#include "cxopt.h"

static int g_failures = 0;

#define CHECK(cond) \
    do { \
        if (!(cond)) { \
            printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
            g_failures++; \
        } \
    } while (0)

/* rc for line, and the priority it left (start value 99) */
static int pri_of(const char *line, int *rc)
{
    int pri = 99;

    *rc = es_cx_priority_line(line, &pri);
    return pri;
}

/* The same for CX_POPUP. */
static int popup_of(const char *line, int *rc)
{
    int popup = 99;

    *rc = es_cx_popup_line(line, &popup);
    return popup;
}

int main(void)
{
    int rc;
    int pri;

    /* the tooltype as Commodities documents it, and its spellings */
    pri = pri_of("CX_PRIORITY=5", &rc);
    CHECK(rc == 1 && pri == 5);
    pri = pri_of("cx_priority=-3", &rc);
    CHECK(rc == 1 && pri == -3);
    pri = pri_of("CxPriority=+2", &rc);
    CHECK(rc == 1 && pri == 2);
    pri = pri_of("CX-PRIORITY=0", &rc);
    CHECK(rc == 1 && pri == 0);
    pri = pri_of("  CX_PRIORITY = 7 \n", &rc);
    CHECK(rc == 1 && pri == 7);
    pri = pri_of("CX_PRIORITY=1\r\n", &rc);
    CHECK(rc == 1 && pri == 1);

    /* the ends of a BYTE, and just past them */
    pri = pri_of("CX_PRIORITY=127", &rc);
    CHECK(rc == 1 && pri == 127);
    pri = pri_of("CX_PRIORITY=-128", &rc);
    CHECK(rc == 1 && pri == -128);
    pri = pri_of("CX_PRIORITY=128", &rc);
    CHECK(rc == -1 && pri == 99);
    pri = pri_of("CX_PRIORITY=-129", &rc);
    CHECK(rc == -1 && pri == 99);
    pri = pri_of("CX_PRIORITY=99999999999999999999", &rc);
    CHECK(rc == -1 && pri == 99);

    /* ours, but not a number: refused, priority untouched */
    pri = pri_of("CX_PRIORITY=", &rc);
    CHECK(rc == -1 && pri == 99);
    pri = pri_of("CX_PRIORITY=high", &rc);
    CHECK(rc == -1 && pri == 99);
    pri = pri_of("CX_PRIORITY=5x", &rc);
    CHECK(rc == -1 && pri == 99);
    pri = pri_of("CX_PRIORITY=-", &rc);
    CHECK(rc == -1 && pri == 99);
    pri = pri_of("CX_PRIORITY=1 2", &rc);
    CHECK(rc == -1 && pri == 99);

    /* not ours: everything else goes on to the settings parser */
    pri = pri_of("CX_POPKEY=ctrl alt p", &rc);
    CHECK(rc == 0 && pri == 99);
    pri = pri_of("CX_PRI=5", &rc);
    CHECK(rc == 0 && pri == 99);
    pri = pri_of("CX_PRIORITYX=5", &rc);
    CHECK(rc == 0 && pri == 99);
    pri = pri_of("CX_PRIORITY", &rc);
    CHECK(rc == 0 && pri == 99);
    pri = pri_of("EDGEPX=12", &rc);
    CHECK(rc == 0 && pri == 99);
    pri = pri_of("", &rc);
    CHECK(rc == 0 && pri == 99);
    pri = pri_of("# CX_PRIORITY=5", &rc);
    CHECK(rc == 0 && pri == 99);
    CHECK(es_cx_priority_line(0, &pri) == 0);
    CHECK(es_cx_priority_line("CX_PRIORITY=1", 0) == 0);

    /* CX_POPUP: yes or no, nothing else */
    CHECK(popup_of("CX_POPUP=YES", &rc) == 1 && rc == 1);
    CHECK(popup_of("cx_popup = no \n", &rc) == 0 && rc == 1);
    CHECK(popup_of("CxPopup=Yes\r\n", &rc) == 1 && rc == 1);
    CHECK(popup_of("CX_POPUP=", &rc) == 99 && rc == -1);
    CHECK(popup_of("CX_POPUP=y", &rc) == 99 && rc == -1);
    CHECK(popup_of("CX_POPUP=yesterday", &rc) == 99 && rc == -1);
    CHECK(popup_of("CX_POPUP=no way", &rc) == 99 && rc == -1);
    CHECK(popup_of("CX_POPUP", &rc) == 99 && rc == 0);
    CHECK(popup_of("CX_POPKEY=ctrl alt p", &rc) == 99 && rc == 0);
    CHECK(popup_of("CX_POPUPS=yes", &rc) == 99 && rc == 0);
    CHECK(popup_of("CX_PRIORITY=1", &rc) == 99 && rc == 0);
    CHECK(es_cx_popup_line(0, &pri) == 0);
    CHECK(es_cx_popup_line("CX_POPUP=yes", 0) == 0);

    if (g_failures != 0) {
        printf("cxopt_test: %d failure(s)\n", g_failures);
        return 1;
    }
    printf("cxopt_test: all tests passed\n");
    return 0;
}
