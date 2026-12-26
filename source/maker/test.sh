#!/usr/bin/env bash
# The Zelda maker's test (maker/README.md, "Testing"): the runtime built (maker/build-runtime.sh, unless maker/out/ has
# it and --rebuild isn't given), each sample project written into it by makerkit (no compiler) and played in the
# emulator on its own route (its "playtest", maker_core...: the runtime's play test parts); and the core sample's test
# build into its second room (maker/README.md, "Test-play: start here"), played from power-on with no button pressed
# (route maker_start), and the core sample as a game that begins in it, and one that begins in Clock Town (maker/README.md,
# "How its game begins"), each from a new file (routes maker_begin and maker_town).
#
# Usage: maker/test.sh [--rebuild] [--frames] [PROJECT.json ...]   (maker/projects/*.json when none is named)
# Writes maker/out/: each project's NAME.z64 (from your own ROM: never share it), NAME.bps (its patch from the runtime)
# and run-NAME/ (the play test's numbers; with --frames its pictures too, of your ROM: never commit them); and the
# core's others, core-start.z64, core-begin.z64 and core-town.z64, and their run-core-*/. With MOD_OOT_ROM set (your ROM of Ocarina of Time), its
# models in a project are in its .z64 too (its .bps has a hole for each).
set -euo pipefail

MAKER=$(cd "$(dirname "$0")" && pwd)
OUT="$MAKER/out"
REBUILD=0
FRAMES=()
PROJECTS=()
for a in "$@"; do
    case "$a" in
        --rebuild) REBUILD=1 ;;
        --frames) FRAMES=(--render --frames) ;;
        *) PROJECTS+=("$(cd "$(dirname "$a")" && pwd)/$(basename "$a")") ;;
    esac
done
[ ${#PROJECTS[@]} -gt 0 ] || PROJECTS=("$MAKER"/projects/*.json)

if [ "$REBUILD" = 1 ] || [ ! -f "$OUT/runtime.json" ] || [ ! -f "$OUT/scratch.txt" ] || \
        [ ! -d "$(cat "$OUT/scratch.txt")" ]; then
    "$MAKER/build-runtime.sh" --out "$OUT"
fi
SCRATCH=$(cat "$OUT/scratch.txt")
# Your ROM of Ocarina of Time, for a project with models of it (as the kit's checks take it)
OOT=()
[ -z "${MOD_OOT_ROM:-}" ] || OOT=(--oot "$(realpath "$MOD_OOT_ROM")")
[ -z "${MAKER_ROM:-}" ] || OOT+=(--mm "$(realpath "$MAKER_ROM")")
# Start here's test: the core sample's first scene, its second room (each a place from 0), as makerkit's --test and
# the route's MAKER_TEST
START_TEST="0/1"
START_TEST_JSON='{"scene": 0, "room": 1}'
FAILED=()
for p in "${PROJECTS[@]}"; do
    name=$(basename "$p" .json)
    route=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("playtest", ""))' "$p")
    # (A route that starts in its project, not in the game: the project's a test build into its first room)
    TEST=(); TEST_JSON=
    if [ "$route" = maker_gear ] || [ "$route" = maker_moves ] || [ "$route" = maker_fights ]; then TEST=(--test 0/0); TEST_JSON='{"scene": 0, "room": 0}'; fi
    echo "== $name: written into the runtime"
    (cd "$MAKER" && python3 -m makerkit fill "$OUT/runtime.z64" "$p" --runtime "$OUT/runtime.json" "${OOT[@]}" "${TEST[@]}" \
        -o "$OUT/$name.z64" --bps "$OUT/$name.bps")
    if [ -z "$route" ]; then
        echo "== $name: no play test route (\"playtest\"): written only"
        continue
    fi
    echo "== $name: played (route $route)"
    if ! (cd "$SCRATCH" && MAKER_PROJECT="$p" MAKER_RUNTIME="$OUT/runtime.json" MAKER_KIT="$MAKER" \
            MAKER_TEST="$TEST_JSON" scripts/playtest.sh --route "$route" --rom "$OUT/$name.z64" --out "$OUT/run-$name" "${FRAMES[@]}"); then
        FAILED+=("$name")
    fi
    if [ "$name" = core ]; then
        echo "== core: a test build into its second room (start here), played from power-on (route maker_start)"
        (cd "$MAKER" && python3 -m makerkit fill "$OUT/runtime.z64" "$p" --runtime "$OUT/runtime.json" \
            --test "$START_TEST" -o "$OUT/core-start.z64")
        if ! (cd "$SCRATCH" && MAKER_PROJECT="$p" MAKER_RUNTIME="$OUT/runtime.json" MAKER_KIT="$MAKER" \
                MAKER_TEST="$START_TEST_JSON" scripts/playtest.sh --route maker_start --rom "$OUT/core-start.z64" \
                --out "$OUT/run-core-start" "${FRAMES[@]}"); then
            FAILED+=("core-start")
        fi
        for way in dungeon:begin town:town; do
            as=core-${way#*:}
            echo "== $as: the core as a game that begins in the ${way%:*}, from a new file (route maker_${way#*:})"
            python3 -c 'import json,sys; p = json.load(open(sys.argv[1])); p["begin"] = sys.argv[2]; json.dump(p, open(sys.argv[3], "w"))' \
                "$p" "${way%:*}" "$OUT/$as.json"
            (cd "$MAKER" && python3 -m makerkit fill "$OUT/runtime.z64" "$OUT/$as.json" --runtime "$OUT/runtime.json" \
                -o "$OUT/$as.z64")
            if ! (cd "$SCRATCH" && MAKER_PROJECT="$OUT/$as.json" MAKER_RUNTIME="$OUT/runtime.json" MAKER_KIT="$MAKER" \
                    scripts/playtest.sh --route "maker_${way#*:}" --rom "$OUT/$as.z64" --out "$OUT/run-$as" "${FRAMES[@]}"); then
                FAILED+=("$as")
            fi
        done
    fi
done
if [ ${#FAILED[@]} -gt 0 ]; then
    echo "== Failed: ${FAILED[*]}" >&2
    exit 1
fi
echo "== Every project played"
