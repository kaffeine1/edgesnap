/*
 * Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net>
 * SPDX-License-Identifier: MIT
 *
 * support.h - what the two preferences editors show under Project. It is
 * only ever opened from the menu: nothing here is shown at start or at
 * any other time.
 */

#ifndef EDGESNAP_SUPPORT_H
#define EDGESNAP_SUPPORT_H

#define ESP_REPO_URL    "https://github.com/kaffeine1/edgesnap"

#ifndef ES_NO_SUPPORT_LINKS
/* Support development..., left out of the copy for AROS's contrib, whose
 * About leads to the repository and so to the same links.
 *
 * A requester's text cannot be selected, and no URL opener is assumed
 * on any of the three systems, so the link is handed to the clipboard
 * instead, for the user to paste into a browser. */
#define ESP_SUPPORT_URL "https://www.patreon.com/c/kaffeine1"
#define ESP_KOFI_URL    "https://ko-fi.com/kaffeine1"

/* The whole requester text in the user's language: Patreon first, then
 * Ko-fi, each with its link. */
const char *esp_support_body(void);

/* Put `text` on the clipboard (unit 0) as IFF FTXT: 1 done, 0 not. */
int esp_clip_text(const char *text);
#endif

/* The About text: version, date, author, licence and the repository. */
const char *esp_about_body(void);

#endif /* EDGESNAP_SUPPORT_H */
