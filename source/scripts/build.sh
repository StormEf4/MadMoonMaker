#!/usr/bin/env bash
# Builds the modded ROM.
#
# Usage: scripts/build.sh [path/to/MajorasMask-US.z64] [decomp_dir]
#
# Without a ROM path, the ROM is taken from the rom/ folder. It must be the North American (US) 1.0 release of
# The Legend of Zelda: Majora's Mask (.z64, .n64 or .v64). It is only read locally to extract the game's assets; it is
# never modified or uploaded.
#
# Your Ocarina of Time (US 1.0) and Super Mario 64 (US) ROMs may sit in rom/ beside it (up to three ROMs there, told
# apart by their headers), or be named by MOD_OOT_ROM and MOD_SM64_ROM. Without them the build makes the same ROM and
# the same .bps (the pieces of those games are holes, zeros: docs/how-it-works.md, "Pieces of other games: the fill");
# with them it also checks the pieces' programs against them, fills a copy of the ROM as the patcher would, and checks
# the player's path gives that same game. The filled ROM is never in out/: it's decomp/build/n64-us/mm-mod-filled.z64
# (what scripts/playtest.sh plays), its record beside it.
#
# Output: out/mm-mod.z64 (the game without the other games' pieces), out/mm-mod.bps (when `flips`
#         is installed), out/patcher/ (the patcher that fills the pieces from a player's own ROMs)
# Log:    out/build-log.txt
#
# Options (environment variables):
#   MOD_OOT_ROM, MOD_SM64_ROM   your Ocarina of Time (US 1.0) and Super Mario 64 (US) ROMs, when they aren't in rom/
#   MOD_TRIAL=1      A trial build: tools/kit.py trial writes a trial scene of the mod's own and a door to it into
#                    THIS checkout before the game is compiled (its door's spot read from your ROM), for a checkout
#                    that's thrown away afterwards (the CI build's trial_scene; docs/github-build.md, "A trial build").
#                    Output: out/mm-mod-trial.z64 and out/trial.md (what it has, where its door is)
# (Two masks on a new file's C buttons, for testing, are the developer kit's Test masks: src/mod_dev.def, turned on on the
# title screen's Options page or with the Developer Kit, never a build option)
set -euo pipefail

MOD_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROM_ARG="${1:-}"
DECOMP_DIR="${2:-$MOD_DIR/decomp}"
OUT_DIR="$MOD_DIR/out"
LOG="$OUT_DIR/build-log.txt"
JOBS="${JOBS:-$(nproc 2>/dev/null || echo 4)}"
# The mod changes code, so the output can't match the original ROM byte for byte.
MAKE_ARGS=(VERSION=n64-us NON_MATCHING=1 COMPARE=0 -j"$JOBS")
BASEROM="$DECOMP_DIR/baseroms/n64-us/baserom.z64"
MOD_TRIAL="${MOD_TRIAL:-0}"
OUT_NAME=mm-mod
if [ "$MOD_TRIAL" = 1 ]; then
    OUT_NAME=mm-mod-trial
fi

mkdir -p "$OUT_DIR"
: > "$LOG"

# The other games' ROMs named by the environment, made absolute (the build runs from the decompilation's folder)
for var in MOD_OOT_ROM MOD_SM64_ROM; do
    if [ -n "${!var:-}" ]; then
        if [ ! -f "${!var}" ]; then
            echo "error: $var names ${!var}, which isn't a file" >&2
            exit 1
        fi
        export "$var=$(cd "$(dirname "${!var}")" && pwd)/$(basename "${!var}")"
    fi
done

# Runs a build step with its output going to the log, printing only a summary line.
step() {
    local message="$1"
    local start=$SECONDS
    shift
    printf '==> %s... ' "$message"
    echo "#### $message" >> "$LOG"
    if "$@" >> "$LOG" 2>&1; then
        printf 'done (%ds)\n' $((SECONDS - start))
    else
        printf 'FAILED\n\n'
        echo "------------------------------ last lines of the log ------------------------------"
        tail -n 30 "$LOG"
        echo "-----------------------------------------------------------------------------------"
        echo
        echo "The build failed while: $message"
        echo "The full log is in out/build-log.txt. If you ask for help, include that file."
        exit 1
    fi
}

