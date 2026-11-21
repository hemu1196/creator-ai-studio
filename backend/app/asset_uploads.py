"""Direct multipart asset transport. Only small JSON tickets cross the frontend host.
Voice recordings are AES-GCM encrypted in the browser before temporary media-bucket staging;
the voice bucket remains server-only, with no browser CORS or presigned access.
"""
import base64,json,math,os,re,uuid
from datetime import datetime,timedelta
from pathlib import Path
from contextlib import ExitStack
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.routing import APIRoute
from pydantic import BaseModel,Field
from sqlalchemy import func,update
from starlette.datastructures import FormData,UploadFile
from starlette.concurrency import run_in_threadpool
from app.database import get_db,SessionLocal
from app.models import UploadSession
from app.security import cloud_mode,principal
from app.config import TEMP_DIR
from app.services import object_storage as storage

router=APIRouter(prefix='/api')
PART_SIZE=16*1024**2

def spec(target,field):
    if target=='/api/creations' and field in ('visual','audio'):return (200 if field=='visual' else 64)*1024**2,False
    if re.fullmatch(r'/api/voices/[^/]+/recordings',target) and field in ('reference','challenge'):return (64 if field=='reference' else 8)*1024**2,True
    if re.fullmatch(r'/api/clips/[^/]+/voiceover',target) and field=='file':return 64*1024**2,False
    if re.fullmatch(r'/api/rights/[^/]+/file',target) and field=='file':return 200*1024**2,False
    if target=='/api/watermark/upload-logo' and field=='file':return 10*1024**2,False
    raise HTTPException(422,'Unsupported direct asset destination.')

class AssetStart(BaseModel):
    target:str=Field(max_length=300)
    field:str=Field(max_length=40)
    filename:str=Field(max_length=240)
    size:int=Field(gt=0,le=200*1024**2+16)
    content_type:str=Field(default='application/octet-stream',max_length=120)
    key:str|None=Field(default=None,max_length=100)
    nonce:str|None=Field(default=None,max_length=100)
    consent:bool=False
    consent_version:str=Field(default='',max_length=100)

def validate_recording_consent(db,target,consent,version):
    from app.voice_api import owned,CONSENT_VERSION
    if consent is not True or version!=CONSENT_VERSION:raise HTTPException(422,'Explicit current informed consent is required.')
    profile=owned(db,target.split('/')[3])
    if profile.status!='awaiting_recordings' or profile.challenge_used_at:raise HTTPException(409,'Start a new enrollment; this challenge has already been used.')
    if profile.challenge_expires<datetime.utcnow():raise HTTPException(410,'Challenge expired. Create a new enrollment.')

@router.post('/assets/initialize')
def initialize_asset(payload:AssetStart,db=Depends(get_db)):
    if not cloud_mode():raise HTTPException(409,'Direct assets require cloud mode.')
    limit,private=spec(payload.target,payload.field)
    if payload.size>limit+(16 if private else 0):raise HTTPException(413,'Asset exceeds the supported size.')
    metadata={'asset_form':True,'target':payload.target,'field':payload.field,'filename':Path(payload.filename).name,'content_type':payload.content_type,'private':private}
    if private:
        validate_recording_consent(db,payload.target,payload.consent,payload.consent_version)
        from app.services.private_voice_storage import cipher
        try:
            key=base64.b64decode(payload.key or '',validate=True);nonce=base64.b64decode(payload.nonce or '',validate=True)
            if len(key)!=32 or len(nonce)!=12:raise ValueError()
            metadata.update(wrapped_key=cipher().encrypt(key).decode(),nonce=payload.nonce)
        except Exception:raise HTTPException(422,'Private recording encryption is not configured correctly.')
    elif payload.key or payload.nonce:raise HTTPException(422,'Unexpected encryption metadata.')
    owner=db.info['owner_id']
    if db.bind.dialect.name=='postgresql':
        from sqlalchemy import text
        db.execute(text('SELECT pg_advisory_xact_lock(hashtext(:owner))'),{'owner':owner})
    recent=db.query(UploadSession).filter(UploadSession.created_at>datetime.utcnow()-timedelta(days=1)).count()
    if recent>=int(os.getenv('USER_DAILY_ASSET_UPLOAD_LIMIT','50')):raise HTTPException(429,'Daily asset upload limit reached.')
    active=db.query(UploadSession).filter(UploadSession.status.in_(['uploading','ready','consuming']),UploadSession.expires_at>datetime.utcnow()).count()
    if active>=10:raise HTTPException(429,'Finish or cancel existing uploads first.')
    reserved=db.query(func.coalesce(func.sum(UploadSession.file_size),0)).filter(UploadSession.status=='uploading',UploadSession.expires_at>datetime.utcnow()).scalar()
    if storage.usage(owner)+reserved+payload.size>int(os.getenv('USER_STORAGE_QUOTA_BYTES',str(10*1024**3))):raise HTTPException(413,'Storage quota exceeded.')
    id=str(uuid.uuid4());path=TEMP_DIR/'form-assets'/id;key=storage.object_key(path,owner)
    result=storage.client().create_multipart_upload(Bucket=storage.bucket(),Key=key,ContentType='application/octet-stream')
    item=UploadSession(id=id,owner_id=owner,project_id=id,filename=metadata['filename'],file_size=payload.size,object_key=key,upload_id=result['UploadId'],local_path=str(path),settings_json=json.dumps(metadata),status='uploading',expires_at=datetime.utcnow()+timedelta(hours=1))
    db.add(item);db.commit()
    return {'id':id,'part_size':PART_SIZE,'parts':math.ceil(payload.size/PART_SIZE),'expires_at':item.expires_at}

