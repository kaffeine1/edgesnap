#!/bin/sh
# Copyright (c) 2026 Michele Dipace <michele.dipace@kaffeine.net>
# SPDX-License-Identifier: MIT
#
# Build the AROS aarch64 lane (native Raspberry Pi) on the hosted bench
# and bring the binaries back, as scripts/build-aros.sh does for x86_64.
#   scripts/build-aros-aarch64.sh   -> build/aros-aarch64/{edgesnap.library,
#                                      EdgeSnap,EdgeSnapPrefs,esnaptest,sidebyside}
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
HOST="${ES_AROS_HOST:-codex_aros@ns31722153.ip-141-94-154.eu}"
KEY="${ES_AROS_KEY:-$HOME/.ssh/codex_aros_alma}"
WS="${ES_AROS_WS:-/srv/codex-aros/src/edgesnap-eval}"
TC="${ES_AROS_ARM_TOOLCHAIN:-/srv/codex-aros/src/toolchain-core-aarch64/bin}"
GENMODULE="${ES_AROS_ARM_GENMODULE:-/srv/codex-aros/src/core-raspi-aarch64-20260912/bin/linux-x86_64/tools/genmodule}"
# "new": the build for AROS built since 2026-11-24, on the headers of an
# AROS master of that date or later (see Makefile.aros-aarch64).
if [ "${1:-}" = new ]; then
    SYSROOT="${ES_AROS_ARM_NEW_SYSROOT:-/srv/codex-aros/src/sysroot-raspi-aarch64-master-20261213}"
    LANE=aros-arm64-new
else
    SYSROOT=
    LANE=aros-aarch64
fi
SSH="ssh -o BatchMode=yes -o ConnectTimeout=15 -i $KEY"

# The private diaries never leave this machine.
rsync -az -e "$SSH" --delete \
    --exclude build --exclude .git --exclude '*.local.md' --exclude '__pycache__' \
    "$ROOT/" "$HOST:$WS/"

$SSH "$HOST" "cd '$WS' && make -f Makefile.aros-aarch64 \
    AROS_TOOLCHAIN='$TC' GENMODULE='$GENMODULE' SYSROOT='$SYSROOT' \
    OUT='build/$LANE' clean all"

mkdir -p "$ROOT/build/$LANE"
for b in edgesnap.library EdgeSnap EdgeSnapPrefs esnaptest sidebyside; do
    scp -q -i "$KEY" "$HOST:$WS/build/$LANE/$b" "$ROOT/build/$LANE/$b"
    file "$ROOT/build/$LANE/$b" | grep -q "ARM aarch64.*AROS Research Operating System" \
        || { echo "ERROR: $b is not an AROS aarch64 binary" >&2; exit 1; }
    echo "$b: $(stat -f%z "$ROOT/build/$LANE/$b") byte, $LANE"
done
