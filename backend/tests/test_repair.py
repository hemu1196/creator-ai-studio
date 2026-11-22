from app.services.ai_highlighter import detect_highlight_clips

def test_no_invented_highlights_without_speech():
 assert detect_highlight_clips([],600)==[]

def test_short_source_does_not_claim_requested_duration():
 assert detect_highlight_clips([{'start':0,'end':30,'text':'A real sentence.'}],30,min_duration=75)==[]

def test_ninety_seconds_produces_one_distinct_clip():
 segments=[{'start':i,'end':i+5,'text':'Here is why a complete sentence matters.'} for i in range(0,90,5)]
 clips=detect_highlight_clips(segments,90,7,75,90)
 assert len(clips)==1 and 75<=clips[0]['duration']<=90

def test_interval_selection_can_fill_seven_without_overlap():
 segments=[{'start':i,'end':i+5,'text':'Here is why a complete sentence matters.'} for i in range(0,600,5)]
 clips=detect_highlight_clips(segments,600,7,75,90)
 assert len(clips)==7
 assert all(a['end_time']<=b['start_time'] for a,b in zip(clips,clips[1:]))

def test_synthesis_settings_rejected_without_removing_original():
 import pytest
 from fastapi import HTTPException
 from app.voice_schemas import VoiceSettings,validate_settings
 assert validate_settings(VoiceSettings(),None,'local').mode=='original'
 with pytest.raises(HTTPException,match='removed'):
  validate_settings(VoiceSettings(mode='cloned',replacement_confirmed=True),None,'local')


def test_idle_embedded_worker_reports_available(monkeypatch,tmp_path):
 from app import security
 from app.services import resource_monitor as monitor
 monkeypatch.setattr(security,'cloud_mode',lambda:False)
 monkeypatch.setattr(monitor,'TEMP_DIR',tmp_path)
 status=monitor.snapshot()
 assert status['live_workers']==1
 assert status['worker_mode']=='embedded local executor'
