# HemLLM V6 architecture

```mermaid
flowchart LR
  Browser[Next.js on Vercel] -->|verified JWT| API[FastAPI]
  Browser -->|signed multipart PUT| R2[Private R2 media]
  API --> Auth[Supabase Auth]
  API --> DB[PostgreSQL / local SQLite]
  API --> R2
  DB --> CPU[Durable CPU worker]
  DB --> GPU[Optional synthesis worker]
  GPU --> Maya[Private Maya service]
  CPU --> R2
  GPU --> R2
  API --> Voices[Encrypted private voice bucket]
  GPU --> Voices
  Cleanup[Cleanup worker] --> DB
  Cleanup --> R2
```

The Mac is a local development option, not the intended production compute dependency. API, CPU and GPU workers share DB/storage identities and identical absolute staging paths. Cloud mode disables static storage, validates issuer/audience/signature/expiry/confirmed email and scopes ORM resources to the JWT subject. PostgreSQL migrations enable RLS and revoke direct browser-role table access. Internal operator/workers use deliberately unscoped privileged sessions. Real hosted security remains an acceptance gate.

## Editing and media

Project/Clip store additive JSON instructions. Long-form scenes are validated against owned source/rights assets, normalized to a common canvas/frame rate/audio format, concatenated with controlled timestamps and retimed actual captions, then passed through the existing FFmpeg/branding renderer. Chapters are muxed into MP4. Output uses unique atomic paths, H264/yuv420p/AAC and faststart; prior output pointers survive failures. Exact Short mode copies a compatible full video stream and replaces audio only, deliberately skipping new captions/branding.

`timeline.py` implements ordered cuts, silence proposals, audio mixing, color/canvas limits and chapter metadata. `creation_api.py`/`creation_worker.py` use actual supplied/synthesized audio with authorized visuals. Script mismatch fails instead of inventing speech timing. Renderer/Caption/Overlay modules reuse HarfBuzz/FreeType/Noto. Preview PNGs share export layout but final caption/framing inspection still requires rendering.

## Rights and voices

`rights_api.py`/`v6_models.py` store private rights assets, documents, risks, acknowledgements, complaints and admin audits. Acknowledgement hashes exclude temporary signed URLs and invalidate when relevant information changes. This is a declaration/review workflow, not automated clearance or Content ID.

`voice_api.py`/`voice_models.py` implement owner-scoped profiles, informed consent, randomized one-use challenge, quality checks and independent admin/operator review. Self-approval is blocked. Private recordings use Fernet outside static storage and a separate encrypted R2 bucket. Decrypted workspaces are locked and cleaned after completion/crash; model registrations are per-request and deleted. Revocation is rechecked before publishing/reusing synthetic narration. Previously authorized exports cannot be recalled.

Maya code/weights are external optional dependencies; code revision is pinned in the GPU template, while deployed weights/version and language/speaker quality need actual operator validation. No GPU inference, identity similarity measurement or trained per-user model is claimed. The adapter has no fake audio fallback.

## Reliability and lifecycle

DB jobs have atomic claims, leases/heartbeats, bounded retries and owner-scoped history. Worker-kind filters split CPU/synthesis/delete responsibilities. Per-user concurrency defaults1. Local executor jobs use the same durable states. FFmpeg cancellation is cooperative; in-process model stages may finish first. Native process timeouts, source/timeline/size limits and free-disk checks bound work.

MediaDeletion tombstones protect cleanup against queued/running jobs and support retry. Original/generated/ZIP/all/project scopes remove owned objects and files; history/settings/rights documents/saved voices are retained when only media is removed. Cloud cleanup defaults24h/72h for newly completed media; local automatic expiry is off. Legacy completion times are not inferred. Account deletion disables access, removes app data and optionally calls protected Supabase identity deletion; otherwise it explicitly awaits operator completion. Audit/backup retention needs finalized legal/operator policy.

## Still external or incomplete

Actual PostgreSQL/R2/Docker/GPU concurrency and recovery, hosted email/accounts/two-user privacy,500MB/2GB transfers, Mac-off/mobile proof, GPU TTS/cloning/mixed speech/similarity, final legal complaint/takedown procedures and commercial brand clearance. Script/Audio/enrollment asset uploads are direct API bounded multipart, not resumable R2 parity. No multi-track graphical compositor, automated footage generation, lip sync or music-stem separation is provided.
