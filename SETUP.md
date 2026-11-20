# Setup Guide — Creator AI Studio V2

## Prerequisites
- macOS (Apple Silicon recommended)
- Python 3.11+
- Node.js 18+ & npm
- FFmpeg & FFprobe (install via `brew install ffmpeg`)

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

# Install dependencies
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
All pipeline and integration tests will execute and verify FFprobe metadata, vertical reframing, caption overlays, watermarking, and ZIP batch export.
