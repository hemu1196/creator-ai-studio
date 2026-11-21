from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import DATABASE_URL

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def run_db_migrations():
    """
    Safely adds new columns to SQLite tables without resetting data or dropping tables.
    """
    from sqlalchemy import inspect
    additions = {
        "projects": {"language": "VARCHAR(20) DEFAULT 'auto'", "detected_language": "VARCHAR(20) DEFAULT 'en'", "caption_language": "VARCHAR(20) DEFAULT 'same'", "transcription_model": "VARCHAR(50) DEFAULT 'base'"},
        "clips": {"language": "VARCHAR(20) DEFAULT 'en'", "engagement_config_json": "TEXT"},
        "transcripts": {"is_edited": "BOOLEAN DEFAULT false", "original_text": "TEXT"},
        "brand_kits": {"engagement_config_json": "TEXT", "watermark_style_json": "TEXT"},
        "watermark_assets": {}, "settings": {},
    }
    with engine.begin() as conn:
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
    if cloud_mode() and engine.dialect.name == "postgresql":
        # Supabase REST clients must never access processing tables directly.
        with engine.begin() as conn:
            roles = {row[0] for row in conn.execute(text("SELECT rolname FROM pg_roles WHERE rolname IN ('anon','authenticated')"))}
            for table in Base.metadata.tables:
                conn.execute(text(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY'))
                conn.execute(text(f'REVOKE ALL ON TABLE "{table}" FROM PUBLIC'))
                for role in roles:
                    conn.execute(text(f'REVOKE ALL ON TABLE "{table}" FROM "{role}"'))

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
