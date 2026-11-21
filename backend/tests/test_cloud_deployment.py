"""Cloud transport, migration, cleanup and worker behavior. No external cloud modifications."""
import io,json,os,time,uuid
from datetime import datetime,timedelta
from pathlib import Path
import pytest
from test_cloud_security import cloud_client,asset_form
from app.models import UploadSession,ProcessingJob,Project

def png():
 from PIL import Image
 out=io.BytesIO();Image.new('RGBA',(32,32),(0,128,255,255)).save(out,'PNG');return out.getvalue()

def test_cloud_asset_real_handler_single_use_and_tenant(cloud_client,asset_form):
 client,bearer,factory=cloud_client;target='/api/watermark/upload-logo'
 payload=asset_form(target,{'file':('owned.png',png())})
 assert client.post(target,headers=bearer('bob'),json=payload).status_code==404
 r=client.post(target,headers=bearer('alice'),json=payload)
 assert r.status_code==200,r.text
 try:
  assert r.json()['width']==32
  assert client.post(target,headers=bearer('alice'),json=payload).status_code==404
  with factory() as db:assert db.get(UploadSession,payload['_asset_form']['files']['file']).status=='consumed'
 finally:Path(r.json()['logo_path']).unlink(missing_ok=True)

def test_asset_destination_binding_and_no_cloud_multipart(cloud_client,asset_form):
 client,bearer,_=cloud_client
 payload=asset_form('/api/watermark/upload-logo',{'file':('owned.png',png())})
 assert client.post('/api/clips/alice-clip/voiceover',headers=bearer('alice'),json=payload).status_code==403
 assert client.post('/api/watermark/upload-logo',headers=bearer('alice'),files={'file':('owned.png',png())}).status_code==409

def test_private_transport_authentication_and_consent(cloud_client,asset_form):
 client,bearer,factory=cloud_client
 p=client.post('/api/voices',headers=bearer('alice'),json={'name':'Private'}).json()
 target='/api/voices/'+p['id']+'/recordings'
 payload=asset_form(target,{'reference':('ref.wav',b'owned private speech'),'challenge':('challenge.wav',b'challenge')},{'consent':'false','consent_version':'owned-voice-v1'})
 assert all(b'owned private speech' not in data for data in asset_form.objects.values())
 assert client.post(target,headers=bearer('alice'),json=payload).status_code==422
 assert not asset_form.deleted  # Reject consent before downloading or decrypting recordings.
 bad=asset_form(target,{'reference':('ref.wav',b'owned private speech')},{'consent':'true','consent_version':'owned-voice-v1'})
 id=bad['_asset_form']['files']['reference']
 with factory() as db:
  item=db.get(UploadSession,id);asset_form.objects[item.local_path]=b'tampered';item.file_size=8;db.commit()
 r=client.post(target,headers=bearer('alice'),json=bad)
 assert r.status_code==422 and 'authentication' in r.json()['detail']

def test_asset_limits_and_encryption_required(cloud_client,monkeypatch):
 client,bearer,_=cloud_client
 for body in [dict(target='/api/creations',field='visual',size=201*1024**2,filename='huge.mp4'),dict(target='/api/voices/id/recordings',field='reference',size=100,filename='ref.wav'),dict(target='/api/admin/status',field='file',size=100,filename='x')]:
  assert client.post('/api/assets/initialize',headers=bearer('alice'),json=body).status_code in (413,422)

def test_synthesis_default_queue_and_cancel_recovery(cloud_client,monkeypatch):
 _,_,factory=cloud_client
 from app.services import jobs
 monkeypatch.setattr(jobs,'SessionLocal',factory);monkeypatch.delenv('CREATOR_WORKER_KINDS',raising=False)
 id=jobs.enqueue('voice_synthesis','narration','alice')
 assert jobs.claim('worker')==id
 with factory() as db:
  j=db.get(ProcessingJob,id);j.status='cancel_requested';j.lease_until=datetime.utcnow()-timedelta(seconds=1);db.commit()
 jobs.claim('worker-two')
 with factory() as db:assert db.get(ProcessingJob,id).status=='cancelled'

