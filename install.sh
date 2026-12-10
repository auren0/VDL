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

# Global 'vdl' command: symlink into ~/.local/bin, never replacing anything else.
BIN_DIR="$HOME/.local/bin"
LINK="$BIN_DIR/vdl"
TARGET="$PWD/.venv/bin/vdl"

mkdir -p "$BIN_DIR"
if [[ -L "$LINK" && "$(readlink "$LINK")" == "$TARGET" ]]; then
    linked=1
elif [[ -e "$LINK" || -L "$LINK" ]]; then
    linked=0
    echo "Warning: $LINK already exists and is not our symlink; leaving it untouched." >&2
else
    ln -s "$TARGET" "$LINK"
    linked=1
fi

echo
if (( ! linked )); then
    echo "Done, but the global 'vdl' command was not installed. Run it with:"
    echo "  $PWD/vdl.sh https://youtu.be/VIDEO"
    echo "To install it, remove or rename $LINK and re-run ./install.sh"
    exit 0
fi

echo "Done. From any directory:"
echo "  vdl https://youtu.be/VIDEO"

if [[ ":$PATH:" != *":$BIN_DIR:"* ]]; then
    echo
    echo "$BIN_DIR is not in your PATH. Add it with:"
    case "$(basename -- "${SHELL:-bash}")" in
        fish) echo '  fish_add_path ~/.local/bin' ;;
        zsh)  echo "  echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.zshrc && source ~/.zshrc" ;;
        *)    echo "  echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.bashrc && source ~/.bashrc" ;;
    esac
fi
