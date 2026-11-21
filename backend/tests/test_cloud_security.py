"""Offline cryptographic/tenant/lease tests. These do not substitute for deployed account tests."""
import time
from datetime import datetime,timedelta
from types import SimpleNamespace
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.main import app
from app.database import Base,get_db
from app.models import Project,Clip,BrandKit,ProcessingJob,WatermarkAsset
from app.security import configure_tenant_session,principal
from app.config import STORAGE_DIR

@pytest.fixture
def cloud_client(monkeypatch):
 from app import security
 key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
 public=key.public_key()
 monkeypatch.setenv('CREATOR_MODE','cloud');monkeypatch.setenv('SUPABASE_URL','https://auth.example.test');monkeypatch.setenv('SUPABASE_ANON_KEY','public-test-key')
 for name,value in {'S3_BUCKET':'test-private','S3_ENDPOINT_URL':'https://storage.example.test','S3_ACCESS_KEY_ID':'test-key','S3_SECRET_ACCESS_KEY':'test-secret'}.items():monkeypatch.setenv(name,value)
 monkeypatch.setenv('CREATOR_ALLOWED_EMAILS','alice@example.test,bob@example.test')
 monkeypatch.setattr(security,'key_client',lambda:SimpleNamespace(get_signing_key_from_jwt=lambda token:SimpleNamespace(key=public)))
 def auth_user(url,headers,timeout):
  claims=jwt.decode(headers['Authorization'][7:],options={'verify_signature':False})
  return SimpleNamespace(raise_for_status=lambda:None,json=lambda:{'id':claims['sub'],'email_confirmed_at':'2026-01-01'})
 monkeypatch.setattr(security.httpx,'get',auth_user)
 engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool);Base.metadata.create_all(engine);factory=sessionmaker(bind=engine)
 with factory() as db:
  for owner in ['alice','bob']:
   p=Project(id=owner+'-project',owner_id=owner,title=owner,source_filename='video.mp4',source_path=str(STORAGE_DIR/'videos'/f'{owner}.mp4'))
   c=Clip(id=owner+'-clip',owner_id=owner,project=p,title=owner,start_time=0,end_time=10,duration=10)
   db.add_all([p,c,BrandKit(id=owner+'-brand',owner_id=owner,name=owner)])
  db.add(WatermarkAsset(id='bob-logo',owner_id='bob',name='logo',file_path=str(STORAGE_DIR/'watermarks'/'bob.png'),file_type='png'))
  db.commit()
 def scoped_db():
  with factory() as db:
   claims=principal.get()
   if claims:configure_tenant_session(db,claims['sub'])
   yield db
 app.dependency_overrides[get_db]=scoped_db
 def bearer(owner,**extra):
  now=int(time.time());claims={'sub':owner,'email':owner+'@example.test','role':'authenticated','iss':'https://auth.example.test/auth/v1','aud':'authenticated','iat':now,'exp':now+300,**extra}
  return {'Authorization':'Bearer '+jwt.encode(claims,key,algorithm='RS256')}
 try:yield TestClient(app),bearer,factory
 finally:app.dependency_overrides.clear();engine.dispose();security._confirmed.clear()

def test_anonymous_forged_and_expired_tokens(cloud_client):
 client,bearer,_=cloud_client
 assert client.get('/api/projects').status_code==401
 assert client.get('/api/projects',headers={'Authorization':'Bearer forged'}).status_code==401
 assert client.get('/api/projects',headers=bearer('alice',exp=1)).status_code==401
 assert client.get('/storage/videos/bob.mp4').status_code==404
 assert client.post('/api/upload',headers=bearer('alice'),content=b'not-a-multipart-body').status_code==409

def test_cross_account_api_access(cloud_client):
 client,bearer,_=cloud_client;alice=bearer('alice');bob=bearer('bob')
 assert [p['id'] for p in client.get('/api/projects',headers=alice).json()]==['alice-project']
 assert [p['id'] for p in client.get('/api/projects',headers=bob).json()]==['bob-project']
 for path in ['/api/projects/bob-project','/api/clips/bob-clip','/api/clips/bob-clip/download-token','/api/projects/bob-project/transcript']:
  assert client.get(path,headers=alice).status_code==404
 assert client.post('/api/clips/bob-clip/render',headers=alice).status_code==404
 assert client.delete('/api/projects/bob-project',headers=alice).status_code==404
 assert [b['id'] for b in client.get('/api/brand-kits',headers=alice).json()]==['alice-brand']
 response=client.patch('/api/clips/alice-clip',headers=alice,json={'watermark_config':{'type':'logo','logo_path':str(STORAGE_DIR/'watermarks'/'bob.png')}})
 assert response.status_code==403
 assert client.get('/api/admin/status',headers=alice).status_code==403