def test_cloud_startup_does_not_migrate(tmp_path,monkeypatch):
 from sqlalchemy import create_engine,inspect
 from app import database
 engine=create_engine('sqlite:///'+str(tmp_path/'schema.db'));monkeypatch.setattr(database,'engine',engine)
 monkeypatch.setenv('CREATOR_MODE','cloud')
 with pytest.raises(RuntimeError):database.prepare_database()
 assert not inspect(engine).get_table_names()
 monkeypatch.setenv('CREATOR_MODE','local');database.initialize_database();database.initialize_database()
 monkeypatch.setenv('CREATOR_MODE','cloud');database.verify_schema()
 with pytest.raises(RuntimeError):database.prepare_database()
 assert len(inspect(engine).get_table_names())==16
 engine.dispose()

def test_orphans_preserve_references_active_work_and_unmanaged_files(cloud_client,monkeypatch,tmp_path):
 _,_,factory=cloud_client
 from app.services import orphan_cleanup
 monkeypatch.setattr(orphan_cleanup,'STORAGE_DIR',tmp_path)
 directory=tmp_path/'videos';directory.mkdir();old=time.time()-48*3600
 orphan=directory/(str(uuid.uuid4())+'.mp4');orphan.write_bytes(b'orphan');os.utime(orphan,(old,old))
 manual=directory/'personal-original.mp4';manual.write_bytes(b'keep');os.utime(manual,(old,old))
 owned=directory/(str(uuid.uuid4())+'.mp4');owned.write_bytes(b'owned');os.utime(owned,(old,old))
 with factory() as db:
  for p in db.query(Project):p.status='completed'
  db.get(Project,'alice-project').source_path=str(owned);db.commit()
  db.add(ProcessingJob(id='active',owner_id='alice',kind='render',target_id='alice-clip',status='running',lease_until=datetime.utcnow()+timedelta(minutes=1)));db.commit()
  assert orphan_cleanup.cleanup_orphans(db)==0 and orphan.exists()
  db.get(ProcessingJob,'active').status='completed';db.commit()
  assert orphan_cleanup.cleanup_orphans(db)==1
 assert not orphan.exists() and manual.exists() and owned.exists()

def test_readiness_reports_missing_worker_and_cleanup(cloud_client,monkeypatch,tmp_path):
 client,_,_=cloud_client
 from app.services import resource_monitor
 monkeypatch.setattr(resource_monitor,'TEMP_DIR',tmp_path)
 r=client.get('/api/ready')
 assert r.status_code==503 and r.json()['checks']['worker'] is False

def test_zip_refuses_insufficient_space(tmp_path,monkeypatch):
 from app.services.video_engine import batch_zip_export
 from types import SimpleNamespace
 source=tmp_path/'source.mp4';source.write_bytes(b'actual bytes')
 monkeypatch.setattr('shutil.disk_usage',lambda p:SimpleNamespace(free=1))
 with pytest.raises(ValueError,match='working disk'):batch_zip_export([str(source)],str(tmp_path/'export.zip'))
 assert not (tmp_path/'export.zip').exists()

def test_exhausted_worker_unblocks_retention(cloud_client,monkeypatch):
 _,_,factory=cloud_client
 from app.services import jobs
 from app.models import Clip
 monkeypatch.setattr(jobs,'SessionLocal',factory)
 with factory() as db:
  db.get(Clip,'alice-clip').status='rendering'
  db.add(ProcessingJob(id='dead-render',owner_id='alice',kind='render',target_id='alice-clip',status='running',attempts=3,lease_until=datetime.utcnow()-timedelta(seconds=1)));db.commit()
 jobs.claim('replacement')
 with factory() as db:
  assert db.get(ProcessingJob,'dead-render').status=='failed'
  assert db.get(Clip,'alice-clip').status=='failed'

