"""Conservative disk admission and explicit, non-destructive-by-default cleanup."""
import hashlib
import json
import os
import shutil
import time
from pathlib import Path
from app.config import STORAGE_DIR, TEMP_DIR, EXPORTS_DIR

MARKER='.hemllm-workspace.json'

def reserve_bytes():return int(os.getenv('LOCAL_MIN_FREE_BYTES',str(2*1024**3)))

def require_space(estimated_bytes):
    required=max(0,int(estimated_bytes))+reserve_bytes()
    free=shutil.disk_usage(STORAGE_DIR).free
    if free<required:
        raise ValueError(f'Not enough local disk space: need approximately {required/1024**3:.2f} GiB including the safety reserve; {free/1024**3:.2f} GiB available. Preview cleanup or reduce duration/resolution.')

def processing_estimate(duration,source_bytes=0):
    # Audio, multiple encoded outputs, caption PNGs, and an export copy.
    # Estimate is deliberately conservative; actual encoded size varies.
    return int(source_bytes)*2+int(max(0,duration)*8*1024**2)+256*1024**2

def mark_workspace(path):
    (Path(path)/MARKER).write_text(json.dumps({'version':1,'created':time.time(),'state':'running','pid':os.getpid()}))

def finish_workspace(path,success):
    marker=Path(path)/MARKER
    if marker.exists():
        data=json.loads(marker.read_text());data.update(state='completed' if success else 'failed',finished=time.time());marker.write_text(json.dumps(data))
    from app.security import cloud_mode
    if not success or cloud_mode() or os.getenv('LOCAL_TEMP_CLEANUP','true').lower()=='true':shutil.rmtree(path)

def _live(pid):
    try:os.kill(int(pid),0);return True
    except (OSError,ValueError,TypeError):return False

def preview():
    now=time.time();candidates=[]
    hours=max(1,float(os.getenv('LOCAL_TEMP_RETENTION_HOURS','24')))
    for marker in TEMP_DIR.glob('*/'+MARKER):
        directory=marker.parent
        try:
            if directory.is_symlink():continue
            data=json.loads(marker.read_text())
            if data.get('version')!=1:continue
            if data.get('state')=='running' and _live(data.get('pid')):continue
            if now-data.get('finished',data.get('created',now))<hours*3600:continue
            # Refuse symlinks anywhere; no traversal outside a marked workspace.
            files=list(directory.rglob('*'))
            if any(p.is_symlink() for p in files):continue
            size=sum(p.stat().st_size for p in files if p.is_file())
            candidates.append({'path':str(directory),'bytes':size,'kind':'marked temporary workspace'})
        except (OSError,ValueError,TypeError):continue
    days=max(0,int(os.getenv('LOCAL_EXPORT_RETENTION_DAYS','0')))
    if days:
        for p in EXPORTS_DIR.glob('*.zip'):
            if p.is_symlink() or not p.is_file():continue
            if now-p.stat().st_mtime>days*86400:candidates.append({'path':str(p),'bytes':p.stat().st_size,'kind':'expired downloadable ZIP copy'})
    candidates.sort(key=lambda item:item['path'])
    # Fingerprint includes modification time so an old confirmation cannot remove a new file.
    fingerprint=[(c['path'],c['bytes'],Path(c['path']).stat().st_mtime_ns) for c in candidates]
    token=hashlib.sha256(json.dumps(fingerprint).encode()).hexdigest()[:20]
    return {'candidates':candidates,'reclaimable_bytes':sum(c['bytes'] for c in candidates),'confirmation':token,'policy':{'temporary_hours':hours,'export_days':days,'auto_new_temporary':os.getenv('LOCAL_TEMP_CLEANUP','true').lower()=='true'}}

def apply(confirmation):
    plan=preview()
    if confirmation!=plan['confirmation']:raise ValueError('Cleanup preview changed. Preview again before confirming.')
    for item in plan['candidates']:
        path=Path(item['path'])
        # Only preview-selected marked workspaces or expired ZIP copies are eligible.
        if path.is_dir():shutil.rmtree(path)
        else:path.unlink()
    return {'removed_count':len(plan['candidates']),'reclaimed_bytes':plan['reclaimable_bytes']}


def cleanup_abandoned():
    """Remove only expired marked intermediate workspaces, never ZIPs or user media."""
    if os.getenv('LOCAL_TEMP_CLEANUP','true').lower() != 'true':return 0
    removed=0
    for item in preview()['candidates']:
        if item['kind'] != 'marked temporary workspace':continue
        path=Path(item['path'])
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path);removed+=1
    return removed
