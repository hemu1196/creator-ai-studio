from app.asset_uploads import AssetFormRoute
import hashlib
import hmac
import json
import os
import shutil
import time
import uuid
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks, Request
from sqlalchemy.orm import Session
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from app.config import (
    VIDEOS_DIR, WATERMARKS_DIR, EXPORTS_DIR, RENDERS_DIR,
    MAX_UPLOAD_SIZE_BYTES, STORAGE_DIR
)
from app.database import get_db
from app.models import Project, Clip, Transcript, BrandKit, WatermarkAsset, ApplicationSetting
from app.schemas import (
    ProjectResponse, ClipResponse, ClipUpdate, BrandKitCreate,
    BrandKitResponse, BatchApplyBrandKit, TranscriptResponse,
    UrlInspectRequest, UrlImportRequest, RetranscribeRequest,
    TranscriptUpdateRequest, UploadTicketRequest, UploadTicketResponse
)
from app.services.video_engine import ffprobe_metadata, batch_zip_export
from app.services.watermark_renderer import validate_image
from app.services.background_worker import dispatch_project_pipeline, dispatch_clip_render
from app.services.ai_highlighter import detect_highlight_clips
from app.services.url_importer import (
    validate_remote_url, fetch_youtube_oembed, download_authorized_media_url
)

router = APIRouter(prefix="/api",route_class=AssetFormRoute)

SECRET_UPLOAD_KEY = os.environ.get("CREATOR_STUDIO_SECRET", "creator-studio-secure-token-2026")
UPLOAD_RATE_LIMITS: dict = {}

def check_upload_rate_limit(client_ip: str, max_requests: int = 30, window_seconds: int = 3600):
    now = time.time()
    timestamps = UPLOAD_RATE_LIMITS.get(client_ip, [])
    timestamps = [t for t in timestamps if now - t < window_seconds]
    if len(timestamps) >= max_requests:
        raise HTTPException(
            status_code=429,
            detail="Upload rate limit reached (max 30 uploads/hour). Please wait before uploading more videos."
        )
    timestamps.append(now)
    UPLOAD_RATE_LIMITS[client_ip] = timestamps

def generate_ticket_token(project_id: str, filename: str, file_size: int, expires_at: int) -> str:
    payload = f"{project_id}:{expires_at}"
    sig = hmac.new(SECRET_UPLOAD_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{project_id}.{expires_at}.{sig}"

def verify_ticket_token(token: str) -> str:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Malformed token")
        project_id, expires_str, sig = parts
        expires_at = int(expires_str)
        if time.time() > expires_at:
            raise HTTPException(status_code=403, detail="Upload ticket has expired. Please request a new ticket.")
        expected_sig = hmac.new(SECRET_UPLOAD_KEY.encode(), f"{project_id}:{expires_at}".encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            raise HTTPException(status_code=403, detail="Invalid upload ticket signature.")
        return project_id
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=403, detail="Invalid upload authorization ticket.")

@router.get("/health")
def engine_health():
    from app.security import cloud_mode
    return {"status": "healthy", "service": "creator-ai-studio", "mode": "cloud" if cloud_mode() else "local"}

def validated_upload_voice(raw, db):
    from app.voice_schemas import VoiceSettings, validate_settings
    from app.voice_api import owner
    try:
        settings = VoiceSettings.model_validate_json(raw)
        validate_settings(settings, db, owner())
        return settings.model_dump_json()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, "Invalid voice settings.") from exc

@router.post("/upload/direct-ticket", response_model=UploadTicketResponse)
def create_upload_ticket(
    req: Request,
    payload: UploadTicketRequest
):
    """
    Issues a cryptographically signed upload authorization ticket.
    Enforces server-side size quota (up to 2GB) and rate limits.
    Directs browser uploads straight to backend/storage, bypassing Vercel's 4.5MB limit.
    """
    from app.security import cloud_mode
    if cloud_mode():
        raise HTTPException(409, "Use direct cloud multipart uploads.")
    client_ip = req.client.host if req.client else "unknown"
    check_upload_rate_limit(client_ip)

    ext = Path(payload.filename).suffix.lower()
    allowed_exts = [".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"]
    if ext not in allowed_exts:
        raise HTTPException(status_code=400, detail=f"Unsupported format '{ext}'. Allowed: {', '.join(allowed_exts)}")

    if payload.file_size > MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"File exceeds maximum allowed size ({MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB)."
        )

    project_id = str(uuid.uuid4())
    expires_at = int(time.time()) + 3600  # Valid for 1 hour
    token = generate_ticket_token(project_id, payload.filename, payload.file_size, expires_at)

    return UploadTicketResponse(
        project_id=project_id,
        upload_url="/api/upload/signed",
        token=token,
        max_size_bytes=MAX_UPLOAD_SIZE_BYTES,
        expires_at=expires_at,
        filename=payload.filename
    )

