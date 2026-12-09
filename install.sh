#!/usr/bin/env bash
set -euo pipefail
if [[ $# -lt 1 || $# -gt 2 ]]; then
    echo "Usage: $0 nao@PEPPER [pepper-humble.tar.gz]" >&2
    exit 2
fi
repo=$(cd "$(dirname "$0")" && pwd)
exec python3 "$repo/scripts/install_runtime.py" "$1" "${2:-$repo/.pepper-build/pepper-humble.tar.gz}"
