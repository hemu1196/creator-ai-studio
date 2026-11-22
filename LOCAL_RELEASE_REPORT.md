# HemLLM V6 local release verification

Verified on 22 November 2026 on the existing Mac checkout. The application was repaired in place. No cloud deployment, purchase, repository visibility change, main merge or history rewrite is part of this release.

## Verification

- Backend: 124 tests passed. Existing framework/UTC deprecation warnings remain.
- Frontend: two transport tests passed; the production build passed with the default Next.js compiler and a local BACKEND_URL. These are transport/build checks, not a replacement for the browser test.
- Five modes: actual HTTP uploads, local Whisper transcription, rendering, H.264/AAC probing, individual downloads, ZIP exports and byte/range-serving checks passed against an isolated test library. Tests use generated speech and visuals, not private user media. Source-length and non-overlap constraints prevent fabricated extra Shorts.
- Browser: Safari's normal file picker uploaded a 90-second generated video into the real local app. The valid form enabled Generate; clicking it submitted a real job, progress reached MP4 rendering, and the completed clip played. The caption theme and text watermark selected in the form reached the exported video. Permissions review and the MP4 download were exercised through the UI. The downloaded bytes matched the current render, FFprobe found H.264/AAC, and the downloaded file played in QuickTime with playback volume enabled.
- Audio and branding: original sound and supplied narration are retained. Actual speech captions and selected text watermarks are checked in the acceptance harness; logo rendering and Indic shaping have automated regression coverage. No claim is made that every language or arbitrary source has perfect recognition/cut boundaries.
- Local services: FastAPI, the frontend proxy, SQLite and the embedded processing executor were healthy. The normal start/health/owned-process stop workflow was tested. No Redis, cloud login, paid API or GPU service is required.

The user also independently verified Long Video → Shorts generation and downloading. Machine-specific screenshots, cleanup measurements, downloaded samples and verification identifiers are kept outside Git. The final delivery records the pushed commit and post-push smoke-test outcome rather than embedding a self-referential commit hash here.

## Supported audio

Original video sound, uploaded replacement narration, Audio → Video and Script → Video with supplied matching narration are supported. AI voice cloning, enrollment/training and synthetic narrator controls/routes are removed from the exposed application. Stored legacy recordings and schema remain so existing data is not lost. Shared audio/crypto dependencies are preserved because supported features still use them. Landing/About wording no longer promises synthetic voices.

## Cleanup

Cleanup removed regenerable Next.js caches/builds, application/test Python bytecode and pytest caches. Five old completed test-only download copies were removed only after explicit user approval. Original recordings, library exports, all databases/history, model weights, configuration, credentials, virtual environments and installed dependencies were preserved. Media-like files are not automatically discarded just because they are old or named with a UUID. Additional build caches created by verification may be removed once their services stop; startup recreates them.

## Deployment safeguard

The existing `codex/hemllm-v6` branch disables Vercel Git deployments in both root and frontend `vercel.json` files with `git.deploymentEnabled`. The GitHub workflow is manual-only. The remote branch was checked before publication and already contained both safeguards. No Vercel deploy command or deploy hook is called. Other branches, especially a later main merge, require their own deployment review.

## Reproduce

Follow README.md and LOCAL_SETUP.md. Use `./start.sh`, open http://localhost:3000, and run `./health-check.sh` in another terminal. Stop with `./stop.sh` or Ctrl+C. The isolated five-mode harness is `scripts/verify-repair-media.py`; it requires generated test fixtures and checks its storage destination before running.

Limitations: CPU time/disk needs grow with source length and caption density; missing models fail explicitly rather than downloading silently. Whisper cancellation is cooperative between model stages. Highlights use local heuristics. Caption translation, speech synthesis, face tracking and lip synchronization are not offered. Seek/AAC fixtures can show audio alignment offsets of roughly 64 ms; exact sample alignment is not certified. Fresh installation on another machine and hours-long stress testing are outside this small-media release verification. License and historical privacy caveats remain in SECURITY_AUDIT.md and THIRD_PARTY_NOTICES.md.
