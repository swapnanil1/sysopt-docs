#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
packages=(base-devel cmake ninja git openssl curl python tar gzip diffutils hip-runtime-amd hipblas rocblas rocminfo)
if [[ " $* " != *" --dry-run "* && " $* " != *" --check "* && " $* " != *" --help "* && " $* " != *" --offline "* ]] && " $* " != *" --rollback "* && command -v pacman >/dev/null; then
    if ! pacman -Q "${packages[@]}" >/dev/null 2>&1; then
        printf 'Missing prerequisites. Command: sudo pacman -Syu --needed %s\n' "${packages[*]}"
        read -rp 'Run this system upgrade and install dependencies? [y/N] ' answer
        [[ $answer == [yY] ]] || exit 1
        sudo pacman -Syu --needed "${packages[@]}"
    fi
fi
exec python3 -B "$here/setup.py" "$@"
