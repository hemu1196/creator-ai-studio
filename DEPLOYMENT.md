# Creator AI Studio V4 — Deployment & Production Guide

This guide details the dual-tier deployment architecture for **Creator AI Studio V4 (Multilingual AI Edition)**:
1. **Public Showcase Tier**: Next.js frontend deployed on Vercel for public showcase, portfolio demonstrations, and UI exploration.
2. **Private Full-Stack Tier**: Secure, zero-cost access for 2 users (you and a collaborator) connecting to your local Apple Silicon Mac running Whisper, HarfBuzz complex Indic text shaping, and FFmpeg.

---

## 🏗 Dual-Tier System Architecture

```
                                 ┌───────────────────────────────────────────────┐
                                 │                PUBLIC INTERNET                │
                                 └───────────────────────┬───────────────────────┘
                                                         │
                                        https://creator-ai-studio-alpha.vercel.app
                                                         │
                                                         ▼
                                         ┌───────────────────────────────┐
                                         │       Vercel Serverless       │
                                         │      Next.js 16 Showcase      │
                                         │   (Demo Mode / UI Exploration)│
                                         └───────────────────────────────┘

====================================================================================================
                        SECURE PRIVATE TIER (Zero Cost • Encrypted WireGuard)
====================================================================================================

      ┌─────────────────────────┐                                 ┌─────────────────────────┐
      │       Creator Mac       │                                 │    Collaborator Phone   │
      │  (Whisper + FFmpeg + DB)│                                 │       or Laptop         │
      │  Tailscale: 100.x.y.z   │                                 │  Tailscale: 100.a.b.c   │
      └────────────┬────────────┘                                 └────────────┬────────────┘
                   │                                                           │
                   │           Tailscale Mesh VPN (Encrypted WireGuard)        │
                   └───────────────────────────────────▲───────────────────────┘
                                                       │
                                      https://<your-mac>.tailnet.ts.net
                                                       │
                                                       ▼
                                         ┌───────────────────────────┐
                                         │   Local Next.js Frontend  │
                                         │    (Port 3000 / HTTPS)    │
                                         └─────────────┬─────────────┘
                                                       │  Internal Proxy
                                                       ▼
                                         ┌───────────────────────────┐
                                         │   FastAPI Video Engine    │
                                         │  Local Whisper + FFmpeg   │
                                         │       (Port 8000)         │
                                         └───────────────────────────┘
```

---

## 🌐 Tier 1: Public Vercel Showcase Deployment

- **Live URL**: `https://creator-ai-studio-alpha.vercel.app`
- **Framework**: Next.js 16 (App Router + Turbopack)
- **Role**: Portfolio showcase, UI exploration, preset demonstrations.
- **Environment Handling**:
  - Automatically activates **Showcase Mode** when no private backend is connected.
  - Returns structured, graceful JSON responses on all `/api/*` endpoints without 404 HTML crashes.
  - Informs visitors that heavy AI transcription and 1080p video rendering run locally on creator hardware to maintain zero cloud subscription costs.

### Connecting a Public Backend to Vercel (Optional)
If you configure an authenticated HTTPS proxy or Cloudflare Tunnel:
1. Open your Vercel Project Dashboard.
2. Go to **Settings** > **Environment Variables**.
3. Add `BACKEND_URL`: `https://your-secure-backend-domain.com`.
4. Redeploy. The Next.js route handlers will automatically proxy all `/api/*` traffic to your secure backend.

---

## 🔒 Tier 2: Private Full-Stack Access for 2 Users (Tailscale)

This configuration enables you and your friend to access the complete video engine (Whisper speech transcription, highlight detection, 1080p MP4 rendering, and ZIP exports) with **zero hosting costs**, **zero port forwarding**, and **complete security**.

