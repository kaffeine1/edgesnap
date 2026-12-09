#!/usr/bin/env python3
# Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net>
# SPDX-License-Identifier: MIT
#
# The SDK for the channels besides Aminet: OS4Depot, MorphOS-Storage and
# The AROS Archives. It takes the archive make-sdk.sh left for Aminet,
# unchanged, so every channel carries the same bytes, and writes each
# channel's readme from the body of the Aminet one.
#
#   scripts/make-sdk-channels.py          (after scripts/make-sdk.sh)
#
# Output, beside build/channels/aminet-sdk:
#   os4depot-sdk/         edgesnap-sdk.lha + edgesnap-sdk_lha.readme
#   morphos-storage-sdk/  edgesnap-sdk.lha + edgesnap-sdk.readme
#                         + MORPHOS-STORAGE-SDK-<v>.txt (the form)
#   arosarchives-sdk/     edgesnap-sdk.lha + edgesnap-sdk_lha.readme
#   publish-arosarchives-sdk-<v>.sh       (Michele runs it)
#
# AROS_SDK_FILEID: empty for the first upload (a new entry); from the
# second one on, the FileID of the entry to replace, read from its page.
# OS4DEPOT_SDK_REPLACES likewise: empty the first time, then
# development/library/misc/edgesnap-sdk.lha.

import hashlib
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CH = os.path.join(ROOT, "build", "channels")
SRC = os.path.join(CH, "aminet-sdk")
EMAIL = "michele.dipace@kaffeine.net"
URL = "https://github.com/kaffeine1/edgesnap"
KOFI_URL = "https://ko-fi.com/kaffeine1"
SHORT = "SDK of the window snapping library"

AROS_SDK_FILEID = ""
OS4DEPOT_SDK_REPLACES = ""

# Where each channel keeps EdgeSnap itself, for the sentence that sends
# the reader to the library.
WHERE = {
    "aminet": "(util/cdity on Aminet)",
    "os4depot": "(utility/workbench on OS4Depot)",
    "morphos": "(Ambient/Commodities on MorphOS-Storage)",
    "aros": "(utility/workbench on The AROS Archives, one archive for each\n"
            "of x86_64, aarch64 and i386)",
}


def read_aminet():
    path = os.path.join(SRC, "edgesnap-sdk.readme")
    text = open(path, encoding="ascii").read()
    head, body = text.split("\n\n", 1)
    fields = {}
    for line in head.split("\n"):
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    if WHERE["aminet"] not in body:
        sys.exit("ERROR: the Aminet SDK readme no longer says %s"
                 % WHERE["aminet"])
    body = body.rstrip("\n")
    if "MIT" not in body:
        # An archive packed before 2caeac3 (2.28): its readme had the
        # licence in a License: field only. Same last line as now.
        tail = "\n" + URL
        if not body.endswith(tail):
            sys.exit("ERROR: the SDK readme names no licence and does not "
                     "end with the repository URL")
        body += ", under the MIT license (LICENSE)."
    return fields, body


def body_for(body, channel):
    return body.replace(WHERE["aminet"], WHERE[channel]).split("\n")


def os4depot(version, body):
    head = [
        "name:EdgeSnap SDK",
        "description:%s" % SHORT,
        "version:%s" % version,
        "author:Michele Dipace",
        "submitter:Michele Dipace",
        "email:%s" % EMAIL,
        "url:%s" % URL,
        "donateurl:%s" % KOFI_URL,
        "category:development/library/misc",
        "requirements:AmigaOS 4.1, EdgeSnap 0.56 or later",
        # No MIT in their list: Other, as the EdgeSnap readme; the body
        # names the licence and the archive carries it.
        "license:Other",
    ]
    if OS4DEPOT_SDK_REPLACES:
        head.append("replaces:%s" % OS4DEPOT_SDK_REPLACES)
    head += ["distribute:yes", "minosversion:4.0", "hend:", ""]
    return head + body_for(body, "os4depot")


