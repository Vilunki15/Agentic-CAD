#!/usr/bin/env bash
# Linux (Ubuntu/Debian) and macOS: install OpenSCAD, Python and a venv with CadQuery for this
# workspace. Run once after cloning:   tools/setup.sh
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [ "$(uname)" = "Darwin" ]; then
    if ! command -v brew >/dev/null 2>&1; then
        echo "Homebrew is needed first. Install it from https://brew.sh (one command), then run"
        echo "this script again."
        exit 1
    fi
    echo "== brew: git, Python 3.12, OpenSCAD"
    brew install git python@3.12
    if ls -d /Applications/OpenSCAD*.app "$HOME"/Applications/OpenSCAD*.app >/dev/null 2>&1; then
        echo "OpenSCAD is already installed"
    else
        # The 2021.01 cask is disabled in Homebrew (fails Gatekeeper); the snapshot is signed.
        brew install --cask openscad@snapshot
    fi
    PY="$(brew --prefix python@3.12)/bin/python3.12"
    OSC="$(ls -d /Applications/OpenSCAD*.app "$HOME"/Applications/OpenSCAD*.app 2>/dev/null | head -1)/Contents/MacOS/OpenSCAD"
else
    echo "== apt: OpenSCAD, Python, GL/X libraries CadQuery (OCP/VTK) needs, xvfb for headless PNG"
    sudo apt-get update
    sudo apt-get install -y openscad git python3 python3-venv python3-pip \
        libgl1 libglu1-mesa libxrender1 libxcursor1 libxft2 libxinerama1 libxi6 libfontconfig1 \
        xvfb
    PY=python3
    OSC=openscad
    if ! "$PY" -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
        echo "NOTE: $("$PY" --version) is older than 3.11, so pip installs an older CadQuery."
        echo "      Ubuntu 24.04 / Debian 12 or newer is recommended."
    fi
fi

echo "== venv + CadQuery (about 1.8 GB)"
"$PY" -m venv "$ROOT/.venv"
"$ROOT/.venv/bin/pip" install --upgrade pip
"$ROOT/.venv/bin/pip" install cadquery trimesh manifold3d

if [ -t 0 ] && [ -z "$(git -C "$ROOT" config user.name || true)" ]; then
    echo "== git: the agent commits every version of your models. Which name should the commits have?"
    read -r -p "Name (a nickname is fine): " gname
    gname="${gname:-CAD user}"
    git -C "$ROOT" config user.name "$gname"
    [ -n "$(git -C "$ROOT" config user.email || true)" ] || git -C "$ROOT" config user.email "cad@localhost"
fi

echo "== check"
"$OSC" --version
"$ROOT/.venv/bin/python" -c "import cadquery as cq, os; print('cadquery', cq.__version__, flush=True); os._exit(0)"
chmod +x "$ROOT/tools/build.sh" "$ROOT/tools/setup.sh"
echo "ok – try:  tools/build.sh mounting_plate --dxf"
