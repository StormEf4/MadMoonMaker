#!/usr/bin/env bash
# The play test (docs/how-it-works.md, "The play test"): the ROM the build made, booted in mupen64plus with no window
# and no sound, played along a route that waits on the game's own state (tools/playtest/route.py), and its numbers and
# pass or fail written to <out>/playtest.json and <out>/playtest.md. Nothing of the ROM is copied anywhere.
#
# Usage: scripts/playtest.sh [--route normal|trial|sweep] [--seed N | --no-jitter] [--only STEPS] [--repeat N [--seeds A..B]]
#                            [--render] [--frames] [--out DIR] [--rom ROM] [--elf ELF]
#        scripts/playtest.sh --list [--route normal|trial|sweep]   (the route's step names)
#        scripts/playtest.sh --trial-scratch [scripts/trial.sh's options]   (the trial built in a scratch copy of
#                            this checkout and its route played there: scripts/trial.sh)
#        scripts/playtest.sh --selftest [--render] [--cpu C] [--out DIR]   (no ROM: the harness on its own test program)
#
#   --route trial   the trial build's route (a checkout tools/kit.py trial wrote into: MOD_TRIAL=1 scripts/build.sh)
#   --route sweep   every scene of the game's warped into at noon on day 1 and 22:00 on day 3, each arrival measured
#                   (the heaps, the object space, the engine's lists): numbers, an opt-in route (about 3 minutes here)
#   --seed N        the core's interrupt jitter seeded N: the same seed plays the same run, frame for frame, on any
#                   machine at any speed (default a fresh seed, recorded in playtest.json; a failure's report prints
#                   the command that reproduces it)
#   --no-jitter     the core's interrupt timing not randomized at all: a fixed baseline (the seed unused)
#   --cpu C         the core's CPU: dynarec (the recompiler, CI's and the default), cached or pure (its interpreters):
#                   a failure that comes under the recompiler on every seed and never under pure is the emulator's
#   --only STEPS    only these steps (comma separated, each a step's name or the start of one: --list), with the start
#                   (boot to South Clock Town), the steps they need first and the memory route's story put back
#   --repeat N      the run N times, seeds 1 to N (or --seeds A..B), each into <out>/run-<seed>/, then each step's
#                   passes, frames and failed seeds in <out>/playtest-repeat.json and .md: a timing-sensitive step is
#                   tried with --only STEP --repeat 10 before one green run is trusted
#   --trace STEP    that step traced frame by frame (the camera, the fill, the main music, the distortion and quake,
#                   Link's cutscene action) into playtest.json's traces: tools/playtest/compare.py compares two runs'
#                   (a before and after of a move onto the kit, both --no-jitter or one seed)
#   --render        the rendered pass: a real video plugin (Rice's) under xvfb-run, and the screen's brightness
#   --frames        also the pictures at each place, into <out>/frames (they're made from your ROM: keep them to
#                   yourself)
# Defaults: --out out/playtest, --rom decomp/build/n64-us/mm-mod-filled.z64 (the game with the pieces of other games
# your ROMs filled, which scripts/build.sh leaves there and never in out/), else decomp/build/n64-us/mm-n64-us-compressed.z64
# (the ROM the patch makes, when nothing was filled), --elf decomp/build/n64-us/mm-n64-us.elf (its symbols). The ROM
# played is checked against the build's record (decomp/build/n64-us/mm-mod-fill.json) by its sha1.
#
# Needs Ubuntu 24.04's packages (the versions CI pins: .github/workflows/build-patch.yml):
#   sudo apt-get install libmupen64plus2 libmupen64plus-dev mupen64plus-rsp-hle
#   and for --render: xvfb mupen64plus-video-rice libgl1-mesa-dri
# The self-test also needs the MIPS binutils the build installs (binutils-mips-linux-gnu).
#
# Exit: 0 passed, 1 failed (a crash, a hang, a place not reached...), 2 couldn't run (the emulator or a file missing),
# 3 the harness itself broke (in its setup, or during the run: a step's own bug, a read outside RDRAM, the harness stuck).
set -euo pipefail

MOD_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROUTE=normal
RENDER=0
FRAMES=0
SELFTEST=0
LIST=0
OUT="$MOD_DIR/out/playtest"
ROM=""
FILLED="$MOD_DIR/decomp/build/n64-us/mm-mod-filled.z64"
HOLLOW="$MOD_DIR/decomp/build/n64-us/mm-n64-us-compressed.z64"
FILL_RECORD="$MOD_DIR/decomp/build/n64-us/mm-mod-fill.json"
ELF="$MOD_DIR/decomp/build/n64-us/mm-n64-us.elf"
EXTRA=()
if [ "${1:-}" = "--trial-scratch" ]; then
    shift
    exec "$MOD_DIR/scripts/trial.sh" "$@"
