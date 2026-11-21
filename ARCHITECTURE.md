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

### 7. Large Video Ingestion & Direct Signed Upload Architecture
- **Next.js 16 Proxy Limit Fix**: Next.js by default truncates proxy / rewrite bodies at 10 MB (`DEFAULT_BODY_CLONE_SIZE_LIMIT`). In `frontend/next.config.ts`, `experimental.proxyClientMaxBodySize` is set to 2 GB (`2147483648`) and `proxyTimeout` is set to 300 seconds, enabling full local uploads up to 2 GB through the Next.js reverse proxy.
- **Vercel Serverless Function Limit**: Vercel hard limits serverless request bodies to 4.5 MB (`FUNCTION_PAYLOAD_TOO_LARGE`, HTTP 413). Consequently, large media files (such as 78 MB or 200 MB podcasts) cannot be proxied through Vercel Functions.
- **Cryptographic Signed Upload Architecture**:
  1. Frontend calls `POST /api/upload/direct-ticket` with filename and size.
  2. Backend validates file extension, IP rate limits, and 2 GB quota, returning an HMAC-SHA256 signed ticket with a 1-hour expiration timestamp.
  3. Frontend uploads directly to the backend storage endpoint (`POST /api/upload/signed`) or private object storage (S3 / Cloudflare R2 / MinIO) using `XMLHttpRequest` with progress events (`xhr.upload.onprogress`), completely bypassing Vercel.
  4. Backend validates ticket HMAC signature, saves the video, probes metadata, and queues background processing for Whisper transcription and highlight generation.
- **Cryptographic Signed Download Tokens**:
  - `GET /api/clips/{clip_id}/download-token`: Issues a time-limited HMAC download token.
  - `GET /api/clips/{clip_id}/download`: Enforces token verification before streaming the rendered 1080p MP4.

## V5 local/cloud separation

`CREATOR_MODE=local` preserves the private single-user SQLite/ThreadPool workflow. `CREATOR_MODE=cloud` requires PostgreSQL, HTTPS Supabase/R2 endpoints, a strong signing secret, allowed origins and authorized emails. Startup refuses incomplete cloud settings. This mode must never be enabled by merely exposing the Mac.

Authentication verifies RS256/ES256 signatures against Supabase JWKS, audience, issuer, expiry and authenticated role. Verified email is checked against Supabase's user endpoint, cached for at most 30 seconds. Browser clients use the official Supabase SDK with session refresh. The server scopes every ORM select/update/delete and new-row ownership. Private media is not mounted statically in cloud mode. Processing tables enable PostgreSQL RLS and revoke direct anon/authenticated REST grants; the API uses its private database role. Legacy local rows keep null ownership and are not automatically assigned to a public user.

`overlay_layout.py` generates shared RGBA geometry. Top watermark, caption band and bottom engagement band are distinct. Collisions move branding to safe coordinates and separate CTA rectangles. Telugu/Hindi glyphs use the caption engine's HarfBuzz/FreeType shaping. Uploaded SVGs are restricted to safe shapes, external resources/entities/events are rejected, and output is rasterized before use. PNG/WebP/JPEG dimensions and byte size are bounded.

Original source → crop/blur → watermark timing → caption sequence → full-duration social PNG → one H.264/AAC encode → atomic file replacement. The original voice is not dubbed. Caption generation scales to the actual output canvas. Render URLs version local outputs; cloud responses use 15-minute object-storage signatures.

The cloud API initializes owner-specific multipart objects, signs individual 16 MiB parts, verifies actual part sizes, completes the object, checks its stored length and queues processing. A single CPU worker claims durable database jobs atomically, refreshes its lease every 20 seconds and recovers expired work up to three attempts. Queue cancellations are supported before execution. Running-process cancellation is not yet implemented.
