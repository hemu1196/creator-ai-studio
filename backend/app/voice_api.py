from app.asset_uploads import AssetFormRoute
from app.services.private_voice_storage import private_workspace
import os,json,secrets,hashlib,tempfile,uuid
from pathlib import Path
from datetime import datetime,timedelta
from fastapi import APIRouter,Depends,HTTPException,UploadFile,File,Form
from pydantic import BaseModel,Field
from starlette.concurrency import run_in_threadpool
from app.database import get_db,SessionLocal
from app.security import principal,cloud_mode
from app.voice_models import VoiceProfile,VoiceAudit,NarrationAsset
from app.models import Clip,Project
from app.services.voice_synthesis import capabilities,NAMED_NARRATORS
from app.services.private_voice_storage import PRIVATE_DIR,store

router=APIRouter(prefix='/api',route_class=AssetFormRoute)
CONSENT_VERSION='owned-voice-v1'
CONSENT_TEXT='I am the speaker. I authorize private voice cloning, storage, synthesis and a human ownership review of my recordings. I understand generated speech is synthetic and I may revoke consent or delete this voice.'
WORDS=('silver','river','garden','morning','paper','window','gentle','planet','yellow','forest','quiet','summer','circle','water','open','little')

def owner():return (principal.get() or {}).get('sub') or 'local-owner'
def audit(db,profile,action,detail='',actor=None):
    db.add(VoiceAudit(owner_id=profile.owner_id,actor_id=actor or owner(),profile_id=profile.id,action=action,detail=detail))
def owned(db,id,usable=False):
    p=db.query(VoiceProfile).filter(VoiceProfile.id==id,VoiceProfile.owner_id==owner()).first()
    if not p or p.deleted_at:raise HTTPException(404,'Voice profile not found.')
    if usable and (p.status!='verified' or p.revoked_at or not p.consent_at):raise HTTPException(403,'This voice has not passed consent and ownership review.')
    return p

def view(p):
    return {'id':p.id,'name':p.name,'language':p.language,'status':p.status,'provider':p.provider,'model_version':p.model_version,
        'created_at':p.created_at,'consent_version':p.consent_version,'revoked_at':p.revoked_at,'quality':json.loads(p.quality_json or '{}'),
        'review_method':p.review_method,'reviewed_at':p.reviewed_at,'error':p.error,
        'validated_languages':capabilities()['validated_languages'],'synthetic_disclosure':'Generated narration is synthetic.'}

class NewVoice(BaseModel):
    name:str=Field(min_length=1,max_length=100)
    language:str=Field(default='en',pattern='^(en|te|hi)$')
class RenameVoice(BaseModel):name:str=Field(min_length=1,max_length=100)
class ReviewVoice(BaseModel):
    method:str=Field(pattern='^(live_call|in_person)$')
    notes:str=Field(min_length=25,max_length=1000)
    ownership_confirmed:bool
class SynthesisRequest(BaseModel):
    text:str=Field(min_length=1,max_length=5000)
    language:str=Field(default='en',pattern='^(en|te|hi)$')
    profile_id:str|None=None
    narrator:str|None=None
    clip_id:str|None=None
    project_id:str|None=None

@router.get('/voice-capabilities')
def voice_capabilities():return {**capabilities(),'enrollment_enabled':not cloud_mode() or bool(os.getenv('VOICE_ENCRYPTION_KEY') and os.getenv('S3_VOICE_BUCKET')),'consent_version':CONSENT_VERSION,'consent_text':CONSENT_TEXT,'enrollment_target_seconds':180,'human_review_required':True}

@router.get('/voices')
def list_voices(db=Depends(get_db)):
    return [view(p) for p in db.query(VoiceProfile).filter(VoiceProfile.owner_id==owner(),VoiceProfile.status!='deleted').order_by(VoiceProfile.created_at.desc())]

@router.post('/voices')
def create_voice(payload:NewVoice,db=Depends(get_db)):
    if not payload.name.strip():raise HTTPException(422,'Profile name cannot be blank.')
    active=db.query(VoiceProfile).filter(VoiceProfile.owner_id==owner(),VoiceProfile.status!='deleted').count()
    recent=db.query(VoiceProfile).filter(VoiceProfile.owner_id==owner(),VoiceProfile.created_at>datetime.utcnow()-timedelta(days=1)).count()
    if recent>=int(os.getenv('USER_DAILY_VOICE_ENROLLMENTS','10')):raise HTTPException(429,'Daily voice enrollment limit reached.')
    if active>=int(os.getenv('USER_VOICE_PROFILE_LIMIT','5')):raise HTTPException(429,'Voice profile quota reached.')
    phrase='For my private voice profile, I say '+ ' '.join(secrets.choice(WORDS) for _ in range(7)) +'.'
    p=VoiceProfile(id=str(uuid.uuid4()),owner_id=owner(),name=payload.name.strip(),language=payload.language,challenge_phrase=phrase,challenge_expires=datetime.utcnow()+timedelta(minutes=20))
    db.add(p);audit(db,p,'enrollment_started');db.commit()
    return {**view(p),'challenge':phrase,'challenge_expires':p.challenge_expires,'consent_text':CONSENT_TEXT,'consent_version':CONSENT_VERSION}

