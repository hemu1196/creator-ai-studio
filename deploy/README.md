> Archived optional cloud preparation. Cloud launch is paused; use the root README and LOCAL_SETUP.md for the local-first release.

# Ubuntu CPU deployment — V6 fixed deployment path

Prepared locally; no cloud host was deployed. Wait for separate approval before any migration against Supabase, deployment, push or purchase. The current source includes uncommitted fixes: a checkout of the old remote commit alone is insufficient. Use the supplied reviewed source bundle or an approved future commit.

## Image and architecture

Use Ubuntu 24.04 LTS with official Docker Engine and Compose v2. The container userspace is Debian Bookworm, compatible with an Ubuntu host. The Python 3.13 base is pinned to the multi-architecture OCI digest in `Dockerfile`; CPU-only torch is pinned to 2.15.0+cpu and the existing Python package versions are retained. Both amd64 and arm64 base manifests and CPython 3.13 CPU torch wheels exist. Whisper's source package and native Linux FFmpeg/font behavior still require an actual image build. There is no Docker daemon/CLI installed on the preparation Mac, so container build/runtime verification is NOT claimed.

On the selected native architecture, from the extracted source root:

```bash
docker build --platform linux/amd64 -t hemllm-creator:v6 .
# On an ARM64 host use --platform linux/arm64 instead.
bash deploy/verify-image.sh hemllm-creator:v6
```

The image verifier uses fresh local SQLite and disposable container storage, without loading cloud credentials. It checks imports, CPU torch, FFmpeg codecs/filters, fonts and security/transport/cleanup tests. Full media acceptance additionally requires authorized real footage. Emulated builds are smoke checks, not native performance benchmarks.

Capture the resulting immutable image ID and preserve the approved image artifact:

```bash
docker image inspect hemllm-creator:v6 --format '{{.Id}}'
docker image save hemllm-creator:v6 -o hemllm-creator-v6.image.tar
sha256sum hemllm-creator-v6.image.tar
```

Re-deploy that same reviewed image/archive for repeatability. The pinned base and source checksum make inputs reviewable; APT repositories and unpinned transitive dependency selection mean a rebuild is not certified bit-for-bit identical. A fully hermetic build needs an OS package snapshot and cross-platform dependency lock after native build validation. Never include `.env` files in source/image archives.

## Private staging environment

Assemble `deploy/.env.cloud` privately from `.env.cloud.example`, `.env.b2.example`, and the protected local Supabase/B2 environment files. Do not print resolved configuration or values. Keep mode 600. Required settings and defaults are listed in `CLOUD_DEPLOYMENT_CHECKLIST.md`. Set CREATOR_MODE=cloud, a proper PostgreSQL psycopg URL with TLS, matching Supabase URL/public key, a persistent Studio secret and explicit frontend origins. Preserve the separate voice key pair. Supply a valid persistent Fernet key before enabling enrollment. The Dockerfile defaults to cloud mode (missing cloud configuration fails closed), sets `/data` and `/private-data`, and pre-creates a UID-10001-owned Whisper cache so a newly created model volume is writable. Check ownership of any pre-existing volumes before reuse.

API, worker and cleanup must use the same environment, database, media volume and private encryption key. The migration service uses that same staging database, so running it requires explicit schema-change approval. Current credentials must be confirmed before any staging connectivity check; this preparation does not attempt it.

## Initialization and start — only after approval

```bash
chmod 600 deploy/.env.cloud
docker compose -f deploy/compose.yml config --quiet
# With runtime services stopped, and ONLY after staging migration approval:
docker compose -f deploy/compose.yml stop api worker cleanup
docker compose -f deploy/compose.yml run --rm migrate
# API/worker/cleanup also depend on the migration service completing successfully:
docker compose -f deploy/compose.yml up -d api worker cleanup
```

Migration holds a PostgreSQL transaction advisory lock over table creation, additive columns and security grants. API, worker and cleanup perform schema/security verification rather than DDL in cloud mode. They refuse incomplete schema, unsafe browser grants, missing RLS or a server role unable to bypass default-deny RLS. The server database role is private and intentionally privileged; browser user isolation remains in verified ORM sessions. Run migrations once per upgrade before restarting consumers. Never use `import app.main` as a migration command now. Local mode retains automatic SQLite setup.

The API binds only to 127.0.0.1:8000. Configure a host Caddy service with `API_HOST` set to the approved HTTPS API hostname and `deploy/Caddyfile`. It caps API metadata at 1 MB: actual file bytes now go straight to B2. Leave credentials and the voice bucket server-only. Expose only HTTPS and restricted SSH; do not expose 8000 publicly.

