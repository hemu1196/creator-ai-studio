# Creator AI Studio V3

> **Autonomous AI-powered video clipping and branding studio inspired by Cliphi.**
> Transform long-form videos into up to seven professional 75–90-second 9:16 vertical Shorts with synchronized animated captions, custom creator watermarks, and 1080p Full HD MP4 export. 100% free and runs locally on your machine with zero cloud subscriptions or API fees.

---

## ✨ Key Features

- **Four-Step Workflow**: Import/Upload → Generate → Customize → Download.
- **Dual Import Modes**: Local file upload and secure URL import (direct HTTPS media streaming with SSRF protection, plus compliant YouTube metadata inspection).
- **Easy Mode & Advanced Mode**: Clean, streamlined interface for beginners; granular duration, template, and encoding controls for experienced creators.
- **Local AI Transcription**: Powered by OpenAI Whisper on Apple Silicon / Metal with word-level timestamps and zero cloud costs.
- **Smart Highlight Detection**: Identifies 75–90-second high-retention segments ranked by hook strength, coherence, and viral potential. Strictly avoids generating filler or duplicates.
- **9:16 Vertical Reframing**: Center crop and blurred-background framing.
- **Synchronized Captions**: 4 visual presets ("Modern Pop", "Minimal Clean", "Neon Viral", "Classic Subtitle") with active-word karaoke highlighting.
- **Custom Watermark Studio**:
  - Logo watermarks (PNG, transparent PNG, JPEG, sanitized SVG)
  - Text handles (`@MyChannel`, brand names)
  - Combined Logo + Text overlay
  - 3×3 position matrix + custom X/Y sliders
  - Opacity, scale, and color controls
  - Timing selector: Entire video, Intro only (0–5s), Outro only (last 5s), or custom timestamps
  - Zero forced platform watermarks
- **Reusable Brand Kits**: Save branding presets and apply to all generated Shorts with 1 click.
- **Full HD 1080p MP4 Export**: H.264/AAC 30 FPS export; single MP4 or complete batch ZIP download with project manifest. Verified via FFprobe.
- **Smart Clip Search**: Search moments across transcript by semantic intent ("find funniest parts", "tech tutorial", "story").

---

## 🚀 Quick Start

Run both Backend and Frontend together:
```bash
./start.sh
```

- **Web Application**: [http://localhost:3000](http://localhost:3000)
- **Public Showcase (Vercel)**: [https://creator-ai-studio-alpha.vercel.app](https://creator-ai-studio-alpha.vercel.app)
- **Backend API**: [http://127.0.0.1:8000](http://127.0.0.1:8000)
- **API Documentation**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **Deployment Guide**: [DEPLOYMENT.md](DEPLOYMENT.md)

---

## 🧪 Automated Testing

Run the full automated test suite verifying video metadata, transcription, highlight detection, caption overlays, watermarks, 1080p MP4 rendering, and ZIP batch export:
```bash
cd backend
PYTHONPATH=. ./venv/bin/pytest -v tests/
```

---

## 🛠 Tech Stack

- **Frontend**: Next.js 16 (App Router), TypeScript, Tailwind CSS, Lucide Icons, Framer Motion
- **Backend**: FastAPI, SQLAlchemy, SQLite, Pydantic, Python 3.13
- **AI / Speech**: Local OpenAI Whisper (`tiny`/`base`), Apple Metal acceleration
- **Video Engine**: FFmpeg 9.0, FFprobe, Pillow RGBA synthesis

---

## 📄 Documentation

- [SETUP.md](SETUP.md) — Detailed manual setup instructions
- [ARCHITECTURE.md](ARCHITECTURE.md) — System architecture and data flow
- [PROGRESS.md](PROGRESS.md) — Development milestones, test results, and roadmap
