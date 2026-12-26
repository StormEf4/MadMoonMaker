#!/usr/bin/env bash
# Prepares a copy of the Majora's Mask decompilation (zeldaret/mm) with this mod applied.
#
# Usage: scripts/setup.sh [--discard] [decomp_dir]   (default: ./decomp)
#
# - Fetches zeldaret/mm at the commit pinned in DECOMP_COMMIT (only that commit, to keep the download small)
# - Applies patches/*.patch (the hooks into vanilla code)
# - Copies the mod's new source files (src/), assets (assets/, such as music and text) and ROM layout lists (spec/)
#   into the decomp tree
#
# The decomp directory is managed by this script: when DECOMP_COMMIT or the patches change, the vanilla files are
# reset and the new patches applied. Safe to run repeatedly. It won't reset vanilla files that have edits not saved
# into the patches (tools/kit.py save-patch saves them; --discard throws them away), and it removes the copies of files
# the mod no longer has (renamed or deleted in src/, assets/ or spec/).
set -euo pipefail

MOD_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DISCARD=0
if [ "${1:-}" = --discard ]; then
    DISCARD=1
    shift
fi
DECOMP_DIR="${1:-$MOD_DIR/decomp}"
DECOMP_REPO="${DECOMP_REPO:-https://github.com/zeldaret/mm.git}"
DECOMP_COMMIT="$(tr -d '[:space:]' < "$MOD_DIR/DECOMP_COMMIT")"
PATCH_MARKER=.mod_patches_applied
# What `git diff` showed right after the patches were applied, and the mod's files copied in last time
APPLIED_DIFF=.mod_patches_applied.diff
COPIED=.mod_copied_files

if [ ! -d "$DECOMP_DIR/.git" ]; then
    git init --quiet "$DECOMP_DIR"
    git -C "$DECOMP_DIR" remote add origin "$DECOMP_REPO"
fi

cd "$DECOMP_DIR"

patches_hash="$(cat "$MOD_DIR"/patches/*.patch | git hash-object --stdin)"

vanilla_diff() {
    git --no-pager diff --no-color --no-ext-diff
}

# Several sessions may share the decomp, and edits to its vanilla files live only there until they're saved into the
# patch: refuse to reset them unless they're what was applied, or what the patches now are (just saved)
refuse_unsaved_edits() {
    local current
    [ "$DISCARD" = 1 ] && return
    current="$(vanilla_diff | git hash-object --stdin)"
    if [ "$current" = "$(git hash-object --stdin < /dev/null)" ] || [ "$current" = "$patches_hash" ] ||
        { [ -f "$APPLIED_DIFF" ] && [ "$current" = "$(git hash-object "$APPLIED_DIFF")" ]; } ||
        { [ -f "$PATCH_MARKER" ] && [ "$current" = "$(cat "$PATCH_MARKER")" ]; }; then
        return
    fi
    echo "error: $DECOMP_DIR has edits to vanilla files that aren't saved into patches/, and setup would reset them." >&2
    echo "  Save them first: tools/kit.py save-patch (git -C decomp diff > patches/0001-mod-hooks.patch)," >&2
    echo "  or throw them away: scripts/setup.sh --discard. What isn't saved (or what the patches changed since):" >&2
    if [ -f "$APPLIED_DIFF" ]; then
        diff "$APPLIED_DIFF" <(vanilla_diff) | head -n 20 | sed 's/^/    /' >&2
    else
        diff <(cat "$MOD_DIR"/patches/*.patch) <(vanilla_diff) | head -n 20 | sed 's/^/    /' >&2
    fi
    exit 1
}

if [ "$(git rev-parse --quiet --verify HEAD || true)" != "$DECOMP_COMMIT" ]; then
    echo "==> Fetching decomp commit $DECOMP_COMMIT from $DECOMP_REPO"
    git fetch --quiet --depth 1 origin "$DECOMP_COMMIT"
    # Drop the previous version's patches before moving to the new commit
    if git rev-parse --quiet --verify HEAD >/dev/null; then
        refuse_unsaved_edits
    fi
    git checkout --quiet -- . 2>/dev/null || true
    rm -f "$PATCH_MARKER"
    git checkout --quiet --detach FETCH_HEAD
fi

if [ -f "$PATCH_MARKER" ] && [ "$(cat "$PATCH_MARKER")" = "$patches_hash" ]; then
    echo "==> Patches already applied"
else
    if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
        refuse_unsaved_edits
        echo "==> Resetting vanilla files for the updated patches"
        git checkout --quiet -- .
    fi
    for patch in "$MOD_DIR"/patches/*.patch; do
        echo "==> Applying $(basename "$patch")"
        if ! git apply "$patch"; then
            echo "error: $(basename "$patch") does not apply to decomp commit $DECOMP_COMMIT." >&2
            exit 1
        fi
    done
    vanilla_diff > "$APPLIED_DIFF"
    echo "$patches_hash" > "$PATCH_MARKER"
fi

echo "==> Copying mod sources"
# Copies of files the mod no longer has (renamed or deleted) go, so they can't be built or included by mistake. The
# models made in Blender (assets/models/) stay in the mod: tools/import_model.py reads them and writes their C into
# src/, and the decomp's Makefile would take every PNG under its assets/ for a texture of its own (ZAPD, its format read
# from its name) and fail on theirs
copied="$(cd "$MOD_DIR" && find src assets spec -type f ! -path '*/__pycache__/*' ! -path 'assets/models/*' | sort)"
if [ -f "$COPIED" ]; then
    comm -23 "$COPIED" <(echo "$copied") | while IFS= read -r f; do
        if git ls-files --error-unmatch -- "$f" >/dev/null 2>&1; then
            echo "warning: $f is no longer in the mod, but it's a file of the decomp's own: left as it is" >&2
        elif [ -e "$f" ]; then
            echo "==> Removing $f (no longer in the mod)"
            rm -f "$f"
        fi
    done
fi
echo "$copied" > "$COPIED"
cp -R "$MOD_DIR/src/." "$DECOMP_DIR/src/"
(cd "$MOD_DIR" && tar -cf - --exclude=./assets/models ./assets) | tar -xf - -C "$DECOMP_DIR"
cp -R "$MOD_DIR/spec/." "$DECOMP_DIR/spec/"

echo "==> Decomp ready at $DECOMP_DIR"
