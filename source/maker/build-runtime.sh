#!/usr/bin/env bash
# The Zelda maker's runtime (maker/README.md), built once with the decomp's toolchain: a throwaway copy of this
# checkout with the runtime put in (maker/runtime/apply.py), built, and its manifest written. The copy is like the
# trial build's: never commit from it.
#
# Usage: maker/build-runtime.sh [--out DIR] [--scratch DIR] [--check]
#   --out      where its files go (maker/out/ by default): runtime.z64 (made from your own ROM: never share it),
#              runtime.bps (the patch from your ROM to it: what's shared), runtime.json (its manifest), and
#              runtime-id.txt
#   --scratch  the copy (${TMPDIR:-/tmp}/maker-runtime-N by default, N this checkout's own number: made again each
#              time)
#   --check    also run scripts/check.sh in the copy (every check of the kit's, on the runtime)
# Needs this checkout installed (scripts/install.sh YOUR_ROM.z64: its decomp set up with your ROM and built once).
set -euo pipefail

KIT=$(cd "$(dirname "$0")/.." && pwd)
OUT="$KIT/maker/out"
SCRATCH="${TMPDIR:-/tmp}/maker-runtime-$(printf %s "$KIT" | cksum | cut -d' ' -f1)"
CHECK=0
while [ $# -gt 0 ]; do
    case "$1" in
        --out) OUT=$2; shift 2 ;;
        --scratch) SCRATCH=$2; shift 2 ;;
        --check) CHECK=1; shift ;;
        *) sed -n 2,13p "$0"; exit 2 ;;
    esac
done
[ -d "$KIT/decomp/include" ] || { echo "build-runtime: $KIT isn't installed (scripts/install.sh YOUR_ROM.z64 first)" >&2; exit 1; }
case "$(cd "$(dirname "$SCRATCH")" && pwd)/$(basename "$SCRATCH")/" in
    "$KIT"/*) echo "build-runtime: the copy can't be inside the checkout ($SCRATCH)" >&2; exit 1 ;;
esac
mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd)
START=$(date +%s)

echo "== 1. A throwaway copy of the checkout: $SCRATCH"
rm -rf "$SCRATCH"
mkdir -p "$SCRATCH"
# cp -a, not tar: the decomp's Python is an absolute link, which GNU tar won't make again. maker/out goes: the
# copy's own build writes its out/.
cp -a "$KIT/." "$SCRATCH/"
rm -rf "$SCRATCH/maker/out"

echo "== 2. The runtime put in (the kit's own commands, then the runtime's sources and edits)"
cd "$SCRATCH"
python3 maker/runtime/apply.py "$SCRATCH"

echo "== 3. Built once"
scripts/setup.sh
scripts/build.sh
if [ "$CHECK" = 1 ]; then
    scripts/check.sh
fi
NAME=$(sed -n 's/^OUT_NAME=//p' scripts/build.sh | head -1)
ROM="$SCRATCH/out/$NAME.z64"
[ -f "$ROM" ] || { echo "build-runtime: no $ROM after the build" >&2; exit 1; }

echo "== 4. Its manifest, its ROM and its patch: $OUT"
python3 maker/runtime/manifest.py "$SCRATCH" "$ROM" "$OUT/runtime.json"
cp "$ROM" "$OUT/runtime.z64"
if [ -f "$SCRATCH/out/$NAME.bps" ]; then
    cp "$SCRATCH/out/$NAME.bps" "$OUT/runtime.bps"
else
    echo "build-runtime: no patch made (no Floating IPS: scripts/install.sh builds it)" >&2
fi
cp "$SCRATCH/maker-runtime-id.txt" "$OUT/runtime-id.txt"
echo "$SCRATCH" > "$OUT/scratch.txt"
echo "== Done in $(( $(date +%s) - START )) s: runtime $(head -1 "$OUT/runtime-id.txt") in $OUT"
