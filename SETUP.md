> Archived optional cloud/reference notes. Cloud launch is paused. For the current local-first release, start with [LOCAL_SETUP.md](LOCAL_SETUP.md). Do not deploy from these notes.

# Local setup and verification

Use the existing checkout at `/path/to/creator-ai-studio`; existing startup remains `./start.sh`. Back up SQLite and storage first. Schema changes add columns/tables without replacing projects. Python dependencies are in `backend/requirements.txt`, frontend dependencies in `frontend/package.json`. Private voice encryption explicitly uses `cryptography`.

Local mode is a trusted loopback/shared Studio; never publish it as the authenticated cloud service. `CREATOR_STUDIO_STORAGE_DIR` isolates media/SQLite; `CREATOR_PRIVATE_DIR` isolates encrypted references and key material outside static storage. Cloud mode requires PostgreSQL/Auth/private R2 settings and an explicit encryption key; see the manual guide.

## Verification commands

From repository root:

```bash
PYTHONPATH=backend CREATOR_STUDIO_STORAGE_DIR=/tmp/hemllm-tests CREATOR_PRIVATE_DIR=/tmp/hemllm-private-tests backend/venv/bin/python -m pytest backend/tests -q
cd frontend
npm run build
```

The existing full media suites reference separately available authorized local fixtures. The formerly tracked synthetic MP4 remains on this machine but is excluded from Git; a clean clone must supply/generate appropriate authorized fixtures before those suites run. Pure security/rights/voice-control tests do not demonstrate real hosted services or synthesis.

CPU/GPU Dockerfiles and compose templates are deployment artifacts, not locally executed Linux/GPU proof. No Docker CLI or configured cloud environment was available in this run. Optional voice synthesis stays disabled without actual service/language benchmarks; supplied narration remains usable.

Useful operator modules: `app.voice_admin`, `app.voice_benchmark`, `app.services.jobs`, `app.media_lifecycle`. Exact commands/settings, rollback and data safeguards are in [MANUAL_DEPLOYMENT_GUIDE.md](MANUAL_DEPLOYMENT_GUIDE.md).
