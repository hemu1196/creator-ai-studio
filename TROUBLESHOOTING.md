# Troubleshooting

- **Engine Offline:** run `./start.sh`, then `./health-check.sh`. Read `.local-run/backend.log` and `.local-run/frontend.log` privately. Startup errors are not a reason to create cloud accounts.
- **Port occupied:** stop the app that owns it, or change both launcher ports in `.env.local`. The launcher intentionally does not kill unrelated processes.
- **Missing FFmpeg/FFprobe:** install FFmpeg and restart the terminal. Confirm `ffmpeg -version` and `ffprobe -version`; libx264 must be available. Cairo, HarfBuzz and FreeType are needed for SVG/Indic text.
- **Missing model:** run `./download-model.sh base` or the named model from the error; select the same model in the upload form. Downloading needs Internet. Core editing uses cached models offline. No synthetic transcript is substituted on failure.
- **Low disk / HTTP 507:** Settings shows free space and the configured reserve. Run `./cleanup.sh` for a preview. Do not delete originals, database, models or keys. Reduce clip duration/resolution, or move the entire data directory while stopped and configure its new absolute path. Disk estimates are conservative and cannot reserve space against other applications.
- **HTTP 413:** reduce the file or explicitly raise MAX_UPLOAD_SIZE_BYTES after checking disk space. Small disks should use the 512 MiB example ceiling.
- **Captions inaccurate:** correct transcript text and select the spoken language. Tiny is less accurate than base/small; mixed speech and timing need human review. Re-render after editing.
- **Video cannot play:** confirm the render completed, refresh the project, and check that its media still exists. Export uses H.264/AAC, yuv420p, faststart and range serving. An HTML/JSON error is not video. Missing media cannot be recovered by extending retention.
- **Export asks for rights review:** open the project's copyright permissions, review its current summary and acknowledge it. A declaration is not legal clearance.
- **Script creation fails:** supply real narration closely matching the script, plus a visual long enough for the recording. The app never silently loops an insufficient video or invents voice audio.
- **AI voices disabled:** expected without a private validated Linux/NVIDIA service. Use original sound or Upload My Voiceover. Personal cloning also requires consent and ownership review.
- **Cancel seems slow:** Whisper can finish its current inference stage before cancellation is checked. FFmpeg subprocess cancellation is cooperative. Wait for cancelled status before deletion; do not repeatedly start the same job.
- **Restart after interruption:** queued jobs resume, expired running leases retry within limits. Review failed jobs and retry from the UI. An active lease is not stolen immediately.
- **Build helper permission:** use `npm run build -- --webpack` with local BACKEND_URL set, as documented. No deployment command is needed.
- **Unsupported operating system:** Windows native launcher and Ubuntu/ARM64 execution are unverified. Do not treat an optional Docker configuration as proof of support.

Before sharing a bug report, remove credentials, signed download links, personal transcripts, voice samples, private video frames and full local paths. Include OS, tool versions, creation mode and a small synthetic reproduction. Never publish environment files or the SQLite database.
