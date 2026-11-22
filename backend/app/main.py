from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import STORAGE_DIR
from app.database import prepare_database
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

from app.cloud_config import validate_cloud_config
validate_cloud_config()

# Create DB tables & run safe column migrations
prepare_database()

from contextlib import asynccontextmanager
import asyncio

@asynccontextmanager
async def lifespan(app):
    app.state.local_worker_ready = False
    async def recover():
        while True:
            if not cloud_mode():
                from app.services.jobs import recover_local_jobs
                from app.services.background_worker import executor
                if not app.state.local_worker_ready:
                    await asyncio.wrap_future(executor.submit(lambda: True))
                await asyncio.to_thread(recover_local_jobs)
                app.state.local_worker_ready = not executor._shutdown
                app.state.local_worker_at = __import__("time").time()
                from app.services.local_storage import cleanup_abandoned
                await asyncio.to_thread(cleanup_abandoned)
            await asyncio.sleep(30)
    task=asyncio.create_task(recover()) if not cloud_mode() else None
    try:yield
    finally:
        if task:
            task.cancel()
            try:await task
            except asyncio.CancelledError:pass

app = FastAPI(
    lifespan=lifespan,
    title="Creator AI Studio API",
    description="High-performance local AI video clipping, captioning, and branding platform",
    version="6.0.0"
)

app.middleware("http")(authenticate_request)

# CORS configuration for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[x.strip() for x in os.getenv("CREATOR_ALLOWED_ORIGINS", "http://localhost:3000").split(",")] if cloud_mode() else [x.strip() for x in os.getenv("CREATOR_ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")],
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
from app.asset_uploads import router as asset_router
app.include_router(asset_router)
voice_router.routes[:] = [route for route in voice_router.routes if route.path in ('/api/narrations/{id}', '/api/clips/{clip_id}/voiceover', '/api/clips/{id}/script')]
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


@app.get('/api/ready')
def readiness():
    from fastapi.responses import JSONResponse
    from app.services.resource_monitor import snapshot
    from app.database import engine
    from sqlalchemy import text
    checks={'database':False,'disk':False,'worker':False,'cleanup':not cloud_mode()}
    if not cloud_mode():
        checks['worker'] = bool(getattr(app.state,'local_worker_ready',False)) and __import__('time').time() - getattr(app.state,'local_worker_at',0) < 90
    try:
        with engine.connect() as conn:checks['database']=conn.execute(text('SELECT 1')).scalar()==1
        state=snapshot();checks['disk']=state['disk_ready']
        if cloud_mode():
            checks['worker']=state['live_workers']>0
            checks['cleanup']=state['cleanup_last_ok'] and state['cleanup_age_seconds'] is not None and state['cleanup_age_seconds']<180
    except Exception:pass
    return JSONResponse({'status':'ready' if all(checks.values()) else 'not_ready','checks':checks},status_code=200 if all(checks.values()) else 503)

from app.local_api import router as local_router
app.include_router(local_router)
