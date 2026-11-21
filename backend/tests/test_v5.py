import json
from pathlib import Path
import pytest
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Project,Clip,BrandKit
from app.security import configure_tenant_session
from app.services.overlay_layout import compose_branding,watermark_tile,engagement_layer
from app.services.watermark_renderer import sanitize_svg

def overlaps(a,b):
 return a[0]<b[0]+b[2] and a[0]+a[2]>b[0] and a[1]<b[1]+b[3] and a[1]+a[3]>b[1]

@pytest.mark.parametrize('text',['Hema Chandra — Creator','హేమచంద్ర తెలుగు ఛానల్','हेमचंद्र हिंदी चैनल','A very long creator channel name '*8])
def test_branding_inside_safe_zones(text):
 layer,layout=compose_branding({'type':'text','text':text,'position':'top_center'})
 rects=layout['rects']
 for rect in rects.values():
  x,y,w,h=rect
  assert x>=0 and y>=0 and x+w<=1080 and y+h<=1920
  assert not overlaps(rect,layout['caption_safe_zone'])
 assert abs(rects['watermark'][0]+rects['watermark'][2]/2-540)<=1
 assert not overlaps(rects['subscribe'],rects['like'])
 assert layer.getbbox()

@pytest.mark.parametrize('position',['bottom_center','middle_left','custom'])
def test_collision_resolution(position):
 _,layout=compose_branding({'type':'text','text':'My brand','position':position,'pos_y':0.8,'pos_x':0.9}, {'subscribe_x':0.5,'like_x':0.5})
 rects=list(layout['rects'].values())
 assert all(not overlaps(a,b) for i,a in enumerate(rects) for b in rects[i+1:])

def test_explicit_overlay_opt_out():
 layer,_=compose_branding({'type':'none'},{'subscribe_enabled':False,'like_enabled':False})
 assert layer.getbbox() is None

@pytest.mark.parametrize('svg',['<svg onmouseover="alert(1)"/>','<!DOCTYPE svg><svg/>','<svg><image href="file:///etc/passwd"/></svg>','<svg><style>@import "https://example.com";</style></svg>'])
def test_svg_active_content_rejected(svg):
 with pytest.raises(ValueError):sanitize_svg(svg)

def test_two_tenant_database_privacy():
 engine=create_engine('sqlite://');Base.metadata.create_all(engine);factory=sessionmaker(bind=engine)
 with factory() as db:
  db.add_all([Project(id='a-project',owner_id='alice',title='Alice private',source_filename='a.mp4',source_path='/tmp/a.mp4'),Project(id='b-project',owner_id='bob',title='Bob private',source_filename='b.mp4',source_path='/tmp/b.mp4'),BrandKit(id='bob-kit',owner_id='bob',name='Bob logo',is_default=True)])
  db.commit()
 with factory() as alice:
  configure_tenant_session(alice,'alice')
  assert [p.id for p in alice.query(Project).all()]==['a-project']
  assert alice.query(Project).filter(Project.id=='b-project').first() is None
  assert alice.query(BrandKit).first() is None
  assert alice.query(Project).filter(Project.id=='b-project').update({'title':'stolen'})==0
  alice.add(BrandKit(id='alice-kit',name='My branding'));alice.commit()
 with factory() as bob:
  configure_tenant_session(bob,'bob')
  assert bob.query(Project).first().title=='Bob private'
  assert bob.query(BrandKit).filter(BrandKit.id=='alice-kit').first() is None
 engine.dispose()

def test_no_synthetic_transcript_on_whisper_failure(monkeypatch,tmp_path):
 import sys,types
 from app.services.ai_transcription import transcribe_audio
 source=tmp_path/'real-placeholder.wav';source.write_bytes(b'RIFF')
 def fail(*args,**kwargs):raise RuntimeError('model unavailable')
 monkeypatch.setitem(sys.modules,'whisper',types.SimpleNamespace(load_model=fail))
 with pytest.raises(RuntimeError,match='no synthetic transcript'):transcribe_audio(str(source))


def test_svg_is_rasterized_to_real_png(tmp_path):
 from app.services.watermark_renderer import rasterize_svg
 path=tmp_path/'logo.png'
 rasterize_svg(sanitize_svg('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><rect width="100" height="100" fill="#6366f1"/></svg>'),path)
 image=Image.open(path);assert image.size==(1024,1024) and image.format=='PNG'


def test_social_settings_persist_in_brand_kit():
 engine=create_engine('sqlite://');Base.metadata.create_all(engine);factory=sessionmaker(bind=engine)
 with factory() as db:
  db.add(BrandKit(id='persist',name='My channel',position='top_center',engagement_config_json=json.dumps({'subscribe_text':'మరిన్ని వీడియోలు','like_text':'पसंद करें'})))
  db.commit()
 with factory() as db:
  kit=db.get(BrandKit,'persist');assert kit.engagement_config['subscribe_text']=='మరిన్ని వీడియోలు'
  assert kit.engagement_config['subscribe_enabled'] is True
 engine.dispose()
