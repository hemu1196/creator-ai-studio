"""Durable DB queue with atomic claims, lease heartbeats, bounded retries and crash recovery."""
import os
import time
import uuid
import threading
from datetime import datetime, timedelta
from sqlalchemy import or_, update
from app.database import SessionLocal
from app.models import ProcessingJob
from app import voice_models,v6_models

LEASE_SECONDS=120

def enqueue(kind, target_id, owner_id=None):
    with SessionLocal() as db:
        if kind in ('project','render','creation'):
            from app.models import Project,Clip
            item=db.get(Clip,target_id) if kind=='render' else db.get(Project,target_id)
            project=item.project if kind=='render' and item else item
            if project:
                from app.media_lifecycle import lock_project
                lock_project(db,project.id)
                db.refresh(project)
                if project.deletion_pending or project.source_deleted_at:raise ValueError('Project media is unavailable or deletion is pending.')
                from app.security import cloud_mode
                if not cloud_mode():
                    from pathlib import Path
                    from app.services.local_storage import require_space,processing_estimate
                    source=Path(project.source_path)
                    duration=item.duration if kind=='render' else project.duration
                    if not duration and source.exists() and source.suffix.lower() not in ('.png','.jpg','.jpeg','.webp'):
                        from app.services.video_engine import ffprobe_metadata
                        duration=ffprobe_metadata(str(source))['duration']
                    if kind=='creation' and project.narration_asset_id:
                        from app.voice_models import NarrationAsset
                        narration=db.get(NarrationAsset,project.narration_asset_id)
                        if narration:duration=narration.duration
                    try:require_space(processing_estimate(duration or 180,source.stat().st_size if source.exists() else 0))
                    except ValueError as exc:
                        from fastapi import HTTPException
                        raise HTTPException(507,str(exc)) from exc

        if db.bind.dialect.name == 'postgresql':
            from sqlalchemy import text
            db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:target))"), {'target':kind+':'+target_id})
        existing=db.query(ProcessingJob).filter(ProcessingJob.kind==kind,ProcessingJob.target_id==target_id,
            ProcessingJob.status.in_(['queued','running'])).first()
        if existing:return existing.id
        job=ProcessingJob(kind=kind,target_id=target_id,owner_id=owner_id,status='queued')
        db.add(job);db.commit();return job.id

def claim(worker_id):
    with SessionLocal() as db:
        now=datetime.utcnow()
        kinds=os.getenv("CREATOR_WORKER_KINDS","project,render,creation,voice_enroll,voice_synthesis,voice_delete,media_delete,account_delete").split(",")
        candidates=db.query(ProcessingJob).filter(ProcessingJob.kind.in_(kinds),ProcessingJob.attempts<3,
            or_(ProcessingJob.status=='queued', (ProcessingJob.status=='running') & (ProcessingJob.lease_until<now))).order_by(ProcessingJob.created_at).limit(20).all()
        for job in candidates:
            if job.owner_id:
                if db.bind.dialect.name=='postgresql':
                    from sqlalchemy import text
                    db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:owner))"),{'owner':'worker:'+job.owner_id})
                running=db.query(ProcessingJob).filter(ProcessingJob.owner_id==job.owner_id,ProcessingJob.id!=job.id,ProcessingJob.status.in_(['running','cancel_requested']),ProcessingJob.lease_until>=now).count()
                if running>=int(os.getenv('USER_MAX_CONCURRENT_JOBS','1')):db.commit();continue
            count=db.execute(update(ProcessingJob).where(ProcessingJob.id==job.id,ProcessingJob.attempts==job.attempts,
                or_(ProcessingJob.status=='queued',(ProcessingJob.status=='running') & (ProcessingJob.lease_until<now))).values(
                status='running',worker_id=worker_id,lease_until=now+timedelta(seconds=LEASE_SECONDS),attempts=job.attempts+1)).rowcount
            db.commit()
            if count:return job.id
        from app.services.processes import set_target_cancelled
        for abandoned in db.query(ProcessingJob).filter(ProcessingJob.status=='cancel_requested',ProcessingJob.lease_until<now).all():
            abandoned.status='cancelled';abandoned.lease_until=None;set_target_cancelled(db,abandoned)
        # Exhausted jobs must not remain stuck in running state after a crash.
        from app.services.processes import set_target_failed
        for abandoned in db.query(ProcessingJob).filter(ProcessingJob.status=='running',ProcessingJob.lease_until<now,ProcessingJob.attempts>=3).all():
            abandoned.status='failed';abandoned.error='Worker lease expired after maximum retry attempts.';abandoned.lease_until=None
            set_target_failed(db,abandoned)
        db.commit()
    return None

def heartbeat(job_id,worker_id,stop):
    while not stop.wait(20):
        from app.services.resource_monitor import worker_signal
        worker_signal(worker_id)
        with SessionLocal() as db:
            db.execute(update(ProcessingJob).where(ProcessingJob.id==job_id,ProcessingJob.worker_id==worker_id,
                ProcessingJob.status.in_(['running','cancel_requested'])).values(lease_until=datetime.utcnow()+timedelta(seconds=LEASE_SECONDS)))
            db.commit()