@router.patch('/voices/{id}')
def rename_voice(id:str,payload:RenameVoice,db=Depends(get_db)):
    if not payload.name.strip():raise HTTPException(422,'Profile name cannot be blank.')
    p=owned(db,id);p.name=payload.name.strip();audit(db,p,'renamed');db.commit();return view(p)

@router.get('/voices/{id}/challenge')
def get_challenge(id:str,db=Depends(get_db)):
    p=owned(db,id)
    return {'challenge':p.challenge_phrase,'challenge_expires':p.challenge_expires,'used':bool(p.challenge_used_at)}

async def read_upload(file,limit=64*1024*1024):
    data=await file.read(limit+1)
    if not data or len(data)>limit:raise HTTPException(413,'Recording must be nonempty and under 64 MB.')
    return data

@router.post('/voices/{id}/recordings')
async def submit_recordings(id:str,reference:UploadFile=File(...),challenge:UploadFile=File(...),consent:bool=Form(False),consent_version:str=Form(''),db=Depends(get_db)):
    p=owned(db,id)
    if not consent or consent_version!=CONSENT_VERSION:raise HTTPException(422,'Explicit current informed consent is required.')
    if p.status!='awaiting_recordings' or p.challenge_used_at:raise HTTPException(409,'Start a new enrollment; this challenge has already been used.')
    if p.challenge_expires<datetime.utcnow():raise HTTPException(410,'Challenge expired. Create a new enrollment.')
    data=await read_upload(reference);challenge_data=await read_upload(challenge,8*1024*1024)
    p.consent_at=datetime.utcnow();p.consent_version=consent_version;p.challenge_used_at=datetime.utcnow()
    p.reference_path=await run_in_threadpool(store,p.id,'reference',data,p.owner_id);p.challenge_audio_path=await run_in_threadpool(store,p.id,'challenge',challenge_data,p.owner_id)
    p.status='analyzing';audit(db,p,'consent_recorded',CONSENT_VERSION);db.commit()
    from app.services.voice_worker import dispatch_voice
    dispatch_voice('voice_enroll',p.id,p.owner_id)
    return view(p)

@router.post('/voices/{id}/review')
def approve_voice(id:str,payload:ReviewVoice,db=Depends(get_db)):
    actor=owner()
    allowed=cloud_mode() and actor in os.getenv('CREATOR_ADMIN_IDS','').split(',')
    if not allowed:raise HTTPException(403,'A designated administrator must review ownership independently.')
    # Explicit administrative query, never let a caller nominate another user's voice for synthesis.
    with SessionLocal() as review_db:
        p=review_db.get(VoiceProfile,id)
        if not p or p.deleted_at:raise HTTPException(404,'Voice not found.')
        if p.owner_id==actor:raise HTTPException(403,'An independent administrator must review this voice; self-approval is not permitted.')
        if p.status!='pending_review' or p.revoked_at or not p.consent_at or not payload.ownership_confirmed:raise HTTPException(409,'Recordings, challenge and consent must pass before independent ownership review.')
        p.status='verified';p.review_method=payload.method;p.review_notes=payload.notes;p.reviewed_by=actor;p.reviewed_at=datetime.utcnow()
        audit(review_db,p,'ownership_verified',payload.method,actor);review_db.commit();return view(p)

@router.post('/voices/{id}/revoke')
def revoke_voice(id:str,db=Depends(get_db)):
    p=owned(db,id);p.revoked_at=datetime.utcnow();p.status='revoked';audit(db,p,'consent_revoked');db.commit();return view(p)

@router.delete('/voices/{id}')
def delete_voice(id:str,db=Depends(get_db)):
    p=owned(db,id);p.revoked_at=datetime.utcnow();p.deleted_at=datetime.utcnow();p.status='deletion_pending';audit(db,p,'deletion_requested');db.commit()
    from app.services.private_voice_storage import remove
    try:remove(p)
    except Exception:pass  # Background deletion retries remote cleanup; consent is already revoked.
    from app.services.voice_worker import dispatch_voice
    dispatch_voice('voice_delete',p.id,p.owner_id)
    return {'status':'deletion_pending','message':'Future synthesis is blocked immediately. Encrypted recordings and any private model registration are being removed.'}

