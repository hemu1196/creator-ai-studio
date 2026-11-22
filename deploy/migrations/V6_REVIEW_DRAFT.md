# V6 migration review draft — approval required

No staging SQL has been executed. The saved staging database host fails DNS and does not match the Auth project; the saved application key is rejected. Actual missing tables/columns are therefore UNKNOWN.

The SQL draft is a reference proposal compiled from the current 16 model tables and the known additive column definitions in app/database.py. It creates absent application tables/indexes, adds known missing columns, enables RLS, and revokes PUBLIC/anon/authenticated application-table grants under the same transaction advisory lock as the migration service. It contains no DROP, data UPDATE/DELETE, auth-schema changes, role creation or automatic data ownership assignments.

Do not approve it as the final staging diff before a successful read-only snapshot. Existing column types, foreign-key differences, backend-role ownership and legacy unowned records need review. A populated legacy schema may require a narrower additional migration. Back up staging before any approved application. Do not run both this reference SQL and the service blindly; the deployment path uses python -m app.migrate after its exact reviewed plan is approved.

The model tables are:

- account_deletions
- brand_kits
- clips
- content_reports
- media_deletions
- narration_assets
- processing_jobs
- projects
- report_audits
- rights_assets
- settings
- transcripts
- upload_sessions
- voice_audit
- voice_profiles
- watermark_assets
