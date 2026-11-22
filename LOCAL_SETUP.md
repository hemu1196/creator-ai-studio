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
| LOCAL_TEMP_CLEANUP | true | Remove successful marked render intermediates and expired abandoned marked workspaces. Failed intermediates always clean up. Originals/final MP4s are excluded. |
| LOCAL_TEMP_RETENTION_HOURS | 24 | Minimum age of inactive marked workspaces in cleanup previews. |
| LOCAL_EXPORT_RETENTION_DAYS | 0 | ZIP-copy preview expiry; 0 keeps indefinitely. Completed MP4s never expire automatically. |
| FFMPEG_PATH / FFPROBE_PATH | detected on PATH | Override only if tools are installed elsewhere. |

`.env.example` is a safe template, not automatically loaded. Copy to `.env.local` only if changing settings. Cloud environment files are ignored. Core transcription uses the model selected in the Studio, not a paid API. First startup initializes SQLite with additive schema updates; back up existing `storage/` and `private-data/` before upgrading. Interrupted local queued jobs recover after restart/lease expiry; failed jobs retain useful error messages and previous successful outputs.

A local production build is verified with `(cd frontend && BACKEND_URL=http://127.0.0.1:8000 npm run build)`. Keep BACKEND_URL set when serving a production build or it may use showcase fallback routes. The normal `./start.sh` launcher explicitly sets local mode and the backend address and starts the development frontend plus FastAPI. The backend starts its single-thread durable local processing executor and recovery loop; no separate Redis/Celery/GPU worker is required. `/api/ready` checks database, disk and initialized local executor/recovery freshness.

No dependencies or models were downloaded during the repair. Tiny and base were already cached. Dependency installation on a fresh Mac is separate from startup and may require network access and several GiB. Large speech models are not necessary for testing.

Storage relocation: stop the app, copy the complete storage directory to your desired local disk, and set `CREATOR_STUDIO_STORAGE_DIR=/absolute/path` in `.env.local`. Do not delete the old copy. Existing database media paths are absolute: simply changing the setting opens another library and does not migrate those paths. Keep the original path for existing projects until a supported migration is performed. No automatic relocation or deletion occurs.

Current limits: uploads up to the configured ceiling (default 2 GiB; example 512 MiB), source duration up to 7200 seconds, Short → Short and short-format narration up to 180 seconds. Long narration defaults to 3600 seconds. Disk admission estimates roughly 8 MiB/source-second plus source copies, 256 MiB workspace overhead and a 2 GiB reserve. A two-hour source can therefore require over 58 GiB. These are admission estimates, not reserved space; other applications can consume disk while processing. CPU time grows with duration, model size, output resolution and caption density. No paid service is used.


## Release checks and safe cleanup

Run the backend suite with `PYTHONPATH=backend backend/venv/bin/python -m pytest backend/tests -q`, then `(cd frontend && npm test)` and `(cd frontend && BACKEND_URL=http://127.0.0.1:8000 npm run build)`. Normal startup remains `./start.sh`; stop with `./stop.sh`. Do not remove `.next` while its server is running.

After stopping HemLLM, obsolete `frontend/.next-*`, the regenerable `frontend/.next`, application/test `__pycache__` and `.pytest_cache` directories may be rebuilt. Preserve `backend/venv`, `frontend/node_modules`, every original upload, completed library export, database, environment file, key and cached model. Media-looking files are not classified as disposable solely by age or UUID. `./cleanup.sh` previews only the application's marked temporary workspaces; review the exact paths before applying a cleanup plan.

The repeatable five-mode acceptance harness is `scripts/verify-repair-media.py`. It requires the generated fixtures in `.local-test` and `.repair-test/source90.mp4`, and refuses the normal media library. Start a separate backend on 8011 with `CREATOR_MODE=local CREATOR_STUDIO_STORAGE_DIR="$PWD/.repair-test/final-storage" PYTHONPATH=backend backend/venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8011`, then run `backend/venv/bin/python scripts/verify-repair-media.py --output-dir /private/tmp/hemllm-verification`. Outputs and projects are explicitly test-only; do not commit their media or database.

Both root and frontend `vercel.json` files disable automatic Vercel Git deployments for `main` and `codex/hemllm-v6`. GitHub Actions is manual (`workflow_dispatch`). Other branches are not covered; no cloud deployment is part of local setup.


Transcript persistence uses additive database columns; startup preserves existing projects and media. Existing active text remains intact. Older manually edited projects may lack their original word timings because earlier versions did not keep a separate automatic snapshot: explicitly regenerate Automatic Transcript to restore automatic timestamps without deleting the saved edits. Already overwritten historical edits cannot be recovered from a snapshot that never existed. Current automatic/edited versions persist across process restarts. Run `PYTHONPATH=backend backend/venv/bin/python -m pytest backend/tests/test_transcript_versions.py -q` for persistence and validation regressions.

For real-media persistence checks, start an isolated backend on port 8011 with `CREATOR_STUDIO_STORAGE_DIR="$PWD/.local-release/persistence/storage"`, then run `backend/venv/bin/python scripts/verify-caption-persistence.py --output-dir /private/tmp/hemllm-persistence-check`. It requires the generated `.local-test/speech.wav` fixture, refuses normal library storage, creates two new disposable test projects, explicitly regenerates Whisper, and checks eight actual downloaded text/logo exports (Top Left/Right, portrait/landscape). It never deletes existing projects or media.
