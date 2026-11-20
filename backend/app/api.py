import json
import os
import shutil
import uuid
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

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
    TranscriptUpdateRequest
)
from app.services.video_engine import ffprobe_metadata, batch_zip_export
from app.services.watermark_renderer import validate_image
from app.services.background_worker import dispatch_project_pipeline, dispatch_clip_render
from app.services.ai_highlighter import detect_highlight_clips
from app.services.url_importer import (
    validate_remote_url, fetch_youtube_oembed, download_authorized_media_url
)

router = APIRouter(prefix="/api")

@router.get("/health")
def api_health():
    return {
        "status": "healthy",
        "service": "creator-ai-studio",
        "engine": "local_whisper_ffmpeg",
        "storage": str(STORAGE_DIR)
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
    db: Session = Depends(get_db)
):
    """Uploads a video file and starts the multilingual AI clipping pipeline."""
    ext = Path(file.filename).suffix.lower()
    allowed_exts = [".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"]
    if ext not in allowed_exts:
        raise HTTPException(status_code=400, detail=f"Unsupported video format '{ext}'. Allowed: {', '.join(allowed_exts)}")

    project_id = str(uuid.uuid4())
    save_filename = f"{project_id}{ext}"
    dest_path = VIDEOS_DIR / save_filename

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

    if os.path.exists(project.source_path):
        try:
            os.remove(project.source_path)
        except Exception:
            pass

    db.delete(project)
    db.commit()
    return {"message": "Project deleted successfully."}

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
    
    return TranscriptResponse(
        id=transcript.id,
        project_id=transcript.project_id,
        language=transcript.language,
        full_text=transcript.full_text,
        is_edited=getattr(transcript, "is_edited", False),
        segments=json.loads(transcript.segments_json)
    )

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

    if payload.full_text is not None:
        transcript.full_text = payload.full_text
    if payload.segments is not None:
        transcript.segments_json = json.dumps(payload.segments)
    
    transcript.is_edited = True
    db.commit()
    return {"message": "Transcript updated successfully."}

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

@router.patch("/clips/{clip_id}", response_model=ClipResponse)
def update_clip(clip_id: str, payload: ClipUpdate, db: Session = Depends(get_db)):
    """Update clip metadata, trimming, framing, watermark, or captions."""
    clip = db.query(Clip).filter(Clip.id == clip_id).first()
    if not clip:
        raise HTTPException(status_code=404, detail="Clip not found.")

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
    if payload.caption_preset is not None:
        clip.caption_preset = payload.caption_preset
    if payload.render_resolution is not None:
        clip.render_resolution = payload.render_resolution
    if payload.watermark_config is not None:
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

    clip.status = "rendering"
    db.commit()

    dispatch_clip_render(clip.id)
    return {"message": "Rendering started.", "clip_id": clip.id}

@router.post("/projects/{project_id}/render-all")
def render_all_clips(project_id: str, db: Session = Depends(get_db)):
    """Triggers background rendering for all clips in the project."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    for clip in project.clips:
        clip.status = "rendering"
        dispatch_clip_render(clip.id)

    db.commit()
    return {"message": f"Queued {len(project.clips)} clips for rendering."}

@router.get("/projects/{project_id}/export-zip")
def export_project_zip(project_id: str, db: Session = Depends(get_db)):
    """Exports all rendered MP4s in a single ZIP download."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    rendered_clips = [c.rendered_video_path for c in project.clips if c.rendered_video_path and os.path.exists(c.rendered_video_path)]
    if not rendered_clips:
        raise HTTPException(status_code=400, detail="No rendered videos found. Please render clips first.")

    zip_path = str(EXPORTS_DIR / f"{project.title.replace(' ', '_')}_Shorts.zip")
    batch_zip_export(rendered_clips, zip_path, project.title)

    return FileResponse(
        zip_path,
        media_type="application/zip",
        filename=f"{project.title.replace(' ', '_')}_Shorts.zip"
    )

# --- Watermark Asset & Brand Kit Endpoints ---

@router.post("/watermark/upload-logo")
async def upload_watermark_logo(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Uploads and validates a creator logo (PNG, transparent PNG, JPEG, safe SVG)."""
    ext = Path(file.filename).suffix.lower()
    if ext not in [".png", ".jpg", ".jpeg", ".svg"]:
        raise HTTPException(status_code=400, detail="Only PNG, JPEG, and SVG images are supported.")

    asset_id = str(uuid.uuid4())
    save_path = WATERMARKS_DIR / f"{asset_id}{ext}"

    content = await file.read()
    with open(save_path, "wb") as f:
        f.write(content)

    try:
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

    return {
        "asset_id": asset.id,
        "filename": file.filename,
        "logo_path": str(save_path),
        "preview_url": f"/storage/watermarks/{save_path.name}",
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

    bk = BrandKit(**payload.model_dump())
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

    for k, v in payload.model_dump().items():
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
        clip.caption_preset = bk.caption_preset

    db.commit()
    return {"message": f"Brand kit '{bk.name}' successfully applied to {len(project.clips)} clips."}

@router.get("/settings")
def get_system_settings(db: Session = Depends(get_db)):
    """Returns local system settings and multilingual AI capabilities."""
    return {
        "platform": "Creator AI Studio V4",
        "transcription_engine": "Whisper Multilingual Local (Apple Silicon / Metal)",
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
        "hardware_acceleration": "Apple Videotoolbox / ARM NEON",
        "storage_root": str(STORAGE_DIR)
    }