@router.post("/upload/signed")
async def upload_signed_video(
    token: str = Form(...),
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    template_name: Optional[str] = Form("Podcast Shorts"),
    target_shorts_count: Optional[int] = Form(5),
    min_duration: Optional[float] = Form(75.0),
    max_duration: Optional[float] = Form(90.0),
    language: Optional[str] = Form("auto"),
    caption_language: Optional[str] = Form("same"),
    transcription_model: Optional[str] = Form("base"),
    branding_json: str = Form('{}'),
    rights_json: str = Form('{}'),
    creation_mode: str = Form("long"),
    voice_settings: str = Form('{}'),
    db: Session = Depends(get_db)
):
    """
    Accepts an authenticated direct/resumable upload using a signed ticket.
    Bypasses cloud serverless function limits for files from 10MB to 2GB.
    """
    from app.security import cloud_mode
    if cloud_mode():
        raise HTTPException(409, "Use direct cloud multipart uploads.")
    project_id = verify_ticket_token(token)

    ext = Path(file.filename).suffix.lower()
    allowed_exts = [".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"]
    if ext not in allowed_exts:
        raise HTTPException(status_code=400, detail=f"Unsupported video format '{ext}'.")

    save_filename = f"{project_id}{ext}"
    dest_path = VIDEOS_DIR / save_filename

    from app.rights_api import declaration,record_declaration
    rights=declaration(rights_json)
    from app.branding_settings import validate_branding
    branding=validate_branding(branding_json,db)
    total_size = 0
    with open(dest_path, "wb") as f:
        while chunk := await file.read(1024 * 1024):
            total_size += len(chunk)
            if total_size > MAX_UPLOAD_SIZE_BYTES:
                dest_path.unlink(missing_ok=True)
                raise HTTPException(status_code=400, detail="File exceeds maximum allowed size (2GB).")
            f.write(chunk)

    try:
        meta = ffprobe_metadata(str(dest_path))
    except Exception as e:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"Invalid or corrupted video file: {e}")

    project = Project(
        id=project_id,
        title=title or Path(file.filename).stem.replace("_", " ").title(),
        creation_mode=creation_mode if creation_mode in ("short","longform") else "long",
        branding_settings_json=json.dumps(branding),
        voice_settings_json=validated_upload_voice(voice_settings, db),
        source_filename=file.filename,
        source_path=str(dest_path),
        duration=meta["duration"],
        width=meta["width"],
        height=meta["height"],
        fps=meta["fps"],
        status="uploaded",
        progress=5,
        current_stage="Queued for AI Processing",
        template_name=template_name or "Podcast Shorts",
        target_shorts_count=max(1, min(7, target_shorts_count or 5)),
        min_duration=min_duration or 75.0,
        max_duration=max_duration or 90.0,
        language=language or "auto",
        caption_language=caption_language or "same",
        transcription_model=transcription_model or "base"
    )
    record_declaration(db,project,rights)
    db.add(project)
    db.commit()
    db.refresh(project)

    dispatch_project_pipeline(project.id)
    return {
        "project_id": project.id,
        "message": "Authenticated signed upload successful and queued for processing."
    }

