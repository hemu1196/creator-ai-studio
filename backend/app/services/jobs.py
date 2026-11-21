"""Durable DB queue with atomic claims, lease heartbeats, bounded retries and crash recovery."""
import os
import time
import uuid
import threading
from datetime import datetime, timedelta
from sqlalchemy import or_, update
from app.database import SessionLocal
from app.models import ProcessingJob

LEASE_SECONDS=120

def enqueue(kind, target_id, owner_id=None):
    with SessionLocal() as db:
        existing=db.query(ProcessingJob).filter(ProcessingJob.kind==kind,ProcessingJob.target_id==target_id,
            ProcessingJob.status.in_(['queued','running'])).first()
        if existing:return existing.id
        job=ProcessingJob(kind=kind,target_id=target_id,owner_id=owner_id,status='queued')
        db.add(job);db.commit();return job.id

def claim(worker_id):
    with SessionLocal() as db:
        now=datetime.utcnow()
        candidates=db.query(ProcessingJob).filter(ProcessingJob.attempts<3,
            or_(ProcessingJob.status=='queued', (ProcessingJob.status=='running') & (ProcessingJob.lease_until<now))).order_by(ProcessingJob.created_at).limit(20).all()
        for job in candidates:
            count=db.execute(update(ProcessingJob).where(ProcessingJob.id==job.id,ProcessingJob.attempts==job.attempts,
                or_(ProcessingJob.status=='queued',(ProcessingJob.status=='running') & (ProcessingJob.lease_until<now))).values(
                status='running',worker_id=worker_id,lease_until=now+timedelta(seconds=LEASE_SECONDS),attempts=job.attempts+1)).rowcount
            db.commit()
            if count:return job.id
        # Exhausted jobs must not remain stuck in running state after a crash.
        db.execute(update(ProcessingJob).where(ProcessingJob.status=='running',ProcessingJob.lease_until<now,
            ProcessingJob.attempts>=3).values(status='failed',error='Worker lease expired after maximum attempts.'))
        db.commit()
    return None

def heartbeat(job_id,worker_id,stop):
    while not stop.wait(20):
        with SessionLocal() as db:
            db.execute(update(ProcessingJob).where(ProcessingJob.id==job_id,ProcessingJob.worker_id==worker_id,
                ProcessingJob.status=='running').values(lease_until=datetime.utcnow()+timedelta(seconds=LEASE_SECONDS)))
            db.commit()

def execute(job_id, worker_id):
    from app.models import Project,Clip
    from app.services.background_worker import run_project_pipeline,run_clip_render
    stop=threading.Event();thread=threading.Thread(target=heartbeat,args=(job_id,worker_id,stop),daemon=True);thread.start()
    try:
        with SessionLocal() as db:
            job=db.get(ProcessingJob,job_id);kind,target=job.kind,job.target_id
        if kind=='project':run_project_pipeline(target)
        elif kind=='render':run_clip_render(target)
        else:raise ValueError('Unknown job type')
        with SessionLocal() as db:
            result=db.get(Project if kind=='project' else Clip,target)
            if not result or result.status=='failed':raise RuntimeError('Processing failed; inspect project error and worker logs.')
            db.execute(update(ProcessingJob).where(ProcessingJob.id==job_id,ProcessingJob.worker_id==worker_id).values(status='completed',lease_until=None,error=None));db.commit()
    except Exception as exc:
        with SessionLocal() as db:
            job=db.get(ProcessingJob,job_id)
            if job and job.worker_id==worker_id:
                job.status='queued' if job.attempts<3 else 'failed';job.error=str(exc)[:1000];job.lease_until=None;db.commit()
    finally:
        stop.set();thread.join(timeout=1)

def main():
    from app.database import Base,engine,run_db_migrations
    Base.metadata.create_all(engine);run_db_migrations()
    worker_id=str(uuid.uuid4())
    while True:
        job=claim(worker_id)
        if job:execute(job,worker_id)
        else:time.sleep(2)

if __name__=='__main__':main()