missing_packages() {
    local pkg
    for pkg in git build-essential binutils-mips-linux-gnu curl python3 python3-pip python3-venv libpng-dev \
        libxml2-dev; do
        dpkg -s "$pkg" >/dev/null 2>&1 || echo "$pkg"
    done
}

echo "Majora's Mask mod kit - ROM builder"
echo

# 1. Build tools
if command -v dpkg >/dev/null 2>&1; then
    if [ -n "$(missing_packages)" ]; then
        echo "==> Some build tools are missing: $(missing_packages | tr '\n' ' ')"
        "$MOD_DIR/scripts/install-deps.sh"
        echo
    fi
else
    for cmd in git make gcc mips-linux-gnu-ld curl python3; do
        if ! command -v "$cmd" >/dev/null 2>&1; then
            echo "error: '$cmd' is not installed. See the README for the build requirements." >&2
            exit 1
        fi
    done
fi

# 2. Decompilation + mod
step "Downloading the decompilation and applying the mod" "$MOD_DIR/scripts/setup.sh" "$DECOMP_DIR"

# Build options (again after the trial's setup, which copies the mod's files in afresh)
build_options() {
    # make doesn't track the mod's scene lines and save flags z_sram_NES.c includes (below), so always rebuild it
    rm -f "$DECOMP_DIR/build/n64-us/src/code/z_sram_NES.o"
    # Nor the mod's text (assets/text/mod_message_data.h, included by the game's message_data.h), so always re-encode it
    rm -f "$DECOMP_DIR/build/n64-us/assets/text/message_data.enc.h"
    # Nor the mod's own scenes (src/mod_scenes.def and src/code/mod_scene_entrances.inc.c, included by the game's scene
    # tables), so always rebuild the files that hold their lines (z_sram_NES.o is above)
    rm -f "$DECOMP_DIR/build/n64-us/src/code/z_scene_table.o" "$DECOMP_DIR/build/n64-us/src/code/z_parameter.o"
    # and the world map's region rows (src/mod_scene_regions.h, included by z64inventory.h): the files that hold and
    # read them
    rm -f "$DECOMP_DIR/build/n64-us/src/code/z_inventory.o" "$DECOMP_DIR/build/n64-us/src/code/z_scene.o" \
        "$DECOMP_DIR/build/n64-us/src/overlays/kaleido_scope/ovl_kaleido_scope/z_kaleido_map.o"
    # Nor the mod's own objects (src/mod_objects.def, included by the game's object table through
    # src/mod_object_table.h): always rebuild the file that holds their lines (gObjectTable). Nor the actor table's
    # lines (include/tables/actor_table.h, the patch's): the file that holds them (gActorOverlayTable), so a new actor
    # or object is in a ROM built over an earlier build
    rm -f "$DECOMP_DIR/build/n64-us/src/code/object_table.o" "$DECOMP_DIR/build/n64-us/src/code/z_actor_dlftbls.o"
    # and the mod's sound effects (src/mod_sfx.def, through src/mod_sfx_bank.h, included by the game's sound effect bank
    # tables): the files that hold their parameters and count each bank's (sequence 0 tracks its own includes)
    rm -f "$DECOMP_DIR/build/n64-us/src/audio/sfx_params.o" "$DECOMP_DIR/build/n64-us/src/audio/code_8019AF00.o"
    # Nor the mod's songs (src/mod_sequence_table.h, included by the game's sequence table): the sequence order the
    # audio tables are built from and the file that holds the table's lines (code_8019AF00.o is above)
    rm -f "$DECOMP_DIR/build/n64-us/assets/audio/sequence_order.in" \
        "$DECOMP_DIR/build/n64-us/src/audio/tables/sequence_table.o"
    # Nor the fill's lines (src/mod_foreign.def, through src/mod_foreign.h): the registry that holds each piece's kind
    rm -f "$DECOMP_DIR/build/n64-us/src/code/z_mod_foreign.o"
}
build_options

# 3. ROM
rom=""
if [ -n "$ROM_ARG" ]; then
    rom="$ROM_ARG"
