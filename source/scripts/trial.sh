#!/usr/bin/env bash
# The trial build, played locally (docs/github-build.md, "A trial build"; docs/adding-things.md, "A step in the play
# test"): this checkout copied to a scratch directory outside it, the copy made a trial checkout and built there
# (MOD_TRIAL=1 scripts/build.sh: tools/kit.py trial writes the trial's scenes, its event and its door into the copy,
# never into this checkout), the trial route played in it (scripts/playtest.sh --route trial), and only its report
# brought back into out/trial/ here (playtest.json, playtest.md, verdict.txt, trial.md: numbers only). The copy has no
# .git, so nothing can be committed from it, and it's removed afterwards unless --keep.
#
# With scripts/measure.sh (the normal route and the memory measurement), the local stand-in for both of CI's runs.
#
# Usage: scripts/trial.sh [--dir DIR] [--keep] [--seed N] [--only STEPS] [--repeat N] [--no-jitter] [--cpu C] [--render]
#   --dir DIR    the scratch copy (default ${TMPDIR:-/tmp}/mm-mod-trial-$USER): never inside this checkout
#   --keep       leave the copy there afterwards
#   --seed, --only, --repeat, --no-jitter, --cpu, --render: the play test's (scripts/playtest.sh; --render's numbers
#                only: never --frames, whose pictures would stay in the copy)
#
# Exit: the play test's (0 passed, 1 failed, 2 couldn't run, 3 the harness broke), or 2 if the copy can't be made or
# built.
set -euo pipefail

MOD_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIR="${TMPDIR:-/tmp}/mm-mod-trial-${USER:-$(id -un)}"
KEEP=0
PASS=()
while [ $# -gt 0 ]; do
    case "$1" in
        --dir) DIR="$2"; shift ;;
        --keep) KEEP=1 ;;
        --seed|--only|--repeat|--seeds|--cpu|--trace) PASS+=("$1" "$2"); shift ;;
        --no-jitter|--render) PASS+=("$1") ;;
        *) echo "usage: scripts/trial.sh [--dir DIR] [--keep] [--seed N] [--only STEPS] [--repeat N] [--no-jitter]" \
            "[--cpu C] [--render]" >&2; exit 2 ;;
    esac
    shift
done

if grep -q "mod_trial" "$MOD_DIR/src/mod_scenes.def" 2>/dev/null; then
    echo "trial: this checkout is a trial checkout already (src/mod_scenes.def has the trial's scenes)" >&2
    exit 2
fi
for need in "$MOD_DIR/decomp/extracted/n64-us" "$MOD_DIR/rom/baserom.z64"; do
    if [ ! -e "$need" ]; then
        echo "trial: $need isn't there: run scripts/setup.sh with your ROM first (scripts/build.sh)" >&2
        exit 2
    fi
done
mkdir -p "$(dirname "$DIR")"
REAL_DIR="$(realpath -m "$DIR")"
case "$REAL_DIR/" in
    "$MOD_DIR"/*|"$MOD_DIR/")
        echo "trial: $DIR is inside this checkout: the trial is built in a copy outside it" >&2
        exit 2 ;;
esac
case "$MOD_DIR/" in
    "$REAL_DIR"/*)
        echo "trial: $DIR holds this checkout: the copy would replace it" >&2
        exit 2 ;;
esac

rm -rf "$REAL_DIR"
cleanup() {
    if [ "$KEEP" = 0 ]; then
        rm -rf "$REAL_DIR"
    fi
}
trap cleanup EXIT
echo "trial: copying this checkout to $REAL_DIR"
cp -a --reflink=auto "$MOD_DIR" "$REAL_DIR"
rm -rf "$REAL_DIR/.git" "$REAL_DIR/out"

echo "trial: building the trial there (MOD_TRIAL=1 scripts/build.sh)"
if ! (cd "$REAL_DIR" && MOD_TRIAL=1 scripts/build.sh); then
    echo "trial: the trial build failed (its log: $REAL_DIR/out/build-log.txt$([ "$KEEP" = 1 ] || echo ", removed: --keep keeps it"))" >&2
    mkdir -p "$MOD_DIR/out/trial"
    cp "$REAL_DIR/out/build-log.txt" "$MOD_DIR/out/trial/build-log.txt" 2>/dev/null || true
    exit 2
fi

set +e
(cd "$REAL_DIR" && scripts/playtest.sh --route trial --out "$REAL_DIR/out/trial" "${PASS[@]}")
status=$?
set -e

mkdir -p "$MOD_DIR/out/trial"
for f in playtest.json playtest.md verdict.txt playtest-repeat.json playtest-repeat.md; do
    if [ -f "$REAL_DIR/out/trial/$f" ]; then
        cp "$REAL_DIR/out/trial/$f" "$MOD_DIR/out/trial/$f"
    fi
done
if [ -f "$REAL_DIR/out/trial.md" ]; then
    cp "$REAL_DIR/out/trial.md" "$MOD_DIR/out/trial/trial.md"
fi
for run in "$REAL_DIR"/out/trial/run-*; do
    if [ -d "$run" ]; then
        mkdir -p "$MOD_DIR/out/trial/$(basename "$run")"
        for f in playtest.json playtest.md verdict.txt; do
            if [ -f "$run/$f" ]; then
                cp "$run/$f" "$MOD_DIR/out/trial/$(basename "$run")/$f"
            fi
        done
    fi
done
echo "trial: the report is in out/trial/ ($(cat "$MOD_DIR/out/trial/verdict.txt" 2>/dev/null || echo "no verdict"))"
exit $status