@router.delete('/assets/{id}')
def discard_asset(id:str,db=Depends(get_db)):
    record=db.query(UploadSession).filter(UploadSession.id==id).first()
    if not record or not json.loads(record.settings_json).get('asset_form'):raise HTTPException(404,'Asset upload not found.')
    if record.status=='consuming':raise HTTPException(409,'Asset is in use.')
    if record.status=='uploading':storage.abort_session(record)
    if record.status=='ready':storage.delete_key(record.object_key)
    record.status='cancelled';db.commit()
    return {'status':'cancelled'}

def stage_form(payload,target,stack):
    """Claims are owner-bound, destination-bound, single-use and size checked."""
    claims=principal.get()
    if not claims:raise HTTPException(401,'Sign in first.')
    if not isinstance(payload,dict) or set(payload)!={'fields','files'} or not isinstance(payload['fields'],dict) or not isinstance(payload['files'],dict):raise HTTPException(422,'Invalid asset form.')
    if len(payload['files'])>4 or len(payload['fields'])>30:raise HTTPException(422,'Too many form fields.')
    if re.fullmatch(r'/api/voices/[^/]+/recordings',target):
        with SessionLocal() as consent_db:
            validate_recording_consent(consent_db,target,payload['fields'].get('consent')=='true',payload['fields'].get('consent_version',''))
    fields=[]
    for name,value in payload['fields'].items():
        if not isinstance(value,str) or len(value)>20000:raise HTTPException(422,'Invalid form value.')
        fields.append((name,value))
    for field,id in payload['files'].items():
        if not isinstance(id,str) or len(id)!=36:raise HTTPException(422,'Invalid asset ticket.')
        limit,private=spec(target,field)
        with SessionLocal() as db:
            record=db.query(UploadSession).filter(UploadSession.id==id,UploadSession.owner_id==claims['sub']).first()
            if not record or record.status!='ready' or record.expires_at<datetime.utcnow():raise HTTPException(404,'Asset upload unavailable.')
            meta=json.loads(record.settings_json)
            if not meta.get('asset_form') or meta.get('target')!=target or meta.get('field')!=field or meta.get('private')!=private:raise HTTPException(403,'Asset destination mismatch.')
            claimed=db.execute(update(UploadSession).where(UploadSession.id==id,UploadSession.status=='ready').values(status='consuming',expires_at=datetime.utcnow()+timedelta(hours=1))).rowcount
            if not claimed:raise HTTPException(409,'Asset already in use.')
            db.commit()
            def cleanup(record_id=id,path=record.local_path,key=record.object_key):
                Path(path).unlink(missing_ok=True)
                try:
                    storage.delete_key(key)
                    with SessionLocal() as done:
                        item=done.get(UploadSession,record_id)
                        if item:
                            metadata=json.loads(item.settings_json);metadata.pop('wrapped_key',None);metadata.pop('nonce',None)
                            item.status='consumed';item.settings_json=json.dumps(metadata);done.commit()
                except Exception:
                    # Keep consuming state: retry by expiry cleanup; never silently lose the object reference.
                    __import__('logging').getLogger(__name__).warning('Temporary asset deletion pending.')
            stack.callback(cleanup)
            storage.ensure_local(record.local_path,claims['sub'])
            path=Path(record.local_path)
            if path.stat().st_size!=record.file_size:raise HTTPException(422,'Asset size mismatch.')
            if private:
                from cryptography.hazmat.primitives.ciphers.aead import AESGCM
                from app.services.private_voice_storage import cipher,private_workspace
                directory=Path(stack.enter_context(private_workspace()))
                try:clear=AESGCM(cipher().decrypt(meta['wrapped_key'].encode())).decrypt(base64.b64decode(meta['nonce']),path.read_bytes(),None)
                except Exception:raise HTTPException(422,'Encrypted recording failed authentication.')
                if len(clear)>limit:raise HTTPException(413,'Recording too large.')
                path=directory/'recording';path.write_bytes(clear);path.chmod(0o600)
            file=stack.enter_context(path.open('rb'))
            fields.append((field,UploadFile(file=file,filename=meta['filename'],size=path.stat().st_size)))
    return FormData(fields)

class AssetFormRoute(APIRoute):
    def get_route_handler(self):
        handler=super().get_route_handler()
        async def route(request:Request):
            if cloud_mode() and request.method=='POST' and request.headers.get('content-type','').startswith('application/json'):
                try:payload=await request.json()
                except ValueError:raise HTTPException(422,'Invalid asset metadata JSON.')
                if isinstance(payload,dict) and '_asset_form' in payload:
                    stack=ExitStack()
                    try:
                        request._form=await run_in_threadpool(stage_form,payload['_asset_form'],request.url.path,stack)
                        return await handler(request)
                    finally:await run_in_threadpool(stack.close)
            return await handler(request)
        return route