## Queues and health

The default CPU-side consumer includes project, render, creation, voice_enroll, voice_synthesis, voice_delete, media_delete and account_delete. A CPU-side synthesis job calls the separately configured private GPU service; no GPU model runs in the CPU image. When using the separate GPU worker template, explicitly route synthesis to that worker and remove it from CPU kinds as appropriate. Do not enable synthesis until the private service and languages are validated. The optional Maya GPU image is not ARM64-qualified; use a separately validated x86-64 NVIDIA host.

API is bounded to 1536 MB / 0.75 CPU and two concurrent requests; worker to 5 GB / 3 CPU; cleanup to 256 MB / 0.25 CPU. Logs rotate at 10 MB x 3 per service. One worker processes one heavy job at a time. These are conservative initial limits, not a throughput guarantee. An 8 GB host needs memory/disk benchmarking; 4K or long-form work may require more headroom.

`/api/ready` returns 503 unless DB connectivity, disk reserve, a recent worker heartbeat and a successful recent cleanup sweep all pass. It exposes only check booleans publicly. Authenticated admin status includes disk/load/cgroup memory and heartbeat freshness. Docker health checks monitor API readiness and each worker/cleanup signal; Docker marks unhealthy containers but does not automatically restart a merely unhealthy running process. Wire external alerts/manual recovery accordingly.

## Uploads and retention

All authenticated V6 form-file uploads now use `/api/assets/initialize`, presigned multipart PUTs and server-verified completion. The final endpoint receives only destination/owner-bound, single-use tickets and small text fields. Existing validation and rights/consent rules still run. Main videos use the existing direct source-upload path and automatically detect backend cloud mode; no build-time cloud flag is required. Expired or missing sessions cannot fall back to sending raw files through the app host: legacy raw transfer requires explicit local-backend confirmation.

Voice reference/challenge files are AES-256-GCM encrypted in the browser before temporary media-bucket upload. The key is sent only via the authenticated API and stored Fernet-wrapped; the nonce/key never appear in signed URLs. The backend decrypts inside a leased private workspace before existing consent validation and final encrypted voice storage. No voice-bucket CORS, browser credential or presigned voice access was added. Temporary encrypted staging needs media-quota headroom and a valid persistent Fernet key.

Source upload sessions expire after 24h; form asset sessions after 1h. Cleanup reclaims expired assets and completed-but-uncommitted sources while preserving committed projects. Old untracked multipart uploads are aborted only for recognized source/form namespaces after at least 24h, hourly by default. Keep a reviewed B2 lifecycle policy for unrelated SDK-orphan multipart uploads; no bucket-wide retention policy is changed automatically.

Completed originals default to 24h, generated files to 72h, and failed/cancelled project media to 72h since its last update; explicit project retention extensions are preserved. UUID-managed unreferenced local media gets a 24h grace and is skipped while processing is active. Manual/non-managed filenames, database/key files, referenced media and private voice profiles are protected. Cloud-only orphan cleanup is deliberate; local studio files are not automatically swept by this new orphan policy. Consuming temporary assets are leased and expiry/claim transitions are row-locked. Confirmed deletion still removes all B2 versions, not just hides them.

`ORPHAN_CLEANUP_ENABLED`, `ORPHAN_GRACE_HOURS`, `FAILED_RETENTION_HOURS`, `ORPHAN_MULTIPART_SWEEP_SECONDS`, `USER_DAILY_ASSET_UPLOAD_LIMIT` tune these policies. Monitor failed deletions, disk, B2 versions and bills. API quotas are not provider spending caps. ZIP preparation reserves the uncompressed input size plus configured free-space reserve before writing.

## Acceptance and rollback

After separate staging frontend approval, ship the new frontend code and set BACKEND_URL plus matching public Supabase settings. `NEXT_PUBLIC_API_URL` is optional; it is no longer required to bypass Vercel for asset bytes. Keep B2 CORS limited to approved origins. A newly generated preview deployment URL must be approved explicitly or use a stable staging domain; the old preview origin is not a wildcard.

Run an actual verified-user login/refresh, two-account isolation, the existing large real source upload, two real clips, Safari/Chrome seeking and MP4/ZIP exports. Check Script/Audio creation, rights files, watermarks and encrypted enrollment/consent. Verify retention only on disposable staging projects. Test worker crash/retry/cancellation and disk-pressure readiness. None of this replaces the separate GPU benchmark.

Back up PostgreSQL and the Fernet key, retain the previous image artifact, and never run `compose down -v` as an upgrade. Additive schema upgrades require a restore/forward-fix plan; reverting an image does not undo schema additions. Do not push/deploy production without separate approval.
