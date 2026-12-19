#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ENGINE="$ROOT/tools/chopify"
PY="$ENGINE/.venv/bin/python"
[[ -x "$PY" ]] || { echo "Run ./install_local_clipper.sh first." >&2; exit 1; }
cd "$ENGINE"
python_bin="$PY"
if command -v xdg-open >/dev/null; then xdg-open http://127.0.0.1:8765 >/dev/null 2>&1 || true
elif command -v open >/dev/null; then open http://127.0.0.1:8765 || true
fi
exec "$python_bin" dashboard.py --host 127.0.0.1 --port 8765
