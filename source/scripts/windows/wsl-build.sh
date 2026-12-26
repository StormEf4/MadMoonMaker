#!/usr/bin/env bash
# Runs inside WSL (Ubuntu), started by Build-Windows.bat.
#
# Usage: wsl-build.sh <mod folder as a /mnt/... path> <ROM as a /mnt/... path>
#
# Building straight from the Windows folder (/mnt/c/...) is very slow and fragile, so the mod is copied to the Linux
# home folder and built there. The downloaded decomp and extracted assets stay there between builds, and the result
# is copied back to the Windows folder's out\.
set -uo pipefail

WIN_MOD_DIR="$1"
ROM="$2"
WORK="$HOME/mm-mod"

mkdir -p "$WORK"
# Refresh the mod files, keeping the decomp (big download and extracted assets) from previous builds
find "$WORK" -mindepth 1 -maxdepth 1 ! -name decomp ! -name out -exec rm -rf {} +
tar -C "$WIN_MOD_DIR" --exclude=./decomp --exclude=./out --exclude=./rom --exclude=./.git -cf - . | tar -C "$WORK" -xf -
# Undo Windows line endings, in case a tool on the Windows side added them
find "$WORK" \( -path "$WORK/decomp" -o -path "$WORK/out" \) -prune -o -type f \
    \( -name '*.sh' -o -name '*.py' -o -name '*.patch' -o -name '*.c' -o -name '*.h' -o -name '*.inc' \
    -o -name 'DECOMP_COMMIT' \) \
    -exec sed -i 's/\r$//' {} +
chmod +x "$WORK"/scripts/*.sh "$WORK"/tools/*.sh "$WORK"/tools/*.py

"$WORK/scripts/build.sh" "$ROM"
status=$?

mkdir -p "$WIN_MOD_DIR/out"
cp -f "$WORK"/out/* "$WIN_MOD_DIR/out/" 2>/dev/null
exit $status
