#!/usr/bin/env python3
# Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net>
# SPDX-License-Identifier: MIT
#
# EdgeSnap's texts and their translations.
#
#   scripts/catalog.py extract     catalogs/edgesnap.cd from the sources:
#                                  every ES_T("...") and ES_N("...") and
#                                  the labels of core/config.c's settings
#                                  table; a new text gets the next id
#   scripts/catalog.py header      prefs/es_strings.h from the .cd
#   scripts/catalog.py update LANG catalogs/LANG.ct in the .cd's order,
#                                  keeping its translations, a new text
#                                  left empty
#   scripts/catalog.py catalogs    build/catalogs/LANG/edgesnap.catalog
#                                  for every catalogs/LANG.ct
#   scripts/catalog.py check       the .cd matches the sources and the
#                                  header, every .ct is complete and keeps
#                                  each text's %s and its _ shortcut
#   scripts/catalog.py all         extract, header, update every .ct,
#                                  check, catalogs
#
# The .cd and .ct files are UTF-8 here; the catalogs are ISO-8859-1
# (codeset 4), what AmigaOS 4, MorphOS and AROS take. An id never changes
# meaning: a text whose English changes is a new text with a new id, and
# a text no source uses any more keeps its id, marked unused, so the id
# is never given to another.
#
# Escapes in .cd and .ct texts: \n line break, \e escape (033), \\ and \".

import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CD = os.path.join(ROOT, "catalogs", "edgesnap.cd")
HEADER = os.path.join(ROOT, "prefs", "es_strings.h")
OUT = os.path.join(ROOT, "build", "catalogs")
VERSION_H = os.path.join(ROOT, "include", "edgesnap_version.h")
SOURCES = [
    "prefs/os4/edgesnap_prefs.c",
    "prefs/morphos/edgesnap_prefs.c",
    "prefs/support.c",
    "prefs/offscreen_sys.c",
    "commodity/edgesnap_cx.c",
]
CONFIG = "core/config.c"
CODESET = 4  # IANA MIBenum of ISO-8859-1

FORMAT_RE = re.compile(r"%(?:%|[-+ #0]*\d*(?:\.\d+)?(?:l|h)?[sdiuxXcp])")


# ---------------------------------------------------------------- C side

