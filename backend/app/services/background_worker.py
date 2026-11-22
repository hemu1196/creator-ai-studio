import asyncio
import json
import logging
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Optional, Dict, Any, List

from sqlalchemy.orm import Session
from app.config import (
    AUDIO_DIR, THUMBNAILS_DIR, RENDERS_DIR, EXPORTS_DIR, TEMP_DIR,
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
executor = ThreadPoolExecutor(max_workers=1)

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

        if project.creation_mode in ("script", "audio"):
            db.close()
            from app.services.creation_worker import run_creation
            return run_creation(project_id)
        project.status = "processing"
        project.progress = 10
        project.current_stage = "Analyzing Video Format"
        db.commit()

        from app.security import cloud_mode
        if cloud_mode():
            from app.services.object_storage import ensure_local
            ensure_local(project.source_path, project.owner_id)

        # Stage A: Video Analysis
        meta = ffprobe_metadata(project.source_path)
        from app.services.local_storage import require_space,processing_estimate
        require_space(processing_estimate(meta['duration'],Path(project.source_path).stat().st_size))
        project.duration = meta["duration"]
        project.width = meta["width"]
        project.height = meta["height"]
        project.fps = meta["fps"]
        import os,math
        if not math.isfinite(meta["duration"]) or meta["duration"]<=0 or meta["duration"]>int(os.getenv("SOURCE_MAX_SECONDS","7200")):raise ValueError("Source duration exceeds the configured processing limit or is invalid.")
        if project.creation_mode == "short" and meta["duration"] > 180:
            raise ValueError("Short-to-Short accepts videos up to 180 seconds.")
        project.progress = 25
        project.current_stage = "Extracting Audio"
        db.commit()

        # Stage B: Audio Extraction & Transcription
        audio_path = str(AUDIO_DIR / f"{project.id}.wav")
        if meta["has_audio"]:extract_audio(project.source_path, audio_path)

        project.progress = 40
        project.current_stage = "Transcribing Speech with Local AI"
        db.commit()

        req_lang = getattr(project, "language", "auto") or "auto"
        model_size = getattr(project, "transcription_model", "base") or "base"

        from app.transcript_versions import ensure_versions
        prior=db.query(Transcript).filter(Transcript.project_id==project.id).first()
        if prior:ensure_versions(prior)
        cached=json.loads(prior.automatic_segments_json or '[]') if prior else []
        if prior and prior.original_text is not None and not project.regenerate_transcript:
            transcription_res={'language':prior.language,'full_text':prior.original_text,'segments':cached}
        elif meta["has_audio"]:
            transcription_res=transcribe_audio(audio_path,language=req_lang,model_size=model_size)
        elif project.creation_mode in ('short','longform'):
            transcription_res={'language':req_lang if req_lang!='auto' else 'en','segments':[],'full_text':''}
        else:raise ValueError('Highlight analysis requires an audio track.')
        from app.services.processes import check_cancel
        check_cancel()
        detected_lang = transcription_res.get("language", "en")
        project.detected_language = detected_lang
        
        # Refresh after inference so manual saves made while Whisper ran remain authoritative.
        db.expire_all()
        transcript=db.query(Transcript).filter(Transcript.project_id==project_id).first()
        if not transcript:
            transcript=Transcript(project_id=project_id,owner_id=project.owner_id,language=detected_lang,full_text='',segments_json='[]')
            db.add(transcript);db.flush()
        from app.transcript_versions import store_automatic
        store_automatic(db,transcript,transcription_res,regenerate=project.regenerate_transcript)
        project.regenerate_transcript=False
        db.commit()

        # Stage C & D: Highlight Detection
        project.progress = 70
        project.current_stage = "Detecting Highlights & Selecting Clips"
        db.commit()

        min_dur = project.min_duration or DEFAULT_MIN_DURATION
        max_dur = project.max_duration or DEFAULT_MAX_DURATION
        target_count = project.target_shorts_count or 5

        # Check for default brand kit to apply automatically
        default_brand = db.query(BrandKit).filter(BrandKit.is_default == True, BrandKit.owner_id == project.owner_id).first()
        watermark_config = None
        watermark_type = "none"
        if default_brand:
            watermark_type = default_brand.watermark_type
            watermark_config = {
                "type": default_brand.watermark_type,
                "logo_path": default_brand.logo_path,
                "text": default_brand.text_watermark or "",
                **default_brand.watermark_style,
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

        branding=json.loads(project.branding_settings_json or '{}')
        if branding.get('watermark_config') is not None:
            watermark_config=branding['watermark_config'];watermark_type=watermark_config['type']
        suggested_clips = detect_highlight_clips(
            segments=transcription_res.get("segments", []),
            video_duration=project.duration,
            target_count=target_count,
            min_duration=min_dur,
            max_duration=max_dur,
            template_name=project.template_name or "Podcast Shorts",
            language=detected_lang
        )

        if project.creation_mode in ("short", "longform"):
            suggested_clips = [{"title": project.title, "description": "Full supplied Short; original visuals retained.", "hook": "", "start_time": 0, "end_time": project.duration, "duration": project.duration, "score": 0, "reasoning": "Creator selected Short-to-Short.", "language": detected_lang}]

        # Stage E: Generate thumbnails and persist Clips
        project.progress = 85
        project.current_stage = "Generating Clip Previews"
        db.commit()

        selected_ids = []
        for c_data in suggested_clips:
            existing = db.query(Clip).filter(Clip.project_id == project.id, Clip.start_time == c_data["start_time"], Clip.end_time == c_data["end_time"]).first()
            if existing:
                selected_ids.append(existing.id)
                continue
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
                caption_preset=branding.get("caption_preset") or "Modern Pop",
                watermark_type=watermark_type,
                watermark_config_json=json.dumps(watermark_config) if watermark_config else None,
                engagement_config_json=json.dumps(branding.get("engagement_config") or default_brand.engagement_config) if branding.get("engagement_config") or default_brand else None,
                framing_style="preserve" if project.creation_mode in ("short","longform") else "center",
                voice_settings_json=project.voice_settings_json,
                edit_settings_json=json.dumps({"scenes":[{"start":0,"end":project.duration}],"aspect":"original","resolution":"original"}) if project.creation_mode=="longform" else None,
                thumbnail_path=thumb_path,
                render_resolution="1080p"
            )
            clip.owner_id = project.owner_id
            db.add(clip)
            db.flush()
            selected_ids.append(clip.id)

        db.commit()
        if not cloud_mode():
            clips = db.query(Clip).filter(Clip.project_id == project_id, Clip.id.in_(selected_ids)).all()
            if not clips:raise ValueError('No distinct speech highlights fit the requested duration. Reduce the minimum or use Short-to-Short.')
            from app.services.processes import check_cancel
            for index, item in enumerate(clips):
                check_cancel()
                project.progress = 85 + int(14 * index / len(clips))
                project.current_stage = f'Rendering MP4 {index + 1} of {len(clips)}'
                db.commit()
                if item.status != "rendered" or not item.rendered_video_path or not Path(item.rendered_video_path).is_file():
                    run_clip_render(item.id)
                db.expire_all()
                item = db.get(Clip, item.id)
                if item.status != 'rendered':raise ValueError(item.error_message or 'Clip rendering failed.')
        from datetime import datetime
        project.completed_at=datetime.utcnow()
        project.status = "completed"
        project.progress = 100
        project.current_stage = "Ready for Customization & Export"
        db.commit()
        if cloud_mode():
            from app.services.object_storage import publish
            for clip in project.clips:
                if clip.thumbnail_path: publish(clip.thumbnail_path, project.owner_id, "image/jpeg")
                if not project.rights_required and clip.voice_settings.get("mode", "original") == "original":
                    dispatch_clip_render(clip.id)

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
    output_mp4 = None
    try:
        clip = db.query(Clip).filter(Clip.id == clip_id).first()
        if not clip:
            return

        clip.status = "rendering"
        clip.error_message = None
        db.commit()

        project = clip.project
        from app.services.local_storage import require_space,processing_estimate
        require_space(processing_estimate(clip.duration))
        import uuid
        output_mp4 = str(RENDERS_DIR / f"{clip.id}_{uuid.uuid4().hex}.mp4")

        from app.security import cloud_mode
        if cloud_mode():
            from app.services.object_storage import ensure_local
            ensure_local(project.source_path, project.owner_id)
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

        if cloud_mode() and wm_config and wm_config.get("logo_path"):
            ensure_local(wm_config["logo_path"], project.owner_id)

        from app.services.narration_render import prepare_narration, remux_visual_stream
        audio_override = None
        timeline_work = None
        render_source = project.source_path
        render_start = clip.start_time
        output_size = None
        timeline_config = None
        try:
            if clip.edit_settings_json:
                import tempfile
                from app.timeline import build_timeline
                timeline_work=tempfile.TemporaryDirectory(dir=TEMP_DIR)
                render_source,segments,timeline_config,output_size,_=build_timeline(clip,db,timeline_work.name)
                render_start=0
            audio_override, replacement_segments, synthetic_audio = prepare_narration(clip, db)
            if replacement_segments is not None and not (timeline_config and project.transcript and project.transcript.active_version == "edited"):
                segments = replacement_segments
            if timeline_config and timeline_config.music_asset_id:
                from app.timeline import mix_music
                from app.v6_models import RightsAsset
                music=db.get(RightsAsset,timeline_config.music_asset_id)
                if cloud_mode():ensure_local(music.media_path,project.owner_id)
                mixed=str(Path(timeline_work.name)/'mixed.wav')
                prior_audio=audio_override
                audio_override=mix_music(audio_override or render_source,music.media_path,mixed,clip.duration,timeline_config.music_volume)
                if prior_audio:Path(prior_audio).unlink(missing_ok=True)
            if project.creation_mode == "short" and not clip.edit_settings_json and clip.voice_settings.get("preserve_video"):
                metadata = ffprobe_metadata(project.source_path)
                if metadata["video_codec"] != "h264" or metadata.get("pix_fmt") != "yuv420p" or clip.start_time > 0.001 or abs(clip.duration-project.duration) > 0.05:
                    raise ValueError("Exact visual-stream mode requires the full H.264 yuv420p source Short. Disable it to trim or convert the video.")
                remux_visual_stream(project.source_path, output_mp4, audio_override, clip.start_time, clip.duration, synthetic_audio)
            else:
                render_vertical_clip(
                    source_path=render_source, output_path=output_mp4,
                    start_time=render_start, duration=clip.duration,
                    framing_style=clip.framing_style or "center", caption_preset=clip.caption_preset or "Modern Pop",
                    segments=segments, watermark_config=wm_config, engagement_config={**clip.engagement_config,**({"timing_start":timeline_config.engagement_start,"timing_end":timeline_config.engagement_end} if timeline_config else {})},
                    resolution=clip.render_resolution or "1080p", fps=30,
                    audio_override=audio_override, preserve_visuals=clip.framing_style == "preserve" and not output_size, synthetic_audio=synthetic_audio, output_size=output_size,caption_style=clip.caption_style)
        finally:
            if audio_override:
                Path(audio_override).unlink(missing_ok=True)
            if timeline_work:timeline_work.cleanup()

        if timeline_config and timeline_config.chapters:
            from app.timeline import apply_chapters
            apply_chapters(output_mp4,timeline_config.chapters,clip.duration)
        if clip.voice_settings.get("mode") == "cloned":
            from app.services.voice_worker import valid_profile
            db.expire_all()
            valid_profile(db, clip.voice_settings.get("profile_id"), clip.owner_id or "local-owner")
        from app.services.processes import check_cancel
        check_cancel()
        if cloud_mode():
            from app.services.object_storage import publish
            publish(output_mp4, project.owner_id, "video/mp4")
        clip.status = "rendered"
        from datetime import datetime
        project.completed_at=datetime.utcnow();project.exports_deleted_at=None;project.media_state="available"
        clip.rendered_video_path = output_mp4
        db.commit()

    except Exception as e:
        if output_mp4:Path(output_mp4).unlink(missing_ok=True)
        logger.error(f"Error rendering clip {clip_id}: {e}\n{traceback.format_exc()}")
        try:
            c = db.query(Clip).filter(Clip.id == clip_id).first()
            if c:
                c.status = "failed"
                c.error_message = str(e)[:1000]
                db.commit()
        except Exception:
            pass
    finally:
        db.close()

def dispatch_project_pipeline(project_id: str):
    from app.security import cloud_mode
    if cloud_mode():
        from app.services.jobs import enqueue
        with SessionLocal() as db:
            project = db.get(Project, project_id)
            enqueue("project", project_id, project.owner_id if project else None)
    else:
        from app.services.jobs import schedule_local
        schedule_local("project",project_id)

def dispatch_clip_render(clip_id: str):
    from app.security import cloud_mode
    if cloud_mode():
        from app.services.jobs import enqueue
        with SessionLocal() as db:
            clip = db.get(Clip, clip_id)
            enqueue("render", clip_id, clip.owner_id if clip else None)
    else:
        from app.services.jobs import schedule_local
        schedule_local("render",clip_id)
