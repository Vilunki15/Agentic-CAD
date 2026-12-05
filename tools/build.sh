#!/usr/bin/env bash
# Linux/macOS wrapper for tools/build.py (see that file for the full description).
#   tools/build.sh <name> [--test] [--export] [--dxf] [--part <part>] [--source py|scad] [--profile [<t>]]
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || PY=python3   # .scad models work without the venv
exec "$PY" "$ROOT/tools/build.py" "$@"