@router.post("/upload")
async def upload_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    template_name: Optional[str] = Form("Podcast Shorts"),
    target_shorts_count: Optional[int] = Form(5),
    min_duration: Optional[float] = Form(75.0),
    max_duration: Optional[float] = Form(90.0),
    language: Optional[str] = Form("auto"),
    caption_language: Optional[str] = Form("same"),
    transcription_model: Optional[str] = Form("base"),
    branding_json: str = Form('{}'),
    rights_json: str = Form('{}'),
    creation_mode: str = Form("long"),
    voice_settings: str = Form('{}'),
    db: Session = Depends(get_db)
):
    """Uploads a video file and starts the multilingual AI clipping pipeline."""
    from app.security import cloud_mode
    if cloud_mode():
        raise HTTPException(409, "Use direct cloud multipart uploads.")
    ext = Path(file.filename).suffix.lower()
    allowed_exts = [".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"]
    if ext not in allowed_exts:
        raise HTTPException(status_code=400, detail=f"Unsupported video format '{ext}'. Allowed: {', '.join(allowed_exts)}")

    project_id = str(uuid.uuid4())
    save_filename = f"{project_id}{ext}"
    dest_path = VIDEOS_DIR / save_filename

    from app.rights_api import declaration,record_declaration
    rights=declaration(rights_json)
    from app.branding_settings import validate_branding
    branding=validate_branding(branding_json,db)
    import math
    if not all(math.isfinite(v) for v in (min_duration, max_duration)) or not 1 <= min_duration <= max_duration <= 180:
        raise HTTPException(422, 'Choose durations between 1 and 180 seconds with minimum no greater than maximum.')
    if language not in ('auto','en','te','hi') or caption_language != 'same':
        raise HTTPException(422, 'Use auto, English, Telugu or Hindi; captions preserve the spoken language. Translation is not supported.')
    from app.services.local_storage import require_space
    try:require_space(256 * 1024**2)
    except ValueError as exc:raise HTTPException(507,str(exc)) from exc
    total_size = 0
    with open(dest_path, "wb") as f:
        while chunk := await file.read(1024 * 1024):
            total_size += len(chunk)
            if total_size > MAX_UPLOAD_SIZE_BYTES:
                dest_path.unlink(missing_ok=True)
                raise HTTPException(status_code=400, detail="File exceeds maximum allowed size (2GB).")
            f.write(chunk)

    try:
        meta = ffprobe_metadata(str(dest_path))
    except Exception as e:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"Invalid or corrupted video file: {e}")

    project = Project(
        id=project_id,
        title=title or Path(file.filename).stem.replace("_", " ").title(),
        creation_mode=creation_mode if creation_mode in ("short","longform") else "long",
        branding_settings_json=json.dumps(branding),
        voice_settings_json=validated_upload_voice(voice_settings, db),
        source_filename=file.filename,
        source_path=str(dest_path),
        duration=meta["duration"],
        width=meta["width"],
        height=meta["height"],
        fps=meta["fps"],
        status="uploaded",
        progress=5,
        current_stage="Queued for AI Processing",
        template_name=template_name or "Podcast Shorts",
        target_shorts_count=max(1, min(7, target_shorts_count or 5)),
        min_duration=min_duration or 75.0,
        max_duration=max_duration or 90.0,
        language=language or "auto",
        caption_language=caption_language or "same",
        transcription_model=transcription_model or "base"
    )
    record_declaration(db,project,rights)
    db.add(project)
    db.commit()
    db.refresh(project)

    dispatch_project_pipeline(project.id)
    return {"project_id": project.id, "message": "Video uploaded successfully and queued for processing."}

@router.post("/import/inspect-url")
async def inspect_url(payload: UrlInspectRequest):
    """
    Inspects a remote URL for compatibility and provider type.
    Handles YouTube metadata via official oEmbed API and validates direct media links.
    """
    is_valid, err_msg, prov = validate_remote_url(payload.url)
    if not is_valid:
        raise HTTPException(status_code=400, detail=err_msg)

    if prov.get("provider") == "youtube":
        oembed = await fetch_youtube_oembed(payload.url)
        return {
            "provider": "youtube",
            "title": oembed.get("title", "YouTube Video"),
            "author": oembed.get("author_name", "Creator"),
            "thumbnail_url": oembed.get("thumbnail_url"),
            "can_import_directly": False,
            "message": (
                "YouTube streams cannot be directly ripped or scraped without content-owner credentials. "
                "To process this video in Creator AI Studio, download the MP4 from your YouTube Studio "
                "(Studio > Content > Options > Download) and upload it here, or paste an authorized direct media URL."
            )
        }

    return {
        "provider": "direct_media",
        "can_import_directly": True,
        "message": "Direct media URL verified and ready for import."
    }

@router.post("/import/direct-url")
async def import_direct_url(payload: UrlImportRequest, db: Session = Depends(get_db)):
    """Downloads an authorized direct video stream and queues it for AI clipping."""
    project_id = str(uuid.uuid4())
    from app.security import cloud_mode
    if cloud_mode():
        raise HTTPException(409, "Use direct cloud uploads for public processing.")
    from app.rights_api import declaration,record_declaration
    rights=declaration(payload.rights)
    try:
        dest_path = await download_authorized_media_url(payload.url, project_id)
        meta = ffprobe_metadata(dest_path)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    project = Project(
        id=project_id,
        title=payload.title or Path(dest_path).stem.replace("_", " ").title(),
        source_filename=Path(dest_path).name,
        source_path=dest_path,
        duration=meta["duration"],
        width=meta["width"],
        height=meta["height"],
        fps=meta["fps"],
        status="uploaded",
        progress=5,
        current_stage="Queued for AI Processing",
        template_name=payload.template_name or "Podcast Shorts",
        target_shorts_count=max(1, min(7, payload.target_shorts_count or 5)),
        min_duration=payload.min_duration or 75.0,
        max_duration=payload.max_duration or 90.0,
        language=payload.language or "auto",
        caption_language=payload.caption_language or "same",
        transcription_model=payload.transcription_model or "base"
    )
    record_declaration(db,project,rights)
    db.add(project)
    db.commit()
    db.refresh(project)

    dispatch_project_pipeline(project.id)
    return {"project_id": project.id, "message": "Remote video imported successfully and queued for processing."}

