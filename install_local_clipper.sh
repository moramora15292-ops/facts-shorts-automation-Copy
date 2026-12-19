#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ENGINE="$ROOT/tools/chopify"
PATCH="$ROOT/patches/chopify-low-spec.patch"
PIN="9363aa42b447f098eb1be8fa46b80a3c9d8c7285"
command -v git >/dev/null || { echo "Git is required." >&2; exit 1; }
command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null || { echo "Install FFmpeg + ffprobe first." >&2; exit 1; }
PYTHON=""
for candidate in python3.11 python3.12 python3; do
  if command -v "$candidate" >/dev/null && "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info[:2] in ((3,11),(3,12)) else 1)'; then PYTHON="$candidate"; break; fi
done
[[ -n "$PYTHON" ]] || { echo "Python 3.11 or 3.12 is required." >&2; exit 1; }
if [[ -f "$ROOT/.gitmodules" && -d "$ROOT/.git" ]]; then
  git -C "$ROOT" submodule update --init --depth 1 -- tools/chopify
else
  mkdir -p "$(dirname "$ENGINE")"
  [[ -d "$ENGINE/.git" ]] || git clone --filter=blob:none https://github.com/mehbul/chopify.git "$ENGINE"
  git -C "$ENGINE" fetch --depth 1 origin "$PIN"
  git -C "$ENGINE" checkout --detach "$PIN"
fi
[[ "$(git -C "$ENGINE" rev-parse HEAD)" == "$PIN" ]] || { echo "Pinned engine revision mismatch." >&2; exit 1; }
if ! git -C "$ENGINE" apply --reverse --check "$PATCH" >/dev/null 2>&1; then
  git -C "$ENGINE" apply --check "$PATCH"
  git -C "$ENGINE" apply "$PATCH"
fi
[[ -x "$ENGINE/.venv/bin/python" ]] || "$PYTHON" -m venv "$ENGINE/.venv"
PY="$ENGINE/.venv/bin/python"
"$PY" -m pip install --upgrade pip
# Skip optional sherpa-onnx/Parakeet to reduce the dependency footprint.
"$PY" -m pip install yt-dlp faster-whisper opencv-python numpy py-cpuinfo
"$PY" -c 'import struct,sys,cpuinfo; i=cpuinfo.get_cpu_info(); f=set(i.get("flags") or []); print("CPU:",i.get("brand_raw","unknown")); print("Python bits:",struct.calcsize("P")*8); print("SSE4.1:", "sse4_1" in f); sys.exit(0 if struct.calcsize("P")==8 and "sse4_1" in f else 3)' || {
  echo "This faster-whisper build requires 64-bit x86 with SSE4.1. Check the exact CPU model; a first-gen Core Duo may be incompatible." >&2
  exit 1
}
echo "Low-spec profile installed: Whisper Tiny / CPU / one serial job / up to five clips."
echo "The speech model downloads on first transcription; later local processing can run offline."
echo "Start with: ./start_local_clipper.sh"
