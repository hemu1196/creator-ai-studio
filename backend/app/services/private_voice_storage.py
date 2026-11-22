"""Authenticated encryption for references. Nothing here is mounted by StaticFiles."""
import os
import threading
from pathlib import Path
from functools import lru_cache
from cryptography.fernet import Fernet
from app.config import BASE_DIR
from app.security import cloud_mode

PRIVATE_DIR=Path(os.getenv('CREATOR_PRIVATE_DIR',str(BASE_DIR/'private-data')))
_lock=threading.Lock()

@lru_cache(maxsize=1)
def cipher():
    key=os.getenv('VOICE_ENCRYPTION_KEY')
    if not key:
        if cloud_mode():raise RuntimeError('VOICE_ENCRYPTION_KEY is required before enrolling cloud voices.')
        directory=PRIVATE_DIR/'keys';directory.mkdir(parents=True,exist_ok=True,mode=0o700)
        path=directory/'voice.key'
        with _lock:
            if not path.exists():
                fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
                with os.fdopen(fd,'wb') as f:f.write(Fernet.generate_key())
            key=path.read_bytes()
    return Fernet(key.encode() if isinstance(key,str) else key)

def store(profile_id,kind,data,owner):
    # IDs are generated server-side; no client filename participates in private paths.
    directory=PRIVATE_DIR/'voices'/profile_id;directory.mkdir(parents=True,exist_ok=True,mode=0o700)
    path=directory/(kind+'.enc')
    payload=cipher().encrypt(data)
    fd=os.open(path,os.O_CREAT|os.O_TRUNC|os.O_WRONLY,0o600)
    with os.fdopen(fd,'wb') as f:f.write(payload)
    if cloud_mode():
        from app.services.object_storage import voice_client,voice_bucket,usage
        from app.database import SessionLocal
        from sqlalchemy import text
        with SessionLocal() as db:
            if db.bind.dialect.name=='postgresql':
                db.execute(text('SELECT pg_advisory_xact_lock(hashtext(:owner))'),{'owner':owner})
            if usage(owner,voice=True)+len(payload)>int(os.getenv('USER_VOICE_STORAGE_QUOTA_BYTES',str(1024**3))):
                path.unlink(missing_ok=True)
                raise ValueError('Private voice storage quota exceeded.')
            voice_client().put_object(Bucket=voice_bucket(),Key=f'voices/{owner}/{profile_id}/{kind}.enc',Body=payload,ContentType='application/octet-stream')
            db.commit()
    return str(path)

def read(path,profile_id,kind,owner):
    target=Path(path).resolve();target.relative_to(PRIVATE_DIR.resolve())
    if target.exists():payload=target.read_bytes()
    elif cloud_mode():
        from app.services.object_storage import voice_client,voice_bucket
        result=voice_client().get_object(Bucket=voice_bucket(),Key=f'voices/{owner}/{profile_id}/{kind}.enc')
        try:payload=result['Body'].read()
        finally:result['Body'].close()
    else:raise FileNotFoundError('Private recording is unavailable.')
    return cipher().decrypt(payload)

def remove(profile):
    errors=[]
    for kind,path in [('reference',profile.reference_path),('challenge',profile.challenge_audio_path)]:
        if path:
            target=Path(path).resolve();target.relative_to(PRIVATE_DIR.resolve());target.unlink(missing_ok=True)
        if cloud_mode():
            try:
                from app.services.object_storage import delete_key
                delete_key(f'voices/{profile.owner_id}/{profile.id}/{kind}.enc',voice=True)
            except Exception as exc:errors.append(exc)
    if errors:raise RuntimeError('Private object deletion is pending; consent remains revoked.') from errors[0]


from contextlib import contextmanager
@contextmanager
def private_workspace():
    """A held OS lock prevents crash cleanup from touching a live decrypted workspace."""
    import tempfile,fcntl
    PRIVATE_DIR.mkdir(parents=True,exist_ok=True,mode=0o700)
    with tempfile.TemporaryDirectory(prefix='voice-work-',dir=PRIVATE_DIR) as directory:
        path=Path(directory)/'.lease'
        fd=os.open(path,os.O_CREAT|os.O_RDWR,0o600)
        with os.fdopen(fd,'a+') as lease:
            fcntl.flock(lease,fcntl.LOCK_EX)
            yield directory

def cleanup_workspaces():
    import time,fcntl,shutil
    if not PRIVATE_DIR.exists():return
    for directory in PRIVATE_DIR.glob('voice-work-*'):
        if directory.is_symlink() or not directory.is_dir() or time.time()-directory.stat().st_mtime<3600:continue
        lease_path=directory/'.lease'
        if not lease_path.exists():continue
        with lease_path.open('a+') as lease:
            try:fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:continue
            shutil.rmtree(directory)