@router.get("/projects", response_model=List[ProjectResponse])
def list_projects(db: Session = Depends(get_db)):
    """List all projects sorted by newest first."""
    projects = db.query(Project).order_by(Project.created_at.desc()).all()
    for p in projects:
        for c in p.clips:
            if c.watermark_config_json:
                try:
                    c.watermark_config = json.loads(c.watermark_config_json)
                except Exception:
                    c.watermark_config = None
    return projects

@router.get("/projects/{project_id}", response_model=ProjectResponse)
def get_project(project_id: str, db: Session = Depends(get_db)):
    """Get single project details, processing progress, and clips."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    for c in project.clips:
        if c.watermark_config_json:
            try:
                c.watermark_config = json.loads(c.watermark_config_json)
            except Exception:
                c.watermark_config = None

    return project

@router.delete("/projects/{project_id}")
def delete_project(project_id: str, db: Session = Depends(get_db)):
    """Deletes project and its stored assets."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    from app.media_lifecycle import request_deletion,dispatch_delete,lock
    with lock:request=request_deletion(db,project,'project')
    dispatch_delete(request)
    return {"message":"Project deletion requested.","deletion_id":request}

@router.post("/projects/{project_id}/retry")
def retry_project(project_id: str, db: Session = Depends(get_db)):
    """Retries processing for a failed project."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    project.status = "uploaded"
    project.progress = 5
    project.current_stage = "Queued for Retry"
    project.error_message = None
    db.commit()

    dispatch_project_pipeline(project.id)
    return {"message": "Project queued for retry."}

@router.post("/projects/{project_id}/search")
def search_project_highlights(
    project_id: str,
    query: str = Form(...),
    db: Session = Depends(get_db)
):
    """Semantic/keyword search across project transcript for custom highlights."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project or not project.transcript:
        raise HTTPException(status_code=404, detail="Project or transcript not found.")

    segments = json.loads(project.transcript.segments_json)
    results = detect_highlight_clips(
        segments=segments,
        video_duration=project.duration,
        target_count=project.target_shorts_count,
        min_duration=project.min_duration,
        max_duration=project.max_duration,
        template_name=project.template_name,
        search_query=query
    )
    return {"query": query, "highlights": results}

@router.get("/projects/{project_id}/transcript", response_model=TranscriptResponse)
def get_transcript(project_id: str, db: Session = Depends(get_db)):
    """Get project full transcript with word-level timestamps."""
    transcript = db.query(Transcript).filter(Transcript.project_id == project_id).first()
    if not transcript:
        raise HTTPException(status_code=404, detail="Transcript not found.")
    
    from app.transcript_versions import view
    result=view(transcript);db.commit();return result