def test_direct_multipart_completion_checks_and_reservation(cloud_client,monkeypatch):
 client,bearer,factory=cloud_client
 from app.services import object_storage as storage
 class S3:
  parts=[];completed=0
  def create_multipart_upload(self,**kwargs):return {'UploadId':'actual-upload-id'}
  def list_parts(self,**kwargs):return {'Parts':self.parts}
  def complete_multipart_upload(self,**kwargs):self.completed+=1
  def head_object(self,**kwargs):return {'ContentLength':90}
  def generate_presigned_url(self,*a,**kw):return 'https://storage.example.test/part'
 s3=S3();monkeypatch.setattr(storage,'client',lambda:s3);monkeypatch.setattr(storage,'usage',lambda owner:0);monkeypatch.setenv('USER_STORAGE_QUOTA_BYTES','100')
 body={'target':'/api/creations','field':'visual','filename':'owned.mp4','size':90}
 start=client.post('/api/assets/initialize',headers=bearer('alice'),json=body);assert start.status_code==200,start.text
 id=start.json()['id'];body['size']=20
 assert client.post('/api/assets/initialize',headers=bearer('alice'),json=body).status_code==413
 assert client.get('/api/uploads/'+id+'/parts/2',headers=bearer('alice')).status_code==422
 assert client.post('/api/uploads/'+id+'/complete',headers=bearer('bob')).status_code==404
 assert client.post('/api/uploads/'+id+'/complete',headers=bearer('alice')).status_code==422
 s3.parts=[{'PartNumber':1,'Size':90,'ETag':'etag'}]
 r=client.post('/api/uploads/'+id+'/complete',headers=bearer('alice'))
 assert r.status_code==200 and r.json()['status']=='ready' and s3.completed==1
 assert client.post('/api/uploads/'+id+'/complete',headers=bearer('alice')).status_code==409

def test_expired_ready_assets_delete_versions_and_local_cache(cloud_client,monkeypatch,tmp_path):
 _,_,factory=cloud_client
 from app.services import object_storage as storage
 path=tmp_path/str(uuid.uuid4());path.write_bytes(b'encrypted staged file');deleted=[]
 monkeypatch.setattr(storage,'STORAGE_DIR',tmp_path);monkeypatch.setattr(storage,'delete_key',lambda key:deleted.append(key))
 with factory() as db:
  db.add(UploadSession(id='expired-asset',owner_id='alice',project_id='unused',filename='ref',file_size=21,object_key='users/alice/temp/owned',upload_id='old',local_path=str(path),settings_json=json.dumps({'asset_form':True}),status='ready',expires_at=datetime.utcnow()-timedelta(minutes=1)));db.commit()
  storage.cleanup_expired_uploads(db)
  assert db.get(UploadSession,'expired-asset').status=='expired'
 assert not path.exists() and deleted==['users/alice/temp/owned']

def test_failed_project_retention_keeps_history(cloud_client,monkeypatch):
 _,_,factory=cloud_client
 from app import media_lifecycle
 from app.config import VIDEOS_DIR
 source=VIDEOS_DIR/('failed-retention-test-'+uuid.uuid4().hex+'.bin');source.write_bytes(b'failed original')
 monkeypatch.setattr(media_lifecycle,'SessionLocal',factory);monkeypatch.setattr(media_lifecycle,'cloud_mode',lambda:False);monkeypatch.setenv('MEDIA_EXPIRATION_ENABLED','true');monkeypatch.setenv('FAILED_RETENTION_HOURS','1')
 try:
  with factory() as db:
   p=db.get(Project,'alice-project');p.source_path=str(source);p.status='failed';p.completed_at=None;p.updated_at=datetime.utcnow()-timedelta(hours=2);db.commit()
  media_lifecycle.sweep()
  with factory() as db:assert db.get(Project,'alice-project').source_deleted_at is not None
  assert not source.exists()
 finally:source.unlink(missing_ok=True)

