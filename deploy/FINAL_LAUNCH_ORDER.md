> Archived optional cloud/reference notes. Cloud launch is paused. For the current local-first release, start with [LOCAL_SETUP.md](../LOCAL_SETUP.md). Do not deploy from these notes.

# Final Vercel launch — exact order and approval gates

Production must remain unchanged until staging passes. This is a prepared runbook, not authorization to execute migrations, pushes, hosting changes or deployments. No such action was performed during preparation.

## Completed and verified

- All prior verified source files match the main checkout `/path/to/creator-ai-studio`; branch `codex/hemllm-v6`, base commit `4fe208d`. The cloud fixes are present but uncommitted/unpushed. No branch was merged into main.
- Existing source snapshot: 114 backend tests, two frontend transport tests and a frontend production build passed. The code files still match that reviewed source manifest; this round adds deployment documents/examples and a review-only SQL draft.
- B2 storage/CORS and live owner-bound/encrypted asset transport were verified previously; all temporary test versions were removed. Source video, private voice data and existing features were preserved.
- Dedicated migration service, queue routing, direct uploads, retention/cleanup, monitoring, resource/log limits and the Ubuntu image-verification script are prepared.
- The SQL reference draft was executed twice ONLY on disposable local PostgreSQL: 16 tables, all 16 RLS enabled, anon/authenticated SELECT denied. The temporary database server was stopped afterward.

## Current hard stops

The protected local staging file was retried after the user's latest ready confirmation. Its database hostname still fails DNS and does not match the Auth project; its API key has placeholder markers and is explicitly rejected with HTTP 401. No staging SQL queries, migrations or data changes ran. Actual staging tables/columns remain UNKNOWN. Do not infer that the 16 expected tables are missing or approve an exact diff before inspection.

Docker, Podman, Colima/Lima and native build tools/VMs are unavailable here. The Ubuntu image and worker are not runtime-certified. A parsed Compose file and CPU-wheel availability are not substitutes for a native build. CPU ARM64 remains conditional; the optional Maya GPU template is not ARM64-qualified.

## Remaining tasks — complete in this exact order