@router.post("/projects/{project_id}/retranscribe")
def retranscribe_project(
    project_id: str,
    payload: RetranscribeRequest,
    db: Session = Depends(get_db)
):
    """
    Overrides the detected language or model size and re-runs transcription and highlight detection.
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    project.regenerate_transcript = True
    for clip in project.clips:
        if clip.status != "rendering":clip.status = "suggested"
    project.language = payload.language
    project.transcription_model = payload.model_size
    project.status = "uploaded"
    project.progress = 10
    project.current_stage = f"Queued for Multilingual Reprocessing ({payload.language.upper()})"
    db.commit()

    dispatch_project_pipeline(project.id)
    return {"message": f"Project queued for retranscription with language '{payload.language}' and model '{payload.model_size}'."}

@router.patch("/transcripts/{project_id}")
def update_transcript(
    project_id: str,
    payload: TranscriptUpdateRequest,
    db: Session = Depends(get_db)
):
    """
    Allows user-editable transcript corrections.
    """
    transcript = db.query(Transcript).filter(Transcript.project_id == project_id).first()
    if not transcript:
        raise HTTPException(status_code=404, detail="Transcript not found.")

    from app.transcript_versions import ensure_versions,materialize,view,normalize_segments,text_segments
    ensure_versions(transcript)
    editing=payload.full_text is not None or payload.segments is not None
    if editing:
        duration=transcript.project.duration
        if payload.segments is not None:
            segments=normalize_segments(payload.segments,duration)
            text=' '.join(s['text'] for s in segments)
            if payload.full_text is not None and payload.full_text.split()!=text.split():raise HTTPException(422,'Text must match the supplied timed segments.')
        else:
            text=payload.full_text
            segments=text_segments(text,json.loads(transcript.edited_segments_json or transcript.segments_json or '[]'),duration)
        transcript.edited_text=text;transcript.edited_segments_json=json.dumps(segments,ensure_ascii=False)
        transcript.active_version='edited'
    elif payload.active_version:
        if payload.active_version=='edited' and transcript.edited_segments_json is None:raise HTTPException(409,'Save My Edited Version first.')
        if payload.active_version=='automatic' and transcript.original_text and not json.loads(transcript.automatic_segments_json or '[]'):
            raise HTTPException(409,'Original automatic timestamps are unavailable in this older project. Explicitly regenerate Automatic Transcript; your edits will be preserved.')
        transcript.active_version=payload.active_version
    else:raise HTTPException(422,'Supply an edited transcript or select a version.')
    materialize(transcript)
    for clip in transcript.project.clips:
        if clip.status != "rendering":clip.status = "suggested"
    # Existing exports remain available; the next render uses the newly selected saved version.
    db.commit()
    return {**view(transcript),'message':'Transcript version saved. Render to update subtitles.'}

@router.patch('/clips/{clip_id}/watermark-position')
def save_watermark_position(clip_id: str, payload: dict, db: Session = Depends(get_db)):
    allowed={'top_left','top_center','top_right','middle_left','center','middle_right','bottom_left','bottom_center','bottom_right'}
    if payload.get('position') not in allowed:raise HTTPException(422,'Choose a supported watermark position.')
    clip=db.query(Clip).filter(Clip.id==clip_id).first()
    if not clip:raise HTTPException(404,'Clip not found.')
    config=json.loads(clip.watermark_config_json or '{"type":"none"}')
    config['position']=payload['position']
    clip.watermark_config_json=json.dumps(config);clip.status='suggested';db.commit()
    return {'position':config['position'],'watermark_config':config,'message':'Watermark position saved for this video.'}

@router.get("/clips/{clip_id}", response_model=ClipResponse)
def get_clip(clip_id: str, db: Session = Depends(get_db)):
    """Get clip details."""
    clip = db.query(Clip).filter(Clip.id == clip_id).first()
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found.")
    
    if clip.watermark_config_json:
        try:
            clip.watermark_config = json.loads(clip.watermark_config_json)
        except Exception:
            clip.watermark_config = None

    return clip

def validate_logo_reference(path, db):
    if path and not db.query(WatermarkAsset).filter(WatermarkAsset.file_path == path).first():
        raise HTTPException(status_code=403, detail="Choose a logo uploaded to your account.")

@router.post("/clips/{clip_id}/overlay-preview")
def overlay_preview(clip_id: str, payload: ClipUpdate, db: Session = Depends(get_db)):
    import base64
    import io
    from app.services.overlay_layout import compose_branding
    clip = db.query(Clip).filter(Clip.id == clip_id).first()
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found.")
    wm = payload.watermark_config.model_dump() if payload.watermark_config else json.loads(clip.watermark_config_json or '{"type":"none"}')
    validate_logo_reference(wm.get("logo_path"), db)
    social = payload.engagement_config.model_dump() if payload.engagement_config else clip.engagement_config
    layer, layout = compose_branding(wm, social,clip.canvas_width,clip.canvas_height)
    output = io.BytesIO(); layer.save(output, format="PNG")
    from PIL import Image
    images = {}
    for name, names in [("watermark_image", {"watermark"}), ("social_image", {"subscribe", "like"})]:
        frame = Image.new("RGBA", layer.size)
        for key, rect in layout["rects"].items():
            if key in names:
                x,y,w,h = rect
                frame.alpha_composite(layer.crop((x,y,x+w,y+h)), (x,y))
        png = io.BytesIO(); frame.save(png, format="PNG")
        images[name] = "data:image/png;base64," + base64.b64encode(png.getvalue()).decode()
    return {"image": "data:image/png;base64," + base64.b64encode(output.getvalue()).decode(), "layout": layout, **images}

@router.post("/projects/{project_id}/apply-overlays")
def apply_overlays(project_id: str, payload: ClipUpdate, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    if payload.watermark_config:
        validate_logo_reference(payload.watermark_config.logo_path, db)
    for clip in project.clips:
        if payload.watermark_config:
            clip.watermark_config_json = payload.watermark_config.model_dump_json()
            clip.watermark_type = payload.watermark_config.type
        if payload.engagement_config:
            clip.engagement_config_json = payload.engagement_config.model_dump_json()
        clip.status = "suggested"
    db.commit()
    return {"message": f"Saved branding to {len(project.clips)} clips. Render to export the changes."}

@router.patch("/clips/{clip_id}", response_model=ClipResponse)
def update_clip(clip_id: str, payload: ClipUpdate, db: Session = Depends(get_db)):
    """Update clip metadata, trimming, framing, watermark, or captions."""
    clip = db.query(Clip).filter(Clip.id == clip_id).first()
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found.")

    proposed_start = payload.start_time if payload.start_time is not None else clip.start_time
    proposed_end = payload.end_time if payload.end_time is not None else clip.end_time
    if proposed_start < 0 or proposed_end <= proposed_start or (not clip.edit_settings_json and clip.project.duration > 0 and proposed_end > clip.project.duration):
        raise HTTPException(status_code=422, detail="Trim boundaries must be inside the source video.")
    clip.duration = round(proposed_end - proposed_start, 2)
    if payload.voice_settings is not None:
        from app.voice_schemas import validate_settings
        from app.voice_api import owner
        validate_settings(payload.voice_settings, db, owner())
        clip.voice_settings_json = payload.voice_settings.model_dump_json()
    if payload.title is not None:
        clip.title = payload.title
    if payload.description is not None:
        clip.description = payload.description
    if payload.hook is not None:
        clip.hook = payload.hook
    if payload.start_time is not None:
        clip.start_time = payload.start_time
    if payload.end_time is not None:
        clip.end_time = payload.end_time
        clip.duration = round(clip.end_time - clip.start_time, 2)
    if payload.framing_style is not None:
        clip.framing_style = payload.framing_style
    if payload.caption_style is not None:clip.caption_style_json=payload.caption_style.model_dump_json()
    if payload.caption_preset is not None:
        clip.caption_preset = payload.caption_preset
    if payload.render_resolution is not None:
        clip.render_resolution = payload.render_resolution
    if payload.engagement_config is not None:
        clip.engagement_config_json = payload.engagement_config.model_dump_json()
    if payload.watermark_config is not None:
        validate_logo_reference(payload.watermark_config.logo_path, db)
        clip.watermark_type = payload.watermark_config.type
        clip.watermark_config_json = json.dumps(payload.watermark_config.model_dump())

    clip.status = "suggested"
    db.commit()
    db.refresh(clip)

    if clip.watermark_config_json:
        try:
            clip.watermark_config = json.loads(clip.watermark_config_json)
        except Exception:
            clip.watermark_config = None

    return clip

@router.post("/clips/{clip_id}/render")
def render_clip(clip_id: str, db: Session = Depends(get_db)):
    """Triggers background rendering of the clip into 1080x1920 MP4."""
    clip = db.query(Clip).filter(Clip.id == clip_id).first()
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found.")

    from app.rights_api import require_export_review
    try:require_export_review(db,clip.project)
    except ValueError as exc:raise HTTPException(409,str(exc)) from exc
    if clip.project.deletion_pending or clip.project.source_deleted_at:raise HTTPException(409,'Source unavailable or deletion pending.')
    clip.status = "rendering"
    db.commit()

    try:dispatch_clip_render(clip.id)
    except Exception as exc:
        clip.status="failed";db.commit();raise HTTPException(503,"Unable to queue export: "+str(exc)) from exc
    return {"message": "Rendering started.", "clip_id": clip.id}

@router.get("/clips/{clip_id}/download-token")
def get_clip_download_token(clip_id: str, db: Session = Depends(get_db)):
    """Generates an authorized time-limited download token for a rendered MP4."""
    clip = db.query(Clip).filter(Clip.id == clip_id).first()
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found.")

    if not clip.rendered_url:
        raise HTTPException(status_code=404, detail="Render this clip before downloading.")
    from app.security import cloud_mode
    if cloud_mode():
        from app.services.object_storage import signed_get
        return {"clip_id":clip_id,"download_url":signed_get(clip.rendered_video_path, clip.owner_id, f"{clip_id}.mp4"),"expires_at":int(time.time())+900}
    expires_at = int(time.time()) + 3600  # 1 hour
    sig = hmac.new(SECRET_UPLOAD_KEY.encode(), f"dl:{clip_id}:{expires_at}".encode(), hashlib.sha256).hexdigest()
    token = f"{clip_id}.{expires_at}.{sig}"
    return {
        "clip_id": clip_id,
        "token": token,
        "download_url": f"/api/clips/{clip_id}/download?token={token}",
        "expires_at": expires_at
    }

@router.api_route("/clips/{clip_id}/download", methods=["GET", "HEAD"])
def download_clip_signed(
    clip_id: str,
    token: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Secure, authorized download endpoint for rendered MP4 Shorts.
    Validates signed token or direct access with attachment header.
    """
    clip = db.query(Clip).filter(Clip.id == clip_id).first()
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found.")

    if token:
        try:
            parts = token.split(".")
            if len(parts) != 3:
                raise ValueError("Malformed token")
            c_id, exp_str, sig = parts
            if c_id != clip_id or time.time() > int(exp_str):
                raise HTTPException(status_code=403, detail="Download link has expired.")
            expected = hmac.new(SECRET_UPLOAD_KEY.encode(), f"dl:{clip_id}:{exp_str}".encode(), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(sig, expected):
                raise HTTPException(status_code=403, detail="Invalid download token signature.")
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=403, detail="Unauthorized download request.")

    video_path = clip.rendered_video_path or str(RENDERS_DIR / f"{clip.id}.mp4")
    if not os.path.exists(video_path):
        raise HTTPException(status_code=404, detail="Rendered video file not found on disk. Please render the clip first.")

    safe_title = "".join(c for c in clip.title if c.isalnum() or c in (" ", "_", "-")).rstrip()
    download_filename = f"{safe_title.replace(' ', '_')}_{clip.canvas_width}x{clip.canvas_height}.mp4"

    return FileResponse(
        video_path,
        media_type="video/mp4",
        filename=download_filename
    )

