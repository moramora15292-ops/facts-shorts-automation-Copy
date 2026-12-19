#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ENGINE="$ROOT/tools/chopify"
PIN="9363aa42b447f098eb1be8fa46b80a3c9d8c7285"
command -v git >/dev/null || { echo "Git is required." >&2; exit 1; }
command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null || {
  echo "Install a full FFmpeg build (ffmpeg + ffprobe) and retry." >&2; exit 1;
}
PYTHON=""
for candidate in python3.11 python3.12 python3; do
  if command -v "$candidate" >/dev/null && "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info[:2] in ((3,11),(3,12)) else 1)'; then
    PYTHON="$candidate"; break
  fi
done
[[ -n "$PYTHON" ]] || { echo "Python 3.11 or 3.12 is required." >&2; exit 1; }
if [[ -f "$ROOT/.gitmodules" && -d "$ROOT/.git" ]]; then
  git -C "$ROOT" submodule update --init --depth 1 -- tools/chopify
else
  mkdir -p "$(dirname "$ENGINE")"
  if [[ ! -d "$ENGINE/.git" ]]; then
    git clone --filter=blob:none https://github.com/mehbul/chopify.git "$ENGINE"
  fi
  git -C "$ENGINE" fetch --depth 1 origin "$PIN"
  git -C "$ENGINE" checkout --detach "$PIN"
fi
ACTUAL="$(git -C "$ENGINE" rev-parse HEAD)"
[[ "$ACTUAL" == "$PIN" ]] || { echo "Pinned engine revision mismatch." >&2; exit 1; }
if [[ ! -x "$ENGINE/.venv/bin/python" ]]; then "$PYTHON" -m venv "$ENGINE/.venv"; fi
"$ENGINE/.venv/bin/python" -m pip install --upgrade pip
"$ENGINE/.venv/bin/python" -m pip install -r "$ENGINE/requirements.txt"
echo "Installed. First processing downloads the default speech model (~480 MB)."
echo "Start with: ./start_local_clipper.sh"
