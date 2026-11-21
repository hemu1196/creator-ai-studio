> Archived optional cloud preparation. Cloud launch is paused; use the root README and LOCAL_SETUP.md for the local-first release.

# HemLLM Creator Studio V6 — fixed cloud deployment checklist

Local implementation and regression checks PASS. A cloud rollout is NOT authorized or certified by this document. The production website was not changed. The detailed Ubuntu procedure is in `deploy/README.md`; executable image checks are in `deploy/verify-image.sh`.

## Final validation

| Gate | Result | Evidence / boundary |
|---|---|---|
| Backend regression suite | PASS | 114 tests; 643 existing/library deprecation warnings. |
| Frontend production build | PASS | Next.js compile, TypeScript and all routes completed. |
| Browser transport contract | PASS | Two tests: 20 MiB split into direct storage parts with metadata-only API calls and real WebCrypto AES-GCM; expired/missing sessions cannot fall back to raw uploads. HTTP storage is stubbed in these contract tests. |
| Live B2 backend transport | PASS | Actual multipart initialization/PUT/CORS/completion/readback, real PNG handler, owner-bound replay rejection, encrypted recording staging, consent gate, server-only Fernet voice-bucket roundtrip and removal of all temporary versions. Auth/DB were isolated local fixtures, not a Supabase login. |
| PostgreSQL initialization | PASS | Disposable PostgreSQL 16.15: four concurrent fresh initializers and four concurrent additive upgrades; 16 tables, RLS/grants and runtime checks passed. |
| Cloud runtime without DDL | PASS | Captured runtime startup statements were SELECT only. Runtime now verifies schema, RLS, browser grants and server role instead of migrating. |
| Compose structure and scripts | PASS, static | YAML parsed; successful-migration dependencies, localhost binding and log/resource limits checked; shell and Python syntax checks passed. |
| Native Ubuntu Docker build / execution | NOT RUN — blocker | Docker CLI/daemon is unavailable on the preparation Mac. Run the provided image verifier on the chosen host. A YAML check is not a container runtime test. |
| ARM64 native processing | NOT RUN — blocker for ARM hosting | Official base manifest and Python 3.13 CPU-wheel candidates support ARM64, but native FFmpeg/Whisper/font performance and installation remain unverified. |
| Supabase staging connection / login | DEFERRED | Awaiting the user's confirmation that correct staging credentials are saved. No staging inspection, migration, account creation or schema modification was attempted in this fix round. |
| Optional voice GPU service | NOT RUN — optional feature gate | Personal synthesis and Studio narrators still require a private validated NVIDIA service and language benchmarks. Consent/ownership review remains mandatory. |

## Four fixes delivered

1. **Synthesis routing:** default queue and cloud environment example include `voice_synthesis`. The worker can consume a synthesis job without custom queue overrides. Separate GPU workers remain supported. Exhausted render leases now mark targets failed; crashed cancellation leases recover instead of remaining stuck and pinning retention indefinitely.
2. **Initialization sequencing:** `python -m app.migrate` is the explicit schema command. One PostgreSQL transaction advisory lock protects creation, additive columns and RLS/grants. API, worker and cleanup depend on the migration service's successful completion and perform verification only in cloud mode. Local SQLite auto-setup remains. Both API and worker share fail-closed configuration validation; the Docker image defaults to cloud mode.
3. **Direct file uploads:** existing source-video multipart upload remains and now detects backend cloud mode automatically. Creation visuals/narration, voice reference/challenge, rights attachments, voiceovers and watermarks use direct B2 multipart transport. The application host receives only JSON fields and single-use upload IDs. Backend route adapters preserve the existing file validation, rights review, normalization and consent handlers. Cloud multipart API bodies are rejected rather than silently proxying file bytes through Vercel.
4. **Cleanup / monitoring:** expired source and temporary asset sessions are cleaned under row locks; completed-but-uncommitted source objects are reclaimed only when no committed project references them. Old untracked source/form multipart sessions are aborted only in recognized namespaces. UUID-managed unreferenced media is swept conservatively after a grace period; active work, references, manual filenames, DB/key files and private voice profiles are protected. Failed/cancelled project retention, ZIP free-space reservation, worker/cleanup heartbeats, public readiness checks, admin resource metrics and bounded Docker logs/resources were added.

## Privacy and preservation

