#!/usr/bin/env bash
# Foreground entry for manual launches.
set -euo pipefail
exec "${LLMS_ROOT:-$HOME/llms}/bin/ai" run "$@"