def morphos(fields, body):
    # The form shows the readme; Aminet's shape, as EdgeSnap's own, but
    # no Replaces: it means something only on Aminet.
    head = ["%-14s%s" % (k + ":", fields[k]) for k in
            ("Short", "Author", "Uploader", "Type", "Version",
             "Architecture")]
    return head + [""] + body_for(body, "morphos")


def arosarchives(version, body):
    head = [
        "name:EdgeSnap SDK",
        "description:%s" % SHORT,
        "version:%s" % version,
        "author:Michele Dipace",
        "submitter:Michele Dipace",
        "email:%s" % EMAIL,
        "url:%s" % URL,
        "donateurl:%s" % KOFI_URL,
        "category:development/library",
        "requirements:AROS x86_64 ABIv11, aarch64 or i386; EdgeSnap 0.56 or later",
        "license:Other",
    ]
    head += ["distribute:yes", "hend:", ""]
    return head + body_for(body, "aros")


MORPHOS_FORM = """MorphOS-Storage, EdgeSnap SDK {v}: cosa mettere nel form
(https://www.morphos-storage.net/?page=submit, categoria Development/SDK)

Nome:        Michele Dipace
Email:       {email}
Homepage:    {url}
Software:    EdgeSnap SDK
Versione:    {v}
Archivio:    build/channels/morphos-storage-sdk/edgesnap-sdk.lha
             ({size} byte, md5 {md5})
Readme:      build/channels/morphos-storage-sdk/edgesnap-sdk.readme
Screenshot:  nessuno

Descrizione (corta):
The SDK of edgesnap.library, the window snapping library behind EdgeSnap:
headers, ppcinline calls, the .fd file, autodocs and a small example
client with its MorphOS build, for programs that want to snap, tile and
group their own windows. The same archive serves AmigaOS 4 and AROS.
MIT licence.
"""

AROS_SCRIPT = r'''#!/bin/bash
# EdgeSnap SDK @@VERSION@@ to The AROS Archives, @@WHAT@@.
# The passphrase (the one of EdgeSnap's AROS Archives entry) is asked of
# you, never shown and never written to disk; curl reads it from stdin.
# The site's answer page prints it back in clear, which is why this
# script prints only OK or ERRORE.
#   bash publish-arosarchives-sdk-@@VERSION@@.sh         send it
#   DRY=1 bash publish-arosarchives-sdk-@@VERSION@@.sh   show the fields
set -u
cd "$(dirname "$0")/arosarchives-sdk" || exit 1
URL='https://archives.arosworld.org/index.php?function=submit@@TAIL@@'
lha=edgesnap-sdk.lha
readme=edgesnap-sdk_lha.readme

field() { sed -n "s/^$1://p" "$readme" | head -1; }
body() { sed '1,/^hend:$/d' "$readme"; }

[ -f "$lha" ] && [ -f "$readme" ] || { echo "ERRORE  manca $lha o $readme"; exit 1; }
if [ -n "${DRY:-}" ]; then
    echo "== $lha -> $URL"
    for k in name description version author submitter email url donateurl category replaces requirements license; do
        printf '   f_%-13s %s\n' "$k" "$(field $k)"
    done
    echo "   f_text         $(body | wc -l | tr -d ' ') righe, $(body | wc -c | tr -d ' ') byte"
    echo "   f_userfile     $(stat -f %z "$lha") byte, md5 $(md5 -q "$lha")"
    exit 0
fi
printf 'Passphrase AROS Archives di EdgeSnap (non viene mostrata): '
IFS= read -r -s PASS
echo
[ -n "$PASS" ] || { echo "passphrase vuota: niente invio"; exit 1; }
out=$(mktemp)
printf '%s' "$PASS" | curl -sS -L -o "$out" "$URL" \
    --form-string "f_name=$(field name)" \
    --form-string "f_description=$(field description)" \
    --form-string "f_version=$(field version)" \
    --form-string "f_author=$(field author)" \
    --form-string "f_submitter=$(field submitter)" \
    --form-string "f_email=$(field email)" \
    --form-string "f_url=$(field url)" \
    --form-string "f_donateurl=$(field donateurl)" \
    --form-string "f_category=$(field category)" \
    --form-string "f_replaces=$(field replaces)" \
    --form-string "f_requirements=$(field requirements)" \
    --form-string "f_license=$(field license)" \
    --form-string "f_distributesubm=selected" \
    --form-string "f_distribute=on" \
    -F "f_passphrase=<-" \
    --form-string "f_text=$(body)" \
    --form-string "f_submit_go=Submit" \
    -F "f_userfile=@$lha;type=application/octet-stream"
unset PASS
if grep -qi 'as soon as possible' "$out"; then
    echo "OK      $lha"
    rm -f "$out"
else
    echo "ERRORE  $lha: risposta del sito in $out"
    echo "        (contiene la passphrase in chiaro: cancellalo dopo averlo letto)"
fi
echo "Coda: https://archives.arosworld.org/index.php?function=uploads"
'''