def c_unescape(body):
    out = []
    i = 0
    while i < len(body):
        ch = body[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        i += 1
        ch = body[i]
        simple = {"n": "\n", "t": "\t", "\\": "\\", '"': '"', "'": "'",
                  "r": "\r", "a": "\a", "b": "\b", "f": "\f", "v": "\v",
                  "?": "?"}
        if ch in simple:
            out.append(simple[ch])
            i += 1
        elif ch in "01234567":
            j = i
            while j < len(body) and j < i + 3 and body[j] in "01234567":
                j += 1
            out.append(chr(int(body[i:j], 8)))
            i = j
        elif ch == "x":
            j = i + 1
            while j < len(body) and body[j] in "0123456789abcdefABCDEF":
                j += 1
            out.append(chr(int(body[i + 1:j], 16)))
            i = j
        else:
            raise ValueError("unknown escape \\%s" % ch)
    return "".join(out)


def strip_comments(src):
    # Comments out, string and character literals kept as they are.
    out = []
    i = 0
    n = len(src)
    while i < n:
        if src.startswith("/*", i):
            j = src.find("*/", i + 2)
            out.append(" " * (j + 2 - i))
            i = j + 2
        elif src.startswith("//", i):
            j = src.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif src[i] in "\"'":
            q = src[i]
            j = i + 1
            while src[j] != q:
                j += 2 if src[j] == "\\" else 1
            out.append(src[i:j + 1])
            i = j + 1
        else:
            out.append(src[i])
            i += 1
    return "".join(out)


LIT_RE = re.compile(r'"((?:[^"\\\n]|\\.)*)"')


def literals_at(src, i):
    # Adjacent string literals from src[i] on (blanks between them), as
    # one text; returns (text, end) or (None, i) when something else is
    # there (a macro such as ES_VERSION, which a text must not contain).
    parts = []
    j = i
    while True:
        while j < len(src) and src[j] in " \t\r\n":
            j += 1
        m = LIT_RE.match(src, j)
        if not m:
            break
        parts.append(c_unescape(m.group(1)))
        j = m.end()
    if not parts:
        return None, i
    return "".join(parts), j


def marked_texts(path):
    src = strip_comments(open(os.path.join(ROOT, path), encoding="latin-1").read())
    texts = []
    for m in re.finditer(r"\bES_[TN]\s*\(", src):
        text, end = literals_at(src, m.end())
        rest = src[end:].lstrip()
        if text is None or not rest.startswith(")"):
            if src[m.start():m.start() + 12].startswith(("ES_T(s)", "ES_N(s)")):
                continue
            line = src.count("\n", 0, m.start()) + 1
            sys.exit("ERROR: %s:%d: ES_T/ES_N takes one string literal, "
                     "nothing else" % (path, line))
        texts.append(text)
    return texts


def config_texts():
    # The settings table: page, group, label and help of every entry
    # (the key, in capitals, is the file's vocabulary and stays), and
    # "none" of the qualifier choices (alt, ctrl, shift are key names).
    src = strip_comments(open(os.path.join(ROOT, CONFIG), encoding="latin-1").read())
    start = src.index("es_setting_table[] = {")
    end = src.index("};", start)
    table = src[start:end]
    texts = []
    for entry in re.finditer(r"\{([^{}]*)\}", table):
        body = entry.group(1)
        fields = []
        i = 0
        while len(fields) < 5:
            m = LIT_RE.search(body, i)
            if not m:
                break
            text, j = literals_at(body, m.start())
            fields.append(text)
            i = j
        if len(fields) != 5:
            sys.exit("ERROR: %s: a settings entry without key, page, group, "
                     "label and help" % CONFIG)
        texts.extend(fields[1:])
    if '"none", "alt", "ctrl", "shift"' not in src:
        sys.exit("ERROR: %s: the qualifier choices changed, see config_texts"
                 % CONFIG)
    texts.append("none")
    return texts


def source_texts():
    seen = []
    for path in SOURCES:
        for t in marked_texts(path):
            if t not in seen:
                seen.append(t)
    for t in config_texts():
        if t not in seen:
            seen.append(t)
    return seen


# ------------------------------------------------------ .cd and .ct side

def cd_escape(text):
    return (text.replace("\\", "\\\\").replace("\n", "\\n")
            .replace("\033", "\\e").replace('"', '\\"'))


def cd_unescape(text, where):
    out = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        if i + 1 >= len(text):
            sys.exit("ERROR: %s: a backslash at the end of a text" % where)
        nxt = text[i + 1]
        if nxt == "n":
            out.append("\n")
        elif nxt == "e":
            out.append("\033")
        elif nxt in '\\"':
            out.append(nxt)
        else:
            sys.exit("ERROR: %s: unknown escape \\%s" % (where, nxt))
        i += 2
    return "".join(out)


CD_HEAD = """\
; EdgeSnap's texts: the catalog description. Each text is
; "MSG_NAME (id//)" and its English on the next line, with \\n for a line
; break and \\e for the escape character. scripts/catalog.py extract keeps
; it in step with the sources; do not renumber. A text no source uses any
; more is marked "; unused" and keeps its id, which no other text gets.
; A translation is catalogs/<language>.ct, kept in step by
; scripts/catalog.py update <language>. Keep every %s and %ld of a text,
; in the same order, and its _ (the key of a button or a menu).
#language english
#version 1
;
"""


def read_cd():
    entries = []  # dicts: name, id, text, unused
    if not os.path.exists(CD):
        return entries
    lines = open(CD, encoding="utf-8").read().split("\n")
    unused = False
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("; unused"):
            unused = True
        m = re.match(r"^(MSG_[A-Z0-9_]+) \((\d+)//\)$", line)
        if m:
            text = cd_unescape(lines[i + 1], "%s:%d" % (CD, i + 2))
            entries.append({"name": m.group(1), "id": int(m.group(2)),
                            "text": text, "unused": unused})
            unused = False
            i += 2
            continue
        i += 1
    return entries


def write_cd(entries):
    out = [CD_HEAD.rstrip("\n")]
    for e in entries:
        if e["unused"]:
            out.append("; unused")
        out.append("%s (%d//)" % (e["name"], e["id"]))
        out.append(cd_escape(e["text"]))
    os.makedirs(os.path.dirname(CD), exist_ok=True)
    with open(CD, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(out) + "\n")


def make_name(text, taken):
    words = re.findall(r"[A-Za-z0-9]+", text.replace("'", ""))
    base = "MSG_" + "_".join(w.upper() for w in words[:5])
    if base == "MSG_":
        base = "MSG_TEXT"
    name = base
    n = 2
    while name in taken:
        name = "%s_%d" % (base, n)
        n += 1
    return name


def extract():
    entries = read_cd()
    by_text = {e["text"]: e for e in entries}
    taken = {e["name"] for e in entries}
    next_id = max([e["id"] for e in entries] + [0]) + 1
    wanted = source_texts()
    added = 0
    for t in wanted:
        if t in by_text:
            by_text[t]["unused"] = False
            continue
        name = make_name(t, taken)
        taken.add(name)
        e = {"name": name, "id": next_id, "text": t, "unused": False}
        next_id += 1
        entries.append(e)
        by_text[t] = e
        added += 1
    wanted_set = set(wanted)
    gone = 0
    for e in entries:
        if e["text"] not in wanted_set and not e["unused"]:
            e["unused"] = True
            gone += 1
    write_cd(entries)
    print("edgesnap.cd: %d texts, %d new, %d no longer used"
          % (len(entries), added, gone))


def c_escape(text):
    out = []
    for ch in text:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ord(ch) < 32 or ord(ch) > 126:
            out.append("\\%03o" % ord(ch))
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def header_text(entries):
    used = sorted((e for e in entries if not e["unused"]),
                  key=lambda e: e["text"].encode("latin-1"))
    lines = [
        "/* prefs/es_strings.h - made by scripts/catalog.py header from",
        " * catalogs/edgesnap.cd. Do not edit: run the script. */",
        "",
        "#ifndef ES_STRINGS_H",
        "#define ES_STRINGS_H",
        "",
        "/* Every text by its English, sorted by strcmp(), with its id. */",
        "static const struct {",
        "    const char *en;",
        "    unsigned long id;",
        "} es_strings[] = {",
    ]
    for e in used:
        lines.append("    { %s, %d }," % (c_escape(e["text"]), e["id"]))
    lines += [
        "};",
        "",
        "#define ES_STRINGS_COUNT \\",
        "    ((int)(sizeof(es_strings) / sizeof(es_strings[0])))",
        "",
        "#endif /* ES_STRINGS_H */",
    ]
    return "\n".join(lines) + "\n"


def header():
    with open(HEADER, "w", encoding="latin-1", newline="\n") as fh:
        fh.write(header_text(read_cd()))
    print("es_strings.h written")


def ct_path(lang):
    return os.path.join(ROOT, "catalogs", "%s.ct" % lang)


def read_ct(path):
    meta = {}
    texts = {}
    lines = open(path, encoding="utf-8").read().split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("## "):
            key, _, value = line[3:].partition(" ")
            meta[key] = value.strip()
        elif re.match(r"^MSG_[A-Z0-9_]+$", line):
            text = lines[i + 1] if i + 1 < len(lines) else ""
            if text.strip() and not text.startswith(";"):
                texts[line] = cd_unescape(text, "%s:%d" % (path, i + 2))
                i += 2
                continue
        i += 1
    return meta, texts


def update(lang):
    path = ct_path(lang)
    meta, texts = read_ct(path) if os.path.exists(path) else ({}, {})
    if "language" not in meta:
        meta["language"] = lang
    out = ["## language %s" % meta["language"],
           "## codeset %d" % CODESET]
    for key in sorted(meta):
        if key not in ("language", "codeset"):
            out.append("## %s %s" % (key, meta[key]))
    out.append("; EdgeSnap in %s. Below each name the translation, then the"
               % meta["language"])
    out.append("; English as a comment. An empty line is a text still to "
               "translate:")
    out.append("; it shows in English until then.")
    missing = 0
    for e in read_cd():
        if e["unused"]:
            continue
        out.append(e["name"])
        if e["name"] in texts:
            out.append(cd_escape(texts[e["name"]]))
        else:
            out.append("")
            missing += 1
        out.append("; " + cd_escape(e["text"]))
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(out) + "\n")
    print("%s.ct: %d still to translate" % (lang, missing))