Private recordings use browser AES-256-GCM before temporary upload to the already-CORS-enabled private media bucket. Explicit consent and a current owner-bound challenge are checked before authorization and before decryption. The key is sent only through the authenticated API, stored Fernet-wrapped and removed from consumed/expired temporary metadata. The backend decrypts in a leased private workspace and uses the existing Fernet-encrypted voice bucket for persistent references. No voice-bucket CORS, browser credential or presigned voice access was added. Temporary encrypted staging requires media-quota headroom and a persistent Fernet key.

Existing V6 creation modes, multilingual transcription/captions, watermarking, rights review, supplied narration, private downloads and local workflows remain. Main large-video upload and MP4/ZIP export behavior were retained. Existing URL imports remain local-only in cloud mode; this fix did not add remote URL-ingestion infrastructure. The optional GPU features remain disabled until their configuration and quality gates pass. Tests did not perform voice generation or claim successful speaker ownership verification.

## Runtime configuration

Assemble an ignored mode-600 `deploy/.env.cloud` privately; Compose does not automatically load `.env.b2.local` or `.env.supabase.local`. Never print resolved Compose environment values. Use `docker compose ... config --quiet`.

| Settings | Required use |
|---|---|
| `CREATOR_MODE` | `cloud`; default in the CPU image. Local testing can explicitly override `local`. |
| `DATABASE_URL` | Actual staging `postgresql+psycopg://...` connection with encoded password and TLS. Prefer direct/session pooler port 5432; use an intentional private owner/bypass server role. No browser DB credential. |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY` | Matching staging project and public/publishable application key. New publishable keys belong in `apikey`; user JWTs remain separate bearer tokens. |
| `CREATOR_STUDIO_SECRET` | Persistent random secret, at least 32 characters. |
| `CREATOR_ALLOWED_ORIGINS` | Exact two approved frontend origins, comma separated. No wildcard. |
| `CREATOR_ALLOWED_EMAILS`, `CREATOR_ADMIN_IDS` | Optional staging email allowlist and explicit authorized admin UUIDs. |
| `S3_ENDPOINT_URL`, `S3_REGION`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` | Media endpoint `https://s3.us-east-005.backblazeb2.com`, region `us-east-005`, bucket `hemllm-creator-videos-1196`, restricted media key. |
| `S3_VOICE_ENDPOINT_URL`, `S3_VOICE_REGION`, `S3_VOICE_BUCKET`, `S3_VOICE_ACCESS_KEY_ID`, `S3_VOICE_SECRET_ACCESS_KEY` | Separate restricted voice key and bucket `hemllm-creator-voices-1196`, same region/endpoint. Server-only. Legacy R2 fallback remains available when all optional voice overrides are omitted. |
| `VOICE_ENCRYPTION_KEY` | Valid persistent Fernet key before enrolling voices. Keep protected backups. Invalid nonempty values fail startup; absent values keep enrollment unavailable. |
| `CREATOR_STUDIO_STORAGE_DIR`, `CREATOR_PRIVATE_DIR` | `/data`, `/private-data`; set by image. Shared API/worker/cleanup volumes, UID 10001. |
| `FFMPEG_PATH`, `FFPROBE_PATH` | Optional Linux overrides; PATH finds image binaries. Do not use Mac paths. |
| `CREATOR_WORKER_KINDS` | Default includes project, render, creation, voice_enroll, voice_synthesis, voice_delete, media_delete, account_delete. Route explicitly when using the separate GPU worker. |
| `USER_STORAGE_QUOTA_BYTES`, `USER_VOICE_STORAGE_QUOTA_BYTES` | Defaults 10 GiB media / 1 GiB encrypted voice; B2 versions counted. Not provider billing or host-disk caps. |
| `USER_DAILY_UPLOAD_LIMIT`, `USER_DAILY_ASSET_UPLOAD_LIMIT`, `USER_MAX_CONCURRENT_JOBS` | Defaults 10 source uploads/day, 50 asset uploads/day and 1 running job/user. |
| `USER_VOICE_PROFILE_LIMIT`, `USER_DAILY_VOICE_ENROLLMENTS`, `USER_DAILY_SYNTHESIS_LIMIT`, `VOICE_ENROLLMENT_MIN_SECONDS` | Defaults 5, 10, 30 and 120 seconds. |
| `MAX_UPLOAD_SIZE_BYTES`, `SOURCE_MAX_SECONDS` | Defaults 2 GiB and 7200 seconds. Direct source upload path preserved. |
| `LONGFORM_MAX_SECONDS`, `LONGFORM_RENDER_TIMEOUT`, `EXPORT_MAX_DIMENSION`, `EXPORT_MIN_FREE_BYTES` | Defaults 3600s, 7200s, 3840px and 2 GiB reserve. Benchmark large/4K work on the intended host. |
| `MEDIA_EXPIRATION_ENABLED`, `ORIGINAL_RETENTION_HOURS`, `GENERATED_RETENTION_HOURS`, `MAX_RETENTION_DAYS` | Defaults true, 24, 72, 30; project extensions preserved. |
| `ORPHAN_CLEANUP_ENABLED`, `ORPHAN_GRACE_HOURS`, `FAILED_RETENTION_HOURS`, `ORPHAN_MULTIPART_SWEEP_SECONDS` | Defaults true, 24h (minimum 1h local), 72h, 3600s. Remote untracked multipart grace is at least 24h. Orphan sweeping is cloud-only. |
| `VOICE_SERVICE_URL`, `VOICE_SERVICE_TOKEN`, `VOICE_ALLOW_PRIVATE_HTTP`, `VOICE_VALIDATED_LANGUAGES` | Optional private GPU endpoint, protected credentials, isolated-network exception and actually benchmarked languages. Never expose the stock unauthenticated model server publicly. |
| `SUPABASE_SERVICE_ROLE_KEY` | Optional legacy server-only admin JWT for automatic Auth identity removal. New secret-key bearer handling still needs separate testing; manual identity removal remains supported after application erasure. |
| `BACKEND_URL`, `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Future frontend deployment must point to the approved API and matching staging Auth project. No admin/storage secrets in public variables. |
| `NEXT_PUBLIC_API_URL` | Optional direct API base; no longer needed to bypass Vercel file-size limits. |
| `API_HOST` | Host Caddy's approved HTTPS API hostname. It caps API metadata at 1 MB, since uploads now go to B2. |
| `OMP_NUM_THREADS`, `MKL_NUM_THREADS` | Image defaults 2; tune only after host benchmarks. |

`NEXT_PUBLIC_CLOUD_MODE` is no longer required. The legacy `STORAGE_PATH` / `WHISPER_MODEL` entries in the Mac `.env.example` are not deployment settings consumed by this cloud runtime. `NODE_ENV`, `NEXT_DIST_DIR` remain ordinary frontend tooling controls.

## Operator checklist — after approval

- [ ] Finish saving actual staging credentials and explicitly confirm readiness. Only then run `scripts/check_cloud_schema.py` in its read-only mode. Never import `app.main` as a staging-inspection tool.
- [ ] Review `deploy/README.md`, the source bundle checksum and changes. Choose Ubuntu and native amd64/arm64; do not purchase anything from this checklist without approval.
- [ ] Build the CPU image and run `deploy/verify-image.sh` without cloud credentials. Capture image ID/archive checksum. Native ARM64 remains conditional; the optional Maya GPU template is not ARM64-qualified.
- [ ] Verify volume ownership, disk allowance, persistent Fernet key and off-host DB/key backups. Do not erase or recreate existing volumes during an upgrade.
- [ ] Obtain separate staging migration approval, back up staging, then run the migration service with other runtime services stopped. Runtime services must never mutate schema on import.
- [ ] Start the approved staging stack and Caddy. Observe API/worker/cleanup health and admin metrics; set external alerts. Docker health status alone does not restart an unhealthy running process.
- [ ] Configure staging Auth confirmation/redirects, tested public keys, SMTP and two verified accounts. New preview origins need explicit CORS approval; the old preview URL is not a wildcard.
- [ ] With frontend-deployment approval, deploy the new frontend and configure its API/Auth values. Current hosted pages are unchanged and do not yet contain these fixes.
- [ ] Test the existing large actual source and two clips in Safari/Chrome, MP4/ZIP integrity, all creation modes and tenant isolation. Voice synthesis requires a separate validated GPU; byte transport tests do not certify generation quality.
- [ ] Exercise retention/deletion only on disposable staging data, confirm all B2 versions and local caches, and verify disk-pressure / stale-worker alerts. Keep an approved provider lifecycle policy for unrelated SDK-orphan multipart uploads.
- [ ] Record acceptance results and obtain explicit production rollout approval. No push, deployment, purchase or production change was performed here.
