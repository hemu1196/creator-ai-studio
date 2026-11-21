"""Retryable explicit deletion and timed media expiration; private voice references are separate."""
import os,threading,json
from datetime import datetime,timedelta
from pathlib import Path
from fastapi import APIRouter,Depends,HTTPException
from app.database import get_db,SessionLocal
from app.models import Project,Clip,ProcessingJob
from app.v6_models import MediaDeletion,RightsAsset
from app.voice_models import NarrationAsset
from app.config import STORAGE_DIR,AUDIO_DIR,RENDERS_DIR,THUMBNAILS_DIR,EXPORTS_DIR
from app.security import cloud_mode
from app.voice_api import owner
router=APIRouter(prefix='/api')
lock=threading.RLock()
_last_orphan_multipart=0

def active(db,p):
    targets=[p.id]+[c.id for c in p.clips]+[a.id for a in db.query(NarrationAsset).filter(NarrationAsset.project_id==p.id)]
    return p.status in ('uploaded','processing') or any(c.status=='rendering' for c in p.clips) or db.query(ProcessingJob).filter(ProcessingJob.target_id.in_(targets),ProcessingJob.status.in_(['queued','running','cancel_requested'])).first() is not None

def lock_project(db,id):
    if db.bind.dialect.name=='postgresql':
        from sqlalchemy import text
        db.execute(text('SELECT pg_advisory_xact_lock(hashtext(:target))'),{'target':'project:'+id})

def request_deletion(db,p,scope,reason='deleted'):
    lock_project(db,p.id)
    if scope not in ('original','generated','zip','all','project'):raise HTTPException(422,'Unknown deletion scope.')
    if active(db,p):raise HTTPException(409,'Finish or cancel active jobs before deleting their media.')
    existing=db.query(MediaDeletion).filter(MediaDeletion.project_id==p.id,MediaDeletion.status=='pending').first()
    if existing:return existing.id
    request=MediaDeletion(owner_id=p.owner_id,project_id=p.id,scope=scope,reason=reason)
    db.add(request);p.deletion_pending=True;db.commit()
    return request.id

def _remove(path,p):
    target=Path(path).resolve();target.relative_to(STORAGE_DIR.resolve())
    if cloud_mode():
        from app.services.object_storage import delete_key,object_key
        delete_key(object_key(target,p.owner_id))
    target.unlink(missing_ok=True)

def matching_paths(directory,prefix,p):
    paths=set(str(path) for path in directory.glob(prefix+'*') if path.is_file())
    if cloud_mode():
        from app.services.object_storage import objects
        keyprefix=f'users/{p.owner_id}/{directory.relative_to(STORAGE_DIR).as_posix()}/{prefix}'
        for item in objects(keyprefix):paths.add(str(STORAGE_DIR/Path(item['Key']).relative_to('users/'+p.owner_id)))
    return paths

def run_delete(id):
    with lock,SessionLocal() as db:
        request=db.get(MediaDeletion,id)
        if not request or request.status=='completed':return
        p=db.get(Project,request.project_id)
        if not p:request.status='completed';db.commit();return
        try:
            lock_project(db,p.id)
            if active(db,p):raise ValueError('Deletion deferred while media is in use.')
            scope=request.scope;paths=set()
            if scope in ('original','all','project'):
                paths.update(filter(None,[p.source_path,str(AUDIO_DIR/(p.id+'.wav'))]))
                if p.narration_asset_id:
                    a=db.get(NarrationAsset,p.narration_asset_id)
                    if a and a.file_path:paths.add(a.file_path)
            if scope in ('generated','all','project'):
                for c in p.clips:
                    paths.update(filter(None,[c.rendered_video_path,c.preview_video_path,c.thumbnail_path]))
                    paths.update(matching_paths(RENDERS_DIR,c.id,p));paths.update(matching_paths(THUMBNAILS_DIR,c.id,p))
            if scope in ('zip','generated','all','project'):paths.update(matching_paths(EXPORTS_DIR,p.id,p))
            if scope in ('all','project'):
                for a in db.query(NarrationAsset).filter(NarrationAsset.project_id==p.id):
                    if a.file_path:paths.add(a.file_path)
                for a in db.query(RightsAsset).filter(RightsAsset.project_id==p.id):
                    if a.media_path:paths.add(a.media_path)
                    if scope=='project' and a.document_path:paths.add(a.document_path)
            for path in paths:_remove(path,p)
            now=datetime.utcnow()
            if scope in ('original','all','project'):p.source_deleted_at=now
            if scope in ('generated','all','project'):
                p.exports_deleted_at=now
                for c in p.clips:c.rendered_video_path=None;c.preview_video_path=None;c.thumbnail_path=None;c.status='suggested'
            if scope in ('all','project'):
                for a in db.query(NarrationAsset).filter(NarrationAsset.project_id==p.id):a.file_path=None;a.status='deleted'
                for a in db.query(RightsAsset).filter(RightsAsset.project_id==p.id):a.media_path=None
            p.media_state='media_'+request.reason if scope in ('all','project') else 'source_'+request.reason if scope=='original' else 'exports_'+request.reason if scope=='generated' else 'zip_deleted'
            p.deletion_pending=False;request.status='completed';request.error=None
            if scope=='project':
                db.query(RightsAsset).filter(RightsAsset.project_id==p.id).delete(synchronize_session=False)
                db.query(NarrationAsset).filter(NarrationAsset.project_id==p.id).delete(synchronize_session=False)
                db.delete(p)
            db.commit()
        except Exception as exc:
            db.rollback();request=db.get(MediaDeletion,id);request.error=str(exc)[:500];db.commit()

