"""V6 unit/security checks; not cloud deployment or automated copyright recognition."""
import json
from datetime import datetime,timedelta
from pathlib import Path
import pytest
from test_cloud_security import cloud_client,asset_form
from app.rights_api import declaration,summary,require_export_review
from app.timeline import Timeline,remap_segments,validate_timeline
from app.v6_models import RightsAsset
from app.models import Project,Clip

def test_rights_declaration_fails_without_permission():
 from fastapi import HTTPException
 for raw in [{},{'category':'original','holder':'Me','confirmed':False}]:
  with pytest.raises(HTTPException):declaration(raw)

def test_private_rights_review_and_acknowledgement(cloud_client,asset_form):
 client,bearer,_=cloud_client;a=bearer('alice');b=bearer('bob')
 payload={'kind':'music','title':'Licensed music','category':'licensed_audio','holder':'Composer','confirmed':True,'attribution_required':True}
 assert client.post('/api/projects/bob-project/rights',headers=a,json=payload).status_code==404
 r=client.post('/api/projects/alice-project/rights',headers=a,json=payload);assert r.status_code==200,r.text
 review=r.json();assert review['status']=='Potential copyright risk'
 assert review['matching']['available'] is False and review['matching']['checked'] is False
 assert client.get('/api/projects/alice-project/rights',headers=b).status_code==404
 assert client.post('/api/projects/alice-project/rights/acknowledge',headers=a,json={'signature':'stale','reviewed':True}).status_code==409
 assert client.post('/api/projects/alice-project/rights/acknowledge',headers=a,json={'signature':review['signature'],'reviewed':True}).status_code==200
 assert client.get('/api/projects/alice-project/rights',headers=a).json()['acknowledged'] is True
 record=review['assets'][0]['id']
 assert client.post('/api/rights/'+record+'/file',headers=b,json=asset_form('/api/rights/'+record+'/file',{'file':('license.txt',b'permission')})).status_code==404
 changed=client.patch('/api/rights/'+record,headers=a,json={**payload,'kind':None,'title':None}).status_code
 assert changed==422
 payload.pop('kind');payload.pop('title');payload.update(attribution='Credit Composer',platforms='YouTube only',license_reference='agreement-123')
 updated=client.patch('/api/rights/'+record,headers=a,json=payload).json();assert not updated['acknowledged']
 assert updated['status']=='Rights information provided'

def test_reports_private_and_admin_protected(cloud_client):
 client,bearer,_=cloud_client
 r=client.post('/api/reports',headers=bearer('alice'),json={'kind':'copyright','description':'I own this recording and request an operator review of the referenced use.','contact':'owner@example.test','reference':'case-url'})
 assert r.status_code==200
 assert len(client.get('/api/reports',headers=bearer('alice')).json())==1
 assert client.get('/api/reports',headers=bearer('bob')).json()==[]
 assert client.get('/api/admin/reports',headers=bearer('alice')).status_code==403

def test_timeline_bounds_and_private_asset(cloud_client):
 client,bearer,_=cloud_client;h=bearer('alice')
 assert client.patch('/api/clips/bob-clip/timeline',headers=h,json={'scenes':[{'start':0,'end':1}]}).status_code==404
 assert client.patch('/api/clips/alice-clip/timeline',headers=h,json={'scenes':[{'start':3,'end':1}]}).status_code==422
 # Fixture source duration is zero; out-of-source intervals must fail.
 assert client.patch('/api/clips/alice-clip/timeline',headers=h,json={'scenes':[{'start':0,'end':10}]}).status_code==422
 assert client.patch('/api/clips/alice-clip/timeline',headers=h,json={'scenes':[{'start':0,'end':1,'asset_id':'another-owner-asset'}]}).status_code==422

def test_caption_retiming_tracks_reordered_cuts():
 segments=[{'start':10,'end':14,'text':'real words','words':[{'word':'real','start':10,'end':12},{'word':'words','start':12,'end':14}]}]
 mapped=remap_segments(segments,12,14,3)
 assert mapped[0]['start']==3 and mapped[0]['end']==5
 assert mapped[0]['words']==[{'word':'words','start':3,'end':5}]
 assert segments[0]['start']==10

