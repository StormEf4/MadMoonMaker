#!/usr/bin/env bash
# The Zelda maker's smoke test (maker/README.md, "The smoke test"): every room of every scene of each project, Link put
# there and the game let run a little, in the emulator (the kit's play test harness, as maker/test.sh). For each room it
# checks that the room arrived (the runtime's live block says so), that the frames go on (no crash, no hang), that Link
# stands on a floor, and that the actors' heap keeps the kit's margin; it prints one line a room, and exits 1 if any
# failed.
#
# Each project is written into the runtime as test builds that start in one of its rooms (makerkit smoke: a spawn
# added to each room that has none, as few builds as the scenes' spawns allow, most often one), and each build is
# played on the route maker_smoke: booted straight into its first room, then the game's own scene change into each
# room after (the runtime's play test part maker_smoke.py).
#
# Usage: maker/smoke.sh [--rebuild] [--fights] [PROJECT.json ...]   (maker/projects/*.json when none is named)
# --fights: every boss and creature of the maker's is fought too: its body, its attacks, and beaten by the harness
# With MOD_OOT_ROM set (your ROM of Ocarina of Time), its models in a project are in the builds too; with
# MAKER_ROM (Majora's Mask's plain ROM), the game's own floors and walls.
# Writes maker/out/smoke/NAME/: build-N.json (the project with the spawns it adds), build-N.z64 (its test build, from
# your own ROM: never share it), plan.json, and run-N/ (the play test's numbers).
set -euo pipefail

MAKER=$(cd "$(dirname "$0")" && pwd)
OUT="$MAKER/out"
SMOKE="$OUT/smoke"
REBUILD=0
PROJECTS=()
for a in "$@"; do
    case "$a" in
        --rebuild) REBUILD=1 ;;
        --fights) export MAKER_SMOKE_FIGHTS=1 ;;
        -*) echo "usage: maker/smoke.sh [--rebuild] [--fights] [PROJECT.json ...]" >&2; exit 2 ;;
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
START=$(date +%s)
LINES="$SMOKE/lines.txt"
mkdir -p "$SMOKE"
: > "$LINES"
BROKE=0

for p in "${PROJECTS[@]}"; do
    name=$(basename "$p" .json)
    dir="$SMOKE/$name"
    echo "== $name"
    if ! (cd "$MAKER" && python3 -m makerkit smoke "$OUT/runtime.z64" "$p" --runtime "$OUT/runtime.json" \
            "${OOT[@]}" --out "$dir" > "$SMOKE/$name.log" 2>&1); then
        cat "$SMOKE/$name.log" >&2
        echo "  $name: FAILED: makerkit couldn't write its smoke builds" | tee -a "$LINES"
        continue
    fi
    builds=$(python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["builds"]))' "$dir/plan.json")
    for ((k = 0; k < builds; k++)); do
        IFS=$'\t' read -r project test rom < <(python3 -c '
import json, sys
b = json.load(open(sys.argv[1]))["builds"][int(sys.argv[2])]
print("\t".join([b["project"], json.dumps(b["test"]), b["rom"]]))' "$dir/plan.json" "$k")
        set +e
        (cd "$SCRATCH" && MAKER_PROJECT="$project" MAKER_RUNTIME="$OUT/runtime.json" MAKER_KIT="$MAKER" \
            MAKER_TEST="$test" MAKER_SMOKE="$dir/plan.json" MAKER_SMOKE_BUILD="$k" \
            scripts/playtest.sh --route maker_smoke --rom "$rom" --out "$dir/run-$k" > "$dir/run-$k.log" 2>&1)
        status=$?
        set -e
        if [ "$status" -ge 2 ]; then
            BROKE=1
        fi
        # One line a room, from the run's report (its steps "smoke: SCENE/ROOM", their notes and failures)
        python3 - "$dir/plan.json" "$k" "$dir/run-$k/playtest.json" "$status" <<'EOF' | tee -a "$LINES"
import json, sys
plan, k, report_path, status = json.load(open(sys.argv[1])), int(sys.argv[2]), sys.argv[3], int(sys.argv[4])
try:
    report = json.load(open(report_path))
except (OSError, ValueError):
    report = {"steps": [], "failure": {"message": f"the play test didn't run (exit {status}: see run-{k}.log)"}}
steps = {s["name"]: s for s in report.get("steps", [])}
stopped = (report.get("failure") or {}).get("message", "")
for room in plan["builds"][k]["rooms"]:
    label = f"{room['scene']}/{room['room']}"
    added = " (a spawn added for the test)" if room["added"] else ""
    s = steps.get(f"smoke: {label}")
    if s is None:
        print(f"  {label}: FAILED: not reached, the run stopped before it ({stopped})")
    elif s["result"] == "pass":
        print(f"  {label}: ok: {s['notes']['smoke']}{added}")
    else:
        message = s.get("failure", {}).get("message", s["result"])
        print(f"  {label}: FAILED: {message[len(label) + 2:] if message.startswith(label + ': ') else message}{added}")
room_steps = {f"smoke: {r['scene']}/{r['room']}" for r in plan["builds"][k]["rooms"]}
f = report.get("failure") or {}
if f and f.get("step") not in room_steps:
    print(f"  (the run, build {k}): FAILED: {f.get('step', '')}: {f.get('message', '')}")
if k == 0:
    for u in plan["unchecked"]:
        print(f"  {u['scene']}/{u['room']}: not checked: {u['why']}")
EOF
    done
done

failed=$(grep -c ": FAILED: " "$LINES" || true)
unchecked=$(grep -c ": not checked: " "$LINES" || true)
ok=$(grep -c ": ok: " "$LINES" || true)
echo "== $ok rooms ok, $failed failed, $unchecked not checked, in $(( $(date +%s) - START )) s"
if [ "$failed" -gt 0 ] || [ "$BROKE" = 1 ]; then
    echo "== The smoke test failed (each run's numbers: $SMOKE/NAME/run-N/playtest.md)" >&2
    exit 1
fi
echo "== Every room passed"
