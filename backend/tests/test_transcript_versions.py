import json
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app.models import Project,Transcript,Clip,BrandKit
from app.transcript_versions import store_automatic
client=TestClient(app)

@pytest.fixture
def project():
 import uuid
 id=str(uuid.uuid4())
 with SessionLocal() as db:
  p=Project(id=id,title='Persistence fixture',source_filename='fixture.mp4',source_path='/unused',duration=20,status='completed')
  t=Transcript(project=p,full_text='Automatic words.',original_text='Automatic words.',segments_json=json.dumps([{'start':0,'end':4,'text':'Automatic words.','words':[{'word':'Automatic','start':0,'end':2},{'word':'words.','start':2,'end':4}]}]))
  c=Clip(id=id,project=p,title='Fixture',start_time=0,end_time=10,duration=10,watermark_type='text',watermark_config_json=json.dumps({'type':'text','text':'Keep me','position':'top_center','opacity':0.4,'scale':0.2,'offset_x':0.03,'timing_mode':'intro'}))
  db.add_all([p,t,c]);db.commit()
 yield id
 with SessionLocal() as db:
  p=db.get(Project,id)
  if p:db.delete(p);db.commit()

def test_arbitrary_text_edit_and_version_switch_persist(project):
 before=client.get(f'/api/projects/{project}/transcript').json()
 text='My own correction with more words.'
 saved=client.patch(f'/api/transcripts/{project}',json={'full_text':text});assert saved.status_code==200,saved.text
 after=client.get(f'/api/projects/{project}/transcript').json();assert after['full_text']==text and after['active_version']=='edited'
 assert after['automatic']==before['automatic']
 assert client.patch(f'/api/transcripts/{project}',json={'active_version':'automatic'}).json()['full_text']=='Automatic words.'
 assert client.patch(f'/api/transcripts/{project}',json={'active_version':'edited'}).json()['full_text']==text
 with SessionLocal() as db:assert db.query(Transcript).filter_by(project_id=project).one().edited_text==text

def test_automatic_regeneration_cannot_replace_manual_version(project):
 client.patch(f'/api/transcripts/{project}',json={'full_text':'Keep my manual text.'})
 with SessionLocal() as db:
  t=db.query(Transcript).filter_by(project_id=project).one()
  store_automatic(db,t,{'full_text':'New automatic.','segments':[{'start':0,'end':4,'text':'New automatic.'}],'language':'en'},regenerate=True);db.commit()
 after=client.get(f'/api/projects/{project}/transcript').json()
 assert after['full_text']=='Keep my manual text.' and after['automatic']['full_text']=='New automatic.'

def test_timestamp_edits_validate_and_persist(project):
 segments=[{'start':1,'end':5,'text':'Changed timed words'}]
 assert client.patch(f'/api/transcripts/{project}',json={'segments':segments}).status_code==200
 after=client.get(f'/api/projects/{project}/transcript').json();assert after['segments'][0]['start']==1
 assert after['segments'][0]['words'][-1]['end']==5
 assert client.patch(f'/api/transcripts/{project}',json={'segments':[{'start':5,'end':50,'text':'invalid'}]}).status_code==422
 assert client.get(f'/api/projects/{project}/transcript').json()['segments'][0]['end']==5

@pytest.mark.parametrize('position',['top_left','top_right'])
def test_position_patch_preserves_settings_and_ignores_default_kit(project,position):
 before=client.get('/api/clips/'+project).json()['watermark_config']
 with SessionLocal() as db:
  kit=BrandKit(name='Conflicting default',is_default=True,position='bottom_center',watermark_type='text');db.add(kit);db.commit();kid=kit.id
 try:
  r=client.patch(f'/api/clips/{project}/watermark-position',json={'position':position});assert r.status_code==200,r.text
  after=client.get('/api/clips/'+project).json()['watermark_config'];assert after=={**before,'position':position}
 finally:
  with SessionLocal() as db:db.delete(db.get(BrandKit,kid));db.commit()

def test_legacy_manual_edits_survive_initialization(project):
 with SessionLocal() as db:
  t=db.query(Transcript).filter_by(project_id=project).one();t.is_edited=True;t.full_text='Legacy saved correction';db.commit()
 after=client.get(f'/api/projects/{project}/transcript').json()
 assert after['active_version']=='edited' and after['edited']['full_text']=='Legacy saved correction'
 assert client.patch(f'/api/transcripts/{project}',json={'active_version':'automatic'}).status_code==409
