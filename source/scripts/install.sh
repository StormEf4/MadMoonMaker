#!/usr/bin/env bash
# One command from a fresh checkout to a built ROM that plays like plain Majora's Mask, with the kit in (README.md,
# "Install").
#
# Usage: scripts/install.sh [--no-playtest] [/path/to/your/majoras-mask-us.z64]
#   With no ROM named, the one in rom/ (as scripts/build.sh finds it). Your ROM is the North American (US) 1.0 release;
#   it's checked, copied into the decomp, and never committed (rom/ and decomp/ are ignored by git).
#
# 1. The build's packages (scripts/install-deps.sh: Debian, Ubuntu, WSL)
# 2. The patch maker: Floating IPS (flips) at the commit CI pins (.github/workflows/build-patch.yml's FLIPS_COMMIT),
#    built into /usr/local/bin unless a flips is already on the path; without it the ROM still builds, with no .bps
# 3. The play test's emulator: Ubuntu 24.04's mupen64plus packages at the versions CI pins
#    (build-patch.yml's M64P_CORE_VERSION and M64P_RSP_VERSION), or the system's own where those aren't offered
#    (another Ubuntu)
# 4. The ROM built: scripts/build.sh (the decomp set up at DECOMP_COMMIT, the patch applied, the mod's files copied in),
#    out/mm-mod.z64, its patch out/mm-mod.bps and the patcher out/patcher/, the player's path checked
# 5. The ROM played: scripts/playtest.sh, the normal route (boot, a new file, the game's opening, Clock Town's four
#    parts and Termina Field), its verdict last
# --no-playtest leaves out steps 3 and 5.
set -euo pipefail

MOD_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PLAYTEST=1
ROM=""
for a in "$@"; do
    case "$a" in
        --no-playtest) PLAYTEST=0 ;;
        -h|--help) sed -n 2,19p "$0"; exit 0 ;;
        -*) echo "install.sh: unknown option $a" >&2; exit 2 ;;
        *) ROM="$a" ;;
    esac
done
if [ -n "$ROM" ] && [ ! -f "$ROM" ]; then
    echo "install.sh: no file $ROM" >&2
    exit 1
fi

SUDO=""
if [ "$(id -u)" -ne 0 ]; then
    SUDO="sudo"
fi

# A version CI pins, read from its workflow
pin() { sed -n "s/^ *$1: *//p" "$MOD_DIR/.github/workflows/build-patch.yml" | head -1; }

# Floating IPS built at a commit into /usr/local/bin: fails at the first step that fails
build_flips() {
    git clone --quiet https://github.com/Alcaro/Flips "$1/flips" &&
        git -C "$1/flips" checkout --quiet "$2" &&
        make -C "$1/flips" TARGET=cli CFLAGS=-O2 -j"$(nproc)" >/dev/null &&
        $SUDO install -m 755 "$1/flips/flips" /usr/local/bin/flips
}

echo "==> 1. The build's packages"
"$MOD_DIR/scripts/install-deps.sh"

echo "==> 2. The patch maker: Floating IPS (flips)"
if command -v flips >/dev/null 2>&1; then
    echo "== flips is already here: $(command -v flips)"
else
    flips_commit="$(pin FLIPS_COMMIT)"
    flips_tmp="$(mktemp -d)"
    if [ -n "$flips_commit" ] && build_flips "$flips_tmp" "$flips_commit"; then
        echo "== flips at $flips_commit (CI's), in /usr/local/bin"
    else
        echo "warning: flips couldn't be built: the ROM builds without its .bps (README.md, \"Sharing your mod\")" >&2
    fi
    rm -rf "$flips_tmp"
fi

if [ "$PLAYTEST" = 1 ]; then
    echo "==> 3. The play test's emulator (mupen64plus)"
    core="$(pin M64P_CORE_VERSION)"
    rsp="$(pin M64P_RSP_VERSION)"
    packages=(libmupen64plus2 libmupen64plus-dev mupen64plus-rsp-hle)
    if [ -n "$core" ] && [ -n "$rsp" ] &&
        $SUDO apt-get install -y libmupen64plus2="$core" libmupen64plus-dev="$core" mupen64plus-rsp-hle="$rsp"; then
        echo "== mupen64plus $core, its RSP plugin $rsp (CI's versions)"
    else
        echo "warning: CI's mupen64plus versions aren't offered here (they're Ubuntu 24.04's): installing this system's" \
            "own, which the play test may read differently" >&2
        $SUDO apt-get install -y "${packages[@]}"
    fi
fi

echo "==> 4. The ROM built"
if [ -n "$ROM" ]; then
    "$MOD_DIR/scripts/build.sh" "$ROM"
else
    "$MOD_DIR/scripts/build.sh"
fi

if [ "$PLAYTEST" = 1 ]; then
    echo "==> 5. The ROM played in the emulator"
    "$MOD_DIR/scripts/playtest.sh"
fi

echo
echo "Installed: out/mm-mod.z64 builds$([ "$PLAYTEST" = 1 ] && echo " and plays")$([ -f "$MOD_DIR/out/mm-mod.bps" ] &&
    echo ", its patch out/mm-mod.bps"). Next: README.md, \"A first thing\"."