def test_worker_and_cleanup_signal_expiry(monkeypatch,tmp_path):
 from app.services import resource_monitor as monitor
 monkeypatch.setattr(monitor,'TEMP_DIR',tmp_path)
 monitor.worker_signal('cpu');monitor.write_signal('cleanup-status.json',{'at':time.time(),'ok':True})
 state=monitor.snapshot();assert state['live_workers']==1 and state['cleanup_last_ok']
 monitor.write_signal('worker-cpu.json',{'at':time.time()-200})
 assert monitor.snapshot()['live_workers']==0

def test_orphan_multipart_only_aborts_old_untracked_managed_keys(cloud_client,monkeypatch):
 _,_,factory=cloud_client
 from datetime import timezone
 from app.services import object_storage as storage,orphan_cleanup
 old=datetime.now(timezone.utc)-timedelta(hours=48);recent=datetime.now(timezone.utc)
 managed='users/alice/temp/form-assets/'+str(uuid.uuid4());aborted=[]
 class Pager:
  def paginate(self,**kw):return [{'Uploads':[{'Key':managed,'UploadId':'orphan','Initiated':old},{'Key':'unrelated/private.mp4','UploadId':'leave-other','Initiated':old},{'Key':managed,'UploadId':'new','Initiated':recent},{'Key':managed,'UploadId':'tracked','Initiated':old}]}]
 class S3:
  def get_paginator(self,name):assert name=='list_multipart_uploads';return Pager()
  def abort_multipart_upload(self,**kwargs):aborted.append(kwargs['UploadId'])
 monkeypatch.setattr(storage,'client',lambda:S3())
 with factory() as db:
  db.add(UploadSession(id='tracking',owner_id='alice',project_id='unused',filename='f',file_size=1,object_key=managed,upload_id='tracked',local_path='/unused',settings_json='{}',status='uploading',expires_at=datetime.utcnow()+timedelta(hours=1)));db.commit()
  assert orphan_cleanup.cleanup_orphan_multipart(db)==1
 assert aborted==['orphan']

def test_expired_source_cleanup_preserves_committed_project(cloud_client,monkeypatch,tmp_path):
 _,_,factory=cloud_client
 from app.services import object_storage as storage
 deleted=[]
 monkeypatch.setattr(storage,'STORAGE_DIR',tmp_path);monkeypatch.setattr(storage,'abort_session',lambda record:None);monkeypatch.setattr(storage,'delete_key',lambda key:deleted.append(key))
 with factory() as db:
  for id,project in [('orphan-source','no-project'),('committed-source','alice-project')]:
   path=tmp_path/id;path.write_bytes(b'bytes')
   db.add(UploadSession(id=id,owner_id='alice',project_id=project,filename='source.mp4',file_size=5,object_key='users/alice/'+id,upload_id=id,local_path=str(path),settings_json='{}',status='uploading',expires_at=datetime.utcnow()-timedelta(hours=1)))
  db.commit();storage.cleanup_expired_uploads(db)
 assert deleted==['users/alice/orphan-source']
 assert not (tmp_path/'orphan-source').exists() and (tmp_path/'committed-source').exists()

def test_shared_cloud_configuration_rejects_invalid_private_key(cloud_client,monkeypatch):
 from app.cloud_config import validate_cloud_config
 monkeypatch.setenv('DATABASE_URL','postgresql+psycopg://unused.example.test/test')
 monkeypatch.setenv('CREATOR_STUDIO_SECRET','test-only-studio-secret-with-more-than-32-chars')
 monkeypatch.setenv('CREATOR_ALLOWED_ORIGINS','https://frontend.example.test')
 monkeypatch.setenv('VOICE_ENCRYPTION_KEY','invalid-test-fernet-key')
 with pytest.raises(RuntimeError,match='valid persistent Fernet key'):validate_cloud_config()
