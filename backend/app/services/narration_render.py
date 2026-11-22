from app.services.processes import run_process
import json,uuid,subprocess,os
from pathlib import Path
from app.config import TEMP_DIR,FFMPEG_PATH
from app.voice_models import NarrationAsset
from app.voice_schemas import VoiceSettings,validate_settings
from app.services.audio_tools import align_audio
from app.security import cloud_mode


def prepare_narration(clip,db):
    settings=VoiceSettings.model_validate(clip.voice_settings)
    if settings.mode=='original':
        if clip.project.creation_mode in ('script','audio'):raise ValueError('This creation requires its supplied or generated narration.')
        return None,None,False
    owner=clip.owner_id or 'local-owner';validate_settings(settings,db,owner)
    if not settings.narration_id:raise ValueError('Generate and listen to a narration preview before rendering this voice selection.')
    a=db.query(NarrationAsset).filter(NarrationAsset.id==settings.narration_id,NarrationAsset.owner_id==owner).first()
    if not a or a.status!='ready':raise ValueError('The selected narration is not ready.')
    if a.clip_id and a.clip_id!=clip.id:raise ValueError('Generate or upload narration for this Short instead of reusing another timeline implicitly.')
    if a.synthetic:
        from app.services.voice_worker import valid_profile
        if a.profile_id:valid_profile(db,a.profile_id,owner)
    if cloud_mode():
        from app.services.object_storage import ensure_local
        ensure_local(a.file_path,owner)
    target=TEMP_DIR/('aligned-'+uuid.uuid4().hex+'.wav')
    try:
        align_audio(a.file_path,target,clip.duration,settings.offset,settings.volume)
        if clip.project.transcript and clip.project.transcript.active_version == "edited":
            return str(target),json.loads(clip.project.transcript.segments_json or "[]"),a.synthetic
        if a.transcript_json:
            transcript=json.loads(a.transcript_json)
        else:
            from app.services.ai_transcription import transcribe_audio
            transcript=transcribe_audio(a.file_path,clip.language or 'auto','base')
            a.transcript_json=json.dumps(transcript,ensure_ascii=False);db.commit()
        if clip.project.narration_asset_id == a.id and clip.project.transcript:
            segments=json.loads(clip.project.transcript.segments_json or '[]')
        else:
            segments=json.loads(json.dumps(transcript['segments']))
        for segment in segments:
            segment['start']+=clip.start_time+settings.offset;segment['end']+=clip.start_time+settings.offset
            for word in segment.get('words',[]):word['start']+=clip.start_time+settings.offset;word['end']+=clip.start_time+settings.offset
        return str(target),segments,a.synthetic
    except Exception:
        target.unlink(missing_ok=True)
        raise

def remux_visual_stream(source,output,audio,start,duration,synthetic=False):
    final=Path(output);part=final.with_name(final.stem+'.'+uuid.uuid4().hex+'.part.mp4')
    cmd=[FFMPEG_PATH,'-v','error','-y','-ss',str(start),'-i',str(source)]
    if audio:cmd+=['-i',str(audio)]
    cmd+=['-map','0:v:0','-map','1:a:0' if audio else '0:a?','-c:v','copy','-c:a','aac','-b:a','192k','-t',str(duration),'-movflags','+faststart']
    if synthetic:cmd+=['-metadata','comment=Synthetic narration; visual stream retained.']
    try:
        run_process(cmd+[str(part)],capture_output=True,check=True,timeout=600)
        os.replace(part,final)
    finally:part.unlink(missing_ok=True)
    return str(final)