1. **Correct the local staging settings.** Copy the exact database connection string from staging's Connect dialog and the actual publishable key into `deploy/.env.supabase.local`; encode special password characters. Use `postgresql+psycopg`, TLS, and the session pooler when the client needs IPv4. Ensure DB project, public URL and key belong to hemllm-v6-staging. Do not send credentials in chat. This local correction needs no cloud mutation.
2. **Pass read-only staging checks.** Re-run TLS connectivity, SHOW transaction_read_only, schema/catalog/column/grant inspection and GET-only Auth settings/JWKS checks. Do not import app.main or run the migration service for inspection. A publishable key is an application key, not a user JWT; valid-key metadata checks do not prove a real user login. Stop if DNS, credentials, project identity, TLS or schema inspection fails.
3. **Review/freeze the candidate and exact migration diff.** Review the local Git diff, include untracked implementation files, and create a reviewed local candidate commit/source checksum. Compare the real staging snapshot against the model/migration definitions. `deploy/migrations/V6_REVIEW_DRAFT.sql` is prepared but is only a reference until this comparison passes. Unknown legacy column/type/ownership differences require a specific migration; do not drop or reassign user data. Do not push main.
4. **Approve a Linux build host, then validate the image and worker.** Using an existing approved Ubuntu 24.04 host, or separately approving any new hosting/purchase, build the reviewed snapshot for its native amd64/arm64 architecture. Run `bash deploy/verify-image.sh`, isolated PostgreSQL queue/migration tests, and an actual authorized video/Whisper/FFmpeg workload. Record CPU, peak RAM, disk, UID/cache permissions, image ID and archive checksum. No cloud environment file is required for image-only tests. See deploy/README.md. Stop on any failure; choose adequate resources before deployment.
5. **Approve and apply staging migrations.** Approval must identify the inspected staging project and exact final diff. Verify a staging backup and restore procedure, stop conflicting consumers, run only the dedicated migration service, then repeat read-only schema/RLS/grant checks. Never run the draft blindly; never migrate production in this step.
6. **Approve staging backend deployment.** Configure its protected environment using BACKEND_ENV_REQUIREMENTS.md. Run FastAPI, one CPU worker and cleanup as independent containers outside Vercel, initially on one host with shared volumes. Configure DNS/TLS/Caddy and firewall, keep port 8000 localhost-only, verify /api/ready, worker/cleanup heartbeats, disk reserve, logs and alerts. Confirm the default voice_synthesis route; optional synthesis stays disabled unless its private GPU service is validated.
7. **Configure Vercel Preview scope and approve Preview delivery.** Review Production Branch/settings without changing them. Set only Preview-scoped values from `.env.vercel.preview.example`, preferably branch-scoped for the release candidate. Project root is frontend; install npm ci, build npm run build, framework Next.js. A source push can trigger deployment; obtain explicit push and Preview-deployment approval first. Use a non-production release branch or an explicitly approved Preview CLI deployment. Never push main as a staging shortcut. Variables apply to a new build, not an existing deployment.
8. **Approve the exact Preview origin integrations.** Copy the actual new Preview/branch domain. The existing immutable Preview URL is not automatically updated with new code, and new Preview URLs are not covered by old CORS entries. Approve adding/replacing that exact origin in backend CORS, video-bucket CORS and Supabase Auth redirects; back up and preserve necessary existing rules. No wildcard and no voice-bucket browser access. Keep Production environment/settings unchanged. Rebuild/recreate only the approved staging components if configuration changes require it.
9. **Pass end-to-end staging acceptance.** Use the matrix below with two actual verified accounts. All required CPU features must pass; distinguish optional GPU quality from byte transport. Test only disposable staging records for deletion/retention. Record outcomes and remaining limits. This is the mandatory gate before any Production change.
10. **Review the Production configuration and rollback package.** Decide explicitly whether Production uses separate DB/storage/backend resources or an approved promotion/reuse of the staging resources. Do not silently point Production at staging data. Prepare Production-specific values, database backup, persistent Fernet-key backup, previous frontend deployment ID and a compatible backend image. For a first backend launch there is no proven previous Production backend image: rollback may mean returning the frontend to its existing showcase and stopping new consumers while preserving data. Obtain explicit approval for Production resources, migrations/configuration, and the rollback scope; create nothing automatically.
11. **Approve and build the Production candidate without domain cutover.** Only after step 9 passes and step 10 is approved, prepare the Production backend and any approved Production migration; verify readiness. Build the same reviewed frontend source with Production-scoped values. A controlled Vercel path is `vercel --prod --skip-domain` from the correctly linked frontend project; this is itself a Production deployment and requires approval even though the existing domain remains untouched. Do not blindly promote a Preview artifact containing staging public keys. Keep main pushes held so Git automation cannot bypass the gate. Smoke-test the candidate's deployment URL using approved Production test data.
12. **Approve domain promotion, then monitor.** Record the current Production deployment ID, approve the final cutover, and promote the already reviewed Production candidate. Confirm frontend/API/Auth/storage alignment, authentication, real upload/process/playback/download, readiness and cleanup. Maintain an agreed observation window. Reconcile the Git main branch only under explicit push approval and with its automatic-deployment effects understood. If a rollback trigger fires, execute only the previously approved rollback scope described below.

## Vercel Preview variables

| Name | Preview value source |
|---|---|
| BACKEND_URL | Approved staging HTTPS API base without /api |
| NEXT_PUBLIC_API_URL | Same staging API base; recommended explicit browser routing for all API responses; backend CORS must allow the exact Preview origin |
| NEXT_PUBLIC_SUPABASE_URL | Actual staging public project URL |
| NEXT_PUBLIC_SUPABASE_ANON_KEY | Actual staging publishable key, copied privately despite its legacy variable name |

The last three are public browser configuration, never admin/storage credentials. Set no DATABASE_URL, S3 secrets, Fernet key, service-role key or GPU token on Vercel. NEXT_PUBLIC_CLOUD_MODE is no longer needed. Confirm no new frontend build is in showcase fallback and every data request targets the intended staging backend.

