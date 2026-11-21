# Creator AI Studio V4 — Multilingual AI Edition

> **Autonomous AI-powered multilingual video clipping and branding studio inspired by Cliphi.**
> Transform long-form videos into up to seven professional 75–90-second 9:16 vertical Shorts with automatic spoken-language detection, complex Indian script text shaping (HarfBuzz + FreeType + Google Noto fonts), synchronized animated captions, custom creator watermarks, and 1080p Full HD MP4 export. 100% free and runs locally on your machine with zero cloud subscriptions or API fees.

---

## ✨ Key Features

- **Automatic Spoken Language Detection**: Natively recognizes English (`en`), Telugu (`te`), Hindi (`hi`), and mixed code-switching (Telugu-English / Hindi-English) directly from audio spectrograms using local Whisper models.
- **Strict Audio Preservation**: 100% authentic original speaker audio — never synthetically dubbed, translated, or replaced.
- **Complex Indian Script Shaping**: Integrated HarfBuzz (`uharfbuzz`) and FreeType engine with official Google Noto fonts (`NotoSansTelugu.ttf`, `NotoSansDevanagari.ttf`), rendering complex Telugu conjuncts (*vattulu*, *halant*) and Devanagari ligatures (*matras*) with pixel-perfect accuracy.
- **Multilingual Hook & Title Generation**: Generates contextual viral hooks and titles in native scripts (తెలుగు, हिंदी, and English) using language-specific viral markers.
- **Multilingual Animated Captions**: All 4 presets (*Modern Pop*, *Minimal Clean*, *Neon Viral*, *Classic Subtitle*) support dynamic active-word karaoke highlighting in native scripts.
- **Multilingual Watermark Studio**:
  - Native script text watermarks (e.g. `@తెలుగుక్రియేటర్`, `@क्रिएटरस्टूडियो`, `@CreatorHandle`)
  - Custom logo watermarks (PNG, transparent PNG, JPEG, sanitized SVG)
  - Combined Logo + Text overlay with 3×3 positioning matrix and custom X/Y sliders
  - Opacity, scale, color, and timing controls (entire video, intro only, outro only, custom)
  - Zero forced platform watermarks
- **User-Editable Transcripts & Dynamic Reprocessing**:
  - Live transcript review and editing in the Clip Editor with native script support
  - 1-click "Override Language / Retranscribe" action to switch detected language or model size (`base`, `small`, `tiny`) and regenerate clips instantly
- **Four-Step Workflow**: Import/Upload → Generate → Customize → Download.
- **Dual Import Modes**: Local file upload and secure URL import (direct HTTPS media streaming with SSRF protection, plus compliant YouTube metadata inspection).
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
**Test Results**: **35/35 tests PASSED (100% success rate)** across API, pipeline, multilingual shaping, and long-video acceptance suites.

---

## 🛠 Tech Stack

- **Frontend**: Next.js 16 (App Router), TypeScript, Tailwind CSS, Lucide Icons, Framer Motion
- **Backend**: FastAPI, SQLAlchemy, SQLite, Pydantic, Python 3.13
- **AI / Speech**: Local OpenAI Whisper (`tiny`, `base`, `small`), Apple Metal acceleration
- **Text Shaping**: HarfBuzz (`uharfbuzz` 0.57.0), FreeType (`freetype-py` 2.5.1), Google Noto Sans fonts (Telugu & Devanagari)
- **Video Engine**: FFmpeg 9.0, FFprobe, Pillow RGBA synthesis

---

## 📄 Documentation

- [SETUP.md](SETUP.md) — Detailed manual setup instructions
- [ARCHITECTURE.md](ARCHITECTURE.md) — System architecture, multilingual pipeline, and data flow
- [PROGRESS.md](PROGRESS.md) — Development milestones, test results, and verification report

## V5 implementation status (21 November 2026)

V4 playback, signed MP4 and ZIP fixes are retained. V5 adds shared HarfBuzz branding geometry, top-center watermark defaults, persistent Subscribe/Like graphics, safe-zone collision resolution, live branding PNG previews, per-clip/per-project settings and Brand Kit persistence. Original audio is retained. Outputs remain H.264/AAC, yuv420p, 30 FPS, 1080×1920 with faststart.

Local mode remains the default. Existing SQLite data and videos are preserved. Cloud mode is implemented but **not deployed or accepted for production**. No public-cloud resources have been purchased; no GitHub push or Vercel deployment has been performed.

Cloud code includes Supabase JWT/email verification, an explicit authorized-email list, tenant-scoped database operations, disabled static storage, private R2/S3 signed delivery, 16 MiB multipart uploads, retries/cancellation/resume, PostgreSQL-capable migrations and a durable database job queue with leases/heartbeats. See DEPLOYMENT.md for configuration and acceptance gates.

The live editor previews branding on the source; final captions and blur framing are inspected using the rendered output. This is explicitly labelled in the UI. Default social graphics persist for the entire encoded duration; creators can explicitly disable them. No mandatory application watermark is added.
