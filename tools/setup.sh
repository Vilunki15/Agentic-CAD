#!/usr/bin/env bash
# Kubuntu/Ubuntu/Debian: install OpenSCAD, a Python venv and CadQuery for this workspace.
# Run once after cloning:   tools/setup.sh
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "== apt: OpenSCAD, Python, GL/X libraries CadQuery (OCP/VTK) needs, xvfb for headless PNG"
sudo apt-get update
sudo apt-get install -y openscad git python3 python3-venv python3-pip \
    libgl1 libglu1-mesa libxrender1 libxcursor1 libxft2 libxinerama1 libxi6 libfontconfig1 \
    xvfb

echo "== venv + CadQuery"
python3 -m venv "$ROOT/.venv"
"$ROOT/.venv/bin/pip" install --upgrade pip
"$ROOT/.venv/bin/pip" install cadquery trimesh manifold3d

echo "== check"
openscad --version
"$ROOT/.venv/bin/python" -c "import cadquery as cq, os; print('cadquery', cq.__version__, flush=True); os._exit(0)"
chmod +x "$ROOT/tools/build.sh" "$ROOT/tools/setup.sh"
echo "ok – try:  tools/build.sh mounting_plate --dxf"
