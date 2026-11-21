from app.services.processes import run_process
"""Non-destructive scene editing and timestamp-preserving CPU exports."""
import json,os,subprocess,tempfile,shutil,math,uuid
from pathlib import Path
from typing import Literal
from pydantic import BaseModel,Field,model_validator
from fastapi import APIRouter,Depends,HTTPException
from app.database import get_db,SessionLocal
from app.models import Project,Clip,ProcessingJob
from app.v6_models import RightsAsset
from app.voice_api import owner
from app.config import TEMP_DIR,FFMPEG_PATH,RENDERS_DIR
from app.security import cloud_mode
from app.services.video_engine import ffprobe_metadata
router=APIRouter(prefix='/api')

class Scene(BaseModel):
    start:float=Field(ge=0,allow_inf_nan=False)
    end:float=Field(gt=0,allow_inf_nan=False)
    asset_id:str|None=None
    label:str=Field(default='',max_length=160)
    @model_validator(mode='after')
    def bounds(self):
        if self.end-self.start<0.1:raise ValueError('A scene must last at least 0.1 seconds.')
        return self
class Chapter(BaseModel):
    time:float=Field(ge=0,allow_inf_nan=False)
    title:str=Field(min_length=1,max_length=160)
class Timeline(BaseModel):
    scenes:list[Scene]=Field(min_length=1,max_length=100)
    aspect:Literal['original','16:9','9:16']='original'
    resolution:Literal['original','1080p','720p']='original'
    chapters:list[Chapter]=Field(default_factory=list,max_length=100)
    music_asset_id:str|None=None
    music_volume:float=Field(default=0.15,ge=0,le=1,allow_inf_nan=False)
    original_volume:float=Field(default=1,ge=0,le=2,allow_inf_nan=False)
    brightness:float=Field(default=0,ge=-0.5,le=0.5,allow_inf_nan=False)
    contrast:float=Field(default=1,ge=0.5,le=2,allow_inf_nan=False)
    saturation:float=Field(default=1,ge=0,le=2,allow_inf_nan=False)
    engagement_start:float=Field(default=0,ge=0,allow_inf_nan=False)
    engagement_end:float|None=Field(default=None,gt=0,allow_inf_nan=False)

def clip_owned(db,id):
    c=db.query(Clip).filter(Clip.id==id).first()
    if not c:raise HTTPException(404,'Clip not found.')
    return c

def validate_timeline(t,p,db):
    total=0
    for scene in t.scenes:
        if scene.asset_id:
            a=db.query(RightsAsset).filter(RightsAsset.id==scene.asset_id,RightsAsset.project_id==p.id,RightsAsset.owner_id==(p.owner_id or 'local-owner'),RightsAsset.kind=='video').first()
            if not a or not a.media_path or a.duration is None:raise ValueError('Choose your own uploaded and documented video scene.')
            end=a.duration
        else:end=p.duration
        if scene.end>end+0.02:raise ValueError('Scene extends past its source duration.')
        total+=scene.end-scene.start
    if total>int(os.getenv('LONGFORM_MAX_SECONDS','3600')):raise ValueError('Export exceeds the configured long-form duration limit.')
    if any(ch.time>=total for ch in t.chapters):raise ValueError('Chapters must fall inside the output timeline.')
    if t.engagement_end is not None and t.engagement_end<=t.engagement_start:raise ValueError('Engagement timing end must follow start.')
    if t.music_asset_id:
        a=db.query(RightsAsset).filter(RightsAsset.id==t.music_asset_id,RightsAsset.project_id==p.id,RightsAsset.owner_id==(p.owner_id or 'local-owner'),RightsAsset.kind=='music').first()
        if not a or not a.media_path:raise ValueError('Choose your own documented uploaded music track.')
    return round(total,6)