@router.post("/projects/{project_id}/render-all")
def render_all_clips(project_id: str, db: Session = Depends(get_db)):
    """Triggers background rendering for all clips in the project."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    for clip in project.clips:
        clip.status = "rendering"

    db.commit()
    for clip in project.clips:
        dispatch_clip_render(clip.id)
    return {"message": f"Queued {len(project.clips)} clips for rendering."}

@router.api_route("/projects/{project_id}/export-zip", methods=["GET", "HEAD"])
def export_project_zip(project_id: str, db: Session = Depends(get_db)):
    """Exports all rendered MP4s in a single ZIP download."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    rendered_clips = [c.rendered_video_path for c in project.clips if c.status == "rendered" and c.rendered_video_path and os.path.exists(c.rendered_video_path)]
    if not rendered_clips:
        raise HTTPException(status_code=400, detail="No rendered videos found. Please render clips first.")

    zip_path = str(EXPORTS_DIR / f"{project.id}_{uuid.uuid4().hex}.zip")
    batch_zip_export(rendered_clips, zip_path, project.title)

    return FileResponse(
        zip_path,
        media_type="application/zip",
        filename=f"{project.id}_Shorts.zip",
        background=BackgroundTask(os.unlink, zip_path)
    )

# --- Watermark Asset & Brand Kit Endpoints ---

