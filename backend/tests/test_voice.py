"""Voice safety tests do not claim real enrollment or cloned-audio acceptance."""
import json
from datetime import datetime,timedelta
from pathlib import Path
import pytest
from test_cloud_security import cloud_client,asset_form
from app.voice_models import VoiceProfile,NarrationAsset


def test_ai_voice_routes_removed(cloud_client):
 client,bearer,_=cloud_client
 for path in ('/api/voices','/api/narrations'):
  assert client.post(path,headers=bearer('alice'),json={}).status_code==404
 assert client.get('/api/voice-capabilities',headers=bearer('alice')).status_code==404


def test_original_and_uploaded_settings_remain_supported():
 from app.voice_schemas import VoiceSettings
 assert VoiceSettings(mode='original').mode=='original'
 assert VoiceSettings(mode='uploaded',replacement_confirmed=True).mode=='uploaded'
