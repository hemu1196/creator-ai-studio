from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import STORAGE_DIR
from app.database import engine, Base, run_db_migrations
from app.api import router

# Create DB tables & run safe column migrations
Base.metadata.create_all(bind=engine)
run_db_migrations()

app = FastAPI(
    title="Creator AI Studio API",
    description="High-performance local AI video clipping, captioning, and branding platform",
    version="2.0.0"
)

# CORS configuration for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static storage directory for direct media streaming
app.mount("/storage", StaticFiles(directory=str(STORAGE_DIR)), name="storage")

# Include API endpoints
app.include_router(router)

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "creator-ai-studio"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