def test_media_deletion_preserves_history_rights_and_voices(cloud_client,monkeypatch):
 from app import media_lifecycle
 from app.voice_models import VoiceProfile
 from app.config import VIDEOS_DIR,RENDERS_DIR
 client,bearer,factory=cloud_client
 monkeypatch.setattr(media_lifecycle,'SessionLocal',factory);monkeypatch.setattr(media_lifecycle,'cloud_mode',lambda:False)
 source=VIDEOS_DIR/'v6-unit-owned.bin';source.write_bytes(b'unit storage fixture')
 output=RENDERS_DIR/'alice-clip-v6-unit.bin';output.write_bytes(b'unit generated storage fixture')
 with factory() as db:
  p=db.get(Project,'alice-project');p.source_path=str(source);p.status='completed';p.completed_at=datetime.utcnow()-timedelta(hours=25)
  c=db.get(Clip,'alice-clip');c.rendered_video_path=str(output)
  db.add(RightsAsset(id='license-kept',project_id=p.id,owner_id='alice',kind='source',category='original',title='Own recording',holder='Alice'))
  db.add(VoiceProfile(id='voice-kept',owner_id='alice',name='Private voice',challenge_phrase='test fixture',challenge_expires=datetime.utcnow()))
  db.commit();request=media_lifecycle.request_deletion(db,p,'all')
 media_lifecycle.run_delete(request)
 assert not source.exists() and not output.exists()
 with factory() as db:
  assert db.get(Project,'alice-project').media_state=='media_deleted'
  assert db.get(RightsAsset,'license-kept') and db.get(VoiceProfile,'voice-kept')
  assert db.get(Project,'bob-project')

def test_active_jobs_prevent_media_deletion(cloud_client):
 from app.media_lifecycle import request_deletion
 from fastapi import HTTPException
 _,_,factory=cloud_client
 with factory() as db:
  p=db.get(Project,'alice-project');p.status='processing';db.commit()
  with pytest.raises(HTTPException) as exc:request_deletion(db,p,'all')
  assert exc.value.status_code==409

def test_cancel_queued_and_running_jobs_are_owned(cloud_client):
 from app.models import ProcessingJob
 client,bearer,factory=cloud_client
 with factory() as db:
  db.add_all([ProcessingJob(id='alice-queued',owner_id='alice',kind='render',target_id='alice-clip',status='queued'),ProcessingJob(id='bob-running',owner_id='bob',kind='render',target_id='bob-clip',status='running')]);db.commit()
 assert client.post('/api/jobs/bob-running/cancel',headers=bearer('alice')).status_code==404
 assert client.post('/api/jobs/alice-queued/cancel',headers=bearer('alice')).json()['status']=='cancelled'
 assert client.post('/api/jobs/bob-running/cancel',headers=bearer('bob')).json()['status']=='cancel_requested'
 with factory() as db:assert db.get(Clip,'alice-clip').status=='cancelled'

def test_running_subprocess_cancels_without_waiting_for_completion(cloud_client,monkeypatch):
 import sys,time,threading
 from app import database
 from app.models import ProcessingJob
 from app.services.processes import current_job,run_process,JobCancelled
 _,_,factory=cloud_client;monkeypatch.setattr(database,'SessionLocal',factory)
 with factory() as db:db.add(ProcessingJob(id='cancel-process',owner_id='alice',kind='render',target_id='alice-clip',status='running'));db.commit()
 def cancel():
  time.sleep(0.2)
  with factory() as db:j=db.get(ProcessingJob,'cancel-process');j.status='cancel_requested';db.commit()
 thread=threading.Thread(target=cancel);thread.start();context=current_job.set('cancel-process');started=time.monotonic()
 try:
  with pytest.raises(JobCancelled):run_process([sys.executable,'-c','import time; time.sleep(15)'],capture_output=True,timeout=20)
  assert time.monotonic()-started<5
 finally:current_job.reset(context);thread.join()

