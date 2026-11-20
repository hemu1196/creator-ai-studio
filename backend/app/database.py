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
    with engine.connect() as conn:
        # Check projects columns
        proj_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(projects)")).fetchall()]
        if "language" not in proj_cols:
            conn.execute(text("ALTER TABLE projects ADD COLUMN language VARCHAR(20) DEFAULT 'auto'"))
        if "detected_language" not in proj_cols:
            conn.execute(text("ALTER TABLE projects ADD COLUMN detected_language VARCHAR(20) DEFAULT 'en'"))
        if "caption_language" not in proj_cols:
            conn.execute(text("ALTER TABLE projects ADD COLUMN caption_language VARCHAR(20) DEFAULT 'same'"))
        if "transcription_model" not in proj_cols:
            conn.execute(text("ALTER TABLE projects ADD COLUMN transcription_model VARCHAR(50) DEFAULT 'base'"))

        # Check clips columns
        clip_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(clips)")).fetchall()]
        if "language" not in clip_cols:
            conn.execute(text("ALTER TABLE clips ADD COLUMN language VARCHAR(20) DEFAULT 'en'"))

        # Check transcripts columns
        trans_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(transcripts)")).fetchall()]
        if "is_edited" not in trans_cols:
            conn.execute(text("ALTER TABLE transcripts ADD COLUMN is_edited BOOLEAN DEFAULT 0"))
        if "original_text" not in trans_cols:
            conn.execute(text("ALTER TABLE transcripts ADD COLUMN original_text TEXT"))

        conn.commit()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
