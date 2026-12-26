#!/usr/bin/env bash
# The memory measurement, locally (docs/how-it-works.md, "Memory"; docs/github-build.md, "Memory"): what a
# CI build's Memory job and normal play test give tools/mod_memory.py --measured, made here from the ROM scripts/build.sh
# left. The build's map read by tools/check_memory.py, the normal route played N times (each with a fresh seed of its
# own: scripts/playtest.sh), then mod_memory.py --measured over the runs, which takes the lowest of those it accepts
# and says whether MEASURED would change ("unchanged: nothing to paste" or "changed: paste the block ...").
#
# Usage: scripts/measure.sh [--runs N] [--load] [--build] [--out DIR]
#   --runs N   play the normal route N times (default 3)
#   --load     the last of several runs beside one busy process a core (load changes nothing in the game: the harness
#              is frame-locked; it proves that again)
#   --build    rebuild first when a source is newer than the ELF (otherwise that's refused)
#   --out DIR  where the runs go (default out/measure): memory.json, run-1/ ... run-N/
#
# Numbers only: nothing of the ROM leaves out/. Never in a trial checkout (its route isn't the normal one): with
# scripts/trial.sh, the local stand-in for both of CI's runs.
#
# Exit: mod_memory.py --measured's (0 a block printed, 1 every run refused), or 2 (can't measure: a trial checkout, the
# build missing or stale, a run that couldn't run), 3 (the play test's harness broke).
set -euo pipefail

MOD_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUNS=3
LOAD=0
BUILD=0
OUT="$MOD_DIR/out/measure"
while [ $# -gt 0 ]; do
    case "$1" in
        --runs) RUNS="$2"; shift ;;
        --load) LOAD=1 ;;
        --build) BUILD=1 ;;
        --out) OUT="$2"; shift ;;
        *) echo "usage: scripts/measure.sh [--runs N] [--load] [--build] [--out DIR]" >&2; exit 2 ;;
    esac
    shift
done
case "$RUNS" in
    ''|*[!0-9]*|0) echo "measure: --runs takes a number, 1 or more" >&2; exit 2 ;;
esac

if grep -q "mod_trial" "$MOD_DIR/src/mod_scenes.def" 2>/dev/null; then
    echo "measure: this is a trial checkout (src/mod_scenes.def has the trial's scenes): measure in the checkout you" \
        "commit from" >&2
    exit 2
fi
BUILT="$MOD_DIR/decomp/build/n64-us"
for f in "$BUILT/mm-n64-us.map" "$BUILT/mm-n64-us.elf" "$BUILT/mm-n64-us-compressed.z64"; do
    if [ ! -f "$f" ]; then
        echo "measure: $f isn't there (build the ROM first: scripts/build.sh)" >&2
        exit 2
    fi
done
STALE="$(cd "$MOD_DIR" && find src spec assets patches -type f -newer "$BUILT/mm-n64-us.elf" 2>/dev/null | head -20)"
if [ -n "$STALE" ]; then
    if [ "$BUILD" = 1 ]; then
        "$MOD_DIR/scripts/build.sh"
    else
        echo "measure: these are newer than the build (scripts/build.sh, or --build):" >&2
        echo "$STALE" | sed 's/^/  /' >&2
        exit 2
    fi
fi

mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
RUN="local run, commit $(git -C "$MOD_DIR" rev-parse --short HEAD)"
if [ -n "$(git -C "$MOD_DIR" status --porcelain 2>/dev/null)" ]; then
    RUN="$RUN with uncommitted changes"
fi
RUN="$RUN, $(date -u +%F)"

# (check_memory.py writes its JSON before it exits 1 under the floor: exactly when a measurement is wanted)
rm -f "$OUT/memory.json"
python3 "$MOD_DIR/tools/check_memory.py" "$BUILT/mm-n64-us.map" --json "$OUT/memory.json" --run "$RUN" || true
if [ ! -f "$OUT/memory.json" ]; then
    echo "measure: tools/check_memory.py wrote no memory.json" >&2
    exit 2
fi

LOADERS=()
stop_load() {
    for pid in "${LOADERS[@]}"; do
        kill "$pid" 2>/dev/null || true
    done
}
trap stop_load EXIT
for i in $(seq 1 "$RUNS"); do
    rm -rf "$OUT/run-$i"
    if [ "$LOAD" = 1 ] && [ "$RUNS" -gt 1 ] && [ "$i" = "$RUNS" ]; then
        for _ in $(seq 1 "$(nproc)"); do
            yes >/dev/null &
            LOADERS+=($!)
        done
        echo "measure: run $i of $RUNS beside $(nproc) busy processes"
    else
        echo "measure: run $i of $RUNS"
    fi
    set +e
    "$MOD_DIR/scripts/playtest.sh" --route normal --out "$OUT/run-$i" >"$OUT/run-$i.log" 2>&1
    status=$?
    set -e
    echo "measure: $(cat "$OUT/run-$i/verdict.txt" 2>/dev/null || echo "run $i: no verdict (exit $status)")"
    if [ "$status" -ge 2 ]; then
        echo "measure: run $i couldn't be played (scripts/playtest.sh exit $status: $OUT/run-$i.log)" >&2
        exit "$status"
    fi
done
stop_load
LOADERS=()

PLAYS=()
for i in $(seq 1 "$RUNS"); do
    PLAYS+=("$OUT/run-$i/playtest.json")
done
set +e
python3 "$MOD_DIR/tools/mod_memory.py" --measured "${PLAYS[@]}" "$OUT/memory.json"
status=$?
set -e
exit $status