elif [ ! -f "$BASEROM" ]; then
    roms=()
    while IFS= read -r f; do
        roms+=("$f")
    done < <(find "$MOD_DIR/rom" -maxdepth 1 -type f \( -iname '*.z64' -o -iname '*.n64' -o -iname '*.v64' \) \
        2>/dev/null | sort)
    if [ "${#roms[@]}" -eq 1 ]; then
        rom="${roms[0]}"
    elif [ "${#roms[@]}" -eq 0 ]; then
        echo
        echo "Your Majora's Mask (US) ROM is needed. Either copy it into the 'rom' folder and run this again, or run:"
        echo "  scripts/build.sh /path/to/your/rom.z64"
        exit 1
    elif [ "${#roms[@]}" -le 3 ]; then
        # Majora's Mask beside Ocarina of Time and Super Mario 64: the one whose header says Majora's Mask
        if ! rom="$(python3 "$MOD_DIR/tools/foreign.py" pick-mm "${roms[@]}")"; then
            echo "  or run: scripts/build.sh /path/to/your/rom.z64"
            exit 1
        fi
    else
        echo
        echo "There are more than three ROMs in the 'rom' folder. Keep only your Majora's Mask (US), Ocarina of Time"
        echo "(US 1.0) and Super Mario 64 (US) ROMs there, or run:"
        echo "  scripts/build.sh /path/to/your/rom.z64"
        exit 1
    fi
fi
if [ -n "$rom" ]; then
    echo "==> Checking the ROM ($(basename "$rom"))"
    mkdir -p "$(dirname "$BASEROM")"
    if ! python3 "$MOD_DIR/tools/prepare_rom.py" "$rom" "$BASEROM.tmp"; then
        rm -f "$BASEROM.tmp"
        exit 1
    fi
    # Only one baserom may exist; the decomp would pick up any other one first
    rm -f "$(dirname "$BASEROM")"/baserom.n64 "$(dirname "$BASEROM")"/baserom.v64
    mv "$BASEROM.tmp" "$BASEROM"
fi

cd "$DECOMP_DIR"

# The decomp's tools Makefile downloads the IDO compilers with a plain `curl -sL`, which saves a failed download (an
# error page, a rate limit) as the archive, and tar then fails on it. They're fetched here first, retried and checked
# to really be gzip archives; the Makefile sees them already there and skips its own download
# A release file through GitHub's API (signed in with GITHUB_TOKEN): its id from the release's asset list, then the
# file itself
fetch_release_asset() {
    local version="$1" name="$2" dest="$3" asset
    asset="$(curl -fsSL -H "Authorization: Bearer $GITHUB_TOKEN" \
        "https://api.github.com/repos/decompals/ido-static-recomp/releases/tags/$version" |
        python3 -c 'import json,sys; print(next(a["url"] for a in json.load(sys.stdin)["assets"] if a["name"] == sys.argv[1]))' "$name")" ||
        return 1
    curl -fsSL --retry 3 --retry-delay 5 -H "Authorization: Bearer $GITHUB_TOKEN" -H "Accept: application/octet-stream" \
        "$asset" -o "$dest"
}

fetch_compilers() {
    local os version archive url tries
    case "$(uname -s)" in
        Darwin) os=macos ;;
        *) os=linux ;;
    esac
    version="$(sed -n 's/^IDO_RECOMP_VERSION *:= *//p' tools/Makefile)"
    mkdir -p tools/compiler_archives/archives
    for ido in 5.3 7.1; do
        archive="tools/compiler_archives/archives/ido-$ido-recomp-$os.tar.gz"
        url="https://github.com/decompals/ido-static-recomp/releases/download/$version/ido-$ido-recomp-$os.tar.gz"
        if [ -f "$archive" ] && gzip -t "$archive" 2>/dev/null; then
            continue
        fi
        rm -f "$archive"
        for tries in 1 2 3 4 5; do
            if curl -fsSL --retry 3 --retry-delay 5 "$url" -o "$archive" && gzip -t "$archive" 2>/dev/null; then
                break
            fi
            rm -f "$archive"
            # The same file through GitHub's API, signed in (a CI run has GITHUB_TOKEN): a different route from the
            # anonymous release link, which is what keeps failing on CI runners
            if [ -n "${GITHUB_TOKEN:-}" ] && fetch_release_asset "$version" "ido-$ido-recomp-$os.tar.gz" "$archive" &&
                gzip -t "$archive" 2>/dev/null; then
                echo "IDO $ido: downloaded through the GitHub API"
                break
            fi
            rm -f "$archive"
            # Where it failed, for the log: the status of each hop of the redirect
            echo "IDO $ido: download $tries failed ($(curl -sS -o /dev/null -L -w '%{http_code} at %{url_effective}' "$url" 2>&1)), trying again"
            sleep $((tries * 5))
        done
        if [ ! -f "$archive" ]; then
            echo "Couldn't download IDO $ido from $url"
            return 1
        fi
    done
}

