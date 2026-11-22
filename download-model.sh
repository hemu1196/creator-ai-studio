#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
MODEL="${1:-tiny}"
case "$MODEL" in tiny|base|small) ;; *) echo 'Choose tiny (~75 MB), base (~142 MB), or small (~466 MB).'; exit 1;; esac
PYTHONPATH="$ROOT/backend" "$ROOT/backend/venv/bin/python" - "$MODEL" <<'PYMODEL'
import sys, shutil
import whisper
model=sys.argv[1]
size={'tiny':75,'base':142,'small':466}[model]
print(f'Explicit model download: {model}, approximately {size} MB. Existing verified cache is reused.')
if shutil.disk_usage('.').free < (size*2+2048)*1024**2:raise SystemExit('Not enough free disk space.')
whisper.load_model(model,device='cpu')
print('Model ready for offline transcription.')
PYMODEL
