#!/usr/bin/env bash
# Installs the packages needed to build the ROM on Debian, Ubuntu and WSL.
set -euo pipefail

PACKAGES=(git build-essential binutils-mips-linux-gnu curl python3 python3-pip python3-venv libpng-dev libxml2-dev)

if ! command -v apt-get >/dev/null 2>&1; then
    echo "This installer only supports Debian/Ubuntu (including WSL). Install these packages yourself:" >&2
    echo "  ${PACKAGES[*]}" >&2
    echo "On macOS, follow https://github.com/zeldaret/mm/blob/main/docs/BUILDING_MACOS.md" >&2
    exit 1
fi

SUDO=""
if [ "$(id -u)" -ne 0 ]; then
    SUDO="sudo"
    echo "Installing build tools. If asked for a password, type your Linux/Ubuntu password"
    echo "(nothing shows on screen while you type) and press Enter."
fi

$SUDO apt-get update
$SUDO apt-get install -y "${PACKAGES[@]}"
