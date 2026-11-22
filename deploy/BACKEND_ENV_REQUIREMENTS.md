> Archived optional cloud preparation. Cloud launch is paused; use the root README and LOCAL_SETUP.md for the local-first release.

# Backend/worker environment contract — no credential values

Use one protected mode-600 `deploy/.env.cloud` per environment. Assemble privately from the example plus the locally saved settings. The two local credential files are not automatically loaded by Compose. Staging and Production must be selected deliberately; never copy staging public keys into a Production build by accident.

## Required startup values

| Name | Requirement |
|---|---|
| CREATOR_MODE | cloud (also the CPU image default) |
| DATABASE_URL | Actual PostgreSQL psycopg URI, URL-encoded password, TLS. Use the exact staging Connect string; prefer session pooler port 5432 when IPv4 is needed. Server role must own/bypass app-table RLS. |
| SUPABASE_URL | Same project as the database and browser public key |
| SUPABASE_ANON_KEY | Actual publishable application key; variable name is legacy, value may be modern sb_publishable format |
| CREATOR_STUDIO_SECRET | Persistent random secret, at least 32 characters |
| CREATOR_ALLOWED_ORIGINS | Exact approved frontend origins; update only with approval for a new Preview origin |
| S3_ENDPOINT_URL | https://s3.us-east-005.backblazeb2.com for the existing video bucket |
| S3_REGION | us-east-005 |
| S3_BUCKET | hemllm-creator-videos-1196 |
| S3_ACCESS_KEY_ID, S3_SECRET_ACCESS_KEY | Separate restricted video application key, server-only |

## Private voice storage and optional synthesis

| Name | Requirement |
|---|---|
| S3_VOICE_ENDPOINT_URL, S3_VOICE_REGION | Existing voice endpoint/region, explicit for separate B2 keys |
| S3_VOICE_BUCKET | hemllm-creator-voices-1196 |
| S3_VOICE_ACCESS_KEY_ID, S3_VOICE_SECRET_ACCESS_KEY | Separate restricted voice key, server-only |
| VOICE_ENCRYPTION_KEY | Persistent valid Fernet key before enrollment; preserve protected backup and original key if migrating existing references |
| CREATOR_ADMIN_IDS | Explicit authorized Supabase admin user UUIDs for independent review |
| VOICE_SERVICE_URL, VOICE_SERVICE_TOKEN | Optional private, authenticated GPU synthesis endpoint and credential |
| VOICE_ALLOW_PRIVATE_HTTP | false unless deliberately using the isolated model network |
| VOICE_VALIDATED_LANGUAGES | Only languages actually benchmarked; empty keeps synthesis unavailable |
| SUPABASE_SERVICE_ROLE_KEY | Optional tested server-side admin JWT for Auth identity erasure. Current new-secret-key bearer handling is not certified; manual identity removal remains available. |

The voice bucket remains private and server-only. Do not add browser CORS or expose voice keys. Browser reference staging is encrypted before the video bucket receives bytes. User JWTs, publishable keys, storage keys and admin keys are different credentials; do not interchange them.

## Worker, storage paths and limits

| Name | Initial default / purpose |
|---|---|
| CREATOR_WORKER_KINDS | project,render,creation,voice_enroll,voice_synthesis,voice_delete,media_delete,account_delete; route explicitly if a separate GPU worker is used |
| CREATOR_STUDIO_STORAGE_DIR, CREATOR_PRIVATE_DIR | /data, /private-data; same paths and key on API/worker/cleanup |
| FFMPEG_PATH, FFPROBE_PATH | Optional /usr/bin paths; image PATH otherwise resolves Linux binaries |
| OMP_NUM_THREADS, MKL_NUM_THREADS | 2 in CPU image |
| USER_STORAGE_QUOTA_BYTES, USER_VOICE_STORAGE_QUOTA_BYTES | 10737418240 / 1073741824; versions counted, not host-disk or billing caps |
| USER_DAILY_UPLOAD_LIMIT, USER_DAILY_ASSET_UPLOAD_LIMIT | 10 / 50 |
| USER_MAX_CONCURRENT_JOBS | 1 per account; start with one CPU worker |
| USER_VOICE_PROFILE_LIMIT, USER_DAILY_VOICE_ENROLLMENTS, USER_DAILY_SYNTHESIS_LIMIT | 5 / 10 / 30 |
| VOICE_ENROLLMENT_MIN_SECONDS | 120; UI targets approximately three minutes |
| MAX_UPLOAD_SIZE_BYTES, SOURCE_MAX_SECONDS | 2147483648 / 7200 |
| LONGFORM_MAX_SECONDS, LONGFORM_RENDER_TIMEOUT | 3600 / 7200 |
| EXPORT_MAX_DIMENSION, EXPORT_MIN_FREE_BYTES | 3840 / 2147483648; benchmark large jobs before public use |
| MEDIA_EXPIRATION_ENABLED | true |
| ORIGINAL_RETENTION_HOURS, GENERATED_RETENTION_HOURS, MAX_RETENTION_DAYS | 24 / 72 / 30 |
| ORPHAN_CLEANUP_ENABLED, ORPHAN_GRACE_HOURS | true / 24; conservative cloud-only local orphan policy |
| FAILED_RETENTION_HOURS, ORPHAN_MULTIPART_SWEEP_SECONDS | 72 / 3600 |
| CREATOR_ALLOWED_EMAILS | Optional staging verified-email allowlist; recommended until public approval |
| API_HOST | Approved public API hostname for host Caddy, not a database secret |

All CPU services use the same reviewed environment. The migration service needs explicit schema-change approval and uses the same selected database; API and workers verify schema rather than run DDL. Keep worker, cleanup and API volumes together on the first host. If splitting hosts later, validate per-host cache cleanup and the same absolute paths/B2/DB/Fernet settings first.

Compose runtime limits total about 6.75 GiB (API 1.5 GiB, worker 5 GiB, cleanup 0.25 GiB), excluding the OS/Docker and temporary migration process. Use at least 4 vCPU and 8 GiB for controlled tests; 12–16 GiB and sufficient working disk provide safer long-form/4K headroom. Measure actual peak memory, disk, model-download space and render time before choosing the final size. A B2 quota is not a disk limit.

No DATABASE_URL, S3 key, Fernet key, admin key or GPU token belongs in Vercel or any NEXT_PUBLIC variable. Build-time secrets are not needed to build the Docker image. Never print resolved Compose settings; config --quiet validates without echoing values.
