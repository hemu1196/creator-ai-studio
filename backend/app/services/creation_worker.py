import json,os,shutil
from pathlib import Path
from app.database import SessionLocal
from app.models import Project,Clip,Transcript,BrandKit
from app.voice_models import NarrationAsset
from app.services.ai_transcription import transcribe_audio
from app.services.video_engine import ffprobe_metadata
from app.services.audio_tools import audio_duration
from app.security import cloud_mode

def run_creation(id):
    with SessionLocal() as db:
        p=db.get(Project,id)
        if not p:return
        try:
            p.status='processing';p.current_stage='Preparing supplied narration and visuals';p.progress=20;db.commit()
            a=db.get(NarrationAsset,p.narration_asset_id) if p.narration_asset_id else None
            if not a or a.owner_id!=(p.owner_id or 'local-owner') or a.status!='ready':raise ValueError('Create a ready narration preview before rendering this project.')
            if cloud_mode():
                from app.services.object_storage import ensure_local
                ensure_local(a.file_path,a.owner_id);ensure_local(p.source_path,p.owner_id)
            duration=audio_duration(a.file_path)
            form=json.loads(p.edit_settings_json or '{}').get('format','short')
            limit=int(os.getenv('LONGFORM_MAX_SECONDS','3600')) if form=='long' else 180
            if duration>limit:raise ValueError('Narration exceeds this creation duration limit.')
            if Path(p.source_path).suffix.lower() in ('.png','.jpg','.jpeg','.webp'):
                from PIL import Image
                with Image.open(p.source_path) as image:
                    if image.width*image.height>16_000_000:raise ValueError('Visual image is too large.')
                    p.width,p.height=image.size
            else:
                meta=ffprobe_metadata(p.source_path);p.width=meta['width'];p.height=meta['height']
                if meta['duration']<duration-0.05:raise ValueError('Supplied video is shorter than the narration. Supply a longer visual; the video was not silently looped.')
            p.progress=45;p.current_stage='Transcribing actual final narration';db.commit()
            transcript=json.loads(a.transcript_json) if a.transcript_json and not p.regenerate_transcript else transcribe_audio(a.file_path,p.language or 'auto',p.transcription_model or 'base')
            a.transcript_json=json.dumps(transcript,ensure_ascii=False)
            # Script text remains separate; captions follow the actual recording, never fabricated timing.
            if p.script_text:
                from difflib import SequenceMatcher
                normalize=lambda text:''.join(c.lower() for c in text if c.isalnum())
                similarity=SequenceMatcher(None,normalize(p.script_text),normalize(transcript['full_text'])).ratio()
                if similarity<0.70:raise ValueError('The supplied narration differs substantially from the script. Correct the script or supply matching narration.')
            existing=db.query(Transcript).filter(Transcript.project_id==p.id).first()
            if not existing:existing=Transcript(project_id=p.id,owner_id=p.owner_id);db.add(existing)
            db.flush()
            from app.transcript_versions import store_automatic
            store_automatic(db,existing,transcript,regenerate=p.regenerate_transcript)
            p.regenerate_transcript=False
            p.duration=duration;p.fps=30;p.detected_language=transcript['language'];p.progress=70;p.current_stage='Rendering final Short';db.commit()
            clip=db.query(Clip).filter(Clip.project_id==p.id).first()
            if not clip:
                clip=Clip(project=p,owner_id=p.owner_id,title=p.title,language=transcript["language"],start_time=0,end_time=duration,duration=duration,score=0,voice_settings_json=json.dumps({'mode':a.mode,'profile_id':a.profile_id,'narrator':a.narrator,'narration_id':a.id,'replacement_confirmed':True}),status='suggested')
                if form=='long':clip.edit_settings_json=json.dumps({'scenes':[{'start':0,'end':duration}],'aspect':'16:9','resolution':'1080p'})
                brand=db.query(BrandKit).filter(BrandKit.is_default == True,BrandKit.owner_id == p.owner_id).first()
                if brand:
                    clip.watermark_type=brand.watermark_type
                    clip.watermark_config_json=json.dumps({'type':brand.watermark_type,'logo_path':brand.logo_path,'text':brand.text_watermark or '',**brand.watermark_style,'position':brand.position,'pos_x':brand.pos_x,'pos_y':brand.pos_y,'scale':brand.scale,'opacity':brand.opacity,'color':brand.color,'font':brand.font,'timing_mode':brand.timing_mode,'timing_start':brand.timing_start,'timing_end':brand.timing_end})
                    clip.engagement_config_json=json.dumps(brand.engagement_config)
                db.add(clip);db.commit()
            from app.services.background_worker import run_clip_render
            run_clip_render(clip.id);db.expire_all();clip=db.get(Clip,clip.id)
            if clip.status!='rendered':raise ValueError('Video rendering failed. Previous outputs were preserved.')
            p=db.get(Project,id);p.status='completed';p.progress=100;p.current_stage='Ready for Preview & Export';p.error_message=None;db.commit()
        except Exception as exc:
            db.rollback();p=db.get(Project,id)
            if p:p.status='failed';p.error_message=str(exc)[:1000];p.current_stage='Creation failed';db.commit()