# 4. One-time preparation: Python environment, build tools, asset extraction from the ROM
if [ ! -f .mod_setup_done ]; then
    echo "==> First build: preparing everything. This takes a while (10-30 minutes), later builds are much faster."
    step "Creating the Python environment" make venv
    step "Downloading the compilers" fetch_compilers
    step "Building the decomp tools and unpacking the ROM" make "${MAKE_ARGS[@]}" setup
    step "Extracting the game's models, textures and text" make "${MAKE_ARGS[@]}" assets
    touch .mod_setup_done
fi
# The decomp's audio tools, again when the patch has changed them (sfc keeps each zero book, a hole of the fill, its
# own): a checkout set up before keeps its old binaries otherwise. Nothing to do when they're up to date
step "Building the decomp's audio tools" make -C tools/audio

# The trial (MOD_TRIAL=1): written into this checkout now that the ROM is extracted (its door's spot is read from it),
# then copied into the decomp as any change of the mod's is
if [ "$MOD_TRIAL" = 1 ]; then
    step "Writing the trial scene and its door (a test build)" python3 "$MOD_DIR/tools/kit.py" trial \
        --decomp "$DECOMP_DIR" --summary "$OUT_DIR/trial.md"
    step "Copying the trial into the decompilation" "$MOD_DIR/scripts/setup.sh" "$DECOMP_DIR"
    build_options
    echo "==> A trial build: $(sed -n 's/.*Its door: \*\*\(.*\)\*\*\./\1/p' "$OUT_DIR/trial.md")"
fi

# 5. Build
# The pieces of other games: which of their ROMs this build has (a line each, names and versions only), and, for each
# piece whose game's ROM is here, its committed program and header still what that ROM gives (a stale one fails the
# build: re-run tools/foreign.py write). Nothing of the last build's fill is kept: the filled ROM is made again below
FILLED="$DECOMP_DIR/build/n64-us/mm-mod-filled.z64"
FILL_RECORD="$DECOMP_DIR/build/n64-us/mm-mod-fill.json"
rm -f "$FILLED" "$FILL_RECORD"
python3 "$MOD_DIR/tools/foreign.py" roms | sed 's/^/==> /'
step "Checking the pieces of other games against your ROMs" python3 "$MOD_DIR/tools/foreign.py" verify
# The place lines (the trial's door line too) against the ROM's scenes, extracted above: tools/check_places.py's checks
# that need them (check.sh, with no ROM, only notes it skipped them)
step "Checking the place lines against the ROM's scenes" python3 "$MOD_DIR/tools/check_places.py" "$MOD_DIR" \
    "$DECOMP_DIR"
# The mod's messages against the game's own (extracted from the ROM above): only the ids are compared
step "Checking the mod's text ids against the game's" python3 "$MOD_DIR/tools/check_game_text_ids.py" \
    "$MOD_DIR/assets/text/mod_message_data.h" extracted/n64-us/text/message_data.h
