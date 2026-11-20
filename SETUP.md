# Setup Guide — Creator AI Studio V4 (Multilingual AI Edition)

## Prerequisites
- macOS (Apple Silicon M-series recommended) or Linux
- Python 3.11+ (Python 3.13 tested)
- Node.js 18+ & npm
- FFmpeg & FFprobe (install via `brew install ffmpeg`)
- Complex script libraries: `brew install harfbuzz fribidi freetype libraqm`

## Quick Start (Automated)

Start both backend and frontend with a single command:
```bash
cd /Users/hemachandra/creator
./start.sh
```
This will launch:
- Frontend: [http://localhost:3000](http://localhost:3000)
- Backend API: [http://127.0.0.1:8000](http://127.0.0.1:8000)
- Interactive API Docs: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

---

## Manual Step-by-Step Setup

### 1. Backend Setup
```bash
cd /Users/hemachandra/creator/backend

# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies (including uharfbuzz, freetype-py, and openai-whisper)
pip install -r requirements.txt

# Start backend server
PYTHONPATH=. uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend Setup
```bash
cd /Users/hemachandra/creator/frontend

# Install dependencies
npm install

# Start development server
npm run dev
```

### 3. Running Automated Tests
```bash
cd /Users/hemachandra/creator/backend
PYTHONPATH=. ./venv/bin/pytest -v tests/
```
All 35 pipeline, multilingual shaping, API, and acceptance tests will execute and verify FFprobe metadata, vertical reframing, complex Telugu/Hindi text shaping, caption overlays, watermarking, and ZIP batch export.