def languages():
    d = os.path.join(ROOT, "catalogs")
    return sorted(f[:-3] for f in os.listdir(d) if f.endswith(".ct"))


def shortcut(text):
    m = re.search(r"_(.)", text)
    return m is not None


def check():
    problems = []
    entries = read_cd()
    used = [e for e in entries if not e["unused"]]
    wanted = source_texts()
    have = {e["text"] for e in used}
    for t in wanted:
        if t not in have:
            problems.append("not in edgesnap.cd (run extract): %r" % t)
    for e in used:
        if e["text"] not in wanted:
            problems.append("in edgesnap.cd but unused: %s" % e["name"])
    ids = [e["id"] for e in entries]
    if len(ids) != len(set(ids)):
        problems.append("edgesnap.cd: an id used twice")
    if os.path.exists(HEADER):
        if open(HEADER, encoding="latin-1").read() != header_text(entries):
            problems.append("prefs/es_strings.h is behind edgesnap.cd "
                            "(run header)")
    else:
        problems.append("prefs/es_strings.h missing (run header)")
    for lang in languages():
        _, texts = read_ct(ct_path(lang))
        for e in used:
            t = texts.get(e["name"])
            if t is None:
                print("note: %s.ct has no %s yet" % (lang, e["name"]))
                continue
            if FORMAT_RE.findall(t) != FORMAT_RE.findall(e["text"]):
                problems.append("%s.ct %s: the %%s of the English, in its "
                                "order, are needed" % (lang, e["name"]))
            if shortcut(e["text"]) != shortcut(t):
                problems.append("%s.ct %s: the English has a _ shortcut "
                                "and this does not, or the other way" %
                                (lang, e["name"]))
            if e["text"].count("\n") != t.count("\n") and \
                    e["text"].endswith(":") is False and \
                    "\n" in e["text"] and len(e["text"]) < 60:
                print("note: %s.ct %s: a different number of lines"
                      % (lang, e["name"]))
            try:
                t.encode("latin-1")
            except UnicodeEncodeError:
                problems.append("%s.ct %s: a character ISO-8859-1 has not"
                                % (lang, e["name"]))
        for name in texts:
            if name not in {e["name"] for e in used}:
                print("note: %s.ct has %s, which is unused" % (lang, name))
    # Commodities copies a broker's description into CBD_DESCRLEN (40)
    # bytes: a longer text is cut in Exchange, in every language.
    src = open(os.path.join(ROOT, "commodity", "edgesnap_cx.c"),
               encoding="latin-1").read()
    descr = re.findall(r'nb_Descr\s*=\s*\(STRPTR\)ES_T\("((?:[^"\\]|\\.)*)"\)',
                       src)
    if len(descr) != 1:
        problems.append("commodity/edgesnap_cx.c: no single ES_T text "
                        "for nb_Descr to measure")
    for e in used:
        if not descr or e["text"] != c_unescape(descr[0]):
            continue
        variants = [("English", e["text"])]
        for lang in languages():
            t = read_ct(ct_path(lang))[1].get(e["name"])
            if t:
                variants.append((lang, t))
        for lang, t in variants:
            n = len(t.encode("latin-1", "replace"))
            if n > 39:
                problems.append("%s %s: %d characters, Commodities keeps "
                                "39" % (lang, e["name"], n))
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print("check: %d texts, %d languages, ok" % (len(used), len(languages())))
    return 0


