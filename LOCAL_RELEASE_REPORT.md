# Local V6 release verification — 22 November 2026

The existing V6 checkout was improved in place. Cloud launch is paused; optional cloud modules and the earlier B2/queue/migration/privacy fixes are preserved. No Supabase, B2 or Vercel mutation was performed for this local-first release.

## Results

| Check | Result / scope |
| --- | --- |
| Backend | **PASS — 124 tests**, including API, FFmpeg, multilingual shaping/captions, worker routing, cancellation, tenant security, object-storage unit regressions, local admission and cleanup preservation. 645 existing/framework UTC/Pydantic/TestClient deprecation warnings remain. |
| Frontend | **PASS — 2 transport tests**; TypeScript and full production bundle passed with `npm run build -- --webpack` (18 routes). Default Turbopack helper was denied permission in the agent environment, so it is not claimed verified. |
| Database | **PASS** — isolated SQLite initialization, additive schema compatibility and durable local jobs. Actual Supabase staging was deliberately not contacted after the local-first scope change. |
| Five modes | **PASS** — real localhost HTTP upload/transcription/render/export using synthetic 640×360 media and actual recorded local test speech. Long→Shorts produced two distinct clips; Short→Short, Long→Long, Script→Video and Audio→Video each produced output. This is small-media acceptance, not a new hours-long stress run. |
| Long-form editing | **PASS** — two trimmed/joined scenes, chapters saved, 16:9 canvas, actual 1280×720 eight-second export. |
| Media | **PASS** — FFprobe H.264/AAC/yuv420p; MP4 moov before mdat; binary MIME/content; 200/206/416 and HEAD; individual ticket download bytes; ZIP `unzip -t`. |
| Browser | **PASS** — real Chrome result/editor playback; both result clips loaded without media errors; Safari played both clips and sought into the first. Actual synthetic-project screenshots included in README. |
| Captions / branding / audio | **PASS** — real Whisper words/timestamps, burned Modern Pop captions, text watermark and Like/Subscribe graphics; supplied narration and original audio paths. Indic shaping/themes and overlay layout have automated FFmpeg/image regression coverage. Every language's recognition accuracy is not certified by these checks. |
| Cancel / save / deletion | **PASS** — a newly created local verification job cancelled; generated media removed only for a newly created disposable test project, while its project record remained. No pre-existing user files were deleted. |
| Startup / shutdown | **PASS** — loopback startup and health, refusal of occupied ports, owned-process shutdown and restart with saved verification projects. Recovery tests preserve live leases and retry interrupted non-destructive local processing. |
| Setup | **PASS prerequisite check** on existing Apple Silicon dependencies. Fresh dependency install on another computer remains unverified. |
| Security | **PASS scanner checks** with explicit historical privacy caveats in SECURITY_AUDIT.md. No application license approved. |

## Storage

Initial free space was approximately **12 GiB** (rounded `df`). After builds and acceptance work, approximately **11.56 GiB** remained at the audit snapshot. Around **1.07 GiB** of rebuildable cache/test artifacts was identified for separate approval; this includes new temporary test libraries outside the checkout. No pre-existing data was deleted and no existing cache cleanup was applied. Free space fluctuates with system activity; these are snapshots, not a quota guarantee.

Measured allocated sizes: backend virtual environment 1,265,025,024 bytes; node_modules 579,141,632 bytes; frontend cache/build output approximately 663 MB after the build; existing storage/temp 45,056 bytes; older test_output 4,861,952 bytes; older acceptance output 27,250,688 bytes; developer fixtures 117,665,792 bytes; completed renders 260,509,696 bytes; ZIP copies 155,516,928 bytes; cached tiny/base models 220,839,936 bytes. Exact private paths and final measurements are in the separate local disk audit, deliberately outside Git. No byte-identical duplicate completed render groups were found. Unreferenced or visually similar media was not automatically classified as disposable.

Original uploads, saved project database/history, prior completed renders/ZIPs, environment files (0600), encryption keys and model caches were preserved. The existing 92,681,127-byte user source video remains in storage. New marked render workspaces are eligible for preview by age; opt-in automatic cleanup affects only newly created workspaces. Defaults keep originals and completed MP4s indefinitely. Disk admission runs before queueing and again before processing/rendering.

## Run and review

Use `./start.sh`, http://localhost:3000, `./health-check.sh`, then Ctrl+C or `./stop.sh`. `./cleanup.sh` only previews; a separate fingerprint confirmation applies its exact current plan. Nothing in this report authorizes removal of old cache/media files.

The real acceptance harness is `scripts/verify-local-media.py` (macOS only). It refuses normal user storage. Start with `CREATOR_STUDIO_STORAGE_DIR="$PWD/.local-test/storage" CREATOR_PRIVATE_DIR="$PWD/.local-test/private" ./start.sh`, then run `backend/venv/bin/python scripts/verify-local-media.py` in a second terminal. It creates synthetic test projects; do not commit its ignored media. Stop this verification instance before starting the normal library.

Remaining gates: choose/approve an application license; owner privacy review of historical paths/metadata; fresh-clone install on another Mac; native Ubuntu/Windows/ARM64 checks; optional GPU voice certification. No CPU voice-cloning claim. Default Turbopack remains environment-blocked; Webpack passed. No purchase, public visibility change, release, main merge or cloud deployment is part of this work. The existing development PR is prepared for owner review; exact final commit/push status is recorded in the delivery message rather than embedding a self-referential commit hash here.
