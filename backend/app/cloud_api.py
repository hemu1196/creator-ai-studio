import os
import math
import uuid
from pathlib import Path
from datetime import datetime,timedelta
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from sqlalchemy import func
from app.database import get_db
from app.models import Project,ProcessingJob,UploadSession
from app.config import VIDEOS_DIR,MAX_UPLOAD_SIZE_BYTES
from app.security import cloud_mode,principal
from app.rights_api import RightsDeclaration,declaration,record_declaration
from app.voice_schemas import VoiceSettings,validate_settings
from app.services import object_storage as storage

router=APIRouter(prefix='/api')
PART_SIZE=16*1024*1024

class InitUpload(BaseModel):
    rights:RightsDeclaration
    branding:dict=Field(default_factory=dict)
    voice_settings:VoiceSettings=Field(default_factory=VoiceSettings)
    filename:str=Field(max_length=240)
    size:int=Field(gt=0,le=MAX_UPLOAD_SIZE_BYTES)
    title:str=Field(default='My video',max_length=240)
    language:str=Field(default='auto',pattern='^(auto|en|te|hi)$')
    transcription_model:str=Field(default='base',pattern='^(tiny|base|small)$')
    creation_mode:str=Field(default='long',pattern='^(long|short|longform)$')
    shorts_count:int=Field(default=5,ge=1,le=7)
    min_duration:float=Field(default=75,ge=5,le=600)
    max_duration:float=Field(default=90,ge=5,le=600)

def require_cloud():
    if not cloud_mode():raise HTTPException(409,'Cloud uploads are unavailable in local mode.')

def upload_record(id,db):
    record=db.query(UploadSession).filter(UploadSession.id==id).with_for_update().first()
    if not record:raise HTTPException(404,'Upload not found.')
    if record.status!='uploading':raise HTTPException(409,'Upload is not active.')
    if record.expires_at<datetime.utcnow():raise HTTPException(410,'Upload expired. Start a new upload.')
    return record

@router.post('/uploads/initialize')
def initialize_upload(payload:InitUpload,db=Depends(get_db)):
    require_cloud()
    declaration(payload.rights.model_dump())
    if payload.max_duration<payload.min_duration:raise HTTPException(422,"Maximum clip duration must follow minimum duration.")
    from app.branding_settings import validate_branding
    payload.branding=validate_branding(payload.branding,db)
    ext=Path(payload.filename).suffix.lower()
    if ext not in {'.mp4','.mov','.mkv','.webm','.m4v'}:raise HTTPException(422,'Unsupported video format.')
    owner=db.info['owner_id']
    storage.cleanup_expired_uploads(db)
    validate_settings(payload.voice_settings,db,owner)
    if db.bind.dialect.name == 'postgresql':
        from sqlalchemy import text
        db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:owner))"), {'owner':owner})
    recent=db.query(UploadSession).filter(UploadSession.created_at > datetime.utcnow()-timedelta(days=1)).count()
    if recent>=int(os.getenv('USER_DAILY_UPLOAD_LIMIT','10')):raise HTTPException(429,'Daily processing quota reached.')
    active=db.query(UploadSession).filter(UploadSession.status=='uploading',UploadSession.expires_at>datetime.utcnow()).count()
    if active>=3:raise HTTPException(429,'Finish or cancel an active upload before starting another.')
    used=storage.usage(owner)+db.query(func.coalesce(func.sum(UploadSession.file_size),0)).filter(UploadSession.status=='uploading',UploadSession.expires_at>datetime.utcnow()).scalar()
    if used+payload.size>int(os.getenv('USER_STORAGE_QUOTA_BYTES',str(10*1024**3))):raise HTTPException(413,'Your storage quota is full.')
    id=str(uuid.uuid4());project_id=str(uuid.uuid4());path=str(VIDEOS_DIR/f'{project_id}{ext}')
    key=storage.object_key(path,owner)
    result=storage.client().create_multipart_upload(Bucket=storage.bucket(),Key=key,ContentType='video/mp4')
    record=UploadSession(id=id,project_id=project_id,filename=payload.filename,file_size=payload.size,
        object_key=key,upload_id=result['UploadId'],local_path=path,settings_json=payload.model_dump_json(),
        status='uploading',expires_at=datetime.utcnow()+timedelta(hours=24))
    db.add(record);db.commit()
    return {'id':id,'part_size':PART_SIZE,'parts':math.ceil(payload.size/PART_SIZE),'expires_at':record.expires_at}

