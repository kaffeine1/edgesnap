/*
 * Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net>
 * SPDX-License-Identifier: MIT
 *
 * support.h - what the two preferences editors show under Project:
 * About... and Support development.... Both are only ever opened from
 * the menu: nothing here is shown at start or at any other time.
 *
 * A requester's text cannot be selected, and no URL opener is assumed
 * on any of the three systems, so the link is handed to the clipboard
 * instead, for the user to paste into a browser.
 */

#ifndef EDGESNAP_SUPPORT_H
#define EDGESNAP_SUPPORT_H

#define ESP_REPO_URL    "https://github.com/kaffeine1/edgesnap"
#define ESP_SUPPORT_URL "https://www.patreon.com/c/kaffeine1"
#define ESP_KOFI_URL    "https://ko-fi.com/kaffeine1"

/* The whole requester text in the user's language: Patreon first, then
 * Ko-fi, each with its link. */
const char *esp_support_body(void);

/* The About text: version, date, author, licence and the repository. */
const char *esp_about_body(void);

/* Put `text` on the clipboard (unit 0) as IFF FTXT: 1 done, 0 not. */
int esp_clip_text(const char *text);

#endif /* EDGESNAP_SUPPORT_H */
