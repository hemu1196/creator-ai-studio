import json,os,time
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services import local_storage as storage

client=TestClient(app)

def test_local_hosts_and_origins():
    assert client.get('/health',headers={'host':'evil.example'}).status_code==403
    assert client.get('/api/projects',headers={'origin':'https://evil.example'}).status_code==403
    assert client.get('/api/projects',headers={'sec-fetch-site':'cross-site'}).status_code==403
    assert client.get('/api/local/status').json()['mode']=='local'

def test_space_admission(monkeypatch):
    import shutil
    monkeypatch.setattr(storage.shutil,'disk_usage',lambda p:shutil._ntuple_diskusage(100,95,5))
    with pytest.raises(ValueError,match='Not enough local disk space'):storage.require_space(10)

def test_cleanup_preview_requires_current_confirmation(tmp_path,monkeypatch):
    temp=tmp_path/'temp';temp.mkdir();exports=tmp_path/'exports';exports.mkdir()
    monkeypatch.setattr(storage,'TEMP_DIR',temp);monkeypatch.setattr(storage,'EXPORTS_DIR',exports)
    old=temp/'unmarked-original';old.mkdir();(old/'keep.mp4').write_bytes(b'keep')
    marked=temp/'owned';marked.mkdir();storage.mark_workspace(marked)
    marker=marked/storage.MARKER;data=json.loads(marker.read_text());data.update(state='failed',finished=time.time()-90000);marker.write_text(json.dumps(data))
    (marked/'frame.png').write_bytes(b'temporary')
    plan=storage.preview();assert len(plan['candidates'])==1
    with pytest.raises(ValueError):storage.apply('invalid')
    assert (old/'keep.mp4').exists() and marked.exists()
    result=storage.apply(plan['confirmation']);assert result['removed_count']==1
    assert old.exists() and not marked.exists()

def test_live_workspace_and_symlinks_excluded(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'TEMP_DIR',tmp_path)
    live=tmp_path/'live';live.mkdir();storage.mark_workspace(live)
    link=tmp_path/'link';link.symlink_to(live,target_is_directory=True)
    assert storage.preview()['candidates']==[]

def test_missing_model_never_downloads(monkeypatch,tmp_path):
    from app.services.ai_transcription import load_local_model
    monkeypatch.setenv('XDG_CACHE_HOME',str(tmp_path));monkeypatch.setenv('CREATOR_ALLOW_MODEL_DOWNLOAD','false')
    with pytest.raises(RuntimeError,match='download-model.sh'):load_local_model('tiny')

def test_cleanup_api_confirmation_required():
    assert client.post('/api/local/cleanup',json={}).status_code==422

def test_recover_local_queue_preserves_live_leases(monkeypatch):
    from datetime import datetime,timedelta
    from app.database import SessionLocal
    from app.models import ProcessingJob
    from app.services import jobs
    calls=[]
    monkeypatch.setattr(jobs,'schedule_local',lambda *args:calls.append(args))
    with SessionLocal() as db:
        for id,status,expiry in [('recover-queued','queued',None),('recover-expired','running',datetime.utcnow()-timedelta(seconds=1)),('recover-live','running',datetime.utcnow()+timedelta(minutes=3))]:
            db.add(ProcessingJob(id=id,kind='render',target_id=id,status=status,lease_until=expiry,attempts=1))
        db.commit()
    jobs.recover_local_jobs()
    assert {x[1] for x in calls}>={'recover-queued','recover-expired'}
    assert 'recover-live' not in {x[1] for x in calls}
    with SessionLocal() as db:
        for id in ['recover-queued','recover-expired','recover-live']:db.delete(db.get(ProcessingJob,id))
        db.commit()

def test_corrupt_cached_model_never_downloads(monkeypatch,tmp_path):
    from app.services.ai_transcription import load_local_model
    root=tmp_path/'whisper';root.mkdir();(root/'tiny.pt').write_bytes(b'not model weights')
    monkeypatch.setenv('XDG_CACHE_HOME',str(tmp_path))
    with pytest.raises(RuntimeError,match='integrity check'):load_local_model('tiny')

def test_cleanup_opt_in_only_removes_new_marked_workspace(monkeypatch,tmp_path):
    owned=tmp_path/'new';owned.mkdir();storage.mark_workspace(owned)
    old=tmp_path/'old';old.mkdir();(old/'keep').write_text('keep')
    monkeypatch.setenv('LOCAL_TEMP_CLEANUP','true');storage.finish_workspace(owned,True)
    assert not owned.exists() and (old/'keep').exists()

def test_job_admission_fails_before_queueing(monkeypatch,tmp_path):
    from app.database import SessionLocal
    from app.models import Project,ProcessingJob
    from app.services.jobs import enqueue
    from fastapi import HTTPException
    source=tmp_path/'owned.mp4';source.write_bytes(b'fixture')
    with SessionLocal() as db:
        db.add(Project(id='space-admission',title='Test',source_filename='owned.mp4',source_path=str(source),duration=120));db.commit()
    def insufficient(_):raise ValueError('Not enough local disk space')
    monkeypatch.setattr(storage,'require_space',insufficient)
    with pytest.raises(HTTPException) as exc:enqueue('project','space-admission')
    assert exc.value.status_code==507
    with SessionLocal() as db:
        assert db.query(ProcessingJob).filter_by(target_id='space-admission').count()==0
        db.delete(db.get(Project,'space-admission'));db.commit()
