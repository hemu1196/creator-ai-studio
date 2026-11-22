# Deployment checkpoint

Follow [MANUAL_DEPLOYMENT_GUIDE.md](MANUAL_DEPLOYMENT_GUIDE.md) for the complete27-step runbook.

Actual Vercel dashboard inspection confirmed project `creator-ai-studio-6n8e`, repository `hemu1196/creator-ai-studio`, production `main`, root `frontend`, Next.js preset and Node26.x. Public production remains commit `ac5e44f8d77b8354471257735823344547a303c7`; `/api/health` still reports Showcase Mode and a Mac-based processing engine. No Vercel setting was changed and no push/redeploy occurred.

Prepared architecture: Vercel frontend, FastAPI/CPU worker/cleanup on persistent Linux compute, Supabase PostgreSQL/Auth, private R2 media and a separate optional private NVIDIA Maya service/synthesis worker. The CPU and GPU compose files publish no public model endpoint. Auth, worker secrets, R2/Fernet keys and optional Supabase service-role key remain backend-only.

No paid/free cloud resources were provisioned. `deploy/.env.cloud` and frontend cloud auth configuration were absent. Linux Docker builds, real PostgreSQL/R2 transfers, hosted signup/recovery/two-user isolation,500MB/2GB uploads, GPU inference and Mac-off/mobile acceptance are pending. Model flags stay disabled until real listening/language tests pass. Legal/brand review and public notice contact are also launch gates.

A local staging branch/commit is prepared for owner review. Paid provisioning, GitHub push/production merge and public deployment require the owner's explicit authorization. Existing production remains untouched.
