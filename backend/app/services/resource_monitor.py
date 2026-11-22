"""Non-secret host/container and durable-worker signals. No filenames or credentials exported."""
import json,os,shutil,time,uuid
from pathlib import Path
from app.config import TEMP_DIR,STORAGE_DIR

def write_signal(name,payload):
    TEMP_DIR.mkdir(parents=True,exist_ok=True)
    path=TEMP_DIR/name;part=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    try:part.write_text(json.dumps(payload));part.replace(path)
    finally:part.unlink(missing_ok=True)

def worker_signal(worker_id):write_signal('worker-'+worker_id+'.json',{'at':time.time()})

def snapshot():
    disk=shutil.disk_usage(STORAGE_DIR);reserve=int(os.getenv('LOCAL_MIN_FREE_BYTES',os.getenv('EXPORT_MIN_FREE_BYTES',str(2*1024**3))))
    now=time.time();workers=[]
    for path in TEMP_DIR.glob('worker-*.json'):
        try:workers.append(now-json.loads(path.read_text())['at'])
        except (OSError,ValueError,KeyError):continue
    result={'disk_free_bytes':disk.free,'disk_total_bytes':disk.total,'disk_ready':disk.free>=reserve,'live_workers':sum(age<180 for age in workers)}
    from app.security import cloud_mode
    if not cloud_mode():
        from app.services.background_worker import executor
        result['worker_mode']='embedded local executor'
        result['live_workers']=int(not executor._shutdown)
    try:result['load_average']=list(os.getloadavg())
    except OSError:pass
    for field,name in [('container_memory_bytes','memory.current'),('container_memory_limit_bytes','memory.max')]:
        try:
            value=Path('/sys/fs/cgroup/'+name).read_text().strip()
            if value.isdigit():result[field]=int(value)
        except OSError:pass
    try:
        cleanup=json.loads((TEMP_DIR/'cleanup-status.json').read_text());result['cleanup_age_seconds']=max(0,now-cleanup['at']);result['cleanup_last_ok']=cleanup['ok']
    except (OSError,ValueError,KeyError):result['cleanup_age_seconds']=None;result['cleanup_last_ok']=False
    return result


if __name__=='__main__':
    import sys
    name='worker-'+os.environ.get('HOSTNAME','')+'.json' if sys.argv[-1]=='worker' else 'cleanup-status.json'
    try:
        data=json.loads((TEMP_DIR/name).read_text());ok=time.time()-data['at']<180 and data.get('ok',True)
    except (OSError,ValueError,KeyError):ok=False
    sys.exit(0 if ok else 1)
