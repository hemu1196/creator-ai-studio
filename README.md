# HemLLM Creator Studio V6

A local-first video editor that turns your own recordings into captioned Shorts, edits existing Shorts and long videos, and creates videos from a supplied script/narration or audio track. Next.js provides the editor; FastAPI, SQLite, Whisper and FFmpeg process files on your computer.

**No Supabase, Backblaze, Vercel account, subscription or paid API is required for Local Mode.** Install dependencies and your selected Whisper model once; core file-based editing then works offline. Cloud integrations remain optional and cloud launch is paused.

![Actual local V6 projects, using synthetic test media](screenshots/v6-local-projects.jpg)
![Actual local clip editor](screenshots/v6-local-editor.jpg)

## What you can do

| Mode | Local workflow |
| --- | --- |
| Long Video → Shorts | Upload your recording, transcribe actual speech, select distinct highlights and render actual MP4s automatically. |
| Short Video → Short Video | Preserve the source aspect ratio/audio; trim, caption and brand it. |
| Long Video → Long Video | Edit scenes, canvas, chapters, audio levels and adjustments in the timeline. |
| Script → Video | Supply matching recorded narration and your own image/video. Review narration and permissions before rendering. |
| Audio → Video | Combine supplied narration with your own visual and captions. |

Includes English/Telugu/Hindi transcription and shaped captions, subtitle themes, text/logo watermarks, Brand Kits, decorative Like/Subscribe graphics, saved projects, cancellation, MP4 previews/downloads and batch ZIP exports. Highlight scores are heuristics, not predictions of views or copyright clearance.

**Audio support:** original video sound and uploaded narration work locally. AI voice cloning, training, narrator selectors and synthesis routes have been removed from the application. Saved recordings and voice records are preserved. Script → Video requires your matching recorded narration and a supplied visual; it does not generate speech or stock footage.

## Requirements

- macOS Apple Silicon is the verified local platform. Ubuntu and Windows/WSL are assessed below, not certified.
- Python 3.11–3.13 (3.13.14 verified), Node.js 22+ LTS recommended (26.13.1 used in this checkout), npm, FFmpeg with `libx264`, FFprobe, Cairo, HarfBuzz and FreeType.
- At least 8 GB RAM; 16 GB recommended. CPU transcription/rendering can be slow. Metal acceleration is not promised.
- Allow 6 GiB for installation, **10 GiB free recommended before small edits**, and additional space for source videos, outputs and caption workspaces. Admission checks reserve 2 GiB plus an estimated job workspace; long/large jobs may require much more.
- Whisper downloads are explicit: tiny approximately 75 MB, base 142 MB, small 466 MB. Models remain in `~/.cache/whisper`; they are not bundled in Git.

## macOS quick start