def test_configured_expiration_preserves_history(cloud_client,monkeypatch):
 from app import media_lifecycle
 from app.config import VIDEOS_DIR,RENDERS_DIR
 _,_,factory=cloud_client;monkeypatch.setattr(media_lifecycle,'SessionLocal',factory);monkeypatch.setattr(media_lifecycle,'cloud_mode',lambda:False);monkeypatch.setenv('MEDIA_EXPIRATION_ENABLED','true')
 source=VIDEOS_DIR/'v6-expiry-unit.bin';source.write_bytes(b'original storage unit fixture');output=RENDERS_DIR/'alice-clip-expiry-unit.bin';output.write_bytes(b'output storage unit fixture')
 with factory() as db:
  p=db.get(Project,'alice-project');p.source_path=str(source);p.status='completed';p.completed_at=datetime.utcnow()-timedelta(hours=25);db.get(Clip,'alice-clip').rendered_video_path=str(output);db.commit()
 media_lifecycle.sweep();assert not source.exists() and output.exists()
 with factory() as db:
  p=db.get(Project,'alice-project');p.completed_at=datetime.utcnow()-timedelta(hours=73);db.commit()
 media_lifecycle.sweep();assert not output.exists()
 with factory() as db:assert db.get(Project,'alice-project').media_state=='media_expired'

def test_account_deletion_requires_explicit_confirmation(cloud_client,monkeypatch):
 from app.models import Project
 from app.v6_models import AccountDeletion
 from app.services import jobs
 client,bearer,factory=cloud_client
 monkeypatch.setattr(jobs,'enqueue',lambda *args:None)
 assert client.post('/api/account/delete',headers=bearer('alice'),json={}).status_code==422
 with factory() as db:db.get(Project,'alice-project').status='completed';db.commit()
 r=client.post('/api/account/delete',headers=bearer('alice'),json={'confirmation':'DELETE MY ACCOUNT'});assert r.status_code==200,r.text
 assert client.get('/api/account/deletion',headers=bearer('alice')).json()['status']=='requested'
 assert client.get('/api/account/deletion',headers=bearer('bob')).json()['status']=='none'
 assert client.post('/api/voices',headers=bearer('alice'),json={'name':'No new data after deletion request'}).status_code==403


def test_private_workspace_cleanup_skips_active_work(tmp_path,monkeypatch):
 import os,time
 from app.services import private_voice_storage as storage
 monkeypatch.setattr(storage,'PRIVATE_DIR',tmp_path)
 with storage.private_workspace() as directory:
  p=Path(directory);(p/'reference.wav').write_bytes(b'private scratch test bytes');old=time.time()-7200;os.utime(p,(old,old));storage.cleanup_workspaces();assert p.exists()
 orphan=tmp_path/'voice-work-crashed';orphan.mkdir();(orphan/'.lease').write_bytes(b'');(orphan/'reference.wav').write_bytes(b'orphan scratch test');os.utime(orphan,(old,old));storage.cleanup_workspaces();assert not orphan.exists()


def test_admin_rights_inspection_is_authorized_and_audited(cloud_client,monkeypatch):
 from app import rights_api
 from app.v6_models import ReportAudit
 client,bearer,factory=cloud_client
 assert client.get('/api/admin/projects/bob-project/rights',headers=bearer('alice')).status_code==403
 monkeypatch.setenv('CREATOR_ADMIN_IDS','alice');monkeypatch.setattr(rights_api,'SessionLocal',factory)
 assert client.get('/api/admin/projects/bob-project/rights',headers=bearer('alice')).status_code==200
 with factory() as db:
  a=db.query(ReportAudit).one();assert a.owner_id=='bob' and a.actor_id=='alice' and a.action=='rights_review_opened'


def test_subtitle_controls_persist_and_respect_safe_zone(cloud_client):
 client,bearer,_=cloud_client
 r=client.patch('/api/clips/alice-clip',headers=bearer('alice'),json={'caption_style':{'position_y':0.65,'font_scale':1.2,'text_color_hex':'#abcdef'}})
 assert r.status_code==200,r.text
 saved=client.get('/api/clips/alice-clip',headers=bearer('alice')).json()['caption_style']
 assert saved['position_y']==0.65 and saved['font_scale']==1.2 and saved['text_color_hex']=='#abcdef'
 assert client.patch('/api/clips/alice-clip',headers=bearer('alice'),json={'caption_style':{'position_y':0.95}}).status_code==422
 assert client.patch('/api/clips/bob-clip',headers=bearer('alice'),json={'caption_style':{'position_y':0.65}}).status_code==404
