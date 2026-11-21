"""Single-user local diagnostics. No cloud credentials or private file listings."""
import os,shutil,subprocess
from pathlib import Path
from fastapi import APIRouter,HTTPException
from app.security import cloud_mode
from app.config import FFMPEG_PATH,FFPROBE_PATH,MAX_UPLOAD_SIZE_BYTES
from app.services import local_storage
router=APIRouter(prefix='/api/local')

def local_only():
    if cloud_mode():raise HTTPException(404,'Not available.')

@router.get('/status')
def status():
    local_only()
    from app.services.resource_monitor import snapshot
    cache=Path(os.getenv('XDG_CACHE_HOME',str(Path.home()/'.cache')))/'whisper'
    return {'mode':'local','resources':snapshot(),'max_upload_bytes':MAX_UPLOAD_SIZE_BYTES,'minimum_free_bytes':local_storage.reserve_bytes(),'cached_models':[p.stem for p in cache.glob('*.pt') if p.is_file()], 'ffmpeg_available':Path(FFMPEG_PATH).is_file(),'ffprobe_available':Path(FFPROBE_PATH).is_file(),'cleanup':local_storage.preview(),'voice_note':'Uploaded narration works locally. AI synthesis requires an explicitly configured private GPU service.'}

@router.get('/cleanup')
def cleanup_preview():local_only();return local_storage.preview()

@router.post('/cleanup')
def cleanup(payload:dict):
    local_only()
    if payload.get('confirmed') is not True:raise HTTPException(422,'Explicit confirmation is required after preview.')
    try:return local_storage.apply(payload.get('confirmation',''))
    except ValueError as exc:raise HTTPException(409,str(exc)) from exc
