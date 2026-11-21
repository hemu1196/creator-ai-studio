"""Bounded subprocess execution with cooperative durable-job cancellation."""
import subprocess,time
from contextvars import ContextVar
current_job=ContextVar('current_processing_job',default=None)
class JobCancelled(RuntimeError):pass

def check_cancel():
    id=current_job.get()
    if not id:return
    from app.database import SessionLocal
    from app.models import ProcessingJob
    with SessionLocal() as db:
        j=db.get(ProcessingJob,id)
        if j and j.status in ('cancel_requested','cancelled'):raise JobCancelled('Processing cancelled by its owner.')

def run_process(args,*,capture_output=False,text=False,timeout=None,check=False,**kwargs):
    if not current_job.get():return subprocess.run(args,capture_output=capture_output,text=text,timeout=timeout,check=check,**kwargs)
    check_cancel();started=time.monotonic()
    with subprocess.Popen(args,stdout=subprocess.PIPE if capture_output else None,stderr=subprocess.PIPE if capture_output else None,text=text,**kwargs) as process:
        try:
            while True:
                try:stdout,stderr=process.communicate(timeout=1);break
                except subprocess.TimeoutExpired:
                    check_cancel()
                    if timeout and time.monotonic()-started>timeout:raise subprocess.TimeoutExpired(args,timeout)
            check_cancel()
        except BaseException:
            process.terminate()
            try:process.communicate(timeout=5)
            except subprocess.TimeoutExpired:process.kill();process.communicate()
            raise
        result=subprocess.CompletedProcess(args,process.returncode,stdout,stderr)
        if check:result.check_returncode()
        return result

def set_target_cancelled(db,job):
    from app.models import Project,Clip
    from app.voice_models import NarrationAsset
    model=Project if job.kind in ('project','creation') else Clip if job.kind=='render' else NarrationAsset if job.kind=='voice_synthesis' else None
    if model:
        item=db.get(model,job.target_id)
        if item:
            item.status='cancelled'
            if isinstance(item,Project):item.current_stage='Cancelled by owner'

def set_target_failed(db,job):
    """A crashed worker must not leave a target rendering forever after retries exhaust."""
    from app.models import Project,Clip
    from app.voice_models import NarrationAsset,VoiceProfile
    model=Project if job.kind in ('project','creation') else Clip if job.kind=='render' else NarrationAsset if job.kind=='voice_synthesis' else VoiceProfile if job.kind=='voice_enroll' else None
    if model:
        item=db.get(model,job.target_id)
        if item:
            item.status='failed'
            field='error_message' if isinstance(item,(Project,Clip)) else 'error'
            setattr(item,field,'Worker lease expired after maximum retry attempts.')
