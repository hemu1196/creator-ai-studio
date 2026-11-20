#!/usr/bin/env bash
set -e

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

echo "======================================================"
echo "         CREATOR AI STUDIO V2 — STARTUP               "
echo "======================================================"

# Cleanup any stale processes on 8000 or 3000
lsof -ti:8000 | xargs kill -9 2>/dev/null || true
lsof -ti:3000 | xargs kill -9 2>/dev/null || true

# Start Backend
echo "Starting Backend API (http://127.0.0.1:8000)..."
export PYTHONPATH="$DIR/backend"
"$DIR/backend/venv/bin/uvicorn" app.main:app --host 127.0.0.1 --port 8000 &
BACKEND_PID=$!

# Wait for backend to be healthy
sleep 2

# Start Frontend
echo "Starting Frontend Web App (http://localhost:3000)..."
cd "$DIR/frontend"
npm run dev &
FRONTEND_PID=$!

echo ""
echo "Creator AI Studio is running!"
echo "Open: http://localhost:3000"
echo "API Docs: http://127.0.0.1:8000/docs"
echo "Press Ctrl+C to terminate both servers."

trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit" SIGINT SIGTERM EXIT
wait
