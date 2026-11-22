-- REVIEW DRAFT ONLY. NOT APPLIED TO STAGING.
-- Actual staging schema is UNKNOWN because connectivity/key checks failed.
-- Compare against a successful read-only inspection before approval.
-- Mirrors the current SQLAlchemy models and known additive migrations;
-- does not migrate local data, repair unknown type differences, or change auth/storage schemas.
BEGIN;

SET LOCAL search_path = public;

SELECT pg_advisory_xact_lock(623420601042);

CREATE TABLE IF NOT EXISTS account_deletions (
	id VARCHAR(36) NOT NULL,
	owner_id VARCHAR(128) NOT NULL,
	status VARCHAR(40),
	error TEXT,
	created_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS brand_kits (
	owner_id VARCHAR(128),
	id VARCHAR(36) NOT NULL,
	name VARCHAR(255) NOT NULL,
	logo_path VARCHAR(1024),
	text_watermark VARCHAR(255),
	watermark_type VARCHAR(50),
	position VARCHAR(50),
	pos_x FLOAT,
	pos_y FLOAT,
	scale FLOAT,
	opacity FLOAT,
	color VARCHAR(50),
	font VARCHAR(100),
	timing_mode VARCHAR(50),
	timing_start FLOAT,
	timing_end FLOAT,
	caption_preset VARCHAR(50),
	brand_primary_color VARCHAR(50),
	brand_secondary_color VARCHAR(50),
	is_default BOOLEAN,
	engagement_config_json TEXT,
	watermark_style_json TEXT,
	created_at TIMESTAMP WITHOUT TIME ZONE,
	updated_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS content_reports (
	id VARCHAR(36) NOT NULL,
	owner_id VARCHAR(128) NOT NULL,
	project_id VARCHAR(36),
	kind VARCHAR(30) NOT NULL,
	description TEXT NOT NULL,
	contact VARCHAR(320) NOT NULL,
	reference TEXT,
	status VARCHAR(30),
	decision TEXT,
	reviewed_by VARCHAR(128),
	created_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS media_deletions (
	id VARCHAR(36) NOT NULL,
	owner_id VARCHAR(128),
	project_id VARCHAR(36) NOT NULL,
	scope VARCHAR(30) NOT NULL,
	reason VARCHAR(30),
	status VARCHAR(30),
	error TEXT,
	created_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS narration_assets (
	id VARCHAR(36) NOT NULL,
	owner_id VARCHAR(128) NOT NULL,
	profile_id VARCHAR(36),
	project_id VARCHAR(36),
	clip_id VARCHAR(36),
	mode VARCHAR(24),
	text TEXT,
	language VARCHAR(10),
	narrator VARCHAR(80),
	status VARCHAR(30),
	file_path TEXT,
	duration FLOAT,
	transcript_json TEXT,
	synthetic BOOLEAN,
	error TEXT,
	created_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS processing_jobs (
	id VARCHAR(36) NOT NULL,
	owner_id VARCHAR(128),
	kind VARCHAR(30) NOT NULL,
	target_id VARCHAR(36) NOT NULL,
	status VARCHAR(30),
	attempts INTEGER,
	worker_id VARCHAR(36),
	lease_until TIMESTAMP WITHOUT TIME ZONE,
	error TEXT,
	created_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS projects (
	owner_id VARCHAR(128),
	id VARCHAR(36) NOT NULL,
	title VARCHAR(255) NOT NULL,
	source_filename VARCHAR(255) NOT NULL,
	source_path VARCHAR(1024) NOT NULL,
	duration FLOAT,
	width INTEGER,
	height INTEGER,
	fps FLOAT,
	status VARCHAR(50),
	progress INTEGER,
	current_stage VARCHAR(100),
	error_message TEXT,
	template_name VARCHAR(100),
	target_shorts_count INTEGER,
	min_duration FLOAT,
	max_duration FLOAT,
	language VARCHAR(20),
	detected_language VARCHAR(20),
	caption_language VARCHAR(20),
	transcription_model VARCHAR(50),
	created_at TIMESTAMP WITHOUT TIME ZONE,
	updated_at TIMESTAMP WITHOUT TIME ZONE,
	creation_mode VARCHAR(20),
	script_text TEXT,
	narration_asset_id VARCHAR(36),
	voice_settings_json TEXT,
	branding_settings_json TEXT,
	rights_required BOOLEAN,
	rights_review_hash VARCHAR(64),
	edit_settings_json TEXT,
	source_deleted_at TIMESTAMP WITHOUT TIME ZONE,
	exports_deleted_at TIMESTAMP WITHOUT TIME ZONE,
	media_state VARCHAR(40),
	retain_until TIMESTAMP WITHOUT TIME ZONE,
	completed_at TIMESTAMP WITHOUT TIME ZONE,
	deletion_pending BOOLEAN,
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS report_audits (
	id VARCHAR(36) NOT NULL,
	owner_id VARCHAR(128) NOT NULL,
	report_id VARCHAR(36),
	actor_id VARCHAR(128) NOT NULL,
	action VARCHAR(40) NOT NULL,
	detail TEXT,
	created_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS rights_assets (
	id VARCHAR(36) NOT NULL,
	owner_id VARCHAR(128) NOT NULL,
	project_id VARCHAR(36) NOT NULL,
	kind VARCHAR(30) NOT NULL,
	category VARCHAR(40) NOT NULL,
	title VARCHAR(240) NOT NULL,
	holder VARCHAR(240) NOT NULL,
	source_url TEXT,
	license_type VARCHAR(160),
	license_reference TEXT,
	permission TEXT,
	attribution TEXT,
	attribution_required BOOLEAN,
	platforms TEXT,
	restrictions TEXT,
	expires_at TIMESTAMP WITHOUT TIME ZONE,
	document_path TEXT,
	media_path TEXT,
	duration FLOAT,
	declared_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS settings (
	owner_id VARCHAR(128),
	key VARCHAR(100) NOT NULL,
	value TEXT NOT NULL,
	PRIMARY KEY (key)
);

CREATE TABLE IF NOT EXISTS upload_sessions (
	id VARCHAR(36) NOT NULL,
	owner_id VARCHAR(128),
	project_id VARCHAR(36) NOT NULL,
	filename VARCHAR(255) NOT NULL,
	file_size BIGINT NOT NULL,
	object_key VARCHAR(1024) NOT NULL,
	upload_id VARCHAR(1024) NOT NULL,
	local_path VARCHAR(1024) NOT NULL,
	settings_json TEXT NOT NULL,
	status VARCHAR(30),
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS voice_audit (
	id VARCHAR(36) NOT NULL,
	owner_id VARCHAR(128) NOT NULL,
	actor_id VARCHAR(128) NOT NULL,
	profile_id VARCHAR(36),
	action VARCHAR(60) NOT NULL,
	detail TEXT,
	created_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS voice_profiles (
	id VARCHAR(36) NOT NULL,
	owner_id VARCHAR(128) NOT NULL,
	name VARCHAR(100) NOT NULL,
	language VARCHAR(10),
	status VARCHAR(40),
	provider VARCHAR(40),
	model_version VARCHAR(160),
	reference_path TEXT,
	challenge_audio_path TEXT,
	sample_sha256 VARCHAR(64),
	challenge_phrase TEXT NOT NULL,
	challenge_expires TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	challenge_used_at TIMESTAMP WITHOUT TIME ZONE,
	consent_version VARCHAR(40),
	consent_at TIMESTAMP WITHOUT TIME ZONE,
	revoked_at TIMESTAMP WITHOUT TIME ZONE,
	deleted_at TIMESTAMP WITHOUT TIME ZONE,
	quality_json TEXT,
	reference_text TEXT,
	review_method VARCHAR(30),
	reviewed_by VARCHAR(128),
	review_notes TEXT,
	reviewed_at TIMESTAMP WITHOUT TIME ZONE,
	error TEXT,
	created_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS watermark_assets (
	owner_id VARCHAR(128),
	id VARCHAR(36) NOT NULL,
	name VARCHAR(255) NOT NULL,
	file_path VARCHAR(1024) NOT NULL,
	file_type VARCHAR(50) NOT NULL,
	width INTEGER,
	height INTEGER,
	has_alpha BOOLEAN,
	created_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS clips (
	owner_id VARCHAR(128),
	id VARCHAR(36) NOT NULL,
	project_id VARCHAR(36) NOT NULL,
	title VARCHAR(255) NOT NULL,
	description TEXT,
	hook VARCHAR(255),
	start_time FLOAT NOT NULL,
	end_time FLOAT NOT NULL,
	duration FLOAT NOT NULL,
	score FLOAT,
	reasoning TEXT,
	status VARCHAR(50),
	language VARCHAR(20),
	framing_style VARCHAR(50),
	crop_x FLOAT,
	crop_y FLOAT,
	caption_preset VARCHAR(50),
	caption_style_json TEXT,
	watermark_type VARCHAR(50),
	watermark_config_json TEXT,
	engagement_config_json TEXT,
	voice_settings_json TEXT,
	edit_settings_json TEXT,
	thumbnail_path VARCHAR(1024),
	preview_video_path VARCHAR(1024),
	rendered_video_path VARCHAR(1024),
	error_message TEXT,
	render_resolution VARCHAR(20),
	created_at TIMESTAMP WITHOUT TIME ZONE,
	updated_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id),
	FOREIGN KEY(project_id) REFERENCES projects (id)
);

CREATE TABLE IF NOT EXISTS transcripts (
	owner_id VARCHAR(128),
	id VARCHAR(36) NOT NULL,
	project_id VARCHAR(36) NOT NULL,
	language VARCHAR(20),
	full_text TEXT NOT NULL,
	segments_json TEXT NOT NULL,
	is_edited BOOLEAN,
	original_text TEXT,
	created_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id),
	UNIQUE (project_id),
	FOREIGN KEY(project_id) REFERENCES projects (id)
);

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "owner_id" VARCHAR(128);

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "branding_settings_json" TEXT;

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "rights_required" BOOLEAN DEFAULT false;

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "rights_review_hash" VARCHAR(64);

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "edit_settings_json" TEXT;

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "source_deleted_at" TIMESTAMP;

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "exports_deleted_at" TIMESTAMP;

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "media_state" VARCHAR(40) DEFAULT 'available';

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "retain_until" TIMESTAMP;

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "completed_at" TIMESTAMP;

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "deletion_pending" BOOLEAN DEFAULT false;

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "creation_mode" VARCHAR(20) DEFAULT 'long';

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "script_text" TEXT;

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "narration_asset_id" VARCHAR(36);

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "voice_settings_json" TEXT;

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "language" VARCHAR(20) DEFAULT 'auto';

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "detected_language" VARCHAR(20) DEFAULT 'en';

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "caption_language" VARCHAR(20) DEFAULT 'same';

ALTER TABLE public."projects" ADD COLUMN IF NOT EXISTS "transcription_model" VARCHAR(50) DEFAULT 'base';

ALTER TABLE public."clips" ADD COLUMN IF NOT EXISTS "owner_id" VARCHAR(128);

ALTER TABLE public."clips" ADD COLUMN IF NOT EXISTS "error_message" TEXT;

ALTER TABLE public."clips" ADD COLUMN IF NOT EXISTS "edit_settings_json" TEXT;

ALTER TABLE public."clips" ADD COLUMN IF NOT EXISTS "voice_settings_json" TEXT;

ALTER TABLE public."clips" ADD COLUMN IF NOT EXISTS "language" VARCHAR(20) DEFAULT 'en';

ALTER TABLE public."clips" ADD COLUMN IF NOT EXISTS "engagement_config_json" TEXT;

ALTER TABLE public."transcripts" ADD COLUMN IF NOT EXISTS "owner_id" VARCHAR(128);

ALTER TABLE public."transcripts" ADD COLUMN IF NOT EXISTS "is_edited" BOOLEAN DEFAULT false;

ALTER TABLE public."transcripts" ADD COLUMN IF NOT EXISTS "original_text" TEXT;

ALTER TABLE public."brand_kits" ADD COLUMN IF NOT EXISTS "owner_id" VARCHAR(128);

ALTER TABLE public."brand_kits" ADD COLUMN IF NOT EXISTS "engagement_config_json" TEXT;

ALTER TABLE public."brand_kits" ADD COLUMN IF NOT EXISTS "watermark_style_json" TEXT;

ALTER TABLE public."watermark_assets" ADD COLUMN IF NOT EXISTS "owner_id" VARCHAR(128);

ALTER TABLE public."settings" ADD COLUMN IF NOT EXISTS "owner_id" VARCHAR(128);

CREATE UNIQUE INDEX IF NOT EXISTS ix_account_deletions_owner_id ON account_deletions (owner_id);

CREATE INDEX IF NOT EXISTS ix_brand_kits_owner_id ON brand_kits (owner_id);

CREATE INDEX IF NOT EXISTS ix_content_reports_owner_id ON content_reports (owner_id);

CREATE INDEX IF NOT EXISTS ix_content_reports_project_id ON content_reports (project_id);

CREATE INDEX IF NOT EXISTS ix_media_deletions_owner_id ON media_deletions (owner_id);

CREATE INDEX IF NOT EXISTS ix_media_deletions_project_id ON media_deletions (project_id);

CREATE INDEX IF NOT EXISTS ix_narration_assets_clip_id ON narration_assets (clip_id);

CREATE INDEX IF NOT EXISTS ix_narration_assets_owner_id ON narration_assets (owner_id);

CREATE INDEX IF NOT EXISTS ix_narration_assets_profile_id ON narration_assets (profile_id);

CREATE INDEX IF NOT EXISTS ix_narration_assets_project_id ON narration_assets (project_id);

CREATE INDEX IF NOT EXISTS ix_processing_jobs_owner_id ON processing_jobs (owner_id);

CREATE INDEX IF NOT EXISTS ix_processing_jobs_status ON processing_jobs (status);

CREATE INDEX IF NOT EXISTS ix_processing_jobs_target_id ON processing_jobs (target_id);

CREATE INDEX IF NOT EXISTS ix_projects_owner_id ON projects (owner_id);

CREATE INDEX IF NOT EXISTS ix_report_audits_owner_id ON report_audits (owner_id);

CREATE INDEX IF NOT EXISTS ix_report_audits_report_id ON report_audits (report_id);

CREATE INDEX IF NOT EXISTS ix_rights_assets_owner_id ON rights_assets (owner_id);

CREATE INDEX IF NOT EXISTS ix_rights_assets_project_id ON rights_assets (project_id);

CREATE INDEX IF NOT EXISTS ix_settings_owner_id ON settings (owner_id);

CREATE INDEX IF NOT EXISTS ix_upload_sessions_owner_id ON upload_sessions (owner_id);

CREATE INDEX IF NOT EXISTS ix_voice_audit_owner_id ON voice_audit (owner_id);

CREATE INDEX IF NOT EXISTS ix_voice_audit_profile_id ON voice_audit (profile_id);

CREATE INDEX IF NOT EXISTS ix_voice_profiles_owner_id ON voice_profiles (owner_id);

CREATE INDEX IF NOT EXISTS ix_voice_profiles_sample_sha256 ON voice_profiles (sample_sha256);

CREATE INDEX IF NOT EXISTS ix_watermark_assets_owner_id ON watermark_assets (owner_id);

CREATE INDEX IF NOT EXISTS ix_clips_owner_id ON clips (owner_id);

CREATE INDEX IF NOT EXISTS ix_transcripts_owner_id ON transcripts (owner_id);

ALTER TABLE public."projects" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public."projects" FROM PUBLIC;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON TABLE public."projects" FROM "anon"; END IF; END $studio_grants$;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON TABLE public."projects" FROM "authenticated"; END IF; END $studio_grants$;

ALTER TABLE public."transcripts" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public."transcripts" FROM PUBLIC;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON TABLE public."transcripts" FROM "anon"; END IF; END $studio_grants$;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON TABLE public."transcripts" FROM "authenticated"; END IF; END $studio_grants$;

ALTER TABLE public."clips" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public."clips" FROM PUBLIC;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON TABLE public."clips" FROM "anon"; END IF; END $studio_grants$;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON TABLE public."clips" FROM "authenticated"; END IF; END $studio_grants$;

ALTER TABLE public."brand_kits" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public."brand_kits" FROM PUBLIC;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON TABLE public."brand_kits" FROM "anon"; END IF; END $studio_grants$;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON TABLE public."brand_kits" FROM "authenticated"; END IF; END $studio_grants$;

ALTER TABLE public."watermark_assets" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public."watermark_assets" FROM PUBLIC;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON TABLE public."watermark_assets" FROM "anon"; END IF; END $studio_grants$;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON TABLE public."watermark_assets" FROM "authenticated"; END IF; END $studio_grants$;

ALTER TABLE public."settings" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public."settings" FROM PUBLIC;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON TABLE public."settings" FROM "anon"; END IF; END $studio_grants$;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON TABLE public."settings" FROM "authenticated"; END IF; END $studio_grants$;

ALTER TABLE public."processing_jobs" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public."processing_jobs" FROM PUBLIC;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON TABLE public."processing_jobs" FROM "anon"; END IF; END $studio_grants$;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON TABLE public."processing_jobs" FROM "authenticated"; END IF; END $studio_grants$;

ALTER TABLE public."upload_sessions" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public."upload_sessions" FROM PUBLIC;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON TABLE public."upload_sessions" FROM "anon"; END IF; END $studio_grants$;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON TABLE public."upload_sessions" FROM "authenticated"; END IF; END $studio_grants$;

ALTER TABLE public."voice_profiles" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public."voice_profiles" FROM PUBLIC;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON TABLE public."voice_profiles" FROM "anon"; END IF; END $studio_grants$;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON TABLE public."voice_profiles" FROM "authenticated"; END IF; END $studio_grants$;

ALTER TABLE public."narration_assets" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public."narration_assets" FROM PUBLIC;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON TABLE public."narration_assets" FROM "anon"; END IF; END $studio_grants$;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON TABLE public."narration_assets" FROM "authenticated"; END IF; END $studio_grants$;

ALTER TABLE public."voice_audit" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public."voice_audit" FROM PUBLIC;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON TABLE public."voice_audit" FROM "anon"; END IF; END $studio_grants$;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON TABLE public."voice_audit" FROM "authenticated"; END IF; END $studio_grants$;

ALTER TABLE public."rights_assets" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public."rights_assets" FROM PUBLIC;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON TABLE public."rights_assets" FROM "anon"; END IF; END $studio_grants$;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON TABLE public."rights_assets" FROM "authenticated"; END IF; END $studio_grants$;

ALTER TABLE public."content_reports" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public."content_reports" FROM PUBLIC;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON TABLE public."content_reports" FROM "anon"; END IF; END $studio_grants$;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON TABLE public."content_reports" FROM "authenticated"; END IF; END $studio_grants$;

ALTER TABLE public."media_deletions" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public."media_deletions" FROM PUBLIC;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON TABLE public."media_deletions" FROM "anon"; END IF; END $studio_grants$;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON TABLE public."media_deletions" FROM "authenticated"; END IF; END $studio_grants$;

ALTER TABLE public."account_deletions" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public."account_deletions" FROM PUBLIC;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON TABLE public."account_deletions" FROM "anon"; END IF; END $studio_grants$;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON TABLE public."account_deletions" FROM "authenticated"; END IF; END $studio_grants$;

ALTER TABLE public."report_audits" ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public."report_audits" FROM PUBLIC;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN REVOKE ALL ON TABLE public."report_audits" FROM "anon"; END IF; END $studio_grants$;

DO $studio_grants$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN REVOKE ALL ON TABLE public."report_audits" FROM "authenticated"; END IF; END $studio_grants$;

COMMIT;
