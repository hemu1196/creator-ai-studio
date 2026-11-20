#!/usr/bin/env bash
set -e

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$DIR/backend"

echo "Starting Creator AI Studio Backend on port 8000..."
export PYTHONPATH="$DIR/backend"
"$DIR/backend/venv/bin/uvicorn" app.main:app --host 127.0.0.1 --port 8000 --reload