@router.get('/uploads/{id}/parts/{part}')
def sign_part(id:str,part:int,db=Depends(get_db)):
    require_cloud();record=upload_record(id,db)
    if part<1 or part>math.ceil(record.file_size/PART_SIZE):raise HTTPException(422,'Invalid part number.')
    return {'url':storage.client().generate_presigned_url('upload_part',Params={'Bucket':storage.bucket(),'Key':record.object_key,'UploadId':record.upload_id,'PartNumber':part,'ContentLength':min(PART_SIZE,record.file_size-(part-1)*PART_SIZE)},ExpiresIn=max(1,min(900,int((record.expires_at-datetime.utcnow()).total_seconds()))))}

def stored_parts(record):
    parts=[];marker=0
    while True:
        result=storage.client().list_parts(Bucket=storage.bucket(),Key=record.object_key,UploadId=record.upload_id,PartNumberMarker=marker)
        parts.extend(result.get('Parts',[]))
        if not result.get('IsTruncated'):break
        marker=result['NextPartNumberMarker']
    return parts

@router.get('/uploads/{id}')
def resume_upload(id:str,db=Depends(get_db)):
    require_cloud();record=upload_record(id,db)
    return {'id':id,'part_size':PART_SIZE,'parts':math.ceil(record.file_size/PART_SIZE),'completed_parts':[p['PartNumber'] for p in stored_parts(record)]}

@router.post('/uploads/{id}/complete')
def complete_upload(id:str,db=Depends(get_db)):
    require_cloud();record=upload_record(id,db)
    parts=stored_parts(record);expected=math.ceil(record.file_size/PART_SIZE)
    if len(parts)!=expected or sum(p['Size'] for p in parts)!=record.file_size or [p['PartNumber'] for p in parts]!=list(range(1,expected+1)):
        raise HTTPException(422,'Upload is incomplete or has an unexpected size.')
    if any(p['Size']!=PART_SIZE for p in parts[:-1]):raise HTTPException(422,'Unexpected upload part size.')
    storage.client().complete_multipart_upload(Bucket=storage.bucket(),Key=record.object_key,UploadId=record.upload_id,
        MultipartUpload={'Parts':[{'PartNumber':p['PartNumber'],'ETag':p['ETag']} for p in parts]})
    if storage.client().head_object(Bucket=storage.bucket(),Key=record.object_key)['ContentLength']!=record.file_size:
        raise HTTPException(422,'Uploaded file size validation failed.')
    import json
    settings=json.loads(record.settings_json)
    if settings.get('asset_form'):
        record.status='ready';db.commit();return {'upload_id':record.id,'status':'ready'}
    project=Project(id=record.project_id,title=settings['title'],source_filename=record.filename,source_path=record.local_path,
        branding_settings_json=json.dumps(settings.get('branding',{})),status='uploaded',creation_mode=settings.get('creation_mode','long'),progress=5,current_stage='Queued for cloud processing',language=settings['language'],
        min_duration=settings.get('min_duration',75),max_duration=settings.get('max_duration',90),transcription_model=settings['transcription_model'],target_shorts_count=settings['shorts_count'],voice_settings_json=json.dumps(settings.get('voice_settings',{'mode':'original'})))
    record_declaration(db,project,declaration(settings['rights']))
    db.add(project);record.status='completed';db.commit()
    from app.services.jobs import enqueue
    enqueue('project',project.id,db.info['owner_id'])
    return {'project_id':project.id}

@router.delete('/uploads/{id}')
def abort_upload(id:str,db=Depends(get_db)):
    require_cloud();record=upload_record(id,db)
    storage.client().abort_multipart_upload(Bucket=storage.bucket(),Key=record.object_key,UploadId=record.upload_id)
    record.status='cancelled';db.commit();return {'status':'cancelled'}

