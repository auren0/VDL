#!/usr/bin/env bash
# Setup for Linux / macOS: creates .venv and installs vdl.
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
PYTHON="${PYTHON:-python3}"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
    echo "Python 3.10+ is required, but '$PYTHON' was not found." >&2
    exit 1
fi

if [[ ! -d .venv ]]; then
    echo "Creating virtual environment..."
    if ! "$PYTHON" -m venv .venv; then
        echo "Could not create the venv. On Debian/Ubuntu: sudo apt install python3-venv" >&2
        exit 1
    fi
fi

echo "Installing dependencies..."
./.venv/bin/python -m pip install --upgrade pip --quiet
./.venv/bin/python -m pip install --quiet -e .

chmod +x vdl.sh 2>/dev/null || true

echo
echo "Done. Try it:"
echo "  ./vdl.sh https://youtu.be/VIDEO"
echo
echo "For a global 'vdl' command:"
echo "  source .venv/bin/activate"
echo "  vdl https://youtu.be/VIDEO"

if [[ "${1:-}" == "--link" ]]; then
    mkdir -p "$HOME/.local/bin"
    ln -sf "$PWD/.venv/bin/vdl" "$HOME/.local/bin/vdl"
    echo
    echo "Linked: $HOME/.local/bin/vdl"
    echo "Make sure ~/.local/bin is in your PATH."
fi
