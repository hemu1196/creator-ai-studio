# Contributing

Work on a branch and preserve V6 editing, multilingual shaping, rights review, private voice controls and optional cloud modules. Never use actual user storage for tests. Backend tests isolate their database/files through `backend/tests/conftest.py`. Optional ten-minute/Indic speech fixtures are not included; generate or privately supply your own authorized fixtures. `scripts/generate-test-fixture.py` creates a synthetic FFmpeg test pattern/tone and will not overwrite an existing fixture.

Run the backend suite, `npm test` and the frontend Webpack production build from README. For UI changes, follow `frontend/AGENTS.md`, verify real local playback and use synthetic projects in screenshots. For worker/storage changes, verify cancellation, admission checks and cleanup preservation; mocks alone are insufficient for media acceptance.

Do not commit virtual environments, node_modules, caches, weights, environment files, databases, private media or logs. Before pushing: `gitleaks git . --redact=100 --log-opts='--all'` and review the exact staged file list. Scan newly staged/untracked source as well; history scanning alone misses it. Do not print secrets in reports. A finding requires stopping publication, rotating the credential and obtaining approval for any history remediation.

Changes to main, public visibility, releases, cloud deployments and license selection require owner approval. The development branch disables Vercel automatic deployment; CI is manual. Do not enable an automatic deployment in a local-only change. No application OSS license has been approved yet, so contribution/reuse terms must be agreed with the owner before accepting outside code under assumed terms.
