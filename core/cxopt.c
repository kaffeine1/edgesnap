/*
 * Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net>
 * SPDX-License-Identifier: MIT
 *
 * cxopt.c - the commodity's own options (see cxopt.h).
 */

#include "cxopt.h"

static int es_cx_blank(int c)
{
    return c == ' ' || c == '\t' || c == '\r' || c == '\n';
}

static int es_cx_lower(int c)
{
    return (c >= 'A' && c <= 'Z') ? c - 'A' + 'a' : c;
}

int es_cx_priority_line(const char *line, int *pri)
{
    static const char want[] = "cxpriority";
    const char *p;
    int n = 0;
    int neg = 0;
    int digits = 0;
    long v = 0;

    if (line == 0 || pri == 0) {
        return 0;
    }
    for (p = line; *p != '\0' && *p != '='; p++) {
        int c = (unsigned char)*p;

        if (es_cx_blank(c) || c == '_' || c == '-') {
            continue;
        }
        if (want[n] == '\0' || es_cx_lower(c) != want[n]) {
            return 0;
        }
        n++;
    }
    if (*p != '=' || want[n] != '\0') {
        return 0;
    }
    p++;
    while (es_cx_blank((unsigned char)*p)) {
        p++;
    }
    if (*p == '+' || *p == '-') {
        neg = *p == '-';
        p++;
    }
    while (*p >= '0' && *p <= '9') {
        v = v * 10 + (*p - '0');
        if (v > 1000) {
            return -1;
        }
        digits++;
        p++;
    }
    while (es_cx_blank((unsigned char)*p)) {
        p++;
    }
    if (digits == 0 || *p != '\0') {
        return -1;
    }
    if (neg) {
        v = -v;
    }
    if (v < ES_CX_PRI_MIN || v > ES_CX_PRI_MAX) {
        return -1;
    }
    *pri = (int)v;
    return 1;
}
