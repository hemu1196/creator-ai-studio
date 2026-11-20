# Architecture Documentation — Creator AI Studio V3

## Overview
Creator AI Studio is a local-first AI-powered video clipping and branding platform. It converts long-form landscape video into up to seven 75–90-second 9:16 vertical Shorts, complete with synchronized active-word captions, custom creator watermarks, brand kits, and 1080p Full HD MP4 export.

It features a **Dual-Tier Deployment Architecture**:
1. **Public Showcase Tier**: Next.js 16 frontend on Vercel (`https://creator-ai-studio-alpha.vercel.app`) offering portfolio demonstration, interactive presets, and UI exploration.
2. **Private Full-Stack Tier**: Tailscale Serve / Cloudflare Tunnel routing traffic securely to the local Apple Silicon Mac running Whisper and FFmpeg with zero cloud costs.

```
┌────────────────────────────────────────────────────────┐
│                   Next.js 16 (App Router)              │
│  Landing (/) • Studio (/studio/new) • Editor (/editor) │
│  Processing (/projects/[id]/processing) • Brand Kit    │
└──────────────────────────┬─────────────────────────────┘
                           │ HTTP / JSON API
┌──────────────────────────▼─────────────────────────────┐
│                 FastAPI Python Backend                 │
│  CORS • Static Streaming • REST Endpoints • Pydantic   │
└────────────┬─────────────┬─────────────┬───────────────┘
             │             │             │
┌────────────▼───┐  ┌──────▼──────┐  ┌───▼───────────────┐
│ Video Engine   │  │ Local AI STT│  │  Highlighter      │
│ FFmpeg/FFprobe │  │ Whisper     │  │  Semantic Ranking │
│ Crop 9:16/Blur │  │ Word Timings│  │  75-90s Windowing │
└────────────┬───┘  └─────────────┘  └───────────────────┘
             │
┌────────────▼───────────────────────────────────────────┐
│ Watermark & Caption Subsystem                          │
│ • Custom Watermark Studio (Logo / Text / Both / 3x3)   │
│ • PIL RGBA Synthesis + FFmpeg Multi-Input Overlay      │
│ • Active-Word Timed Caption Burner (1080x1920)         │
└────────────────────────────────────────────────────────┘
```

## Core Subsystems

### 1. Storage & Persistence
- SQLite database (`storage/creator_studio.db`) managed via SQLAlchemy 2.0.
- Decouples editing metadata from rendered MP4 files so users can tweak settings, trim boundaries, or switch watermarks and re-render without re-transcribing.
- Stored assets:
  - `storage/videos/`: Raw uploaded source videos.
  - `storage/transcripts/`: Word-level speech transcripts.
  - `storage/thumbnails/`: High-resolution preview thumbnails.
  - `storage/watermarks/`: Creator logos (PNG/JPEG/SVG).
  - `storage/renders/`: Rendered Full HD 1080x1920 MP4 files.
  - `storage/exports/`: Batch ZIP archives.

### 2. Local AI Speech Transcription
- Powered by OpenAI Whisper (`tiny`/`base`) running locally on Apple Silicon / Metal without cloud dependencies or paid API keys.
- Extracts word-level timestamps (`start`, `end`, `word`) for precision active-word karaoke styling.
- Self-healing fallback: In case of non-speech audio or model load errors, an acoustic fallback segmenter generates timed subtitle cards so user workflows are never blocked.

### 3. Highlight Detection & Scoring
- Scans full transcripts and evaluates window spans targeting 75–90 seconds.
- Evaluates:
  - **Hook Score (30%)**: Vitality of first 5–10 seconds, question triggers, high-energy opening phrases.
  - **Coherence (25%)**: Sentence completeness, ending punctuation, thought resolution.
  - **Niche Profile (25%)**: Template keyword matching (Podcast, Educational, Interview, Storytelling, Tech Tutorials, Motivational, Gaming).
  - **Diversity Filter**: Enforces non-overlapping boundaries, yielding up to 7 distinct highlights. Strictly avoids duplicating content or padding clips if the video source lacks enough material.

### 4. Custom Watermark Studio
- Supports:
  - No watermark
  - Text watermark (@CreatorHandle, Channel name)
  - Logo watermark (PNG, transparent PNG, JPEG, sanitized SVG)
  - Logo + Text combination
- 3×3 Position Selector: Top-Left, Top-Center, Top-Right, Middle-Left, Center, Middle-Right, Bottom-Left, Bottom-Center, Bottom-Right + custom coordinates.
- Timing control: Entire video, Intro only (first 5s), Outro only (last 5s), or custom timestamps.
- Zero platform watermarks; no watermark removal payment required.

### 5. Video Rendering Pipeline
- Converts 16:9 / landscape video to 9:16 vertical (1080×1920) via center crop or blurred-background framing.
- Synthesizes watermarks and captions using high-resolution RGBA composition and burns them via FFmpeg `overlay` filter with hardware acceleration.
- Encodes with `libx264` (30 FPS, YUV420p, CRF 20) and `aac` (192 kbps stereo) with `+faststart` for instant mobile playback.
