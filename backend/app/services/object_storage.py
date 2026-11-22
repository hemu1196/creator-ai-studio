"""Private S3/R2 objects; clients receive only short-lived signed operations."""
import os
from functools import lru_cache
from pathlib import Path
import boto3
from botocore.config import Config
from app.config import STORAGE_DIR

def settings(voice=False):
    """Voice overrides are optional for legacy R2; credentials must be a complete pair."""
    from urllib.parse import urlsplit
    prefix='S3_VOICE_' if voice else 'S3_'
    def value(name,default=None):
        return os.getenv(prefix+name) or (os.getenv('S3_'+name,default) if voice else default)
    specific=[os.getenv('S3_VOICE_'+n) for n in ('ACCESS_KEY_ID','SECRET_ACCESS_KEY')]
    if voice and any(specific) and not all(specific):
        raise ValueError('Set both S3_VOICE_ACCESS_KEY_ID and S3_VOICE_SECRET_ACCESS_KEY.')
    endpoint=value('ENDPOINT_URL');parsed=urlsplit(endpoint or '')
    if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ('','/'):
        raise ValueError(prefix+'ENDPOINT_URL must be an HTTPS service endpoint without a bucket or credentials.')
    b2=parsed.hostname.endswith('.backblazeb2.com')
    region=value('REGION','auto')
    if b2 and (region=='auto' or parsed.hostname!='s3.'+region+'.backblazeb2.com'):
        raise ValueError(prefix+'REGION must match the Backblaze S3 endpoint region.')
    key=value('ACCESS_KEY_ID');secret=value('SECRET_ACCESS_KEY')
    if not key or not secret:raise ValueError(prefix+'ACCESS_KEY_ID and SECRET_ACCESS_KEY are required.')
    name=os.getenv('S3_VOICE_BUCKET') if voice else os.getenv('S3_BUCKET')
    if not name:raise ValueError(prefix+'BUCKET is required.')
    return dict(endpoint_url=endpoint,region_name=region,aws_access_key_id=key,aws_secret_access_key=secret,bucket=name,b2=b2)


def _make_client(voice=False):
    options=settings(voice);options.pop('bucket');options.pop('b2')
    # Avoid optional AWS streaming checksum trailers unsupported by some S3 providers.
    return boto3.client('s3',**options,config=Config(signature_version='s3v4',
        s3={'addressing_style':'path'},request_checksum_calculation='when_required',
        response_checksum_validation='when_required',connect_timeout=10,read_timeout=120,
        retries={'mode':'standard','max_attempts':3}))

@lru_cache(maxsize=1)
def client():return _make_client()

@lru_cache(maxsize=1)
def voice_client():return _make_client(True)

def bucket():return os.environ['S3_BUCKET']
def voice_bucket():return os.environ['S3_VOICE_BUCKET']

def objects(prefix,voice=False):
    """Include hidden versions on B2: they still consume storage and contain private data."""
    c=voice_client() if voice else client();b=voice_bucket() if voice else bucket()
    versioned=settings(voice)['b2']
    operation='list_object_versions' if versioned else 'list_objects_v2'
    for page in c.get_paginator(operation).paginate(Bucket=b,Prefix=prefix):
        for field in (('Versions','DeleteMarkers') if versioned else ('Contents',)):
            yield from page.get(field,[])

def delete_key(key,voice=False):
    c=voice_client() if voice else client();b=voice_bucket() if voice else bucket()
    if settings(voice)['b2']:
        for item in list(objects(key,voice)):
            if item['Key']==key:c.delete_object(Bucket=b,Key=key,VersionId=item['VersionId'])
    else:c.delete_object(Bucket=b,Key=key)

def delete_prefix(prefix,voice=False):
    # Each operation carries a version ID; do not silently hide encrypted recordings.
    c=voice_client() if voice else client();b=voice_bucket() if voice else bucket()
    for item in list(objects(prefix,voice)):
        params={'Bucket':b,'Key':item['Key']}
        if 'VersionId' in item:params['VersionId']=item['VersionId']
        c.delete_object(**params)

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


def usage(owner,voice=False):
    if not owner:raise ValueError('Private objects require an owner')
    return sum(item.get('Size',0) for item in objects(f'voices/{owner}/' if voice else f'users/{owner}/',voice))


def remove_project_objects(project):
    """Called only after the owning account explicitly deletes an idle project."""
    paths=[project.source_path]
    for clip in project.clips:
        paths.extend([clip.rendered_video_path,clip.thumbnail_path,clip.preview_video_path])
    from app.config import AUDIO_DIR
    paths.append(str(AUDIO_DIR/f'{project.id}.wav'))
    for path in set(filter(None,paths)):
        delete_key(object_key(path,project.owner_id))
    prefix=f'users/{project.owner_id}/exports/{project.id}_'
    delete_prefix(prefix)
    for path in set(filter(None,paths)):
        target=Path(path).resolve()
        target.relative_to(STORAGE_DIR.resolve())
        target.unlink(missing_ok=True)


def cleanup_expired_uploads(db):
    """Abort only expired application-owned multipart sessions, never arbitrary bucket uploads."""
    from datetime import datetime
    from app.models import UploadSession
    import json
    ids=[row[0] for row in db.query(UploadSession.id).filter(UploadSession.status.in_(['uploading','ready','consuming']),UploadSession.expires_at<datetime.utcnow()).all()]
    for id in ids:
        record=db.query(UploadSession).filter(UploadSession.id==id,UploadSession.status.in_(['uploading','ready','consuming']),UploadSession.expires_at<datetime.utcnow()).populate_existing().with_for_update(skip_locked=True).first()
        if not record:continue
        metadata=json.loads(record.settings_json or '{}')
        if record.status=='uploading':abort_session(record)
        from app.models import Project
        abandoned_source=not metadata.get('asset_form') and not db.query(Project).filter(Project.id==record.project_id).first()
        if metadata.get('asset_form') or abandoned_source:
            # CompleteMultipartUpload may succeed immediately before an API/DB crash.
            # Retain any source referenced by a committed project, erase only its abandoned session.
            delete_key(record.object_key)
            target=Path(record.local_path).resolve();target.relative_to(STORAGE_DIR.resolve());target.unlink(missing_ok=True)
        metadata.pop('wrapped_key',None);metadata.pop('nonce',None)
        record.settings_json=json.dumps(metadata)
        record.status='expired'
        db.commit()

def abort_session(record):
    from botocore.exceptions import ClientError
    try:
        client().abort_multipart_upload(Bucket=bucket(),Key=record.object_key,UploadId=record.upload_id)
    except ClientError as exc:
        if exc.response['Error']['Code']!='NoSuchUpload':raise
