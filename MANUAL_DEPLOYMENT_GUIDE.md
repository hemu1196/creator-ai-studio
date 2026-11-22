> Archived optional cloud/reference notes. Cloud launch is paused. For the current local-first release, start with [LOCAL_SETUP.md](LOCAL_SETUP.md). Do not deploy from these notes.

# HemLLM Creator Studio V6 — manual launch guide

> Latest cloud-readiness audit: see [CLOUD_DEPLOYMENT_CHECKLIST.md](CLOUD_DEPLOYMENT_CHECKLIST.md) for current verification, blockers, environment settings and hosting comparisons. Its current findings supersede older planning estimates below. No deployment is authorized by this guide.

Prepared 21 November 2026. This guide describes the implemented repository at `/path/to/creator-ai-studio`. It does not certify public readiness. No push, cloud provisioning, purchase or deployment was performed.

## 1. Review the local implementation

Open the repository and the delivered verification report. Check `git status --short` and `git log -3 --oneline`. V6 adds five creation modes, non-destructive full-length editing, rights records/review, media lifecycle controls and HemLLM branding. Personal cloning and Studio TTS use an optional real Maya GPU adapter; they remain disabled until configured and benchmarked. Supplied narration works without it.

Success: understand the difference between locally verified media workflows and unverified hosted services. If a feature is marked untested, do not advertise it as working publicly. Actual V6 test media and screenshots are delivered separately and must not be uploaded to GitHub.

## 2. Review hosting requirements and costs before purchase

Use existing GitHub + Vercel, Supabase PostgreSQL/Auth, private Cloudflare R2, a persistent Linux CPU host, DNS/HTTPS, and optionally a separate Linux/NVIDIA GPU host. CPU starting point: 4vCPU/8GB RAM, ample persistent disk (80GB minimum planning allowance), one worker. GPU starting point: NVIDIA CUDA12.8, at least20GB VRAM, one Maya seat. These are planning configurations, not measured production throughput guarantees.

| Item | Planning cost in USD |
|---|---:|
| CPU VM | $48/month |
| Weekly backup allowance | $9.60/month |
| Supabase Pro starting plan | $25/month |
| Vercel Pro planning allowance | $20/month |
| R2 Standard at100GB average, after10GB allowance | about$1.35/month, plus operations |
| CPU baseline total | about$103.95/month |
| Optional DO NVIDIA RTX4000 GPU | $0.76/hour |
| GPU used20hours | +$15.20 |
| GPU kept730hours | +$554.80; combined about$658.75/month |

Taxes, SMTP, domain, additional storage/backups/operations and compute excess are excluded. Confirm checkout prices and availability before buying. Powering off a DO GPU VM does not stop its billing; destroying it does, after preserving required configuration. The earlier$120 budget does not cover an always-on voice GPU.

Free setup allowances are useful for staging: Supabase Free currently has500MB DB and can pause after a week of inactivity; R2 Standard includes10GB-month plus bounded request allowances. Neither provides the required always-on voice GPU. Vercel Hobby eligibility/usage terms must suit your intended service; use an appropriate plan for commercial operation. Heavy inference/export never runs in Vercel Functions.