fi
while [ $# -gt 0 ]; do
    case "$1" in
        --route) ROUTE="$2"; shift ;;
        --render) RENDER=1 ;;
        --frames) FRAMES=1; RENDER=1 ;;
        --selftest) SELFTEST=1 ;;
        --out) OUT="$2"; shift ;;
        --rom) ROM="$2"; shift ;;
        --elf) ELF="$2"; shift ;;
        --verbose) EXTRA+=(--verbose) ;;
        --minutes) EXTRA+=(--minutes "$2"); shift ;;
        --seed) EXTRA+=(--seed "$2"); shift ;;
        --no-jitter) EXTRA+=(--no-jitter) ;;
        --cpu) EXTRA+=(--cpu "$2"); shift ;;
        --only) EXTRA+=(--only "$2"); shift ;;
        --repeat) EXTRA+=(--repeat "$2"); shift ;;
        --seeds) EXTRA+=(--seeds "$2"); shift ;;
        --trace) EXTRA+=(--trace "$2"); shift ;;
        --list) LIST=1 ;;
        *) echo "usage: scripts/playtest.sh [--route normal|trial|sweep] [--seed N | --no-jitter] [--only STEPS]" \
            "[--repeat N [--seeds A..B]] [--trace STEP] [--cpu dynarec|cached|pure] [--render] [--frames] [--out DIR] [--rom ROM] [--elf ELF]" \
            "| --list [--route R] | --selftest [--out DIR]" >&2; exit 2 ;;
    esac
    shift
done
if [ "$LIST" = 1 ]; then
    exec python3 "$MOD_DIR/tools/playtest/route.py" --list --route "$ROUTE"
fi
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"

# The three plugins of the mod's own, built against the core's headers
BUILD="$(mktemp -d)"
trap 'rm -rf "$BUILD"' EXIT
if [ ! -f /usr/include/mupen64plus/m64p_plugin.h ]; then
    echo "play test: mupen64plus's headers aren't installed (sudo apt-get install libmupen64plus-dev)" >&2
    exit 2
fi
for plugin in video input audio; do
    if ! gcc -O2 -Wall -Wextra -Wno-unused-parameter -shared -fPIC -o "$BUILD/harness_$plugin.so" \
        "$MOD_DIR/tools/playtest/$plugin.c"; then
        echo "play test: tools/playtest/$plugin.c didn't build" >&2
        exit 2
    fi
done

if [ "$SELFTEST" = 1 ]; then
    # The test program as a ROM: its code is the boot code the PIF runs from the RSP's data memory (0xA4000040)
    mips-linux-gnu-as -march=vr4300 -32 -o "$BUILD/boot.o" "$MOD_DIR/tools/playtest/selftest/boot.s"
    mips-linux-gnu-ld -Ttext=0xA4000040 -e Selftest_Main -o "$BUILD/boot.elf" "$BUILD/boot.o"
    mips-linux-gnu-objcopy -O binary -j .text "$BUILD/boot.elf" "$BUILD/boot.bin"
    python3 - "$BUILD/boot.bin" "$BUILD/selftest.z64" <<'EOF'
import struct, sys
code = open(sys.argv[1], "rb").read()
assert len(code) <= 0x1000 - 0x40, "the test program is larger than the boot code's room"
# A ROM header: big-endian, clock rate, entry point, release; the name; then the boot code; 1 MB in all
header = struct.pack(">IIII", 0x80371240, 0x0000000F, 0x80000400, 0x0000144B) + bytes(16)
header += b"MMWTF PLAY TEST".ljust(20, b" ") + bytes(7) + b"NZZE" + b"\0"
rom = (header + code).ljust(0x100000, b"\0")
open(sys.argv[2], "wb").write(rom)
EOF
    ARGS=(--selftest --selftest-rom "$BUILD/selftest.z64" --selftest-elf "$BUILD/boot.elf" --plugins "$BUILD" \
        --out "$OUT" "${EXTRA[@]}")
    set +e
    if [ "$RENDER" = 1 ]; then
        xvfb-run -a -s "-screen 0 640x480x24" python3 "$MOD_DIR/tools/playtest/route.py" "${ARGS[@]}" --render
    else
        python3 "$MOD_DIR/tools/playtest/route.py" "${ARGS[@]}"
    fi
    status=$?
    set -e
    exit $status
fi

# The filled ROM when the build filled one, else the hollow one
if [ -z "$ROM" ]; then
    ROM="$HOLLOW"
    if [ -f "$FILLED" ]; then
        ROM="$FILLED"
    fi
fi
for what in "$ROM" "$ELF"; do
    if [ ! -f "$what" ]; then
        echo "play test: $what isn't there (build the ROM first: scripts/build.sh)" >&2
        exit 2
    fi
done
# The ROM played is the one the build made (its sha1 against the build's record), never a stale one
if ! python3 "$MOD_DIR/tools/foreign.py" check-rom "$ROM" --record "$FILL_RECORD"; then
    exit 2
fi
ARGS=(--rom "$ROM" --elf "$ELF" --plugins "$BUILD" --out "$OUT" --route "$ROUTE" --mod "$MOD_DIR" "${EXTRA[@]}")
if [ "$RENDER" = 1 ]; then
    ARGS+=(--render)
    if [ "$FRAMES" = 1 ]; then
        ARGS+=(--frames)
    fi
    if ! command -v xvfb-run >/dev/null 2>&1; then
        echo "play test: the rendered pass needs xvfb-run (sudo apt-get install xvfb mupen64plus-video-rice" \
            "libgl1-mesa-dri)" >&2
        exit 2
    fi
    set +e
    xvfb-run -a -s "-screen 0 640x480x24" python3 "$MOD_DIR/tools/playtest/route.py" "${ARGS[@]}"
    status=$?
    set -e
    exit $status
fi
set +e
python3 "$MOD_DIR/tools/playtest/route.py" "${ARGS[@]}"
status=$?
set -e
exit $status
