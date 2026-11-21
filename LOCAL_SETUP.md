# Local setup

Follow the macOS commands in [README.md](README.md). Use the repository terminal; no Docker or cloud environment is needed. `./setup.sh` checks prerequisites and disk space, preserves an existing virtual environment, installs Python requirements and uses `npm ci`. It never overwrites a project database or downloads AI weights. Dependency installation can download gigabytes; allow 6 GiB free and Internet access. This checkout's existing dependencies were tested; a clean installation on another Mac is not yet verified.

Download exactly the model you intend to select: `./download-model.sh base` (~142 MB), `tiny` (~75 MB), or `small` (~466 MB). The explicit command reuses a valid cached model. Runtime never silently downloads missing weights or substitutes a fabricated transcript.

Run `./start.sh` in a terminal and leave it open. Open http://localhost:3000. Check `./health-check.sh` in a second terminal; stop with Ctrl+C or `./stop.sh`. The launcher records process identity in `.local-run/`, stops only owned process groups, and refuses occupied ports. Avoid running two launchers simultaneously. The backend listens at 127.0.0.1:8000, frontend at 127.0.0.1:3000. Do not expose these through a public tunnel.

Optional `.env.local` settings (no secrets required):

| Name | Default | Meaning |
| --- | --- | --- |
| CREATOR_BACKEND_PORT / CREATOR_FRONTEND_PORT | 8000 / 3000 | Loopback ports; restart both together. |
| CREATOR_STUDIO_STORAGE_DIR | checkout/storage | Optional absolute local data directory; changing this opens a different library. |
| CREATOR_PRIVATE_DIR | checkout/private-data | Private voice files and persistent key directory. |
| MAX_UPLOAD_SIZE_BYTES | 2147483648 | Local upload ceiling; example recommends 536870912 (512 MiB) for small disks. |
| LOCAL_MIN_FREE_BYTES | 2147483648 | Free space preserved in addition to estimated work. |
| LOCAL_TEMP_CLEANUP | false | Opt in to remove only new marked render workspaces when the operation finishes. |
| LOCAL_TEMP_RETENTION_HOURS | 24 | Minimum age of inactive marked workspaces in cleanup previews. |
| LOCAL_EXPORT_RETENTION_DAYS | 0 | ZIP-copy preview expiry; 0 keeps indefinitely. Completed MP4s never expire automatically. |
| FFMPEG_PATH / FFPROBE_PATH | detected on PATH | Override only if tools are installed elsewhere. |
| VOICE_SERVICE_URL / VOICE_SERVICE_TOKEN | unset | Optional private GPU voice endpoint; not required for original/supplied narration. |

`.env.example` is a safe template, not automatically loaded. Copy to `.env.local` only if changing settings. Cloud environment files are ignored. Core transcription uses the model selected in the Studio, not a paid API. First startup initializes SQLite with additive schema updates; back up existing `storage/` and `private-data/` before upgrading. Interrupted local queued jobs recover after restart/lease expiry; failed jobs retain useful error messages and previous successful outputs.

A local production build was verified with `(cd frontend && BACKEND_URL=http://127.0.0.1:8000 npm run build -- --webpack)`. The normal launcher uses the development server for immediate local use. The default Turbopack build was blocked by a compiler-helper permission in the agent environment; Webpack is the supported verified alternative.
