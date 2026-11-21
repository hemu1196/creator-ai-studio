from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import STORAGE_DIR
from app.database import engine, Base, run_db_migrations
from app.api import router
from app.cloud_api import router as cloud_router
from app.voice_api import router as voice_router
from app.creation_api import router as creation_router
from app.security import cloud_mode, authenticate_request
from app.media_lifecycle import router as media_router
from app.account_deletion import router as account_deletion_router
from app import v6_models
from app.rights_api import router as rights_router
from app.timeline import router as timeline_router
import os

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

# Create DB tables & run safe column migrations
Base.metadata.create_all(bind=engine)
run_db_migrations()

app = FastAPI(
    title="Creator AI Studio API",
    description="High-performance local AI video clipping, captioning, and branding platform",
    version="2.0.0"
)

app.middleware("http")(authenticate_request)

# CORS configuration for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[x.strip() for x in os.getenv("CREATOR_ALLOWED_ORIGINS", "http://localhost:3000").split(",")] if cloud_mode() else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static storage directory for direct media streaming
if not cloud_mode():
    app.mount("/storage", StaticFiles(directory=str(STORAGE_DIR)), name="storage")

# Include API endpoints
app.include_router(router)
app.include_router(cloud_router)
app.include_router(voice_router)
app.include_router(creation_router)
app.include_router(rights_router)
app.include_router(timeline_router)
app.include_router(media_router)
app.include_router(account_deletion_router)

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "creator-ai-studio"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