## Staging acceptance matrix

| Workflow | Required evidence |
|---|---|
| Auth | Verified signup/email delivery, login/logout, refresh and expired-token denial; unverified/anonymous rejection; actual ES256 user JWT validation. No key-as-user-token substitution. |
| Ownership | Two accounts cannot read, edit, upload into, obtain tickets for or delete each other's projects, clips, rights records or voices. Admin roles require explicit configured UUIDs. |
| Main upload | Existing large real source reaches B2 as presigned parts; only metadata passes through Vercel. Size/completion/resume/abort behavior correct. Missing/expired auth never falls back to raw Vercel upload. |
| V6 assets | Visuals, narration, rights files and watermarks use direct parts; destination/owner/replay checks and quotas pass. Voice consent/challenge gates precede authorization/decryption; private staging is ciphertext. |
| Processing | Long-to-Short, Short-to-Short, Long-form, Script and Audio with actual supplied media; Whisper language/captions, rights review, watermark timing/position and existing editing behavior. Original audio stays default. |
| Media | Two real generated clips play and seek in Safari/Chrome; MP4s pass FFprobe and private 200/206/416 checks; ZIP passes unzip -t; unauthorized/expired access fails. |
| Worker | Default synthesis claim tested; absent GPU remains clearly unavailable. Crash/retry/cancellation recover without duplicate/stuck work. Measure long job resource usage on the chosen CPU. |
| Retention/privacy | Disposable quota/expiry/deletion tests inspect all B2 versions and local caches. Referenced/active/manual/private-profile data is protected; failed cleanup and disk/stale-worker conditions affect readiness/alerts. No credentials, recording plaintext or signed URLs in logs. |
| Voice/admin erasure | Owned recording + independent review and actual GPU benchmarks if enabling synthesis. New-secret-key Auth admin deletion is not certified; verify the chosen supported admin path or a documented manual identity-erasure process. |

## Production rollback procedure — prepared, not executed

Agree on triggers before approval: login/ownership failure, upload or export regression, sustained API/readiness failures, or a privacy/deletion incident. A suspected ownership or privacy violation should stop new admissions and cleanup/consumers under the approved incident scope.

1. Preserve non-secret diagnostics and record active jobs/uploads; never dump environments or signed URLs. Avoid introducing new mutations during investigation.
2. Restore the recorded last-good Vercel Production deployment using the approved rollback action. Verify its build-time/API/Auth configuration; project environment settings and deployed artifacts are separate snapshots and may need separately approved restoration before a future rebuild.
3. Drain/stop the failed worker/API deployment as approved, preserving named volumes, database and Fernet key. Start only a previously tested backend image compatible with the schema and B2/voice configuration. Do not assume old base commit 4fe208d is a validated B2 rollback image.
4. For a first launch with no previous backend, restore the existing frontend/showcase and suspend the new backend consumers if required. Keep user data private and intact; do not delete buckets, keys, completed objects or volumes.
5. Do not automatically reverse additive SQL or restore the database backup: restoration can discard valid post-launch records. A data restore/repair and reconciliation of B2 objects requires separate explicit approval. Never use compose down -v as rollback.
6. Re-run auth/privacy/readiness checks, communicate service status, and prepare a corrected candidate. Main Git/environment reconciliation must not trigger an unintended fresh Production deployment.

## External actions still requiring approval

Hosting/resource creation or purchase; credential rotation; source push/main merge; any staging or Production migration; backend/DNS deployment; Vercel Preview deployment and integration writes; Production environment/configuration/deployment/domain promotion; and the precise rollback scope. Local document preparation, source verification, isolated migration tests and authorized read-only checks are already complete.

Official behavior references: [Preview environment variables](https://vercel.com/docs/environment-variables), [new deployments after environment edits](https://vercel.com/docs/environment-variables/managing-environment-variables), [Git-triggered deployments](https://vercel.com/docs/git), [Production build without domain assignment](https://vercel.com/docs/cli/deploy), [rollback behavior](https://vercel.com/docs/instant-rollback), [Supabase connection modes](https://supabase.com/docs/guides/database/connecting-to-postgres).