### Step 1: Install Tailscale on your Mac
1. Download **Tailscale** from the Mac App Store or [tailscale.com/download](https://tailscale.com/download).
2. Log in with your preferred identity provider (Google, GitHub, Microsoft).
3. Confirm your Mac is connected to your Tailnet (e.g. `hemas-macbook-air.ts.net`).

### Step 2: Invite Your Collaborator
1. Open the [Tailscale Admin Console](https://login.tailscale.com/admin/users).
2. Click **Invite Users** and send an invitation link to your friend's email.
3. Your friend installs Tailscale on their laptop or mobile device and logs in.
4. Both devices are now on the same private, encrypted WireGuard mesh network.

### Step 3: Serve the Application Securely over HTTPS
On your Mac, launch the Creator AI Studio services:
```bash
cd /Users/hemachandra/creator
./start.sh
```

In a separate terminal window, enable Tailscale HTTPS Serve:
```bash
tailscale serve https / http://127.0.0.1:3000
```

Tailscale automatically issues an authentic Let's Encrypt SSL certificate and provisions your private domain:
`https://hemas-macbook-air.<your-tailnet>.ts.net`

### Step 4: Share the Link with Your Friend
- Send `https://hemas-macbook-air.<your-tailnet>.ts.net` to your friend.
- Because they are on your Tailnet, their browser securely connects directly to your Mac.
- Only devices authenticated in your Tailnet can connect. The public internet has **zero access**.

### What Happens When Your Mac is Offline?
- When your Mac is closed or offline, your Tailnet node simply reports as offline, and the connection gracefully refuses.
- When you open your laptop and run `./start.sh`, the service is instantly live again.
- All database state, transcripts, and rendered 1080p video clips are safely preserved in `/Users/hemachandra/creator/storage`.

---

## ⚡ Alternative: Cloudflare Zero-Trust Tunnel (Zero Installation for Collaborator)

If your friend cannot install Tailscale, you can use a Cloudflare Tunnel:
1. Install Cloudflare client:
   ```bash
   brew install cloudflared
   ```
2. Start an ad-hoc secure tunnel:
   ```bash
   cloudflared tunnel --url http://localhost:3000
   ```
3. Cloudflare generates a temporary URL: `https://<random-id>.trycloudflare.com`.
4. Share the URL with your friend for live testing.

---

## 🛡 Production Security & Large Upload Checklist

- [x] **No Secrets in Frontend**: Zero API keys or database tokens exposed in `NEXT_PUBLIC_` variables.
- [x] **SSRF Protection**: Remote URL inspector validates hostnames and rejects private IP ranges (`127.0.0.1`, `10.0.0.0/8`, `192.168.0.0/16`, `169.254.169.254`).
- [x] **SVG Sanitization**: Watermark uploads strip script execution and event handlers.
- [x] **Content-Type Validation**: All frontend API calls check content-type to prevent unexpected HTML parsing errors.
- [x] **Local Data Isolation**: Video uploads and database records are stored strictly in local storage (`storage/`), never pushed to Git.
- [x] **Large Video Upload Handling**:
  - Local proxy configured with `proxyClientMaxBodySize: 2147483648` (2GB) in `next.config.ts`, overcoming Next.js 16's default 10MB proxy cut-off.
  - Vercel Serverless Function body limit (4.5 MB) documented. Production cloud setups bypass Vercel serverless proxy by requesting signed upload tickets (`POST /api/upload/direct-ticket`) and streaming directly to storage/backend.
  - Cryptographic HMAC-SHA256 tokens guard signed upload endpoints and MP4 downloads with expiration timestamps and rate limits.

## V5 cloud staging runbook — approval required before use

No provisioning, push or deployment is authorized by this document. The implementation has not yet passed external cloud acceptance. Keep the existing Vercel showcase until those checks pass.

Proposed small private pilot: DigitalOcean Basic 4 vCPU/8 GiB CPU VM running separate API and worker containers, Supabase Pro PostgreSQL/Auth, private Cloudflare R2 Standard bucket, existing Vercel frontend. Use one worker initially and measure real processing latency before scaling. No paid AI API or GPU is required for this pilot.

Indicative published monthly rates checked 21 Nov 2026: DigitalOcean VM $48; weekly VM backups add about 20% if selected (verify checkout); Supabase Pro from $25; Vercel Pro $20/platform seat where required; R2 Standard $0.015/GB-month after 10 GB free storage, so 100 GB retained costs about $1.35 storage, excluding operations above free allowances. Estimated baseline including a $9.60 backup allowance is $103.95/month, before tax, SMTP, domain, excess usage and exchange rates. Proposed approval ceiling: US$120/month for staging; this is a budget, not a provider-enforced billing cap. Existing paid plans reduce incremental spend.

Sources: https://www.digitalocean.com/pricing/droplets ; https://supabase.com/pricing ; https://developers.cloudflare.com/r2/pricing/ ; https://vercel.com/docs/plans/pro-plan . Prices can change. Cloud render performance and costs per processed minute have not been measured.

After budget/provider authorization:
1. Create a private Supabase project and configure verified-email signup, production SMTP, strong-password settings, exact Vercel account redirect URL and two independent authorized test accounts. Use asymmetric signing keys. Never put the database password or service-role key in frontend environment variables.
2. Create a private R2 bucket, scoped S3 credentials, CORS from `deploy/r2-cors.json`, and abandoned-multipart lifecycle from `deploy/retention.json`. Do not enable public bucket access. Add retention for export objects only after agreeing a retention period; no existing user content should be expired silently.
3. Provision the approved Linux CPU host. Install Docker/Compose and a TLS reverse proxy. Restrict inbound ports to 443 plus controlled administration; API port 8000 binds loopback in Compose. Set a real API hostname in `deploy/Caddyfile`.
4. Copy `deploy/.env.cloud.example` to ignored `deploy/.env.cloud`; replace placeholders through the provider's secret settings. Use a random signing secret of at least 32 characters. Configure exact allowed emails/admin UUIDs and origin. Point `DATABASE_URL` to private PostgreSQL with TLS, using a dedicated API database role that owns the application tables. Never use the public anon key as a database credential.
5. From deploy, build with `docker compose build`; start with `docker compose up -d`. API and worker share a persistent cache volume; originals, outputs and logos are durable private objects. Model weights are cached in a separate worker volume. **Docker is not installed on this Mac, so these containers have not been built or run here.** Linux dependency resolution and Postgres migration must be verified in staging before release.
6. Verify authorization, RLS grants, storage policies, backups and recovery in staging. PostgreSQL tables are created/migrated additively; existing SQLite remains untouched. No automatic migration of local personal files into public accounts is performed. Take and test a SQLite backup before any separately approved import.
7. Configure Vercel project branch `main`, Root Directory `frontend`, and frontend variables `NEXT_PUBLIC_CLOUD_MODE=true`, `NEXT_PUBLIC_API_URL=https://YOUR_API_HOST`, `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`. Public anon configuration is intentional; never expose service secrets. Large uploads and media bodies go directly to R2, not Vercel. Keep BACKEND_URL unset when using direct browser API calls, or point it to the same real HTTPS backend for small API requests. Do not put localhost in public variables.
8. Request a separate approval for GitHub push and Vercel staging/production deployment. Do not force-push. Local Git author now uses the verified repository-owner GitHub noreply address; deployment authorization still depends on Vercel project permissions.
9. Run real 10/78/200 MB direct uploads, cancel/resume/retry, two-account isolation, exact MP4/ZIP downloads, worker restart recovery, English/Telugu/Hindi/mixed speech, Safari/Chrome/mobile playback, and a run with the Mac off. Inspect first/middle/final/intermediate frames and filter timelines. Only remove showcase restrictions after this gate passes.

Operations: `docker compose logs -f api worker`; restart only failed services with `docker compose restart SERVICE`. Check `/api/jobs` using authenticated requests and `/api/admin/status` as an explicitly configured admin. Backup PostgreSQL and test restoring into a separate project. Inspect the persistent cache and remove only unreferenced temporary files under a documented retention policy. Configure provider billing alerts, account quotas, SMTP and monitoring before opening invitations. No hard billing-cap enforcement or full running-job cancellation is claimed.