Sources: [Supabase](https://supabase.com/pricing), [R2](https://developers.cloudflare.com/r2/pricing/), [Vercel Hobby](https://vercel.com/docs/plans/hobby), [Vercel pricing](https://vercel.com/pricing), [DO GPU rates](https://docs.digitalocean.com/products/droplets/details/pricing/). Recheck these before purchase.

## 3. Review brand and legal launch prerequisites

The product name and wordmark are implemented provisionally. A preliminary exact-name web search did not establish trademark clearance. The authoritative Verisign RDAP lookup for `hemllm.com` returned404 at the time of review; that is not a registrar reservation or a guarantee that the name/domain is legally available. No domain was purchased.

Before permanent commercial use, search exact/similar/phonetic names in target-market trademark registers and relevant goods/services, including [WIPO](https://www.wipo.int/en/web/global-brand-database/index), [USPTO](https://www.uspto.gov/trademarks/search) and applicable national offices; obtain a clearance review. Define the legal entity, jurisdictions, public copyright contact, privacy/audit/backup retention and complaint procedures. `/policies` is a pre-launch draft, not reviewed legal terms. US notice-agent requirements, if applicable, are described by the [US Copyright Office](https://www.copyright.gov/dmca-directory/); other jurisdictions require their own review.

## 4. Prepare and personally push staging when approved

The agent prepares a local `codex/hemllm-v6` branch and a verified local commit; inspect the final report for its exact hash. On your Mac:

```bash
cd /path/to/creator-ai-studio
git status --short
git log -3 --oneline
git ls-files
```

Confirm no secrets, databases, uploads, voice recordings/embeddings, weights, exports or license documents are tracked. A pre-existing synthetic MP4 fixture was removed from the Git index while kept on disk. Do not rewrite history or force-push. When you personally approve publishing the code:

```bash
git push -u origin codex/hemllm-v6
```

This is an instruction for you, not a push already performed. Success: staging branch appears in GitHub and can create a Vercel Preview without changing production `main`.

## 5. Create Supabase project

Open [Supabase Dashboard](https://supabase.com/dashboard) → New project. Choose organization, region near CPU/GPU hosts, name `hemllm-v6-staging`, and a strong database password saved privately. Free can be used for initial setup within limits; production plan choice is yours.

Project → Connect supplies the host/user/database connection. Use SQLAlchemy `postgresql+psycopg://...` with `sslmode=require`; use a session pooler if the host cannot reach the direct IPv6 endpoint. URL-encode special characters in the password. The connection string is secret and belongs only on API/workers. Success: server can connect with SSL. If DNS/network connection fails, resolve host/pooler access rather than weakening TLS.

## 6. Configure authentication

Supabase → Authentication → Sign In / Providers → Email: enable signup and email confirmation. Authentication → URL Configuration: set Site URL to your exact staging frontend origin and allow its `/account` redirect. Configure production SMTP under Authentication → Email; test confirmation and password-reset delivery before opening signup. Do not assume testing email limits cover real users.

Project Settings → API gives Project URL and public anon/client key. Put those public values in frontend settings and their backend counterparts. Never use a service-role key in the browser. Confirm one operator account; Authentication → Users gives its UUID for `CREATOR_ADMIN_IDS`. Leave `CREATOR_ALLOWED_EMAILS` blank for any confirmed registered account, or deliberately set an email allowlist for beta.

## 7. Create private R2 buckets

Open [Cloudflare Dashboard](https://dash.cloudflare.com) → R2 Object Storage → Create bucket. Create `creator-private` (media) and `creator-voices-private` (encrypted recordings). Disable public/r2.dev access and public custom domains.

R2 → Manage API Tokens: create scoped S3 object read/write/delete credentials for these buckets. Endpoint/access key/secret belong on API and workers only. The voice bucket is separate and never receives browser-signed raw-reference access. Success: service credentials can read/write private objects; anonymous URLs cannot.

## 8. Configure direct multipart uploads

Media bucket → Settings → CORS Policy: adapt `deploy/r2-cors.json` to the exact staging/production origins. Its S3-style file uses a `CORSRules` wrapper; if the dashboard editor expects only the rule array, paste its inner array. Allow GET/HEAD/PUT, content-type/range headers and expose ETag/Content-Length/Content-Range/Accept-Ranges. The voice bucket needs no browser CORS.

Long/Short/full-length videos use16MiB presigned parts with progress, retries, cancellation and interrupted-upload resume. They bypass Vercel. Script/Audio visuals and enrollment/narration files currently go directly to the API, within200MB visual/64MB narration limits; they are not resumable R2 multipart yet. `NEXT_PUBLIC_API_URL` must point directly to the API for them.

Review `deploy/retention.json` for temporary/multipart prefix rules only; never expire the whole bucket or voice/license records indiscriminately. Project24h/72h expiry is handled by the application cleanup service.

## 9. Prepare the CPU server and HTTPS/DNS

Choose your Linux VM only after accepting its price. Install Docker Engine/Compose v2 and Caddy from official repositories. Set DNS `api-staging.YOUR_DOMAIN` to the host. Firewall: public80/443, SSH restricted to your IP, no public8000 or DB port.

Clone your approved staging branch on that VM:

```bash
git clone https://github.com/hemu1196/creator-ai-studio.git
cd creator-ai-studio
git checkout codex/hemllm-v6
cp deploy/.env.cloud.example deploy/.env.cloud
chmod 600 deploy/.env.cloud
```

Replace `API_HOST` in `deploy/Caddyfile` with your actual hostname, install it as Caddy's config, validate/reload Caddy. It proxies to loopback8000. Added proxies must support streaming/ranges and the direct API attachment sizes. Success: valid public HTTPS; do not bypass certificate warnings. Caddy configuration and Linux Docker images still need actual host validation.

## 10. Enter backend settings privately

Edit `deploy/.env.cloud` on the server. Do not paste values into chat or commit it.

| Actual variable | Value/source | Visibility |
|---|---|---|
| `CREATOR_MODE` | `cloud` | config |
| `DATABASE_URL` | Supabase Connect, PostgreSQL+psycopg, SSL | secret |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY` | Project Settings → API | public identifiers/client key |
| `CREATOR_STUDIO_SECRET` | independent random value, at least32characters | secret |
| `CREATOR_ALLOWED_ORIGINS` | exact HTTPS frontend origins, comma-separated | public config |
| `CREATOR_ALLOWED_EMAILS` | blank for public verified signup; optional beta list | private config |
| `CREATOR_ADMIN_IDS` | confirmed operator Auth UUIDs | protected config |
| `S3_ENDPOINT_URL`, `S3_REGION` | R2 account endpoint; region `auto` | config |
| `S3_BUCKET`, `S3_VOICE_BUCKET` | the two private bucket names | config |
| `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` | restricted R2 token | secret |
| `CREATOR_STUDIO_STORAGE_DIR` | `/data` (image default); identical absolute path across workers | config |
| `CREATOR_PRIVATE_DIR` | `/private-data` | private path |
| `VOICE_ENCRYPTION_KEY` | Fernet key, separate from application secret | critical secret |
| `USER_STORAGE_QUOTA_BYTES` | default10737418240 (10GiB media per user) | policy |
| `USER_DAILY_UPLOAD_LIMIT` | default10 | policy |
| `USER_MAX_CONCURRENT_JOBS` | default1 per user in durable claim path | policy |
| `USER_VOICE_PROFILE_LIMIT` | default5 | policy |
| `USER_DAILY_VOICE_ENROLLMENTS` | default10 | policy |
| `USER_DAILY_SYNTHESIS_LIMIT` | default30 | policy |
| `MAX_UPLOAD_SIZE_BYTES` | default2147483648 (2GiB), increase only after measured validation | policy |
| `SOURCE_MAX_SECONDS` | default7200 source duration | policy |
| `LONGFORM_MAX_SECONDS` | default3600 final timeline/narration limit | policy |
| `EXPORT_MAX_DIMENSION` | default3840 | policy |
| `LONGFORM_RENDER_TIMEOUT` | default7200seconds for FFmpeg operations | policy |
| `EXPORT_MIN_FREE_BYTES` | default2147483648 reserve; timeline also estimates work space | policy |
| `CREATOR_WORKER_KINDS` | CPU: `project,render,creation,voice_enroll,media_delete,account_delete`; add `voice_delete` if no GPU worker owns it | protected worker routing |
| `MEDIA_EXPIRATION_ENABLED` | `true` in cloud example; local default is off | policy |
| `ORIGINAL_RETENTION_HOURS`, `GENERATED_RETENTION_HOURS` |24,72 after completed processing/export | policy |
| `MAX_RETENTION_DAYS` | default30 | policy |
| `VOICE_SERVICE_URL` | blank until private Maya service is configured | private service locator |
| `VOICE_SERVICE_TOKEN` | only if your own authenticated gateway uses it | secret |
| `VOICE_ALLOW_PRIVATE_HTTP` | false except isolated model-container/private network | protected config |
| `VOICE_VALIDATED_LANGUAGES` | blank until passed benchmarks; then individual `en,te,hi` values | approval flag |
| `SUPABASE_SERVICE_ROLE_KEY` | optional API/CPU-worker-only Auth deletion credential | highly privileged secret |

Generate secrets privately:

```bash
openssl rand -hex 32
docker compose -f deploy/compose.yml build
docker compose -f deploy/compose.yml run --rm --no-deps api python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
```

These commands print sensitive values; run them privately and store them in the environment file/password manager. Back up the Fernet key separately from encrypted voice objects. Losing it prevents recovery of saved recordings.

## 11. Apply database migrations and verify isolation

Back up DB first. Run:

```bash
docker compose -f deploy/compose.yml run --rm --no-deps api python -c 'import app.main'
```

Importing `app.main` registers all models, creates missing tables, adds new Project/Clip columns, enables PostgreSQL RLS and revokes direct PUBLIC/anon/authenticated processing-table privileges. The backend DB role must own/manage these tables. Browser users access FastAPI with validated JWTs, not privileged SQL. Existing local SQLite data is not automatically assigned to cloud users. Migrations preserve rows; local tests do not prove hosted PostgreSQL behavior.

Success: tables/columns exist and RLS is enabled in Supabase Table Editor. If permissions fail, fix the server migration role. Do not disable RLS or expose a privileged key to make tests pass.

## 12. Start API, CPU worker and cleanup

```bash
docker compose -f deploy/compose.yml up -d api worker cleanup
docker compose -f deploy/compose.yml ps
docker compose -f deploy/compose.yml logs --tail=80 api worker cleanup
curl --fail http://127.0.0.1:8000/api/health
```

Success: healthy API, worker claims durable jobs and cleanup loop runs. Keep one CPU worker initially. Uploaded/analyzed/rendered are separate stages; a prepared project does not imply its MP4 is rendered. Cancellation is cooperative: FFmpeg can terminate, but a current Whisper/model stage may finish before cancellation takes effect. Deletion jobs cannot be cancelled after removal confirmation.

## 13. Configure default Studio TTS

Default Studio AI Voice uses built-in Maya voices and does not require a personal enrollment. It still requires the separate private GPU service and deployment listening tests. There is no hidden CPU fallback or fake narration. With no GPU, keep flags blank; supplied narration and original audio remain usable.

Maya upstream declares English/Hindi/Telugu; no language, mixed speech or cross-language speaker similarity has been GPU-verified in this run. Names such as Sreekar/Ahana/Siddhant are upstream built-in selections, not an assurance of identical speakers across languages. Review licensing and notices at [engine](https://github.com/MayaResearch/maya2-native) and [weights](https://huggingface.co/maya-research/maya2-native). Code/weights are Apache-2.0; component attribution includes Mimi CC-BY-4.0 and Apache-2.0 dependencies. Model licensing does not replace consent/rights review for supplied voices.

## 14. Deploy optional GPU service and synthesis worker

Install the NVIDIA driver and [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html); verify `nvidia-smi` and Docker GPU access on the actual host. On a separate Linux NVIDIA host with CUDA12.8 drivers and suitable VRAM, clone the approved branch and privately configure the same DB/R2/encryption values. `deploy/Dockerfile.maya` pins upstream revision `c6b376868e268551d065c4206193e96257bef4a1`, uses Python3.12 and one model seat; app orchestration remains Python3.13.

```bash
docker compose -f deploy/compose.gpu.yml build
docker compose -f deploy/compose.gpu.yml up -d
docker compose -f deploy/compose.gpu.yml logs --tail=80 maya voice-worker
```

GPU worker kinds are `voice_synthesis,voice_delete`; it contacts `http://maya:8080`. No model host port is published. Stock Maya has no authentication: a bearer header alone does not protect it. Never expose8080 publicly. Use private Docker/network routing or a separately authenticated gateway. API only enqueues synthesis, but needs a nonempty private `VOICE_SERVICE_URL` to report configured capabilities. The GPU worker waits for the model health endpoint before startup; wait for model load before tests. Linux/GPU build/inference remains unverified here; fix actual logs rather than enabling pretend availability.

## 15. Personally enroll and independently verify Hemachandra

My AI Voices → enter `Hemachandra` → choose reference language → Add Voice. Personally record about3minutes (minimum2, maximum5) of clean owned speech; separately record the fresh English challenge (4–30seconds). Challenge expires20minutes, one use. Read and explicitly accept consent. No speaker is enrolled from an uploaded project video automatically.

Quality/Whisper challenge checks can lead to `pending_review`, never automatic verification. A different authorized operator must compare both recordings with the actual speaker in a live call or in person. After that real review, operator can record it using the admin API or:

```bash
docker compose -f deploy/compose.yml run --rm --no-deps api python -m app.voice_admin PROFILE_UUID --reviewer-id REVIEWER_AUTH_UUID --method live_call --notes 'Actual independent review notes of at least 25 characters.' --confirm-independent-ownership
```

Reviewer must be configured as an admin in cloud mode and cannot be the owner. Do not approve from a checkbox/challenge alone or insert a verified profile in SQL. Test a second owned profile with a new recording/challenge. Profile IDs are available in the owner-authorized `/api/voices` response for operator review.

## 16. Benchmark voices before enabling languages

From GPU worker, with an actually verified owner profile:

```bash
docker compose -f deploy/compose.gpu.yml exec voice-worker python -m app.voice_benchmark --profile-id PROFILE_UUID --owner-id OWNER_AUTH_UUID --output-dir /private-data/benchmarks/hemachandra
```

This private operator process writes real en/te/hi WAVs and real ASR transcripts; it does not enable the public API. Compare owned reference vs output with native listeners. Record pronunciation, intelligibility, missing/repeated text, speaker similarity, latency and VRAM. Test mixed speech separately. ASR agreement and energy are not identity/similarity proofs. No measured similarity score is available from this local run.

Only set passed values in `VOICE_VALIDATED_LANGUAGES` on API and GPU worker. Restart them. Example: `en` if only English passed. For a Short, explicitly choose Studio/saved voice, approve script, generate/listen to preview, save and render. For Script/Audio synthetic creation, listen and confirm in Copyright Review before export. Narration text is limited to5000characters; long synthetic narration/chunking quality still needs model validation.

Revoke a test voice and verify future synthesis/reuse fails. Owner deletion immediately revokes consent and retries encrypted reference/challenge/model-registration cleanup. Per-request registrations are isolated, within Maya's64character limit, and normally removed after inference. Scratch workspaces use OS locks and crash cleanup. Prior authorized exports/downloads cannot be recalled.

## 17. Connect the existing Vercel staging frontend

Verified in the actual Vercel dashboard: project `creator-ai-studio-6n8e`, repo `hemu1196/creator-ai-studio`, production branch `main`, Root Directory `frontend`, Next.js preset, Node26.x. Current public production is still commit `ac5e44f8d77b8354471257735823344547a303c7`; its health endpoint reports Showcase Mode. Nothing was changed there.

Vercel → project → Settings → Environment Variables → Preview: enter:

```text
NEXT_PUBLIC_API_URL=https://api-staging.YOUR_DOMAIN
BACKEND_URL=https://api-staging.YOUR_DOMAIN
NEXT_PUBLIC_SUPABASE_URL=https://YOUR_PROJECT.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=YOUR_PUBLIC_CLIENT_KEY
NEXT_PUBLIC_SITE_URL=https://YOUR_STAGING_FRONTEND_ORIGIN
NEXT_PUBLIC_COPYRIGHT_CONTACT_EMAIL=YOUR_DESIGNATED_PUBLIC_CONTACT
```

The API URL, Supabase URL/client key, site URL and contact are public identifiers. No R2/database/Fernet/service-role secrets belong in frontend variables. Redeploy staging after build-time public values change. Match actual Preview origin in Supabase redirects and API/R2 CORS. Do not change production variables yet.

## 18. Run real large-upload checks

From a confirmed staging user on another device: test authorized78MB,500MB,2GB files and any proposed larger limit. Check Network: long-video bytes go directly to R2 PUTs, never whole-file Vercel Functions. Test retry, interrupted resume, cancellation, size/duration/format limits, quotas and low disk behavior.

Local V6 acceptance used a real92,681,127-byte source, exceeding78MB. Real hosted500MB/2GB or larger transfers were not tested; the default2GiB guard is configuration, not a performance certification. Increase only after measuring disk, RAM, worker time, provider limits and costs.

## 19. Test all five video modes separately

1. Long → Shorts: meaningful distinct selections, target75–90s or explicit alternatives, no duplicate padding to reach seven; render at least two.
2. Short → Short: trim/crop/resize, captions, explicit narration replacement; exact-stream option requires full H264/yuv420p source and skips new branding/captions.
3. Long → Long: ordered scenes, split/remove/reorder, original/16:9/9:16 canvas, chapters, silence suggestions reviewed before applying, background export beyond90seconds.
4. Script → Video: supplied or enabled synthetic narration, matching script, authorized visual, Short or long format.
5. Audio → Video: actual supplied narration, authorized visual, synchronized actual captions, Short or long format.

Scene/chapter preview shows source cuts and approximate color controls; final captions/music/branding are inspected after rendering. Intro/outro scenes require uploaded documented video assets. Music requires a private documented audio upload. No arbitrary popular music, external publishing, footage generator, lip sync, stem separation or copyright-watermark removal is provided.

## 20. Verify captions, watermark and engagement output

Editor → choose caption theme/correct timed text. Watermark defaults top-center; adjust size/position/styles, Fit/Reset/Center, save default/Brand Kit or apply to outputs. Preview PNGs use the shared canvas layout and do not re-render the full MP4. Server round-trip latency still applies; this is not a zero-latency browser compositor or an exact final caption/framing preview.

Inspect actual exported English/Telugu/Hindi text and logos. For Shorts, Like/Subscribe are full-duration by default. For long-form, set output-relative start/end in timeline; verify graphics at start/middle/end and no caption collisions. HemLLM does not force its watermark into user videos.

## 21. Test Copyright Protection Center

Before import, record/confirm source category and holder. Copyright Center → project: add each music/video/image/logo/text/voice/AI-media license or permission, restrictions/platforms/expiry and attribution. Attach PDF/text evidence; attach music/video only to the correct music/video record. Records are private. Missing evidence/platforms produces review warnings; missing required attribution/expired license produces potential-risk status. Edit information and confirm acknowledgement invalidates/requires re-review appropriately.

Acknowledge the current summary before new exports. No recognition provider is configured, no Content ID access is claimed, and no completed scan/clearance certificate is generated. Optional evaluation: [AudD pricing](https://audd.io/pricing/) currently lists a bounded trial and paid music-recognition plans from$5/month; identification is not license clearance or full visual/text coverage. No provider account was created or media sent to it.

Reports & appeals records private cases; configured admins can inspect referenced project rights and record reviewed/actioned/declined/appealed/resolved decisions with audit records. Status changes do not automatically take down content or establish a statutory notice procedure. Legal/operator review, designated public contact, repeat-infringement handling and applicable counter-notice deadlines/procedures must be finalized before public launch.

## 22. Verify MP4, ZIP and browser behavior

Play/seek in actual Chrome and Safari, and on physical mobile devices. Download individual files and ZIP. Run:

```bash
ffprobe -v error -show_streams -show_format -show_chapters -of json downloaded.mp4
unzip -t downloaded-shorts.zip
curl -I 'FRESH_SIGNED_MP4_URL'
curl -sS -D - -H 'Range: bytes=0-1023' 'FRESH_SIGNED_MP4_URL' -o first-bytes.bin
```

Expected H264/yuv420p +AAC, correct canvas/duration, faststart, tightly aligned audio/video, real chapter markers; HEAD200, bounded/suffix206 with Content-Range, unsatisfiable416. Avoid exposing signed URLs in logs. Re-test a long-open page after ticket expiry: result/editor players attempt one refresh; downloads request a fresh ticket at click time. Hosted CDN/R2 expiry behavior still needs real validation.

## 23. Verify two users and Mac-off operation

Create userB in a separate browser profile. Try userA IDs as B for projects/clips/timeline/transcripts/Brand Kits/uploads/jobs/narrations/voices/reference/license files/reports/deletion. Expect403/404. Test anon, unconfirmed, forged/expired JWTs and non-admin review attempts. Test a deletion request does not affect B or reusable voices.

Shut down Mac development servers or the Mac. From another device repeat upload → real cloud worker → edit → render → play/download, plus enabled voice synthesis. Check CPU/GPU worker logs and PostgreSQL jobs actually advance. Local test fixtures do not replace real hosted users, DB/storage privacy or this proof. Physical mobile and cloud acceptance remain pending.

## 24. Enable/test automatic deletion and account erasure

Cloud example enables `MEDIA_EXPIRATION_ENABLED=true`; cleanup service runs every60seconds. Newly completed originals expire after24hours, exports after72hours unless retained within quota or required by active jobs. Legacy rows without `completed_at` are not automatically backfilled/expired; review them deliberately after backup. Local default is off to preserve existing Mac data.

Project → Delete original/generated/ZIP/all media requires confirmation and preserves metadata, rights documents, unrelated account settings/voices. Delete Project removes that project's records/media. Active queued/running jobs block deletion; requests are retryable with visible pending/error state. Test expired/deleted URLs return404 while history remains. Keep for3more days is bounded by quota/configured maximum.

Account → Delete account requires the exact confirmation phrase. It disables Studio access and queues app-data/voice removal. Without the protected backend `SUPABASE_SERVICE_ROLE_KEY`, Auth identity removal is explicitly `awaiting_identity_deletion`; an operator must remove the user in Supabase Authentication → Users or configure/retry the protected deletion worker. Full hosted erasure, backup expiry and complaint/audit retention require deployment verification/policy review; do not claim an unconfigured identity was deleted.

## 25. Backups and monitoring

Monitor `/api/jobs`, admin counts/free disk, Docker logs, CPU/RAM/GPU, queue age/leases/retries, storage use and provider billing alerts. Start with one CPU worker, one single-seat GPU worker and per-user concurrency1. Benchmark real load before increasing capacity.

Use Supabase backups appropriate to your plan plus protected VM/object/key backups. Test restoration to an isolated DB/bucket/host. Back up Fernet key separately. Never restore an old voice-consent state in a way that silently re-enables a revoked voice. Generated media backups need their own expiry policy; the application's deletion cannot erase third-party downloads or unspecified external backups.

## 26. Diagnose failures and roll back safely

-401/403: identity/email/allowlist/ownership/deletion/consent; repair configuration without disabling auth.
-Voice disabled: missing private service or no passed language flags; no fallback audio is generated.
-Queued synthesis: missing/wrong GPU worker kinds/model readiness.
-Playback error: inspect exact URL, status, MIME, binary bytes and ranges; never rename JSON toMP4.
-Large upload: confirm direct R2/API routing, exact CORS and upload completion; never tunnel2GB through Vercel.
-Render failure: actual error is shown; previous output remains. Check duration/disk/scene bounds/script-audio agreement.
-Deletion pending: repair bucket/model reachability and retry cleanup; consent remains revoked.

Keep previous Vercel deployment and API/worker image tags. To roll back, stop new claims, restore prior images and select the previous Vercel deployment. Additive DB migrations do not require destructive downgrade; restore a verified backup into an isolated DB if necessary. Preserve current revocation/deletion audits. No rollback/deploy has been executed by the agent.

## 27. Launch only after acceptance, with your authorization

After successful staging tests, legal/brand review and cost approval, you can approve merging/pushing the tested staging branch to production `main`, set production API/auth/contact/origin settings and deploy. Re-test Mac-off operation, privacy, deletion, all five modes and every enabled voice language. Only then remove the public showcase state by connecting a verified cloud backend.

Current blockers: no configured/provisioned cloud services, no Linux/GPU inference/build validation, no owned enrollment sample/independent live review, no hosted two-user/large-transfer/Mac-off proof, no physical mobile acceptance, and no completed legal/brand clearance. You must authorize any paid provisioning, GitHub push, production merge or public deployment; none has already happened.

## Backblaze B2 staging storage (separate media and encrypted voice keys)

B2 is an alternative to R2; no database migration or frontend change is required. The existing R2 environment continues working. No Supabase or Vercel environment is changed by these instructions or by the acceptance script. Use the existing **staging** Supabase project and a separately configured staging backend/worker. Do not copy staging credentials into production.

1. Open `deploy/.env.cloud.example` and copy it locally to the ignored `deploy/.env.cloud`. Merge the storage settings from `deploy/.env.b2.example`. Keep unrelated V6 settings, persistent volumes, database URL, authentication, encryption key and worker configuration. Never check the resulting file into Git. Restrict its permissions with `chmod 600 deploy/.env.cloud`. Docker Compose reads this file for the API, worker and cleanup service.
2. In each bucket's Backblaze details, copy its **S3 endpoint** and region. The endpoint must be `https://s3.REGION.backblazeb2.com`, without the bucket name or a path. Set the exact region such as `us-west-004` **only if that is the displayed region**; B2 does not use R2's `auto`. The two endpoints/regions may differ.
3. Set these server-only variables locally:

| Variable | Value |
|---|---|
| `S3_BUCKET` | `hemllm-creator-videos-1196` |
| `S3_ENDPOINT_URL`, `S3_REGION` | Video bucket's HTTPS S3 endpoint and exact region |
| `S3_ACCESS_KEY_ID` | Video application's **keyID** |
| `S3_SECRET_ACCESS_KEY` | Video application's secret **applicationKey** |
| `S3_VOICE_BUCKET` | `hemllm-creator-voices-1196` |
| `S3_VOICE_ENDPOINT_URL`, `S3_VOICE_REGION` | Voice bucket's HTTPS S3 endpoint and exact region |
| `S3_VOICE_ACCESS_KEY_ID` | Voice application's separate **keyID** |
| `S3_VOICE_SECRET_ACCESS_KEY` | Voice application's separate secret **applicationKey** |
| `VOICE_ENCRYPTION_KEY` | Existing persistent Fernet key, generated locally if setting up a new installation |
| `USER_STORAGE_QUOTA_BYTES` | `10737418240` (10 GiB per account, configurable) |
| `USER_VOICE_STORAGE_QUOTA_BYTES` | `1073741824` (1 GiB of encrypted voice versions per account, configurable) |

Use application keys, not the B2 master key, account ID, bucket ID, or application-key name. Both buckets must remain private. Restrict the media key to the video bucket and voice key to the voice bucket, with the required `listFiles`, `readFiles`, `writeFiles` and `deleteFiles` capabilities. Version listing/deletion and multipart abort must work; object-lock retention can prevent deletion. Do not grant the runtime keys account-wide administration. Do not prefix these secrets with `NEXT_PUBLIC_`; they belong only on the API/worker/cleanup hosts. Never paste keys or signed URLs into chat, logs or bug reports. The voice bucket contains Fernet ciphertext and is never given browser upload or download URLs.

For existing R2 installations, omitting all voice credential/endpoint overrides continues to use the media credentials with `S3_VOICE_BUCKET`. If either separate voice credential is supplied, both are mandatory. For B2 with separate restricted keys, configure every voice setting above explicitly. Returning to R2 uses `https://ACCOUNT.r2.cloudflarestorage.com` and region `auto`; preserve the appropriate keys and bucket names. Switching provider does **not** migrate existing objects: keep the original store available until a separately approved migration verifies every object. Back up the voice encryption key securely; changing it makes existing references unreadable.

### Browser CORS

Apply CORS to the **video bucket only** using Backblaze's console or an operator key authorized to edit bucket CORS. Runtime Read/Write keys may not have bucket-administration capabilities; do not broaden them for routine application use. `deploy/b2-cors.json` now matches the two explicitly approved Vercel origins and includes signed `x-amz-*` request headers. Localhost is not allowed. Do not blindly reapply or broaden bucket rules; inspect and back them up first. Read existing rules and merge deliberately before applying because `PutBucketCors` replaces the bucket's CORS configuration. The guide does not apply rules automatically.

Allow `GET`, `HEAD`, `PUT`; request headers `content-type`, `range`; expose `ETag`, `Content-Length`, `Content-Range`, `Accept-Ranges`; cache preflight for 600 seconds. If using the B2 Native API rule editor, use its corresponding format: `allowedOrigins`, `allowedOperations: ["s3_get", "s3_head", "s3_put"]`, `allowedHeaders`, `exposeHeaders`, and `maxAgeSeconds`. Keep existing unrelated rules. The encrypted voice bucket needs no browser CORS. CORS is not authentication and does not make a private bucket public.

Browser multipart upload uses server-generated keys scoped to the authenticated owner, fixed part numbers and lengths, and SigV4 URLs valid for at most 15 minutes or the remaining upload-session lifetime. Completion verifies the server's part list, total size and final object size; clients cannot choose a destination bucket/key. Downloads remain authenticated through the existing API before a short-lived private GET ticket is issued. Seeking is served directly by B2 byte ranges; never log the ticket URL. SDK requests use SigV4 and avoid optional AWS checksum trailers for S3-provider compatibility.

### Cleanup and quotas

B2 retains file versions. Quotas count **all versions**, including hidden originals; normal key-only deletion would hide rather than erase them. Explicit project deletion, timed cleanup, voice revocation and account deletion now delete each version and delete marker in the appropriate bucket. These actions remain behind the existing confirmation/ownership controls. Media reservations include active uploads; encrypted voice uploads check a separate quota under the same per-account PostgreSQL advisory lock. There is no public voice-bucket access.

Run the existing cleanup service with the same staging environment. It aborts expired application upload sessions (24 hours), in addition to existing media expiration and private workspace cleanup. As a defense for uploads orphaned before their database record was committed, configure an approved bucket lifecycle rule to cancel unfinished large files after one day in the Backblaze console. Review existing lifecycle/Object Lock settings first; no bucket-wide retention or cleanup rule is changed by the application. Monitor failed deletion jobs and cleanup errors: permission/retention failures must be resolved before claiming storage was removed. B2 quota enumeration costs grow with the number of versions; monitor listing overhead as usage grows. Plan provider-level billing caps/alerts separately from application quotas.

### Live staging acceptance

The credentials for this installation are saved only in the ignored, mode-600 `deploy/.env.b2.local`. This storage-only file does not configure Supabase, the frontend or a running backend. Keep it separate from production. For a future approved staging deployment, merge its storage values into the staging runtime environment without printing them.

After entering secrets locally, export the environment in a private terminal (never enable shell tracing). For the trusted shell-compatible storage environment file:

```bash
cd /path/to/creator-ai-studio
set -a
. deploy/.env.b2.local
set +a
backend/venv/bin/python scripts/check_b2_storage.py \
  --video /absolute/path/to/real-video-over-5MiB.mp4 \
  --origin https://creator-ai-studio-6n8e.vercel.app
```

Choose a real MP4 between 5 and 128 MiB, ideally a copy of the existing 78 MB project source. Use the exact origin configured in video bucket CORS. The script does not import the server or contact Supabase/Vercel. It creates only random `users/b2-acceptance-UUID/` and `voices/b2-acceptance-UUID/` test prefixes in the two named buckets, tests presigned multipart PUT/preflight/ETag exposure, completion, HEAD, MIME, full download hash, byte ranges (206/416), unsigned private-access denial, multipart abort, encrypted voice roundtrip, separate-key isolation, version quota accounting and removal of test versions. It prints check names and a random test namespace, never credentials or signed URLs. If interrupted, use that namespace to remove only the test data/unfinished multipart upload. A failed permission/CORS test is not proof of working hosted playback.

Then start only the approved staging stack using `docker compose -f deploy/compose.yml up -d --build`. This is an operator deployment step, not performed here. Verify two staging accounts cannot access each other's uploads/download tickets; upload the real source, render two clips, seek/play them in Safari and Chrome, download MP4 and ZIP, run FFprobe and `unzip -t`, and exercise confirmed project/voice deletion. Check both buckets after cleanup, including old versions. These application/browser checks require a running staging backend and configured Supabase authentication and are distinct from the SDK acceptance script. Do not change the production Vercel/Supabase settings or push until separately approved.

Official references: [B2 S3 API and endpoint configuration](https://www.backblaze.com/apidocs/introduction-to-the-s3-compatible-api), [application-key permissions](https://www.backblaze.com/docs/cloud-storage-s3-compatible-app-keys), [CORS formats](https://www.backblaze.com/docs/cloud-storage-cross-origin-resource-sharing-rules), [permanent version deletion](https://www.backblaze.com/apidocs/s3-delete-object).