@router.post("/watermark/upload-logo")
async def upload_watermark_logo(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Uploads and validates a creator logo (PNG, transparent PNG, JPEG, safe SVG)."""
    ext = Path(file.filename).suffix.lower()
    if ext not in [".png", ".jpg", ".jpeg", ".webp", ".svg"]:
        raise HTTPException(status_code=400, detail="Only PNG, WebP, JPEG, and sanitized SVG images are supported.")

    asset_id = str(uuid.uuid4())
    save_path = WATERMARKS_DIR / f"{asset_id}{ext}"

    content = await file.read(10 * 1024 * 1024 + 1)
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Logo must be under 10 MB.")
    with open(save_path, "wb") as f:
        f.write(content)

    try:
        val = validate_image(str(save_path))
        if ext == ".svg":
            from app.services.watermark_renderer import sanitize_svg, rasterize_svg
            safe_svg = sanitize_svg(content.decode("utf-8"))
            png_path = save_path.with_suffix(".png")
            rasterize_svg(safe_svg, png_path)
            save_path.unlink(); save_path = png_path
            val = validate_image(str(save_path))
    except Exception as e:
        save_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"Image validation failed: {e}")

    asset = WatermarkAsset(
        id=asset_id,
        name=file.filename,
        file_path=str(save_path),
        file_type=val["format"],
        width=val["width"],
        height=val["height"],
        has_alpha=val["has_alpha"]
    )
    db.add(asset)
    db.commit()
    from app.security import cloud_mode
    if cloud_mode():
        from app.services.object_storage import publish
        publish(str(save_path), asset.owner_id, "image/png" if save_path.suffix==".png" else "image/"+val["format"])

    return {
        "asset_id": asset.id,
        "filename": file.filename,
        "logo_path": str(save_path),
        "preview_url": Clip.media_url(str(save_path), asset.owner_id),
        "width": val["width"],
        "height": val["height"],
        "has_alpha": val["has_alpha"]
    }

@router.get("/brand-kits", response_model=List[BrandKitResponse])
def list_brand_kits(db: Session = Depends(get_db)):
    """List all saved brand kits."""
    return db.query(BrandKit).order_by(BrandKit.created_at.desc()).all()

@router.post("/brand-kits", response_model=BrandKitResponse)
def create_brand_kit(payload: BrandKitCreate, db: Session = Depends(get_db)):
    """Create and persist a reusable brand kit."""
    if payload.is_default:
        db.query(BrandKit).update({BrandKit.is_default: False})

    values = payload.model_dump()
    validate_logo_reference(values.get("logo_path"), db)
    values["engagement_config_json"] = json.dumps(values.pop("engagement_config"))
    values["watermark_style_json"] = json.dumps(values.pop("watermark_style"))
    bk = BrandKit(**values)
    db.add(bk)
    db.commit()
    db.refresh(bk)
    return bk

@router.patch("/brand-kits/{kit_id}", response_model=BrandKitResponse)
def update_brand_kit(kit_id: str, payload: BrandKitCreate, db: Session = Depends(get_db)):
    """Update existing brand kit."""
    bk = db.query(BrandKit).filter(BrandKit.id == kit_id).first()
    if not bk:
        raise HTTPException(status_code=404, detail="Brand kit not found.")

    values = payload.model_dump()
    validate_logo_reference(values.get("logo_path"), db)
    values["engagement_config_json"] = json.dumps(values.pop("engagement_config"))
    values["watermark_style_json"] = json.dumps(values.pop("watermark_style"))
    if payload.is_default:
        db.query(BrandKit).filter(BrandKit.id != bk.id).update({BrandKit.is_default: False})
    for k, v in values.items():
        setattr(bk, k, v)

    db.commit()
    db.refresh(bk)
    return bk

@router.delete("/brand-kits/{kit_id}")
def delete_brand_kit(kit_id: str, db: Session = Depends(get_db)):
    """Delete a brand kit."""
    bk = db.query(BrandKit).filter(BrandKit.id == kit_id).first()
    if not bk:
        raise HTTPException(status_code=404, detail="Brand kit not found.")
    db.delete(bk)
    db.commit()
    return {"message": "Brand kit deleted."}

@router.post("/projects/{project_id}/apply-brand-kit")
def apply_brand_kit_to_project(
    project_id: str,
    payload: BatchApplyBrandKit,
    db: Session = Depends(get_db)
):
    """Applies a brand kit to all clips in the project."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    bk = db.query(BrandKit).filter(BrandKit.id == payload.brand_kit_id).first()
    if not bk:
        raise HTTPException(status_code=404, detail="Brand kit not found.")

    wm_config = {
        **bk.watermark_style,
        "type": bk.watermark_type,
        "logo_path": bk.logo_path,
        "text": bk.text_watermark or "",
        "position": bk.position,
        "pos_x": bk.pos_x,
        "pos_y": bk.pos_y,
        "scale": bk.scale,
        "opacity": bk.opacity,
        "color": bk.color,
        "font": bk.font,
        "timing_mode": bk.timing_mode,
        "timing_start": bk.timing_start,
        "timing_end": bk.timing_end
    }

    for clip in project.clips:
        clip.watermark_type = bk.watermark_type
        clip.watermark_config_json = json.dumps(wm_config)
        clip.engagement_config_json = json.dumps(bk.engagement_config)
        clip.status = "suggested"
        clip.caption_preset = bk.caption_preset

    db.commit()
    return {"message": f"Brand kit '{bk.name}' successfully applied to {len(project.clips)} clips."}

@router.get("/settings")
def get_system_settings(db: Session = Depends(get_db)):
    """Returns local system settings and multilingual AI capabilities."""
    return {
        "platform": "HemLLM Creator AI Studio V6",
        "transcription_engine": "Whisper Multilingual Local (CPU; CUDA if available)",
        "models_available": ["tiny", "base", "small"],
        "default_model": "base",
        "supported_languages": [
            {"code": "auto", "name": "Auto Detect"},
            {"code": "en", "name": "English"},
            {"code": "te", "name": "Telugu (తెలుగు)"},
            {"code": "hi", "name": "Hindi (हिंदी)"}
        ],
        "complex_script_shaping": "HarfBuzz + FreeType + Google Noto (Telugu & Devanagari)",
        "video_codec": "H.264 (libx264)",
        "audio_codec": "AAC",
        "default_export_resolution": "1080x1920 (9:16)",
        "hardware_acceleration": "CPU libx264",
        "storage_root": str(STORAGE_DIR)
    }
