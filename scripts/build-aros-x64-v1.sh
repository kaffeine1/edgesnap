#!/bin/sh
# Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net>
# SPDX-License-Identifier: MIT
#
# Build the AROS x86_64 ABIv1 lane: the current AROS sources (nightlies,
# AROS.games), not AROS One's ABIv11. The compiler is the one an AROS
# master build made for itself, in a Docker volume on this Mac; its
# x86_64-aros-gcc knows its own SDK, so the Makefile gets no
# AROS_SDK_ROOT, and the ELF header keeps the linker's ABI version 1.
#   scripts/build-aros-x64-v1.sh  -> build/aros-x86_64-v1/{EdgeSnap,...}
#
# ES_X64V1_VOLUME  the Docker volume holding the AROS build (/w)
# ES_X64V1_BUILD   the AROS build directory inside it
# ES_X64V1_IMAGE   the container image that runs its tools
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
VOLUME="${ES_X64V1_VOLUME:-aros-raspi-build}"
BUILD="${ES_X64V1_BUILD:-/w/build-x64}"
IMAGE="${ES_X64V1_IMAGE:-gcc:14-arm64}"
OUT="$ROOT/build/aros-x86_64-v1"
TOOLS="$BUILD/bin/linux-aarch64/tools"

mkdir -p "$OUT"
# The sources go in on stdin and the binaries come back on stdout, so
# nothing of the project stays in the volume; make talks on stderr.
# The private diaries never leave this machine.
COPYFILE_DISABLE=1 tar -C "$ROOT" -cf - --exclude ./build --exclude ./.git \
    --exclude '*.local.md' --exclude '__pycache__' --exclude ./agents . |
docker run -i --rm -v "$VOLUME:/w" "$IMAGE" bash -c "
    set -e
    src=\$(mktemp -d)
    tar -xf - -C \"\$src\"
    cd \"\$src\"
    make -f Makefile.aros-x86_64 AROS_TOOLCHAIN='$TOOLS/crosstools' \
        GENMODULE='$TOOLS/genmodule' AROS_ELF_ABIVERSION= \
        OUT=build/aros-x86_64-v1 clean all >&2
    tar -C build/aros-x86_64-v1 -cf - edgesnap.library EdgeSnap \
        EdgeSnapPrefs esnaptest sidebyside
" | tar -xf - -C "$OUT"

for b in edgesnap.library EdgeSnap EdgeSnapPrefs esnaptest sidebyside; do
    f="$OUT/$b"
    file "$f" | grep -q "x86-64.*AROS Research Operating System" \
        || { echo "ERROR: $b is not an AROS x86_64 binary" >&2; exit 1; }
    # ABI version 1 at offset 8 (ABIv11 has 0x0b there)
    [ "$(xxd -s 8 -l 1 -p "$f")" = "01" ] \
        || { echo "ERROR: $b is not marked ABIv1" >&2; exit 1; }
    echo "$b: $(stat -f%z "$f") byte, AROS x86_64 ABIv1"
done
