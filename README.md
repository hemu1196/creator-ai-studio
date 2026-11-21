# HemLLM Creator Studio V6

**Create Your Story. Your Voice. Your Way.**

An extension of the existing Next.js/FastAPI video studio, preserving V4/V5 upload, playback, editor, multilingual caption, branding and MP4/ZIP functionality. Repository/packages/routes remain in place.

## Current status

The local implementation supports five modes: Long→Shorts, Short→Short, Long→Long, Script→Video and Audio→Video. Real supplied-media workflows are verified locally. Personal cloning and Studio TTS are optional private Maya GPU integrations and remain unverified/disabled until hardware, owned consented samples and language benchmarks are available. No fake narration is substituted.

The public Vercel service is still the earlier showcase. Actual dashboard verification confirmed production `main`, Root Directory `frontend`, Next.js and Node26.x; no settings, push or deployment were performed. Local success is not public readiness.

## Implemented locally

- Non-destructive scene/chapter editing, cuts/reordering/joins, deliberate aspect/resolution, silence-cut proposals, color controls, documented music/intro/outro inputs and asynchronous full-length export.
- Private content-rights declarations, license/attribution/platform/expiry records, documents, review acknowledgement, reporting/appeal cases and audited admin review. No copyright clearance or recognition scan is claimed.
- Multiple private voice profiles with encrypted samples, one-use challenges, explicit consent, independent review, revocation/deletion and per-output voice selection. Original audio is the initial default.
- Shared watermark/engagement layout, script-aware fonts, subtitle placement/size/color, owner Brand Kits and preserved prior outputs after failed renders.
- Durable jobs, retries/leases, cooperative cancellation, per-user concurrency, private multipart cloud upload foundation, media/account deletion orchestration and configurable24h/72h cleanup preserving history/settings/voices.

## Start and learn

Existing local startup: `./start.sh`. Never expose local mode as a public authenticated service. Cloud templates are in `deploy/`; Linux/GPU execution still requires validation.

- [User guide](USER_GUIDE.md)
- [Manual launch guide](MANUAL_DEPLOYMENT_GUIDE.md)
- [Architecture](ARCHITECTURE.md)
- [Setup/testing](SETUP.md)
- [Deployment status](DEPLOYMENT.md)
- [Progress and remaining acceptance](PROGRESS.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md)

Keep uploads, exported videos, private recordings, model weights, databases, secrets and license documents out of Git. Tests that use actual media require separately supplied authorized fixtures; they are not bundled as user videos. Do not push/deploy or provision paid services without the owner's approval.
