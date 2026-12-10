#!/usr/bin/env bash
# Convenience launcher that works without activating the virtualenv.
set -euo pipefail

DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PY="$DIR/.venv/bin/python"

if [[ ! -x "$PY" ]]; then
    echo "vdl: virtualenv not found. Run: bash \"$DIR/install.sh\"" >&2
    exit 1
fi

exec "$PY" -m vdl "$@"