def test_reject_unverified_email(cloud_client,monkeypatch):
 from app import security
 client,bearer,_=cloud_client
 monkeypatch.setattr(security.httpx,'get',lambda *a,**k:SimpleNamespace(raise_for_status=lambda:None,json=lambda:{'id':'alice','email_confirmed_at':None}))
 assert client.get('/api/projects',headers=bearer('alice')).status_code==403

def test_worker_crash_lease_recovery(monkeypatch,tmp_path):
 from app.services import jobs
 engine=create_engine('sqlite:///'+str(tmp_path/'jobs.db'));Base.metadata.create_all(engine);factory=sessionmaker(bind=engine)
 monkeypatch.setattr(jobs,'SessionLocal',factory)
 id=jobs.enqueue('render','actual-clip','alice')
 assert jobs.claim('worker-one')==id
 assert jobs.claim('worker-two') is None
 with factory() as db:
  job=db.get(ProcessingJob,id);job.lease_until=datetime.utcnow()-timedelta(seconds=1);db.commit()
 assert jobs.claim('worker-two')==id
 with factory() as db:
  job=db.get(ProcessingJob,id);assert job.attempts==2 and job.worker_id=='worker-two'
  job.attempts=3;job.lease_until=datetime.utcnow()-timedelta(seconds=1);db.commit()
 assert jobs.claim('worker-three') is None
 with factory() as db:assert db.get(ProcessingJob,id).status=='failed'
 engine.dispose()

@pytest.fixture
def asset_form(cloud_client,monkeypatch,tmp_path):
 """Real ticket claims/decryption/handlers, with object bytes substituted for offline tests."""
 import base64,json,uuid,shutil
 from pathlib import Path
 from cryptography.fernet import Fernet
 from cryptography.hazmat.primitives.ciphers.aead import AESGCM
 from app import asset_uploads
 from app.models import UploadSession
 from app.services import object_storage,private_voice_storage
 _,_,factory=cloud_client
 monkeypatch.setattr(asset_uploads,'SessionLocal',factory)
 monkeypatch.setattr(private_voice_storage,'PRIVATE_DIR',tmp_path/'private')
 monkeypatch.setenv('VOICE_ENCRYPTION_KEY',Fernet.generate_key().decode());private_voice_storage.cipher.cache_clear()
 objects={};deleted=[]
 def download(path,owner):
  p=Path(path);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(objects[str(path)]);return str(p)
 monkeypatch.setattr(object_storage,'ensure_local',download)
 monkeypatch.setattr(object_storage,'delete_key',lambda key,voice=False:deleted.append(key))
 monkeypatch.setattr(object_storage,'publish',lambda *a,**k:None)
 monkeypatch.setattr(object_storage,'signed_get',lambda *a,**k:'https://storage.example.test/private-ticket')
 def form(target,files,fields=None,owner='alice'):
  ids={}
  for field,(filename,data) in files.items():
   id=str(uuid.uuid4());_,private=asset_uploads.spec(target,field)
   meta={'asset_form':True,'target':target,'field':field,'filename':filename,'content_type':'application/octet-stream','private':private}
   if private:
    key=AESGCM.generate_key(bit_length=256);nonce=__import__('os').urandom(12)
    data=AESGCM(key).encrypt(nonce,data,None)
    meta.update(wrapped_key=private_voice_storage.cipher().encrypt(key).decode(),nonce=base64.b64encode(nonce).decode())
   path=str(tmp_path/'staging'/id);objects[path]=data
   with factory() as db:
    db.add(UploadSession(id=id,owner_id=owner,project_id=id,filename=filename,file_size=len(data),object_key='users/'+owner+'/temp/'+id,upload_id=id,local_path=path,settings_json=json.dumps(meta),status='ready',expires_at=datetime.utcnow()+timedelta(hours=1)));db.commit()
   ids[field]=id
  return {'_asset_form':{'fields':fields or {},'files':ids}}
 form.objects=objects;form.deleted=deleted
 try:yield form
 finally:private_voice_storage.cipher.cache_clear()
