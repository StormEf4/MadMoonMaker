#!/usr/bin/env bash
# Host-compiler syntax/type check of C files inside a prepared decomp tree,
# using stub asset headers so no ROM is required.
#
# Usage: tools/syntax_check.sh <decomp_dir> <file.c> [more files...]
# (file paths are relative to <decomp_dir>)
# SYNTAX_INCLUDE=<dir>: searched first for includes (check.sh's stand-ins for the mod's scene list)
set -euo pipefail

MOD_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DECOMP_DIR="$(cd "$1" && pwd)"
shift

STUB_DIR="$DECOMP_DIR/.mod_stub_assets"
if [ ! -d "$STUB_DIR" ]; then
    python3 "$MOD_DIR/tools/gen_stub_asset_headers.py" "$DECOMP_DIR" "$STUB_DIR"
fi

# Same flags as the decomp's CC_CHECK step (see its Makefile), plus the stub include dir.
FLAGS=(
    -fno-builtin -fsyntax-only -funsigned-char -std=gnu89 -m32
    -DNON_MATCHING -DAVOID_UB -DCC_CHECK=1
    -D_LANGUAGE_C -D_MIPS_SZLONG=32 -DF3DEX_GBI_2 -DF3DEX_GBI_PL -DGBI_DOWHILE -DMM_VERSION=N64_US
    -DMIPSEB -D_MIPS_FPSET=16 -D_MIPS_ISA=2 -D_ABIO32=1 -D_MIPS_SIM=_ABIO32 -D_MIPS_SZINT=32 -D_MIPS_SZPTR=32
    -Iinclude -Iinclude/libc -Isrc -Ibuild/n64-us -I. -Iextracted/n64-us -I"$STUB_DIR"
    -Wall -Wextra -Wno-unknown-pragmas -Wno-unused-parameter -Wno-unused-variable -Wno-missing-braces
    -Wno-unused-but-set-variable -Wno-unused-label -Wno-sign-compare -Wno-tautological-compare
    -Werror=implicit-int -Werror=implicit-function-declaration -Werror=int-conversion
    -Werror=incompatible-pointer-types
)

FIRST=()
if [ -n "${SYNTAX_INCLUDE:-}" ]; then
    FIRST=(-I"$SYNTAX_INCLUDE")
fi

# Each file checked on its own, CHECK_JOBS at a time (the CPUs by default), "== file" before its own diagnostics; the
# status is 1 when any file failed
cd "$DECOMP_DIR"
export FLAGS_LIST
FLAGS_LIST="$(printf '%s\n' "${FIRST[@]}" "${FLAGS[@]}")"
status=0
printf '%s\0' "$@" | xargs -0 -P "${CHECK_JOBS:-$(nproc 2>/dev/null || echo 4)}" -n 1 bash -c '
    mapfile -t flags <<< "$FLAGS_LIST"
    out="$(gcc "${flags[@]}" "$1" 2>&1)" && rc=0 || rc=$?
    printf "== %s\n%s" "$1" "${out:+$out
}"
    exit $(( rc ? 1 : 0 ))' _ || status=1
exit $status
