# Architecture Documentation — Creator AI Studio V4 (Multilingual AI Edition)

## Overview
Creator AI Studio is a local-first AI-powered video clipping and branding platform. It converts long-form landscape video into up to seven 75–90-second 9:16 vertical Shorts, complete with automatic spoken language detection, complex Indian script text shaping (HarfBuzz + FreeType + Google Noto fonts), synchronized active-word captions, custom creator watermarks, brand kits, and 1080p Full HD MP4 export.

It features a **Dual-Tier Deployment Architecture**:
1. **Public Showcase Tier**: Next.js 16 frontend on Vercel (`https://creator-ai-studio-alpha.vercel.app`) offering portfolio demonstration, interactive presets, and UI exploration.
2. **Private Full-Stack Tier**: Tailscale Serve / Cloudflare Tunnel routing traffic securely to the local Apple Silicon Mac running Whisper, HarfBuzz, and FFmpeg with zero cloud costs.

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
│ Video Engine   │  │ Multilingual│  │  Highlighter      │
│ FFmpeg/FFprobe │  │ Whisper STT │  │  Language-Aware   │
│ Crop 9:16/Blur │  │ te, hi, en  │  │  Native Hooks/75s │
└────────────┬───┘  └──────┬──────┘  └───────────────────┘
             │             │
┌────────────▼─────────────▼─────────────────────────────┐
│ Multilingual Text Shaping & Watermark Subsystem        │
│ • HarfBuzz (uharfbuzz) + FreeType-py Complex Shaper    │
│ • Google Noto OFL Fonts (NotoSansTelugu, Devanagari)   │
│ • Zero Broken Conjuncts / Matras / Vattulu             │
│ • Custom Multilingual Watermark Studio (Logo/Text/Both)│
│ • PIL RGBA Synthesis + FFmpeg Multi-Input Overlay      │
│ • Active-Word Timed Caption Burner (1080x1920)         │
└────────────────────────────────────────────────────────┘
```

## Core Subsystems

### 1. Storage & Persistence
- SQLite database (`storage/creator_studio.db`) managed via SQLAlchemy 2.0 with dynamic SQLite column migrations (`PRAGMA table_info` and `ALTER TABLE`).
- Stored project metadata includes `language`, `detected_language`, `caption_language`, and `transcription_model`.
- Stored transcript metadata includes `is_edited` and `original_text`.
- Stored clip metadata includes `language` for native script badges.
- Assets:
  - `storage/videos/`: Raw uploaded source videos.
  - `storage/transcripts/`: Word-level speech transcripts with timestamps.
  - `storage/thumbnails/`: High-resolution preview thumbnails.
  - `storage/watermarks/`: Creator logos (PNG/JPEG/SVG).
  - `storage/renders/`: Rendered Full HD 1080x1920 MP4 files.
  - `storage/exports/`: Batch ZIP archives.

### 2. Multilingual AI Speech Transcription & Language Detection
- **Direct Spectrogram Detection**: Whisper log-mel spectrogram analysis detects language natively (`te`, `hi`, `en`) with high confidence before transcription.
- **Multilingual Whisper Models**: Supports `base` (74M params, default), `small` (244M params, high accuracy), and `tiny` (39M params, lightweight) running locally on Apple Silicon / Metal with zero cloud dependencies or paid API keys.
- **Strict Audio Preservation**: Transcribes the original speech directly with `task="transcribe"` without translating or dubbing the audio.
- **Code-Switching Support**: Primed with multilingual initial prompts allowing seamless Telugu-English and Hindi-English sentences without phoneme truncation.
- **Dynamic Reprocessing**: Users can override detected language or switch model size with 1 click via `/api/projects/{id}/retranscribe`.

### 3. HarfBuzz + FreeType Complex Indian Script Shaping
- Standard FreeType/Pillow engines render broken glyphs for Indic scripts because they lack OpenType GSUB/GPOS layout tables.
- Creator AI Studio V4 uses **`uharfbuzz`** and **`freetype-py`** with Google Noto OFL fonts:
  - `NotoSansTelugu.ttf` (868 KB)
  - `NotoSansDevanagari.ttf` (627 KB)
- Shapes subjoined Telugu consonant *vattulu* with negative x_offsets and connects Devanagari *matras* and ligatures seamlessly.
- Renders transparent 1080×1920 RGBA caption cards burned directly into video frames with active-word karaoke highlights across all 4 presets (*Modern Pop*, *Minimal Clean*, *Neon Viral*, *Classic Subtitle*).

### 4. Language-Aware Highlight Detection & Title Generation
- Language-specific dictionaries of viral trigger words:
  - Telugu: `ముఖ్యమైన`, `ఎందుకు`, `ఎలా`, `ఆశ్చర్యం`, `రహస్యం`, `చిట్కా`, `సాధన`, `నిజం`
  - Hindi: `रहस्य`, `सफलता`, `सीखिए`, `महत्वपूर्ण`, `आश्चर्य`, `तरीका`, `नियम`, `सत्य`
- Sentence boundary detection handling Indian punctuation (`।` and `?`).
- Generates native script titles and hook banners in Telugu, Hindi, or English.

### 5. Custom Multilingual Watermark Studio
- Supports:
  - No watermark
  - Native script text watermark (`@తెలుగుక్రియేటర్`, `@क्रिएटरस्टूडियो`, `@CreatorHandle`)
  - Logo watermark (PNG, transparent PNG, JPEG, sanitized SVG)
  - Logo + Text combination
- 3×3 Position Selector: Top-Left, Top-Center, Top-Right, Middle-Left, Center, Middle-Right, Bottom-Left, Bottom-Center, Bottom-Right + custom coordinates.
- Timing control: Entire video, Intro only (first 5s), Outro only (last 5s), or custom timestamps.
- Zero platform watermarks; no watermark removal payment required.

### 6. Video Rendering Pipeline
- Converts 16:9 / landscape video to 9:16 vertical (1080×1920) via center crop or blurred-background framing.
- Synthesizes watermarks and captions using high-resolution RGBA composition and burns them via FFmpeg `overlay` filter with hardware acceleration.
- Encodes with `libx264` (30 FPS, YUV420p, CRF 20) and `aac` (192 kbps stereo) with `+faststart` for instant mobile playback.
