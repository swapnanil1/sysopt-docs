#!/usr/bin/env bash
set -euo pipefail
exec bash "$(dirname -- "$0")/[05] Local LLM/moe/linux/setup.sh" "$@"
