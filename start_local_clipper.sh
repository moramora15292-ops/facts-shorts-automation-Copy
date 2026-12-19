#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ENGINE="$ROOT/tools/chopify"
PY="$ENGINE/.venv/bin/python"
[[ -x "$PY" ]] || { echo "Run ./install_local_clipper.sh first." >&2; exit 1; }
cd "$ENGINE"
exec "$PY" dashboard.py --port 8765