@router.post('/narrations')
def create_narration(payload:SynthesisRequest,db=Depends(get_db)):
    caps=capabilities()
    if not caps['available'] or payload.language not in caps['validated_languages']:raise HTTPException(503,caps['reason'] or 'This language has not passed deployment validation.')
    if bool(payload.profile_id)==bool(payload.narrator):raise HTTPException(422,'Choose one verified voice or one licensed narrator.')
    if payload.profile_id:p=owned(db,payload.profile_id,True)
    elif payload.narrator not in NAMED_NARRATORS:raise HTTPException(422,'Unknown narrator.')
    if payload.clip_id and not db.query(Clip).filter(Clip.id==payload.clip_id).first():raise HTTPException(404,'Clip not found.')
    if payload.project_id and not db.query(Project).filter(Project.id==payload.project_id).first():raise HTTPException(404,'Project not found.')
    recent=db.query(NarrationAsset).filter(NarrationAsset.owner_id==owner(),NarrationAsset.created_at>datetime.utcnow()-timedelta(days=1),NarrationAsset.synthetic==True).count()
    if recent>=int(os.getenv('USER_DAILY_SYNTHESIS_LIMIT','30')):raise HTTPException(429,'Daily narration quota reached.')
    a=NarrationAsset(id=str(uuid.uuid4()),owner_id=owner(),profile_id=payload.profile_id,clip_id=payload.clip_id,project_id=payload.project_id,text=payload.text,language=payload.language,narrator=payload.narrator,mode='cloned' if payload.profile_id else 'narrator',synthetic=True)
    db.add(a)
    if payload.profile_id:audit(db,p,'synthesis_requested',a.id)
    db.commit()
    from app.services.voice_worker import dispatch_voice
    dispatch_voice('voice_synthesis',a.id,a.owner_id)
    return {'id':a.id,'status':a.status,'synthetic':True}

@router.get('/narrations/{id}')
def get_narration(id:str,db=Depends(get_db)):
    a=db.query(NarrationAsset).filter(NarrationAsset.id==id,NarrationAsset.owner_id==owner()).first()
    if not a:raise HTTPException(404,'Narration not found.')
    return {'id':a.id,'status':a.status,'duration':a.duration,'synthetic':a.synthetic,'error':a.error,'audio_url':Clip.media_url(a.file_path,a.owner_id) if a.status=='ready' and a.file_path else None}

@router.post('/clips/{clip_id}/voiceover')
async def upload_voiceover(clip_id:str,file:UploadFile=File(...),db=Depends(get_db)):
    clip=db.query(Clip).filter(Clip.id==clip_id).first()
    if not clip:raise HTTPException(404,'Clip not found.')
    from app.config import AUDIO_DIR
    data=await read_upload(file);id=str(uuid.uuid4());path=AUDIO_DIR/(id+'.upload')
    path.write_bytes(data)
    from app.services.audio_tools import normalize_audio
    output=AUDIO_DIR/(id+'.wav')
    try:duration=await run_in_threadpool(normalize_audio,path,output,int(os.getenv("LONGFORM_MAX_SECONDS","3600")))
    except Exception as exc:raise HTTPException(422,'Audio could not be validated: '+str(exc)) from exc
    finally:path.unlink(missing_ok=True)
    a=NarrationAsset(id=id,owner_id=owner(),clip_id=clip.id,project_id=clip.project_id,mode='uploaded',status='ready',file_path=str(output),duration=duration)
    db.add(a);db.commit()
    if cloud_mode():
        from app.services.object_storage import publish
        await run_in_threadpool(publish,output,a.owner_id,'audio/wav')
    return {'id':a.id,'status':'ready','duration':duration,'synthetic':False}


@router.get('/clips/{id}/script')
def clip_script(id:str,db=Depends(get_db)):
    clip=db.query(Clip).filter(Clip.id==id).first()
    if not clip:raise HTTPException(404,'Clip not found.')
    transcript=clip.project.transcript
    words=[]
    for segment in json.loads(transcript.segments_json or '[]') if transcript else []:
        if segment.get('end',0)<=clip.start_time or segment.get('start',0)>=clip.end_time:continue
        if segment.get('words'):
            words.extend(w['word'] for w in segment['words'] if w.get('end',0)>clip.start_time and w.get('start',0)<clip.end_time)
        else:words.append(segment.get('text',''))
    return {'text':' '.join(words),'language':clip.language}


@router.get('/voices/{id}/reference')
def private_reference(id:str,db=Depends(get_db)):
    import io
    from fastapi.responses import Response
    from app.services.private_voice_storage import read
    from app.services.audio_tools import normalize_audio
    p=owned(db,id)
    if not p.reference_path or not p.consent_at or p.revoked_at:raise HTTPException(404,'Recording is not available.')
    PRIVATE_DIR.mkdir(parents=True,exist_ok=True,mode=0o700)
    with private_workspace() as tmp:
        source=Path(tmp)/'reference.upload';source.write_bytes(read(p.reference_path,p.id,'reference',p.owner_id))
        output=Path(tmp)/'reference.wav';normalize_audio(source,output,300)
        data=output.read_bytes()
    db.refresh(p)
    if p.revoked_at or p.deleted_at:raise HTTPException(404,'Recording consent is no longer valid.')
    audit(db,p,'private_reference_listened');db.commit()
    return Response(data,media_type='audio/wav',headers={'Cache-Control':'no-store','Pragma':'no-cache','X-Content-Type-Options':'nosniff'})