# (make knows nothing of the headers a C file includes: the objects a changed one leaves stale go first)
step "Finding what a changed header leaves to compile again" python3 "$MOD_DIR/tools/stale_objects.py" "$DECOMP_DIR"
step "Compiling the game and the mod" make "${MAKE_ARGS[@]}" rom
# Every file of the built ROM against the base ROM's by name: the game's own unchanged but for what the mod means to
# change (tools/check_rom_files.py prints names and numbers only)
step "Checking the built ROM's files against the game's" python3 "$MOD_DIR/tools/check_rom_files.py" . "$MOD_DIR"
step "Compressing the ROM" make "${MAKE_ARGS[@]}" compress
# The holes' places (known only now, after linking) into the ROM's fill table, then the ROM the patch is made from
# checked to hold no byte of another game: every hole zeros, every mark 0
HOLLOW=build/n64-us/mm-n64-us-compressed.z64
step "Writing the holes' places into the fill table" python3 "$MOD_DIR/tools/foreign.py" fixup "$HOLLOW" \
    build/n64-us/mm-n64-us.map
step "Checking every hole of the ROM is empty" python3 "$MOD_DIR/tools/foreign.py" zero-holes "$HOLLOW"

cp "$HOLLOW" "$OUT_DIR/$OUT_NAME.z64"

# Optional: a .bps patch that can be shared and applied to a US .z64 ROM with any patcher (from the base ROM in its
# .z64 form, which tools/prepare_rom.py made)
rm -f "$OUT_DIR/$OUT_NAME.bps"
if command -v flips >/dev/null 2>&1; then
    step "Creating the .bps patch" flips --create --bps "$BASEROM" "$OUT_DIR/$OUT_NAME.z64" "$OUT_DIR/$OUT_NAME.bps"
fi
# The patcher a player fills the pieces with (tools/fillkit.py as it is, and its page), the .bps beside it: the folder
# HOW-TO-PATCH.txt has the player put the ROMs in
rm -rf "$OUT_DIR/patcher"
PATCHER_BPS=()
if [ -f "$OUT_DIR/$OUT_NAME.bps" ]; then
    PATCHER_BPS=(--bps "$OUT_DIR/$OUT_NAME.bps")
fi
step "Writing the patcher" python3 "$MOD_DIR/tools/foreign.py" patcher "$OUT_DIR/patcher" \
    ${PATCHER_BPS[@]+"${PATCHER_BPS[@]}"}
# The player's manual as a booklet page beside it (docs/guide/, in the look of an N64 instruction booklet)
if [ -d "$MOD_DIR/docs/guide" ]; then
    step "Writing the instruction booklet" python3 "$MOD_DIR/tools/booklet.py" "$OUT_DIR/patcher/Instruction-Booklet.html"
fi

# The fill, as the patcher does it, into a copy that never goes in out/ (the play test's ROM): the pieces your ROMs
# allow, each filled piece's display lists walked (the segment audit), what was filled recorded beside it
step "Filling the pieces of other games your ROMs have" python3 "$MOD_DIR/tools/foreign.py" fill "$HOLLOW" \
    "$FILLED" --record "$FILL_RECORD"
# The player's path from scratch: the .bps on the base ROM, then the shipped patcher with your ROMs, must give that
# same game, byte for byte
if [ -f "$OUT_DIR/$OUT_NAME.bps" ]; then
    step "Checking the player's path gives the same game" python3 "$MOD_DIR/tools/foreign.py" player-path \
        "$BASEROM" "$OUT_DIR/$OUT_NAME.bps" "$OUT_DIR/patcher/mm-mod-patcher.py" --record "$FILL_RECORD"
else
    echo "==> The player's path isn't checked: there's no .bps (install flips to make one)"
fi
# No file to be published holds a run of a filled piece (the .bps, the log, the patcher, a trial's summary), nor the
# repo's tracked files' integer literals read as bytes: by content
if [ -f "$FILLED" ]; then
    leak_files=("$OUT_DIR"/*.bps "$LOG" "$OUT_DIR"/patcher/* "$OUT_DIR"/*.md "$OUT_DIR"/*.json)
    step "Checking nothing to be published holds a piece of another game" python3 "$MOD_DIR/tools/foreign.py" \
        leakscan --filled "$FILLED" --literals "${leak_files[@]}"
fi

echo
echo "Success! Your modded ROM is: out/$OUT_NAME.z64. Open it in your N64 emulator."
echo "Share the patch, never the ROM (README.md, \"Sharing your mod\"): a mod with pieces of Ocarina of Time or Mario 64"
echo "gets them filled by the patcher, out/patcher/mm-mod-patcher.html, from the player's own ROMs."
