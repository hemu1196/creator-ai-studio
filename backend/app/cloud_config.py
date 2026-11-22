"""Shared fail-closed configuration checks; no network calls or schema writes."""
import os
from app.security import cloud_mode

def validate_cloud_config():
    # Refuse an unsafe/incomplete public configuration rather than exposing local mode.
    if cloud_mode():
        required = ["DATABASE_URL", "SUPABASE_URL", "SUPABASE_ANON_KEY", "CREATOR_STUDIO_SECRET", "S3_ENDPOINT_URL", "S3_BUCKET", "S3_ACCESS_KEY_ID", "S3_SECRET_ACCESS_KEY", "CREATOR_ALLOWED_ORIGINS"]
        missing = [name for name in required if not os.getenv(name)]
        if not os.getenv("DATABASE_URL", "").startswith("postgresql"):
            missing.append("PostgreSQL DATABASE_URL")
        for name in ("SUPABASE_URL", "S3_ENDPOINT_URL"):
            if not os.getenv(name, "").startswith("https://"):
                missing.append(name + " must use HTTPS")
        if missing or len(os.getenv("CREATOR_STUDIO_SECRET", "")) < 32:
            raise RuntimeError("Cloud configuration is incomplete: " + ", ".join(missing))

    if cloud_mode():
        from app.services.object_storage import settings
        settings()
        if os.getenv('S3_VOICE_BUCKET'):settings(voice=True)
        if os.getenv('VOICE_ENCRYPTION_KEY'):
            from cryptography.fernet import Fernet
            try:Fernet(os.environ['VOICE_ENCRYPTION_KEY'].encode())
            except Exception:raise RuntimeError('VOICE_ENCRYPTION_KEY must be a valid persistent Fernet key.') from None
