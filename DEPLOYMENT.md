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

## 🛡 Production Security Checklist

- [x] **No Secrets in Frontend**: Zero API keys or database tokens exposed in `NEXT_PUBLIC_` variables.
- [x] **SSRF Protection**: Remote URL inspector validates hostnames and rejects private IP ranges (`127.0.0.1`, `10.0.0.0/8`, `192.168.0.0/16`, `169.254.169.254`).
- [x] **SVG Sanitization**: Watermark uploads strip script execution and event handlers.
- [x] **Content-Type Validation**: All frontend API calls check content-type to prevent unexpected HTML parsing errors.
- [x] **Local Data Isolation**: Video uploads and database records are stored strictly in local storage (`storage/`), never pushed to Git.
