"""Private S3/R2 objects; clients receive only short-lived signed operations."""
import os
from functools import lru_cache
from pathlib import Path
import boto3
from botocore.config import Config
from app.config import STORAGE_DIR

@lru_cache(maxsize=1)
def client():
    return boto3.client('s3', endpoint_url=os.environ['S3_ENDPOINT_URL'],
        aws_access_key_id=os.environ['S3_ACCESS_KEY_ID'],aws_secret_access_key=os.environ['S3_SECRET_ACCESS_KEY'],
        region_name=os.getenv('S3_REGION','auto'),config=Config(signature_version='s3v4'))

def bucket():return os.environ['S3_BUCKET']
def object_key(path, owner):
    relative=Path(path).resolve().relative_to(STORAGE_DIR.resolve()).as_posix()
    if not owner:raise ValueError('Private objects require an owner')
    return f'users/{owner}/{relative}'

def signed_get(path,owner,filename=None):
    params={'Bucket':bucket(),'Key':object_key(path,owner)}
    if filename:
        from urllib.parse import quote
        params['ResponseContentDisposition']="attachment; filename*=UTF-8''"+quote(filename)
    return client().generate_presigned_url('get_object',Params=params,ExpiresIn=900)

def publish(path,owner,content_type):
    from app.database import SessionLocal
    from app.models import UploadSession
    from sqlalchemy import text, func
    from datetime import datetime
    with SessionLocal() as db:
        if db.bind.dialect.name == 'postgresql':
            db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:owner))"), {'owner':owner})
        reserved=db.query(func.coalesce(func.sum(UploadSession.file_size),0)).filter(UploadSession.owner_id==owner,
            UploadSession.status=='uploading',UploadSession.expires_at>datetime.utcnow()).scalar()
        # Count all private objects, including rendered outputs and ZIPs, not only originals.
        if usage(owner)+reserved+Path(path).stat().st_size>int(os.getenv('USER_STORAGE_QUOTA_BYTES',str(10*1024**3))):
            raise ValueError('Account storage quota exceeded. Remove an old project before exporting more media.')
        client().upload_file(str(path),bucket(),object_key(path,owner),ExtraArgs={'ContentType':content_type})
        db.commit()

def ensure_local(path,owner):
    target=Path(path)
    target.resolve().relative_to(STORAGE_DIR.resolve())
    if not target.is_file():
        import shutil,uuid
        size=client().head_object(Bucket=bucket(),Key=object_key(path,owner))['ContentLength']
        target.parent.mkdir(parents=True,exist_ok=True)
        reserve=int(os.getenv('EXPORT_MIN_FREE_BYTES',str(2*1024**3)))
        if shutil.disk_usage(target.parent).free<size+reserve:raise ValueError('Insufficient worker disk to stage this media safely.')
        part=target.with_name(target.name+'.'+uuid.uuid4().hex+'.download')
        try:
            client().download_file(bucket(),object_key(path,owner),str(part))
            if part.stat().st_size!=size:raise ValueError('Downloaded media size mismatch.')
            part.replace(target)
        finally:part.unlink(missing_ok=True)
    return str(target)


def usage(owner):
    total=0
    pages=client().get_paginator('list_objects_v2').paginate(Bucket=bucket(),Prefix=f'users/{owner}/')
    for page in pages:
        total+=sum(item['Size'] for item in page.get('Contents',[]))
    return total


def remove_project_objects(project):
    """Called only after the owning account explicitly deletes an idle project."""
    paths=[project.source_path]
    for clip in project.clips:
        paths.extend([clip.rendered_video_path,clip.thumbnail_path,clip.preview_video_path])
    from app.config import AUDIO_DIR
    paths.append(str(AUDIO_DIR/f'{project.id}.wav'))
    for path in set(filter(None,paths)):
        client().delete_object(Bucket=bucket(),Key=object_key(path,project.owner_id))
    prefix=f'users/{project.owner_id}/exports/{project.id}_'
    for page in client().get_paginator('list_objects_v2').paginate(Bucket=bucket(),Prefix=prefix):
        for item in page.get('Contents',[]):
            client().delete_object(Bucket=bucket(),Key=item['Key'])
    for path in set(filter(None,paths)):
        target=Path(path).resolve()
        target.relative_to(STORAGE_DIR.resolve())
        target.unlink(missing_ok=True)