def output_size(t,p):
    if t.aspect=='original':w,h=p.width,p.height
    elif t.aspect=='16:9':w,h=1920,1080
    else:w,h=1080,1920
    if t.resolution!='original':
        target=720 if t.resolution=='720p' else 1080
        scale=target/min(w,h);w=round(w*scale);h=round(h*scale)
    limit=int(os.getenv('EXPORT_MAX_DIMENSION','3840'))
    if max(w,h)>limit:scale=limit/max(w,h);w=round(w*scale);h=round(h*scale)
    return max(2,w//2*2),max(2,h//2*2)

@router.get('/clips/{id}/timeline')
def get_timeline(id:str,db=Depends(get_db)):
    c=clip_owned(db,id);p=c.project
    t=json.loads(c.edit_settings_json) if c.edit_settings_json else {'scenes':[{'start':c.start_time,'end':c.end_time,'label':'Full source'}],'aspect':'original','resolution':'original'}
    return {'timeline':t,'source_url':Clip.media_url(p.source_path,p.owner_id) if not p.source_deleted_at else None,'source_duration':p.duration,'source_width':p.width,'source_height':p.height,'transcript':json.loads(p.transcript.segments_json or '[]') if p.transcript else [],'preview_url':Clip.media_url(c.preview_video_path,c.owner_id) if c.preview_video_path else None,'duration_limit':int(os.getenv('LONGFORM_MAX_SECONDS','3600'))}

@router.patch('/clips/{id}/timeline')
def save_timeline(id:str,payload:Timeline,db=Depends(get_db)):
    c=clip_owned(db,id);p=c.project
    if p.deletion_pending or p.source_deleted_at:raise HTTPException(409,'Source media is unavailable or deletion is pending.')
    if c.status=='rendering':raise HTTPException(409,'Wait for the current export before changing its timeline.')
    try:duration=validate_timeline(payload,p,db)
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    c.edit_settings_json=payload.model_dump_json();c.duration=duration;c.start_time=0;c.end_time=duration;c.status='suggested';db.commit()
    return {'duration':duration,'timeline':payload.model_dump(),'source_unchanged':True}

@router.post('/clips/{id}/silence-preview')
def silence_preview(id:str,payload:dict,db=Depends(get_db)):
    c=clip_owned(db,id);p=c.project
    if p.source_deleted_at or p.deletion_pending:raise HTTPException(409,'Source unavailable.')
    if cloud_mode():
        from app.services.object_storage import ensure_local
        ensure_local(p.source_path,p.owner_id)
    threshold=max(-60,min(-15,float(payload.get('threshold_db',-35))));minimum=max(0.3,min(5,float(payload.get('minimum_seconds',0.7))))
    if not math.isfinite(threshold) or not math.isfinite(minimum):raise HTTPException(422,'Invalid silence thresholds.')
    import re
    result=run_process([FFMPEG_PATH,'-v','info','-i',p.source_path,'-af',f'silencedetect=noise={threshold}dB:d={minimum}','-f','null','-'],capture_output=True,text=True,timeout=600)
    if result.returncode:raise HTTPException(422,'Silence analysis failed; an audio stream is required.')
    starts=[float(v) for v in re.findall(r'silence_start: ([\d.]+)',result.stderr)];ends=[float(v) for v in re.findall(r'silence_end: ([\d.]+)',result.stderr)]
    if len(starts)>len(ends):ends.append(p.duration)
    keep=[];cursor=0
    for start,end in zip(starts,ends):
        if start-cursor>=0.1:keep.append({'start':cursor,'end':max(cursor+0.1,start),'label':'Speech retained'})
        cursor=end
    if p.duration-cursor>=0.1:keep.append({'start':cursor,'end':p.duration,'label':'Speech retained'})
    return {'suggested_scenes':keep,'silence_ranges':list(zip(starts,ends)),'applied':False,'notice':'Listen and inspect these suggested cuts. Explicitly apply/save them; analysis does not change your video.'}

def remap_segments(segments,start,end,offset):
    mapped=[]
    for original in segments:
        if original['end']<=start or original['start']>=end:continue
        s=dict(original);s['start']=max(start,s['start'])-start+offset;s['end']=min(end,s['end'])-start+offset
        words=[]
        for w in original.get('words',[]):
            if w['end']<=start or w['start']>=end:continue
            words.append({**w,'start':max(start,w['start'])-start+offset,'end':min(end,w['end'])-start+offset})
        s['words']=words
        if original.get('words'):s['text']=' '.join(w['word'] for w in words)
        mapped.append(s)
    return mapped

def build_timeline(c,db,directory,preview_seconds=None):
    t=Timeline.model_validate_json(c.edit_settings_json);p=c.project;duration=validate_timeline(t,p,db);w,h=output_size(t,p)
    # Reserve conservative working space; generated parts and full output coexist.
    required=max(int(os.getenv('EXPORT_MIN_FREE_BYTES',str(2*1024**3))),int(w*h*duration*0.8))
    if shutil.disk_usage(directory).free<required:raise ValueError('Insufficient free disk for this timeline export.')
    parts=[];captions=[];offset=0;owner_id=p.owner_id or 'local-owner'
    for scene in t.scenes:
        length=scene.end-scene.start
        if preview_seconds is not None:length=min(length,preview_seconds-offset)
        if length<0.05:break
        source=p.source_path;segments=json.loads(p.transcript.segments_json or '[]') if p.transcript else []
        if scene.asset_id:
            a=db.get(RightsAsset,scene.asset_id);source=a.media_path
            if cloud_mode():
                from app.services.object_storage import ensure_local
                ensure_local(source,owner_id)
            segments=[]
        meta=ffprobe_metadata(source);part=Path(directory)/f'scene-{len(parts)}.mp4'
        cmd=[FFMPEG_PATH,'-v','error','-y','-ss',str(scene.start),'-t',str(length),*(['-loop','1'] if Path(source).suffix.lower() in ('.png','.jpg','.jpeg','.webp') else []),'-i',source]
        if not meta['has_audio']:cmd+=['-f','lavfi','-i','anullsrc=channel_layout=stereo:sample_rate=48000']
        vf=f'scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,eq=brightness={t.brightness}:contrast={t.contrast}:saturation={t.saturation}'
        cmd+=['-map','0:v:0','-map','0:a:0' if meta['has_audio'] else '1:a:0','-vf',vf,'-af',f'aresample=48000,apad,volume={t.original_volume}','-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-r','30','-c:a','aac','-ar','48000','-ac','2','-t',str(length),str(part)]
        run_process(cmd,capture_output=True,check=True,timeout=int(os.getenv('LONGFORM_RENDER_TIMEOUT','7200')))
        # Use decoded container duration to anchor joins at frame/sample boundaries.
        if scene.asset_id and meta['has_audio']:
            from app.services.ai_transcription import transcribe_audio
            segments=transcribe_audio(str(part),p.language or 'auto','base')['segments']
        segment_start=0 if scene.asset_id else scene.start
        actual=ffprobe_metadata(str(part))['video_duration'];captions.extend(remap_segments(segments,segment_start,segment_start+length,offset));offset+=actual;parts.append((part,actual))
    listing=Path(directory)/'parts.txt';listing.write_text(''.join("file '"+p.name+"'\nduration "+str(actual)+"\n" for p,actual in parts));joined=Path(directory)/'joined.mp4'
    run_process([FFMPEG_PATH,'-v','error','-y','-f','concat','-safe','0','-i',str(listing),'-c:v','copy','-c:a','aac','-af','aresample=async=1:first_pts=0','-t',str(offset),'-movflags','+faststart',str(joined)],capture_output=True,check=True,timeout=600)
    return str(joined),captions,t,(w,h),min(duration,preview_seconds) if preview_seconds else duration

def mix_music(audio_source,music,output,duration,volume):
    run_process([FFMPEG_PATH,'-v','error','-y','-i',str(audio_source),'-i',str(music),'-filter_complex',f'[0:a]aresample=48000,apad[voice];[1:a]aresample=48000,volume={volume},apad[music];[voice][music]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[out]','-map','[out]','-t',str(duration),'-c:a','pcm_s16le',str(output)],capture_output=True,check=True,timeout=600)
    return str(output)

def apply_chapters(path,chapters,duration):
    def escape(text):
        return ''.join('\\'+c if c in '\\=;#' else ' ' if c in '\n\r' else c for c in text)
    ordered=sorted(chapters,key=lambda c:c.time)
    metadata=Path(str(path)+'.chapters.txt');part=Path(str(path)+'.chapters.mp4')
    content=';FFMETADATA1\n'
    for i,ch in enumerate(ordered):
        end=ordered[i+1].time if i+1<len(ordered) else duration
        content+=f'[CHAPTER]\nTIMEBASE=1/1000\nSTART={round(ch.time*1000)}\nEND={round(end*1000)}\ntitle={escape(ch.title)}\n'
    metadata.write_text(content)
    try:
        run_process([FFMPEG_PATH,'-v','error','-y','-i',str(path),'-i',str(metadata),'-map_metadata','1','-map_chapters','1','-map','0','-c','copy','-movflags','+faststart',str(part)],capture_output=True,check=True,timeout=600)
        os.replace(part,path)
    finally:metadata.unlink(missing_ok=True);part.unlink(missing_ok=True)