def chunk(cid, body):
    data = cid + struct.pack(">I", len(body)) + body
    if len(body) % 2:
        data += b"\0"
    return data


def version_line():
    src = open(VERSION_H, encoding="latin-1").read()
    ver = re.search(r'#define ES_VERSION\s+"([^"]+)"', src).group(1)
    date = re.search(r'#define ES_VERSION_DATE\s+"([^"]+)"', src)
    date = date.group(1) if date else ""
    return "$VER: edgesnap.catalog %s%s" % (ver, " (%s)" % date if date else "")


def catalog_bytes(lang, meta, texts):
    by_name = {e["name"]: e for e in read_cd() if not e["unused"]}
    strs = b""
    for name in sorted(texts, key=lambda n: by_name[n]["id"]
                       if n in by_name else 0):
        if name not in by_name:
            continue
        raw = texts[name].encode("latin-1") + b"\0"
        size = len(raw)
        raw += b"\0" * ((4 - len(raw) % 4) % 4)
        strs += struct.pack(">II", by_name[name]["id"], size) + raw
    body = b"CTLG"
    body += chunk(b"FVER", version_line().encode("latin-1") + b"\0")
    body += chunk(b"LANG", meta.get("language", lang).encode("latin-1") + b"\0")
    body += chunk(b"CSET", struct.pack(">I", CODESET) + b"\0" * 28)
    body += chunk(b"STRS", strs)
    return b"FORM" + struct.pack(">I", len(body)) + body


def catalogs():
    for lang in languages():
        meta, texts = read_ct(ct_path(lang))
        # The drawer by the file's name, without accents ("francais"):
        # an archive made here would carry "français" in the wrong
        # letters. The installers copy it to the system's own name.
        d = os.path.join(OUT, lang)
        os.makedirs(d, exist_ok=True)
        data = catalog_bytes(lang, meta, texts)
        with open(os.path.join(d, "edgesnap.catalog"), "wb") as fh:
            fh.write(data)
        print("%s/edgesnap.catalog (%s): %d texts, %d bytes"
              % (lang, meta.get("language", lang), len(texts), len(data)))


def main(argv):
    if len(argv) < 2:
        print(__doc__ or "see the comment at the top", file=sys.stderr)
        return 2
    cmd = argv[1]
    if cmd == "extract":
        extract()
    elif cmd == "header":
        header()
    elif cmd == "update":
        for lang in argv[2:] or languages():
            update(lang)
    elif cmd == "catalogs":
        catalogs()
    elif cmd == "check":
        return check()
    elif cmd == "all":
        extract()
        header()
        for lang in languages():
            update(lang)
        rc = check()
        if rc:
            return rc
        catalogs()
    else:
        print("unknown command %s" % cmd, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