Install [Homebrew](https://brew.sh/) using its official instructions if needed, then:

```bash
brew install python@3.13 node@22 ffmpeg cairo harfbuzz freetype
export PATH="$(brew --prefix python@3.13)/libexec/bin:$(brew --prefix node@22)/bin:$PATH"
git clone https://github.com/hemu1196/creator-ai-studio.git
cd creator-ai-studio
./setup.sh
./download-model.sh base
./start.sh
```

Setup installs pinned dependencies; it does not download models or create cloud resources. Use `tiny` instead of `base` for a smaller/faster model and select **tiny** in the upload form. First installation requires Internet; subsequent local processing uses the cache. Use main for the verified local release.

Open **http://localhost:3000**, then:

1. Choose **Studio**, select a creation mode and upload a small file you own.
2. Choose your installed transcription model and language. Supply the requested rights declaration.
3. Wait for analysis; open the project and review its permissions before export.
4. Use **Customize** for trim/captions/watermarks/engagement, or the **Scene / long-form editor** for timeline editing. Save settings, then render to apply changes.
5. Preview the finished video. Use **Download MP4** or **Download ZIP**. Download links are refreshed when clicked.
6. For Script/Audio creation, supply a real narration recording and your image/video; review the recording. Script text must substantially match the recording.
7. Use the job cancellation control when processing is no longer needed. Running Whisper inference can finish its current stage before cancellation takes effect.

```bash
./health-check.sh       # Backend and editor availability
./stop.sh               # Stop only processes created by this launcher
# Or press Ctrl+C in the ./start.sh terminal.
./start.sh              # Restart, preserving projects
```

If a port is occupied, startup refuses to kill its owner. Logs are private local files in `.local-run/`; do not publish logs or signed media URLs. See [LOCAL_SETUP.md](LOCAL_SETUP.md) for details and [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for common errors.

## Storage and privacy

Projects and media are saved under `storage/`; SQLite uses `storage/creator_studio.db`. Private voice data and its encryption key use `private-data/`. Keep these directories together in a private backup. **Do not delete the database, originals, keys or models to recover space.** Local services bind to loopback and reject foreign Host/Origin requests. Single-user mode trusts people/software on the same computer; it is not suitable for public network hosting or shared untrusted accounts.

Optional settings: copy `.env.example` to `.env.local`, edit the values, then restart. No environment file is required. `start.sh` ignores cloud database/auth/storage credentials and uses local SQLite. It never loads `deploy/.env.*.local`.

```bash
./cleanup.sh                         # Preview only; no files deleted
./cleanup.sh --confirm FINGERPRINT    # Explicitly apply the still-current preview
```

The fingerprint comes from the preview, not this example. Cleanup only selects old **marked** render workspaces and optionally expired downloadable ZIP copies. Originals, saved projects, MP4 exports, unmarked old files, keys, models and databases are excluded. Defaults keep all existing files. `LOCAL_TEMP_CLEANUP=true` opts into automatic removal of newly created render workspaces after success/failure/cancellation. `LOCAL_TEMP_RETENTION_HOURS` controls preview age; `LOCAL_EXPORT_RETENTION_DAYS=0` keeps ZIPs indefinitely. Positive ZIP retention values only make copies eligible for explicitly confirmed cleanup. Project deletion buttons separately require confirmation. The Settings screen shows free disk, cached models, limits and a cleanup preview.

Large jobs are rejected when estimated working space plus reserve exceeds free space. Encoded sizes vary: an estimate is not a filesystem quota, so other applications can still fill the disk during a job. Completed output replacement is atomic; failed rendering preserves the previous completed MP4.

## Ubuntu and Windows

Ubuntu native installation is **not tested in this release**. Expected prerequisites are Python 3.11–3.13, Node 22+, `ffmpeg`, `libcairo2`, `libharfbuzz0b` and `libfreetype6`; use the same setup/start scripts after installation. Linux ARM64 needs matching Torch/Numba/llvmlite wheels; a native ARM64 build has not been verified. Optional Docker files are retained as reference, not required or certified for this local release.

Windows native operation is **not supported/verified** by the shell launcher. WSL2 Ubuntu is an experimental route, requiring the Ubuntu prerequisites and sufficient disk/RAM. macOS `say` is only used in the developer acceptance fixture generator, not a runtime dependency. AI voice synthesis is not offered by this application.

## Key Engineering Decisions

- **Atomic export replacement:** Renders write to marked temporary workspaces and swap atomically so failed exports never corrupt the previous finished MP4.
- **Loopback-only security boundary:** Local services bind to loopback and reject foreign `Host`/`Origin` headers rather than exposing a single-user tool to LAN/public networks.
- **Disk-space admission guards & safe cleanup:** Jobs reserve 2 GiB plus estimated workspace before starting; manual cleanup requires a matching preview fingerprint.
- **Dual transcript preservation:** Whisper's automatic output and user-edited transcripts are stored separately so retries reuse automatic output without overwriting manual edits.

## Verification and contributing

```bash
PYTHONPATH=backend backend/venv/bin/python -m pytest backend/tests -q
(cd frontend && npm test)
(cd frontend && BACKEND_URL=http://127.0.0.1:8000 npm run build -- --webpack)
```

Tests use an isolated SQLite database and storage. Small FFmpeg fixtures can be generated locally; larger speech acceptance fixtures are optional and not distributed. See [CONTRIBUTING.md](CONTRIBUTING.md), [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) and [LOCAL_RELEASE_REPORT.md](LOCAL_RELEASE_REPORT.md) for measured results and limitations. CI runs on pushes and pull requests to `main` (and via manual `workflow_dispatch`); Vercel automatic deployment is disabled for main and the development branch. No merge, visibility change or public release is automatic.

## License and credits

**No application open-source license has been selected.** Publication alone does not grant permission to redistribute/modify the application; the owner must approve a license before describing it as open source. Dependency licenses remain separate. Credits: OpenAI Whisper, FFmpeg, PyTorch, FastAPI, SQLAlchemy, Next.js/React, Pillow, HarfBuzz, FreeType and Google Noto. Bundled fonts include their SIL OFL notices. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Only install model weights you are entitled to use, and only process media/voices for which you have the necessary rights.


## Additional V6 Workflow Notes

Open `http://localhost:3000/studio/new`, enter the content owner, confirm your ownership/permission declaration, choose your video, and configure captions and branding before generating. Progress includes actual MP4 rendering, rather than stopping after suggestions. Review the completed video, open **Review copyright permissions**, acknowledge the current summary, then Download or Download ZIP. Acknowledgment is required for exports and re-renders; it does not certify rights clearance.

A 90-second recording supports **one** distinct 75–90-second clip, not five or seven. Fewer clips are normal when there is insufficient usable speech. A source shorter than the minimum returns an actionable failure; reduce the minimum or use Short → Short. Highlight selection maximizes non-overlapping windows, then uses speech/hook/coherence heuristics. It is not a semantic language model or a guarantee of quality. Review the cut boundaries and transcript.

Short → Short and Long → Long preserve source canvas by default. Shorts exports from Long → Shorts are 1080×1920, 30 fps, H.264/AAC, with your chosen overlays; no mandatory product watermark is added. Script/Audio creation requires a supplied image or sufficiently long video and recorded narration. Listen, review permissions, then render. Audio transcription preserves the spoken language; caption translation and generated voices are unsupported.

Render intermediates are removed after success/failure by default; expired abandoned **marked** workspaces are removed on the local recovery loop. Original uploads, completed MP4s, saved projects, databases, keys, and models are excluded. Settings offers a preview and explicit confirmation for manual cleanup. Set `LOCAL_TEMP_CLEANUP=false` to retain successful intermediate workspaces for diagnostics. See [LOCAL_SETUP.md](LOCAL_SETUP.md) and [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

Repair verification uses isolated `.repair-test/final-storage`, never your media library. See `LOCAL_RELEASE_REPORT.md` for the current verification scope. Machine-specific repair diagnostics remain local and are ignored by Git.


## Release verification

The current local release passed 130 backend tests, two frontend transport tests and a production build. All five modes rendered real MP4s in an isolated test library. Safari upload → Generate → processing → preview → permissions review → download was exercised, and the downloaded H.264/AAC MP4 played in QuickTime. See [LOCAL_RELEASE_REPORT.md](LOCAL_RELEASE_REPORT.md) for scope and limitations.

Both Vercel configuration roots disable Git-triggered deployments for `main` and `codex/hemllm-v6`; GitHub Actions runs manually. Code publication and an intentional cloud deployment are separate actions.


## Saved transcripts and watermark positions

The clip editor offers **Automatic Transcript** (Whisper output) and **My Edited Version**. Save Changes stores your edits in the project database and selects them for the next render. Switching versions preserves both. Text changes retain segment boundaries and distribute changed words inside them; use the timestamp editor for precise segment timing. Explicit Regenerate Automatic Transcript refreshes only the automatic version and preserves the edited version. Normal retries reuse the stored automatic transcript.

Top Left/Top Right and the other position buttons save immediately for that clip and enable live branding preview. Wait for “Position saved”; other watermark settings still use Save Settings. Brand Kit defaults do not replace an existing clip's saved override. **Render Final Short remains available after an earlier export**, so you can rebuild with saved captions/branding while preserving the previous file. Save Changes before rendering, then download the new MP4.
