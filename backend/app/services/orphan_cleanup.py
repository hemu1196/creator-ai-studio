"""Conservative orphan cleanup: UUID-managed files only, references and live jobs protected."""
import os,re,time
from pathlib import Path
from app.config import STORAGE_DIR,TEMP_DIR
from app.models import Project,Clip,WatermarkAsset,BrandKit,UploadSession,ProcessingJob
from app.voice_models import NarrationAsset
from app.v6_models import RightsAsset

UUID_NAME=re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(?:[._-]|$)',re.I)

def cleanup_orphans(db):
    # Rendering and synthesis can create intermediates absent from ORM path columns.
    if db.query(ProcessingJob).filter(ProcessingJob.status.in_(['running','cancel_requested']),ProcessingJob.lease_until>__import__('datetime').datetime.utcnow()).first():return 0
    if db.query(Project).filter(Project.status.in_(['uploaded','processing'])).first():return 0
    refs=set()
    for model,columns in [(Project,['source_path']),(Clip,['rendered_video_path','preview_video_path','thumbnail_path']),(WatermarkAsset,['file_path']),(BrandKit,['logo_path']),(NarrationAsset,['file_path']),(RightsAsset,['media_path','document_path']),(UploadSession,['local_path'])]:
        for row in db.query(model):
            if model is UploadSession and row.status not in ('uploading','ready','consuming'):continue
            for field in columns:
                value=getattr(row,field,None)
                if value:refs.add(Path(value).resolve())
            if model is Project:refs.add((STORAGE_DIR/'audio'/(row.id+'.wav')).resolve())
    cutoff=time.time()-max(3600,int(os.getenv('ORPHAN_GRACE_HOURS','24'))*3600);removed=0
    for folder in ['videos','audio','renders','thumbnails','exports','rights','watermarks','transcripts','temp']:
        base=STORAGE_DIR/folder
        if not base.exists():continue
        for path in base.rglob('*'):
            if path.is_symlink() or not path.is_file() or not UUID_NAME.match(path.name):continue
            if path.suffix.lower() in ('.db','.sqlite','.sqlite3','.key','.pem'):continue
            target=path.resolve()
            try:target.relative_to(STORAGE_DIR.resolve())
            except ValueError:continue
            try:
                if target in refs or path.stat().st_mtime>=cutoff:continue
                path.unlink(missing_ok=True);removed+=1
            except FileNotFoundError:continue
    return removed


def cleanup_orphan_multipart(db):
    """Only expired source/staging uploads created before an UploadSession was committed."""
    from datetime import datetime,timedelta,timezone
    from app.services.object_storage import client,bucket
    cutoff=datetime.now(timezone.utc)-timedelta(hours=max(24,int(os.getenv('ORPHAN_GRACE_HOURS','24'))))
    pattern=re.compile(r'^users/[^/]+/(?:videos/[0-9a-f-]{36}\.(?:mp4|mov|mkv|webm|m4v)|temp/form-assets/[0-9a-f-]{36})$',re.I)
    removed=0
    for page in client().get_paginator('list_multipart_uploads').paginate(Bucket=bucket(),Prefix='users/'):
        uploads=page.get('Uploads',[])
        ids=[item['UploadId'] for item in uploads]
        tracked={row[0] for row in db.query(UploadSession.upload_id).filter(UploadSession.upload_id.in_(ids))} if ids else set()
        for item in uploads:
            initiated=item.get('Initiated')
            if not initiated or item['UploadId'] in tracked or not pattern.fullmatch(item['Key']):continue
            if initiated.replace(tzinfo=initiated.tzinfo or timezone.utc)>=cutoff:continue
            client().abort_multipart_upload(Bucket=bucket(),Key=item['Key'],UploadId=item['UploadId']);removed+=1
    return removed