def dispatch_delete(id):
    if cloud_mode():
        from app.services.jobs import enqueue
        return enqueue('media_delete',id,owner())
    from app.services.background_worker import executor
    executor.submit(run_delete,id)

@router.post('/projects/{id}/media-delete')
def delete_media(id:str,payload:dict,db=Depends(get_db)):
    if payload.get('confirm') is not True:raise HTTPException(422,'Confirm irreversible media deletion first.')
    p=db.query(Project).filter(Project.id==id).first()
    if not p:raise HTTPException(404,'Project not found.')
    with lock:request=request_deletion(db,p,payload.get('scope','all'))
    dispatch_delete(request);return {'id':request,'status':'pending','message':'Deletion requested. Saved voice profiles, account preferences and unrelated projects remain.'}

@router.get('/media-deletions/{id}')
def deletion_status(id:str,db=Depends(get_db)):
    record=db.query(MediaDeletion).filter(MediaDeletion.id==id).first()
    if not record:raise HTTPException(404,'Deletion request not found.')
    return {'id':id,'status':record.status,'error':record.error}

@router.post('/projects/{id}/retention')
def retain(id:str,payload:dict,db=Depends(get_db)):
    p=db.query(Project).filter(Project.id==id).first()
    if not p:raise HTTPException(404,'Project not found.')
    days=payload.get('days',3)
    if not isinstance(days,int) or not 1<=days<=int(os.getenv('MAX_RETENTION_DAYS','30')):raise HTTPException(422,'Invalid retention extension.')
    if p.source_deleted_at or p.exports_deleted_at:raise HTTPException(409,'Deleted media cannot be restored by extending retention.')
    if cloud_mode():
        from app.services.object_storage import usage
        if usage(p.owner_id)>int(os.getenv('USER_STORAGE_QUOTA_BYTES',str(10*1024**3))):raise HTTPException(413,'Storage quota exceeded.')
    p.retain_until=datetime.utcnow()+timedelta(days=days);db.commit();return {'retain_until':p.retain_until}

def sweep():
    global _last_orphan_multipart
    from app.services.private_voice_storage import cleanup_workspaces
    cleanup_workspaces()
    if cloud_mode():
        from app.services.object_storage import cleanup_expired_uploads
        with SessionLocal() as upload_db:
            cleanup_expired_uploads(upload_db)
            from app.services.orphan_cleanup import cleanup_orphan_multipart
            import time
            if time.time()-_last_orphan_multipart>=int(os.getenv('ORPHAN_MULTIPART_SWEEP_SECONDS','3600')):
                cleanup_orphan_multipart(upload_db);_last_orphan_multipart=time.time()
    now=datetime.utcnow()
    with SessionLocal() as db:
        for p in db.query(Project).filter((Project.completed_at.is_not(None)) | Project.status.in_(['failed','cancelled'])).all() if os.getenv('MEDIA_EXPIRATION_ENABLED','true' if cloud_mode() else 'false')=='true' else []:
            if p.deletion_pending or (p.retain_until and p.retain_until>now) or active(db,p):continue
            age=(now-(p.completed_at or p.updated_at or p.created_at)).total_seconds()/3600
            failed_scope='all' if p.status in ('failed','cancelled') and age>=float(os.getenv('FAILED_RETENTION_HOURS','72')) and not p.source_deleted_at else None
            scope='all' if age>=float(os.getenv('GENERATED_RETENTION_HOURS','72')) and not p.exports_deleted_at else 'original' if age>=float(os.getenv('ORIGINAL_RETENTION_HOURS','24')) and not p.source_deleted_at else None
            if p.status in ('failed','cancelled'):scope=failed_scope
            if scope:
                try:id=request_deletion(db,p,scope,'expired')
                except HTTPException:continue
                run_delete(id)
        pending=[r.id for r in db.query(MediaDeletion).filter(MediaDeletion.status=='pending').all()]
    for id in pending:run_delete(id)
    from app.services.orphan_cleanup import cleanup_orphans
    from app.services.resource_monitor import write_signal
    import time
    with SessionLocal() as orphan_db:
        removed=cleanup_orphans(orphan_db) if cloud_mode() and os.getenv('ORPHAN_CLEANUP_ENABLED','true')=='true' else 0
        failures=orphan_db.query(MediaDeletion).filter(MediaDeletion.status=='pending',MediaDeletion.error.is_not(None)).count()
    write_signal('cleanup-status.json',{'at':time.time(),'ok':failures==0,'orphans_removed':removed,'deletion_errors':failures})

def main():
    import time
    from app.main import app
    from app.services.resource_monitor import write_signal
    import logging
    while True:
        try:sweep()
        except Exception as exc:
            write_signal('cleanup-status.json',{'at':time.time(),'ok':False})
            logging.getLogger(__name__).error('Cleanup failed (%s); retrying.',type(exc).__name__)
        time.sleep(60)
if __name__=='__main__':main()
