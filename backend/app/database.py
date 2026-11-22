from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import DATABASE_URL

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def _apply_migrations(conn):
    """
    Additive SQLite/PostgreSQL migration; caller holds the schema lock.
    """
    from sqlalchemy import inspect
    additions = {
        "projects": {"regenerate_transcript":"BOOLEAN DEFAULT false","branding_settings_json":"TEXT","rights_required":"BOOLEAN DEFAULT false","rights_review_hash":"VARCHAR(64)","edit_settings_json":"TEXT","source_deleted_at":"TIMESTAMP","exports_deleted_at":"TIMESTAMP","media_state":"VARCHAR(40) DEFAULT 'available'","retain_until":"TIMESTAMP","completed_at":"TIMESTAMP","deletion_pending":"BOOLEAN DEFAULT false","creation_mode": "VARCHAR(20) DEFAULT 'long'", "script_text": "TEXT", "narration_asset_id": "VARCHAR(36)", "voice_settings_json": "TEXT","language": "VARCHAR(20) DEFAULT 'auto'", "detected_language": "VARCHAR(20) DEFAULT 'en'", "caption_language": "VARCHAR(20) DEFAULT 'same'", "transcription_model": "VARCHAR(50) DEFAULT 'base'"},
        "clips": {"error_message":"TEXT","edit_settings_json":"TEXT","voice_settings_json": "TEXT","language": "VARCHAR(20) DEFAULT 'en'", "engagement_config_json": "TEXT"},
        "transcripts": {"automatic_segments_json":"TEXT","edited_text":"TEXT","edited_segments_json":"TEXT","active_version":"VARCHAR(20) DEFAULT 'automatic'","is_edited": "BOOLEAN DEFAULT false", "original_text": "TEXT"},
        "brand_kits": {"engagement_config_json": "TEXT", "watermark_style_json": "TEXT"},
        "watermark_assets": {}, "settings": {},
    }
    inspector = inspect(conn)
    tables = inspector.get_table_names()
    for table, columns in additions.items():
        if table not in tables:
            continue
        existing = {c["name"] for c in inspector.get_columns(table)}
        for column, sql_type in {"owner_id": "VARCHAR(128)", **columns}.items():
            if column not in existing:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type}"))
    from app.security import cloud_mode
    if cloud_mode() and conn.dialect.name == "postgresql":
        # Supabase REST clients must never access processing tables directly.
        roles = {row[0] for row in conn.execute(text("SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated')"))}
        for table in Base.metadata.tables:
            conn.execute(text(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY'))
            conn.execute(text(f'REVOKE ALL ON TABLE "{table}" FROM PUBLIC'))
            for role in roles:
                conn.execute(text(f'REVOKE ALL ON TABLE "{table}" FROM "{role}"'))


def run_db_migrations():
    with engine.begin() as conn:_apply_migrations(conn)

def initialize_database():
    """One transaction and cross-process lock for schema creation, additions and grants."""
    from app import models,voice_models,v6_models
    from app.security import cloud_mode
    if cloud_mode() and engine.dialect.name!='postgresql':raise RuntimeError('Cloud migrations require PostgreSQL.')
    with engine.begin() as conn:
        if conn.dialect.name=='postgresql':
            conn.execute(text('SELECT pg_advisory_xact_lock(623420601042)'))
        Base.metadata.create_all(bind=conn)
        _apply_migrations(conn)

def verify_schema():
    from sqlalchemy import inspect
    from app import models,voice_models,v6_models
    with engine.connect() as conn:
        inspector=inspect(conn);tables=set(inspector.get_table_names())
        for name,table in Base.metadata.tables.items():
            if name not in tables or set(table.columns.keys())-{c['name'] for c in inspector.get_columns(name)}:
                raise RuntimeError('Database schema is not initialized. Run the dedicated migration service before starting runtime services.')
        if conn.dialect.name=='postgresql':
            roles=conn.execute(text("SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated')")).scalars().all()
            bypass=conn.execute(text('SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname=current_user')).scalar()
            for name in Base.metadata.tables:
                state=conn.execute(text("SELECT relrowsecurity,pg_has_role(current_user,relowner,'USAGE') FROM pg_class WHERE oid=to_regclass(:name)"),{'name':'public.'+name}).first()
                public_access=conn.execute(text("SELECT EXISTS(SELECT 1 FROM pg_class c CROSS JOIN LATERAL aclexplode(COALESCE(c.relacl,acldefault('r',c.relowner))) a WHERE c.oid=to_regclass(:name) AND a.grantee=0)"),{'name':'public.'+name}).scalar()
                if not state or not state[0] or public_access or not (bypass or state[1]):
                    raise RuntimeError('Cloud database security grants are incomplete. Run the migration service with the intended server database role.')
                for role in roles:
                    if conn.execute(text("SELECT has_table_privilege(:role,:name,'SELECT,INSERT,UPDATE,DELETE')"),{'role':role,'name':'public.'+name}).scalar():
                        raise RuntimeError('Browser roles must not directly access Studio tables. Run the migration service first.')

def prepare_database():
    from app.security import cloud_mode
    if cloud_mode():
        if engine.dialect.name!='postgresql':raise RuntimeError('Cloud runtime requires PostgreSQL.')
        verify_schema()
    else:initialize_database()

def get_db():
    db = SessionLocal()
    from app.security import cloud_mode, principal, configure_tenant_session
    if cloud_mode():
        claims = principal.get()
        if not claims:
            from fastapi import HTTPException
            db.close()
            raise HTTPException(401, "Sign in to access your studio.")
        configure_tenant_session(db, claims["sub"])
    try:
        yield db
    finally:
        db.close()