def execute(job_id, worker_id):
    from app.models import Project,Clip
    from app.services.background_worker import run_project_pipeline,run_clip_render
    from app.services.processes import current_job,check_cancel,JobCancelled,set_target_cancelled
    context=current_job.set(job_id)
    stop=threading.Event();thread=threading.Thread(target=heartbeat,args=(job_id,worker_id,stop),daemon=True);thread.start()
    try:
        check_cancel()
        with SessionLocal() as db:
            job=db.get(ProcessingJob,job_id);kind,target=job.kind,job.target_id
        if kind=='account_delete':
            from app.account_deletion import run_delete
            run_delete(target)
        elif kind=='media_delete':
            from app.media_lifecycle import run_delete
            run_delete(target)
        elif kind=='project':run_project_pipeline(target)
        elif kind=='render':run_clip_render(target)
        elif kind in ('voice_enroll','voice_synthesis','voice_delete','creation'):
            from app.services.voice_worker import run_enrollment,run_synthesis,run_delete
            from app.services.creation_worker import run_creation
            {'voice_enroll':run_enrollment,'voice_synthesis':run_synthesis,'voice_delete':run_delete,'creation':run_creation}[kind](target)
        else:raise ValueError('Unknown job type')
        with SessionLocal() as db:
            check_cancel()
            from app.voice_models import VoiceProfile,NarrationAsset
            from app.v6_models import MediaDeletion,AccountDeletion
            model = AccountDeletion if kind=='account_delete' else MediaDeletion if kind=='media_delete' else Project if kind in ('project','creation') else Clip if kind=='render' else NarrationAsset if kind=='voice_synthesis' else VoiceProfile
            result=db.get(model,target)
            successful={'account_delete':{'completed','awaiting_identity_deletion'},'media_delete':{'completed'},'project':{'completed'},'creation':{'completed'},'render':{'rendered'},'voice_enroll':{'pending_review'},'voice_synthesis':{'ready'},'voice_delete':{'deleted'}}
            if not result or result.status not in successful[kind]:raise RuntimeError(getattr(result,'error_message',None) or getattr(result,'error',None) or 'Processing did not reach a verified final state; inspect the target error.')
            db.execute(update(ProcessingJob).where(ProcessingJob.id==job_id,ProcessingJob.worker_id==worker_id).values(status='completed',lease_until=None,error=None));db.commit()
    except JobCancelled:
        with SessionLocal() as db:
            job=db.get(ProcessingJob,job_id)
            if job:
                job.status='cancelled';job.lease_until=None;job.error=None;set_target_cancelled(db,job);db.commit()
    except Exception as exc:
        with SessionLocal() as db:
            job=db.get(ProcessingJob,job_id)
            if job and job.worker_id==worker_id:
                job.status='queued' if job.attempts<3 else 'failed';job.error=str(exc)[:1000];job.lease_until=None
                if job.kind=='account_delete':
                    from app.v6_models import AccountDeletion
                    request=db.get(AccountDeletion,job.target_id)
                    if request:request.error=str(exc)[:500]
                db.commit()
    finally:
        stop.set();thread.join(timeout=1);current_job.reset(context)

def main():
    from app.database import prepare_database
    from app.cloud_config import validate_cloud_config
    validate_cloud_config()
    prepare_database()
    worker_id=os.getenv('HOSTNAME') or str(uuid.uuid4())
    from app.services.resource_monitor import worker_signal
    while True:
        worker_signal(worker_id)
        job=claim(worker_id)
        if job:execute(job,worker_id)
        else:time.sleep(2)

if __name__=='__main__':main()


def schedule_local(kind,target_id,owner_id=None):
    """Use the same durable states for local executor jobs and cloud workers."""
    from app.services.background_worker import executor
    id=enqueue(kind,target_id,owner_id)
    def run():
        worker_id='local-'+str(uuid.uuid4())
        with SessionLocal() as db:
            job=db.get(ProcessingJob,id)
            if not job or job.status!='queued':return
            claimed=db.execute(update(ProcessingJob).where(ProcessingJob.id==id,ProcessingJob.status=='queued',ProcessingJob.attempts==job.attempts).values(status='running',worker_id=worker_id,attempts=job.attempts+1,lease_until=datetime.utcnow()+timedelta(seconds=LEASE_SECONDS))).rowcount
            db.commit()
            if not claimed:return
        execute(id,worker_id)
        with SessionLocal() as db:
            job=db.get(ProcessingJob,id)
            if job and job.status=='queued' and job.attempts<3:executor.submit(run)
    executor.submit(run)
    return id


def recover_local_jobs():
    """Resume durable local work after a restart, without stealing a live lease."""
    from app.services.processes import set_target_cancelled
    with SessionLocal() as db:
        now=datetime.utcnow()
        for job in db.query(ProcessingJob).filter(ProcessingJob.kind.in_(['project','render','creation']),ProcessingJob.status.in_(['running','cancel_requested']),ProcessingJob.lease_until<now).all():
            if job.status=='cancel_requested':job.status='cancelled';set_target_cancelled(db,job)
            elif job.attempts<3:job.status='queued'
            else:
                from app.services.processes import set_target_failed
                job.status='failed';job.error='Interrupted job reached its retry limit.';set_target_failed(db,job)
        db.commit()
        targets=[(j.kind,j.target_id,j.owner_id) for j in db.query(ProcessingJob).filter(ProcessingJob.kind.in_(['project','render','creation']),ProcessingJob.status=='queued',ProcessingJob.attempts<3)]
    for kind,target,owner in targets:schedule_local(kind,target,owner)
