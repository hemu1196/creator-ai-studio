#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
for tool in python3 node npm ffmpeg ffprobe; do
  command -v "$tool" >/dev/null || { echo "Missing $tool. Follow LOCAL_SETUP.md."; exit 1; }
done
python3 -c 'import sys; assert (3,11)<=sys.version_info[:2]<=(3,13), "Use Python 3.11–3.13 (3.13 verified)."'
node -e 'if(Number(process.versions.node.split(".")[0])<22)throw Error("Use Node.js 22 or newer LTS")'
python3 -c 'import shutil; assert shutil.disk_usage(".").free >= 6*1024**3, "Allow at least 6 GiB free for setup, plus space for your videos."'
if [ "${1:-}" = '--check' ]; then echo 'Prerequisites and installation disk reserve: PASS'; exit 0; fi
echo 'Installs dependencies (about 2–4 GB). No AI models are downloaded by this command.'
if [ ! -x backend/venv/bin/python ]; then python3 -m venv backend/venv; fi
backend/venv/bin/python -m pip install -r backend/requirements.txt
(cd frontend && npm ci)
echo 'Setup complete. For transcription run ./download-model.sh tiny (~75 MB) or base (~142 MB). Select the installed model in the Studio upload form, then ./start.sh'