def write(path, lines):
    with open(path, "w", newline="\n") as fh:
        fh.write("\n".join(lines).rstrip("\n") + "\n")


def check(path, problems):
    raw = open(path, "rb").read()
    if b"\r" in raw:
        problems.append("%s: contains CR" % path)
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        problems.append("%s: not plain ASCII" % path)
        return
    for n, line in enumerate(text.split("\n"), 1):
        if len(line) > 78:
            problems.append("%s:%d: %d columns (max 78)" % (path, n, len(line)))


def main():
    archive = os.path.join(SRC, "edgesnap-sdk.lha")
    if not os.path.exists(archive):
        sys.exit("ERROR: %s missing - run scripts/make-sdk.sh first" % archive)
    fields, body = read_aminet()
    version = fields["Version"]
    data = open(archive, "rb").read()
    md5 = hashlib.md5(data).hexdigest()

    out = {}
    for sub, readme, lines in (
            ("os4depot-sdk", "edgesnap-sdk_lha.readme", os4depot(version, body)),
            ("morphos-storage-sdk", "edgesnap-sdk.readme", morphos(fields, body)),
            ("arosarchives-sdk", "edgesnap-sdk_lha.readme",
             arosarchives(version, body))):
        d = os.path.join(CH, sub)
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        shutil.copyfile(archive, os.path.join(d, "edgesnap-sdk.lha"))
        write(os.path.join(d, readme), lines)
        out[sub] = os.path.join(d, readme)

    form = MORPHOS_FORM.format(v=version, email=EMAIL, url=URL,
                               size=len(data), md5=md5)
    write(os.path.join(CH, "morphos-storage-sdk",
                       "MORPHOS-STORAGE-SDK-%s.txt" % version),
          form.split("\n"))

    if AROS_SDK_FILEID:
        what = "replacing FileID %s" % AROS_SDK_FILEID
        tail = "&replace=%s&mode=go" % AROS_SDK_FILEID
    else:
        what = "a new entry (first upload)"
        tail = "&mode=go"
    script = os.path.join(CH, "publish-arosarchives-sdk-%s.sh" % version)
    with open(script, "w", newline="\n") as fh:
        fh.write(AROS_SCRIPT.replace("@@VERSION@@", version)
                 .replace("@@WHAT@@", what).replace("@@TAIL@@", tail))
    os.chmod(script, 0o755)

    problems = []
    for path in out.values():
        check(path, problems)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    for sub, path in out.items():
        print("%-20s %s" % (sub, os.path.relpath(path, ROOT)))
    print("archive              edgesnap-sdk.lha %d byte, md5 %s"
          % (len(data), md5))
    print("aros archives        %s (%s)" % (os.path.relpath(script, ROOT), what))
    return 0


if __name__ == "__main__":
    sys.exit(main())
