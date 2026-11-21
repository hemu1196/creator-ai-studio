"""Voice safety tests do not claim real enrollment or cloned-audio acceptance."""
import json
from datetime import datetime,timedelta
from pathlib import Path
import pytest
from test_cloud_security import cloud_client,asset_form
from app.voice_models import VoiceProfile,NarrationAsset


def test_multiple_private_profiles_and_cross_account_denial(cloud_client,monkeypatch):
 client,bearer,factory=cloud_client;alice=bearer('alice');bob=bearer('bob')
 one=client.post('/api/voices',headers=alice,json={'name':'Privacy Test Voice','language':'en'})
 two=client.post('/api/voices',headers=alice,json={'name':'Second Private Profile','language':'te'})
 assert one.status_code==two.status_code==200
 first,second=one.json(),two.json();assert first['id']!=second['id'] and first['challenge']!=second['challenge']
 assert first['status']=='awaiting_recordings' and not first.get('reference_path')
 assert len(client.get('/api/voices',headers=alice).json())==2
 assert client.get('/api/voices',headers=bob).json()==[]
 for suffix in ['challenge','reference']:
  assert client.get(f"/api/voices/{first['id']}/{suffix}",headers=bob).status_code==404
 assert client.patch('/api/voices/'+first['id'],headers=bob,json={'name':'stolen'}).status_code==404
 assert client.delete('/api/voices/'+first['id'],headers=bob).status_code==404
 monkeypatch.setenv('VOICE_SERVICE_URL','https://model.example.test');monkeypatch.setenv('VOICE_VALIDATED_LANGUAGES','en')
 assert client.post('/api/narrations',headers=bob,json={'profile_id':first['id'],'text':'not authorized','language':'en'}).status_code==404
 assert client.post('/api/narrations',headers=alice,json={'profile_id':first['id'],'text':'not independently verified','language':'en'}).status_code==403


def test_consent_and_expired_challenge_fail_closed(cloud_client,asset_form):
 client,bearer,factory=cloud_client;headers=bearer('alice')
 profile=client.post('/api/voices',headers=headers,json={'name':'Consent Test'}).json()
 path='/api/voices/'+profile['id']+'/recordings'
 files={'reference':('sample.wav',b'RIFF','audio/wav'),'challenge':('challenge.wav',b'RIFF','audio/wav')}
 assert client.post(path,headers=headers,json=asset_form(path,{'reference':('sample.wav',b'RIFF'),'challenge':('challenge.wav',b'RIFF')},{'consent':'false','consent_version':'owned-voice-v1'})).status_code==422
 with factory() as db:
  p=db.get(VoiceProfile,profile['id']);p.challenge_expires=datetime.utcnow()-timedelta(seconds=1);db.commit()
 assert client.post(path,headers=headers,json=asset_form(path,{'reference':('sample.wav',b'RIFF'),'challenge':('challenge.wav',b'RIFF')},{'consent':'true','consent_version':'owned-voice-v1'})).status_code==410
 with factory() as db:
  assert db.get(VoiceProfile,profile['id']).reference_path is None


def test_revocation_and_deletion_block_future_synthesis(cloud_client,monkeypatch):
 client,bearer,factory=cloud_client;headers=bearer('alice')
 p=client.post('/api/voices',headers=headers,json={'name':'Revocation Test'}).json();id=p['id']
 with factory() as db:
  profile=db.get(VoiceProfile,id);profile.status='verified';profile.consent_at=datetime.utcnow();profile.review_method='live_call';db.commit()
 assert client.post('/api/voices/'+id+'/revoke',headers=headers).status_code==200
 monkeypatch.setenv('VOICE_SERVICE_URL','https://model.example.test');monkeypatch.setenv('VOICE_VALIDATED_LANGUAGES','en')
 assert client.post('/api/narrations',headers=headers,json={'profile_id':id,'text':'blocked after revocation','language':'en'}).status_code==403
 from app.services import voice_worker
 monkeypatch.setattr(voice_worker,'dispatch_voice',lambda *args:None)
 assert client.delete('/api/voices/'+id,headers=headers).json()['status']=='deletion_pending'
 assert client.post('/api/narrations',headers=headers,json={'profile_id':id,'text':'blocked after deletion','language':'en'}).status_code==404


def test_owner_cannot_self_approve_voice(cloud_client):
 client,bearer,_=cloud_client;headers=bearer('alice');p=client.post('/api/voices',headers=headers,json={'name':'Not self verified'}).json()
 r=client.post('/api/voices/'+p['id']+'/review',headers=headers,json={'method':'live_call','notes':'I am trying to approve myself without administrator access.','ownership_confirmed':True})
 assert r.status_code==403


def test_reference_encryption_is_private(tmp_path,monkeypatch):
 from app.services import private_voice_storage as storage
 monkeypatch.setattr(storage,'PRIVATE_DIR',tmp_path/'private');monkeypatch.setattr(storage,'cloud_mode',lambda:False)
 storage.cipher.cache_clear()
 try:
  payload=b'private-owned-recording-bytes'
  path=storage.store('server-generated-id','reference',payload,'alice')
  assert Path(path).read_bytes()!=payload and payload not in Path(path).read_bytes()
  assert storage.read(path,'server-generated-id','reference','alice')==payload
  assert Path(path).stat().st_mode & 0o777==0o600
 finally:storage.cipher.cache_clear()


def test_unconfigured_synthesis_is_not_mocked(monkeypatch,tmp_path):
 from app.services.voice_synthesis import capabilities,MayaNativeService
 monkeypatch.delenv('VOICE_SERVICE_URL',raising=False);monkeypatch.delenv('VOICE_VALIDATED_LANGUAGES',raising=False)
 assert capabilities()['available'] is False
 with pytest.raises(RuntimeError,match='not been configured'):MayaNativeService()
 assert not (tmp_path/'out.wav').exists()
 monkeypatch.setenv('VOICE_SERVICE_URL','https://model.example.test')
 with pytest.raises(ValueError,match='not passed'):MayaNativeService().synthesize('Hello','te',tmp_path/'out.wav',narrator='Sreekar')
 assert not (tmp_path/'out.wav').exists()


def test_admin_cannot_approve_own_voice(cloud_client,monkeypatch):
 from app import voice_api
 from app.voice_models import VoiceProfile
 from datetime import datetime
 client,bearer,factory=cloud_client
 monkeypatch.setenv('CREATOR_ADMIN_IDS','alice')
 monkeypatch.setattr(voice_api,'SessionLocal',factory)
 with factory() as db:
  db.add(VoiceProfile(id='self-review',owner_id='alice',name='Own voice',status='pending_review',consent_at=datetime.utcnow(),challenge_phrase='private test challenge',challenge_expires=datetime.utcnow()))
  db.commit()
 r=client.post('/api/voices/self-review/review',headers=bearer('alice'),json={'method':'live_call','notes':'An admin is trying to approve their own personal voice profile.','ownership_confirmed':True})
 assert r.status_code==403


def test_provider_registration_names_fit_real_upstream_contract():
 from app.services.voice_synthesis import request_voice_id,profile_prefix
 user='11111111-1111-1111-1111-111111111111';profile='22222222-2222-2222-2222-222222222222'
 first=request_voice_id(user,profile,'request-one');second=request_voice_id(user,profile,'request-two')
 assert len(first)<=64 and first.startswith(profile_prefix(user,profile)+'_')
 assert first!=second and request_voice_id('another-owner',profile,'request-one')!=first
