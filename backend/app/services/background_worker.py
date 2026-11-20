import asyncio
import json
import logging
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Optional, Dict, Any, List

from sqlalchemy.orm import Session
from app.config import (
    AUDIO_DIR, THUMBNAILS_DIR, RENDERS_DIR, EXPORTS_DIR,
    DEFAULT_MIN_DURATION, DEFAULT_MAX_DURATION
)
from app.database import SessionLocal
from app.models import Project, Transcript, Clip, BrandKit
from app.services.video_engine import (
    ffprobe_metadata, extract_audio, generate_thumbnail,
    render_vertical_clip, batch_zip_export
)
from app.services.ai_transcription import transcribe_audio
from app.services.ai_highlighter import detect_highlight_clips

logger = logging.getLogger("creator_studio.worker")
executor = ThreadPoolExecutor(max_workers=3)

def run_project_pipeline(project_id: str):
    """
    Background worker task for processing an uploaded video.
    Executes: Analysis -> Transcription -> Highlight Detection -> Clip Generation.
    """
    db: Session = SessionLocal()
    try:
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            logger.error(f"Project {project_id} not found.")
            return

        project.status = "processing"
        project.progress = 10
        project.current_stage = "Analyzing Video Format"
        db.commit()

        # Stage A: Video Analysis
        meta = ffprobe_metadata(project.source_path)
        project.duration = meta["duration"]
        project.width = meta["width"]
        project.height = meta["height"]
        project.fps = meta["fps"]
        project.progress = 25
        project.current_stage = "Extracting Audio"
        db.commit()

        # Stage B: Audio Extraction & Transcription
        audio_path = str(AUDIO_DIR / f"{project.id}.wav")
        extract_audio(project.source_path, audio_path)

        project.progress = 40
        project.current_stage = "Transcribing Speech with Local AI"
        db.commit()

        req_lang = getattr(project, "language", "auto") or "auto"
        model_size = getattr(project, "transcription_model", "base") or "base"

        transcription_res = transcribe_audio(audio_path, language=req_lang, model_size=model_size)
        detected_lang = transcription_res.get("language", "en")
        project.detected_language = detected_lang
        
        # Save transcript to DB
        transcript = Transcript(
            project_id=project.id,
            language=detected_lang,
            full_text=transcription_res.get("full_text", ""),
            original_text=transcription_res.get("full_text", ""),
            segments_json=json.dumps(transcription_res.get("segments", []))
        )
        db.add(transcript)
        db.commit()

        # Stage C & D: Highlight Detection
        project.progress = 70
        project.current_stage = "Detecting Highlights & Selecting Clips"
        db.commit()

        min_dur = project.min_duration or DEFAULT_MIN_DURATION
        max_dur = project.max_duration or DEFAULT_MAX_DURATION
        target_count = project.target_shorts_count or 5

        # Check for default brand kit to apply automatically
        default_brand = db.query(BrandKit).filter(BrandKit.is_default == True).first()
        watermark_config = None
        watermark_type = "none"
        if default_brand:
            watermark_type = default_brand.watermark_type
            watermark_config = {
                "type": default_brand.watermark_type,
                "logo_path": default_brand.logo_path,
                "text": default_brand.text_watermark or "",
                "position": default_brand.position,
                "pos_x": default_brand.pos_x,
                "pos_y": default_brand.pos_y,
                "scale": default_brand.scale,
                "opacity": default_brand.opacity,
                "color": default_brand.color,
                "font": default_brand.font,
                "timing_mode": default_brand.timing_mode,
                "timing_start": default_brand.timing_start,
                "timing_end": default_brand.timing_end
            }

        suggested_clips = detect_highlight_clips(
            segments=transcription_res.get("segments", []),
            video_duration=project.duration,
            target_count=target_count,
            min_duration=min_dur,
            max_duration=max_dur,
            template_name=project.template_name or "Podcast Shorts",
            language=detected_lang
        )

        # Stage E: Generate thumbnails and persist Clips
        project.progress = 85
        project.current_stage = "Generating Clip Previews"
        db.commit()

        for c_data in suggested_clips:
            thumb_path = str(THUMBNAILS_DIR / f"{project.id}_{c_data['start_time']:.0f}.jpg")
            generate_thumbnail(project.source_path, c_data["start_time"] + 1.0, thumb_path)

            clip = Clip(
                project_id=project.id,
                title=c_data["title"],
                description=c_data["description"],
                hook=c_data["hook"],
                start_time=c_data["start_time"],
                end_time=c_data["end_time"],
                duration=c_data["duration"],
                score=c_data["score"],
                reasoning=c_data["reasoning"],
                status="suggested",
                language=c_data.get("language", detected_lang),
                framing_style="center",
                caption_preset="Modern Pop",
                watermark_type=watermark_type,
                watermark_config_json=json.dumps(watermark_config) if watermark_config else None,
                thumbnail_path=thumb_path,
                render_resolution="1080p"
            )
            db.add(clip)

        project.status = "completed"
        project.progress = 100
        project.current_stage = "Ready for Customization & Export"
        db.commit()

    except Exception as e:
        logger.error(f"Error processing project {project_id}: {e}\n{traceback.format_exc()}")
        try:
            p = db.query(Project).filter(Project.id == project_id).first()
            if p:
                p.status = "failed"
                p.error_message = str(e)
                p.current_stage = "Failed"
                db.commit()
        except Exception:
            pass
    finally:
        db.close()

def run_clip_render(clip_id: str):
    """
    Background worker task for rendering a single clip to Full HD MP4.
    """
    db: Session = SessionLocal()
    try:
        clip = db.query(Clip).filter(Clip.id == clip_id).first()
        if not clip:
            return

        clip.status = "rendering"
        db.commit()

        project = clip.project
        output_mp4 = str(RENDERS_DIR / f"{clip.id}.mp4")

        # Load segments from transcript if available
        segments = []
        if project.transcript:
            try:
                segments = json.loads(project.transcript.segments_json)
            except Exception:
                segments = []

        # Parse watermark config
        wm_config = None
        if clip.watermark_config_json:
            try:
                wm_config = json.loads(clip.watermark_config_json)
            except Exception:
                pass

        render_vertical_clip(
            source_path=project.source_path,
            output_path=output_mp4,
            start_time=clip.start_time,
            duration=clip.duration,
            framing_style=clip.framing_style or "center",
            caption_preset=clip.caption_preset or "Modern Pop",
            segments=segments,
            watermark_config=wm_config,
            resolution=clip.render_resolution or "1080p",
            fps=30
        )

        clip.status = "rendered"
        clip.rendered_video_path = output_mp4
        db.commit()

    except Exception as e:
        logger.error(f"Error rendering clip {clip_id}: {e}\n{traceback.format_exc()}")
        try:
            c = db.query(Clip).filter(Clip.id == clip_id).first()
            if c:
                c.status = "failed"
                db.commit()
        except Exception:
            pass
    finally:
        db.close()

def dispatch_project_pipeline(project_id: str):
    executor.submit(run_project_pipeline, project_id)

def dispatch_clip_render(clip_id: str):
    executor.submit(run_clip_render, clip_id)
