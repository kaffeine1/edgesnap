/*
 * Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net>
 * SPDX-License-Identifier: MIT
 *
 * prefsiff_test.c - executable specification of the IFF preferences
 * file: what is written, and what is found again in what is read.
 */

#include <stdio.h>
#include <string.h>

#include "prefsiff.h"

static int g_failures = 0;

#define CHECK(cond) \
    do { \
        if (!(cond)) { \
            printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
            g_failures++; \
        } \
    } while (0)

static unsigned long be32(const char *p)
{
    const unsigned char *u = (const unsigned char *)p;

    return ((unsigned long)u[0] << 24) | ((unsigned long)u[1] << 16) |
           ((unsigned long)u[2] << 8) | (unsigned long)u[3];
}

static void test_layout_even(void)
{
    const char *text = "GAP=4\nCORNERS=1\n"; /* 16 bytes */
    char out[128];
    int n = es_prefs_iff_wrap(text, 16, out, (int)sizeof(out));

    CHECK(n == 12 + 14 + 8 + 16);
    CHECK(memcmp(out, "FORM", 4) == 0);
    CHECK(be32(out + 4) == (unsigned long)(n - 8));
    CHECK(memcmp(out + 8, "PREF", 4) == 0);
    CHECK(memcmp(out + 12, "PRHD", 4) == 0);
    CHECK(be32(out + 16) == 6);
    CHECK(memcmp(out + 20, "\0\0\0\0\0\0", 6) == 0);
    CHECK(memcmp(out + 26, "ESNP", 4) == 0);
    CHECK(be32(out + 30) == 16);
    CHECK(memcmp(out + 34, text, 16) == 0);
}

static void test_layout_odd_pads(void)
{
    char out[64];
    int n = es_prefs_iff_wrap("GAP=4\n\n\n", 7, out, (int)sizeof(out));

    /* The chunk says 7, the FORM counts the pad byte. */
    CHECK(n == 12 + 14 + 8 + 7 + 1);
    CHECK(be32(out + 30) == 7);
    CHECK(be32(out + 4) == (unsigned long)(n - 8));
    CHECK(out[n - 1] == 0);
    CHECK(n <= 7 + ES_PREFS_IFF_OVERHEAD);
}

static void test_too_small(void)
{
    char out[48];

    CHECK(es_prefs_iff_wrap("0123456789", 10, out, 43) == -1);
    CHECK(es_prefs_iff_wrap("0123456789", 10, out, 44) == 44);
    CHECK(es_prefs_iff_wrap("x", -1, out, 40) == -1);
}

static void test_round_trip(void)
{
    const char *text = "GAP=4\nKEY_LEFT=ctrl alt left\nPREVIEW=1\n";
    int len = (int)strlen(text);
    char out[256];
    const char *got;
    int n, tl = -1;

    n = es_prefs_iff_wrap(text, len, out, (int)sizeof(out));
    CHECK(n > 0);
    got = es_prefs_iff_text(out, n, &tl);
    CHECK(got == out + 34);
    CHECK(tl == len);
    CHECK(got != 0 && memcmp(got, text, (size_t)len) == 0);
}

static void test_empty_text(void)
{
    char out[64];
    const char *got;
    int n, tl = -1;

    n = es_prefs_iff_wrap("", 0, out, (int)sizeof(out));
    CHECK(n == 34);
    got = es_prefs_iff_text(out, n, &tl);
    CHECK(got != 0);
    CHECK(tl == 0);
}

static void test_old_text_passes(void)
{
    const char *text = "# EdgeSnap settings\nGAP=4\n";
    int tl = -1;

    CHECK(es_prefs_iff_text(text, (int)strlen(text), &tl) == text);
    CHECK(tl == (int)strlen(text));
    CHECK(es_prefs_iff_text("FO", 2, &tl) != 0 && tl == 2);
    CHECK(es_prefs_iff_text("", 0, &tl) != 0 && tl == 0);
}

/* Another FORM, or a PREF without our chunk: nothing to apply. */
static void test_foreign_form(void)
{
    char buf[64];
    int tl = -1;

    memcpy(buf, "FORM\0\0\0\x0c" "ILBMBMHD\0\0\0\0", 20);
    CHECK(es_prefs_iff_text(buf, 20, &tl) == 0);
    CHECK(tl == 0);
    memcpy(buf, "FORM\0\0\0\x12" "PREFPRHD\0\0\0\x06\0\0\0\0\0\0", 26);
    CHECK(es_prefs_iff_text(buf, 26, &tl) == 0);
    CHECK(es_prefs_iff_text(buf, 10, &tl) == 0);
}

/* An unknown chunk of odd length before ours: skipped with its pad. */
static void test_skips_other_chunks(void)
{
    char buf[64];
    const char *got;
    int tl = -1;

    memcpy(buf, "FORM\0\0\0\x1e" "PREF" "XTRA\0\0\0\x03" "abc\0"
                "ESNP\0\0\0\x05" "GAP=1\0", 38);
    got = es_prefs_iff_text(buf, 38, &tl);
    CHECK(got == buf + 32);
    CHECK(tl == 5);
}

/* A file cut short: the chunk is taken as far as the file goes, and a
 * size field larger than the file never reads past it. */
static void test_truncated(void)
{
    char out[128];
    const char *got;
    int n, tl = -1;

    n = es_prefs_iff_wrap("GAP=4\nCORNERS=1\n", 16, out, (int)sizeof(out));
    got = es_prefs_iff_text(out, n - 6, &tl);
    CHECK(got == out + 34);
    CHECK(tl == 10);
    got = es_prefs_iff_text(out, 30, &tl);
    CHECK(got == 0);
    out[4] = (char)0x7f; /* FORM size far beyond the file */
    got = es_prefs_iff_text(out, n, &tl);
    CHECK(got == out + 34 && tl == 16);
    out[4] = 0;
    out[30] = (char)0xff; /* ESNP size far beyond the file */
    got = es_prefs_iff_text(out, n, &tl);
    CHECK(got == out + 34 && tl == 16);
}

int main(void)
{
    test_layout_even();
    test_layout_odd_pads();
    test_too_small();
    test_round_trip();
    test_empty_text();
    test_old_text_passes();
    test_foreign_form();
    test_skips_other_chunks();
    test_truncated();
    if (g_failures != 0) {
        printf("prefsiff_test: %d failure(s)\n", g_failures);
        return 1;
    }
    printf("prefsiff_test: all tests passed\n");
    return 0;
}
