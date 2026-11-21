from app.asset_uploads import AssetFormRoute
import json,uuid,os
from datetime import datetime,timedelta
from starlette.concurrency import run_in_threadpool
from pathlib import Path
from fastapi import APIRouter,Depends,File,Form,UploadFile,HTTPException
from app.database import get_db
from app.models import Project,Clip
from app.voice_models import NarrationAsset
from app.voice_api import owner,owned
from app.services.voice_synthesis import capabilities,NAMED_NARRATORS
from app.config import VIDEOS_DIR,AUDIO_DIR
from app.security import cloud_mode

router=APIRouter(prefix='/api',route_class=AssetFormRoute)

@router.post('/creations')
async def create_from_assets(mode:str=Form(...),title:str=Form('My Short'),language:str=Form('auto'),visual:UploadFile=File(...),audio:UploadFile|None=File(None),script:str=Form(''),voice_mode:str=Form('uploaded'),profile_id:str=Form(''),narrator:str=Form(''),replacement_confirmed:bool=Form(False),rights_json:str=Form('{}'),format:str=Form('short'),db=Depends(get_db)):
    from app.rights_api import declaration,record_declaration
    rights=declaration(rights_json)
    if format not in ('short','long'):raise HTTPException(422,'Choose Short or long-form output.')
    limit=int(os.getenv('LONGFORM_MAX_SECONDS','3600')) if format=='long' else 180
    if mode not in ('script','audio'):raise HTTPException(422,'Choose Script or Audio creation.')
    if language not in ('auto','en','te','hi'):raise HTTPException(422,'Unsupported language.')
    if not replacement_confirmed:raise HTTPException(422,'Confirm that you own the supplied media and explicitly select this narration.')
    if voice_mode not in ('uploaded','cloned','narrator'):raise HTTPException(422,'Choose supplied narration or an enabled synthesis voice.')
    if voice_mode=='cloned':owned(db,profile_id,True)
    if voice_mode!='uploaded':
        recent=db.query(NarrationAsset).filter(NarrationAsset.owner_id==owner(),NarrationAsset.synthetic == True,NarrationAsset.created_at>datetime.utcnow()-timedelta(days=1)).count()
        if recent>=int(os.getenv('USER_DAILY_SYNTHESIS_LIMIT','30')):raise HTTPException(429,'Daily synthesis limit reached.')
        caps=capabilities()
        if not caps['available'] or language not in caps['validated_languages']:raise HTTPException(503,caps['reason'] or 'Language not validated.')
        if not script.strip():raise HTTPException(422,'A script is required for synthesis.')
        if voice_mode=='narrator' and narrator not in NAMED_NARRATORS:raise HTTPException(422,'Unknown narrator.')
    if voice_mode=='uploaded' and not audio:raise HTTPException(422,'Supply a real narration file.')
    ext=Path(visual.filename or '').suffix.lower()
    if ext not in ('.mp4','.mov','.webm','.png','.jpg','.jpeg','.webp'):raise HTTPException(422,'Use an authorized MP4/video or PNG/JPEG/WebP visual.')
    id=str(uuid.uuid4());path=VIDEOS_DIR/(id+ext);total=0
    with open(path,'wb') as output:
        while chunk:=await visual.read(1024*1024):
            total+=len(chunk)
            if total>200*1024*1024:path.unlink(missing_ok=True);raise HTTPException(413,'Visual exceeds the 200 MB asset limit.')
            output.write(chunk)
    project=Project(id=id,owner_id=owner() if cloud_mode() else None,title=title[:240],source_filename=visual.filename or 'visual',source_path=str(path),creation_mode=mode,script_text=script[:5000],language=language,status='uploaded',progress=5,current_stage='Queued for narration processing')
    project.edit_settings_json=json.dumps({"format":format})
    record_declaration(db,project,rights)
    db.add(project)
    asset=NarrationAsset(id=str(uuid.uuid4()),owner_id=owner(),project_id=id,profile_id=profile_id or None,narrator=narrator or None,text=script[:5000],language=language if language!='auto' else 'en',mode=voice_mode,synthetic=voice_mode!='uploaded')
    if voice_mode=='uploaded':
        from app.voice_api import read_upload
        from app.services.audio_tools import normalize_audio
        data=await read_upload(audio);raw=AUDIO_DIR/(asset.id+'.upload');raw.write_bytes(data);output=AUDIO_DIR/(asset.id+'.wav')
        try:asset.duration=await run_in_threadpool(normalize_audio,raw,output,limit)
        except Exception as exc:path.unlink(missing_ok=True);raise HTTPException(422,str(exc)) from exc
        finally:raw.unlink(missing_ok=True)
        asset.file_path=str(output);asset.status='ready';project.narration_asset_id=asset.id
    db.add(asset);db.commit()
    if cloud_mode():
        from app.services.object_storage import publish
        await run_in_threadpool(publish,path,project.owner_id,'image/'+ext.lstrip('.') if ext in ('.png','.jpg','.jpeg','.webp') else 'video/mp4')
        if asset.file_path:await run_in_threadpool(publish,asset.file_path,asset.owner_id,'audio/wav')
    from app.services.voice_worker import dispatch_voice
    if voice_mode=='uploaded':
        project.status='awaiting_review';project.current_stage='Review narration and copyright permissions before export';db.commit()
    else:dispatch_voice('voice_synthesis',asset.id,owner())
    return {'project_id':id,'narration_id':asset.id,'status':'queued'}

@router.post('/projects/{id}/voice-settings')
def apply_voice_settings(id:str,payload:dict,db=Depends(get_db)):
    from app.voice_schemas import VoiceSettings,validate_settings
    project=db.query(Project).filter(Project.id==id).first()
    if not project:raise HTTPException(404,'Project not found.')
    settings=VoiceSettings.model_validate(payload.get('voice_settings',{}));validate_settings(settings,db,owner())
    selected=payload.get('clip_ids')
    if selected is not None and not isinstance(selected,list):raise HTTPException(422,'clip_ids must be a list.')
    for clip in project.clips:
        if selected is None or clip.id in selected:
            # A narration belongs to one timeline. Do not silently reuse one clip's audio for all Shorts.
            value=settings.model_dump()
            if selected is None and value['mode']!='original':value['narration_id']=None
            clip.voice_settings_json=json.dumps(value);clip.status='suggested'
    project.voice_settings_json=settings.model_dump_json();db.commit()
    return {'message':'Voice selection saved. Generate and review a separate narration for each Short before rendering.'}


@router.post('/creations/{id}/render')
def render_reviewed_creation(id:str,payload:dict,db=Depends(get_db)):
    project=db.query(Project).filter(Project.id==id).first()
    if not project:raise HTTPException(404,'Project not found.')
    from app.rights_api import require_export_review
    try:require_export_review(db,project)
    except ValueError as exc:raise HTTPException(409,str(exc)) from exc
    if payload.get('narration_reviewed') is not True:raise HTTPException(422,'Listen to the actual narration and explicitly confirm it.')
    a=db.query(NarrationAsset).filter(NarrationAsset.id==project.narration_asset_id,NarrationAsset.owner_id==owner()).first()
    if not a or a.status!='ready':raise HTTPException(409,'Narration is not ready.')
    if a.profile_id:owned(db,a.profile_id,True)
    project.status='uploaded';project.current_stage='Queued for reviewed narration rendering';db.commit()
    from app.services.voice_worker import dispatch_voice
    dispatch_voice('creation',project.id,project.owner_id)
    return {'project_id':project.id,'status':'queued'}