@router.get('/jobs')
def my_jobs(db=Depends(get_db)):
    return [{'id':j.id,'kind':j.kind,'target_id':j.target_id,'status':j.status,'attempts':j.attempts,'error':j.error,'created_at':j.created_at} for j in db.query(ProcessingJob).order_by(ProcessingJob.created_at.desc()).limit(100)]

@router.get('/account')
def account(db=Depends(get_db)):
    claims=principal.get() or {'sub':'local','email':'Local studio'}
    return {'user_id':claims['sub'],'email':claims['email'],'mode':'cloud' if cloud_mode() else 'local',
        'storage_bytes':storage.usage(claims['sub']) if cloud_mode() else sum(p.stat().st_size for p in __import__('app.config',fromlist=['STORAGE_DIR']).STORAGE_DIR.rglob('*') if p.is_file()),
        'quota_bytes':int(os.getenv('USER_STORAGE_QUOTA_BYTES',str(10*1024**3)))}

@router.get('/admin/status')
def admin_status(db=Depends(get_db)):
    claims=principal.get() or {}
    if not cloud_mode() or claims.get('sub') not in os.getenv('CREATOR_ADMIN_IDS','').split(','):
        raise HTTPException(403,'Administrator access required.')
    # Explicit global admin session, never reuse the tenant-scoped request session.
    from app.database import SessionLocal
    with SessionLocal() as global_db:
        return {'queued':global_db.query(ProcessingJob).filter(ProcessingJob.status=='queued').count(),
            'running':global_db.query(ProcessingJob).filter(ProcessingJob.status=='running').count(),
            'failed':global_db.query(ProcessingJob).filter(ProcessingJob.status=='failed').count(),
            'users_with_projects':global_db.query(Project.owner_id).distinct().count(),
            'disk_free_bytes':__import__('shutil').disk_usage(__import__('app.config',fromlist=['STORAGE_DIR']).STORAGE_DIR).free,
            'resources':__import__('app.services.resource_monitor',fromlist=['snapshot']).snapshot()}


@router.post('/projects/{project_id}/export-ticket')
def export_ticket(project_id:str,db=Depends(get_db)):
    project=db.query(Project).filter(Project.id==project_id).first()
    if not project:raise HTTPException(404,'Project not found.')
    if not cloud_mode():return {'download_url':f'/api/projects/{project_id}/export-zip'}
    from app.config import EXPORTS_DIR
    from app.services.video_engine import batch_zip_export
    clips=[c for c in project.clips if c.status=='rendered' and c.rendered_video_path]
    if not clips:raise HTTPException(409,'Render a Short before exporting.')
    for clip in clips:storage.ensure_local(clip.rendered_video_path,project.owner_id)
    path=EXPORTS_DIR/f'{project.id}_{uuid.uuid4().hex}.zip'
    try:
        batch_zip_export([c.rendered_video_path for c in clips],str(path),project.title)
        storage.publish(path,project.owner_id,'application/zip')
        return {'download_url':storage.signed_get(path,project.owner_id,f'{project.id}_Shorts.zip')}
    finally:path.unlink(missing_ok=True)

@router.post('/jobs/{job_id}/cancel')
def cancel_job(job_id:str,db=Depends(get_db)):
    job=db.query(ProcessingJob).filter(ProcessingJob.id==job_id).first()
    if not job:raise HTTPException(404,'Job not found.')
    if job.kind in ('voice_delete','media_delete','account_delete'):raise HTTPException(409,'Deletion jobs cannot be cancelled after their owner has confirmed removal.')
    if job.status not in ('queued','running'):raise HTTPException(409,'This job is no longer cancellable.')
    immediate=job.status=='queued';job.status='cancelled' if immediate else 'cancel_requested'
    if immediate:
        from app.services.processes import set_target_cancelled
        set_target_cancelled(db,job)
    db.commit();return {'status':job.status,'message':'Running model stages may finish before cooperative cancellation takes effect.'}
