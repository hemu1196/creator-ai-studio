"""Private voice and narration records. Reference paths never appear in public responses."""
import datetime
import uuid
from sqlalchemy import Column,String,Text,DateTime,Float,Integer,Boolean
from app.database import Base

def uid():return str(uuid.uuid4())
def now():return datetime.datetime.utcnow()

class VoiceProfile(Base):
    __tablename__='voice_profiles'
    id=Column(String(36),primary_key=True,default=uid)
    owner_id=Column(String(128),nullable=False,index=True)
    name=Column(String(100),nullable=False)
    language=Column(String(10),default='en')
    status=Column(String(40),default='awaiting_recordings')
    provider=Column(String(40),default='maya2-native')
    model_version=Column(String(160),default='maya-research/maya2-native')
    reference_path=Column(Text,nullable=True)
    challenge_audio_path=Column(Text,nullable=True)
    sample_sha256=Column(String(64),nullable=True,index=True)
    challenge_phrase=Column(Text,nullable=False)
    challenge_expires=Column(DateTime,nullable=False)
    challenge_used_at=Column(DateTime,nullable=True)
    consent_version=Column(String(40),nullable=True)
    consent_at=Column(DateTime,nullable=True)
    revoked_at=Column(DateTime,nullable=True)
    deleted_at=Column(DateTime,nullable=True)
    quality_json=Column(Text,nullable=True)
    reference_text=Column(Text,nullable=True)
    review_method=Column(String(30),nullable=True)
    reviewed_by=Column(String(128),nullable=True)
    review_notes=Column(Text,nullable=True)
    reviewed_at=Column(DateTime,nullable=True)
    error=Column(Text,nullable=True)
    created_at=Column(DateTime,default=now)

class NarrationAsset(Base):
    __tablename__='narration_assets'
    id=Column(String(36),primary_key=True,default=uid)
    owner_id=Column(String(128),nullable=False,index=True)
    profile_id=Column(String(36),nullable=True,index=True)
    project_id=Column(String(36),nullable=True,index=True)
    clip_id=Column(String(36),nullable=True,index=True)
    mode=Column(String(24),default='uploaded')
    text=Column(Text,default='')
    language=Column(String(10),default='en')
    narrator=Column(String(80),nullable=True)
    status=Column(String(30),default='queued')
    file_path=Column(Text,nullable=True)
    duration=Column(Float,default=0)
    transcript_json=Column(Text,nullable=True)
    synthetic=Column(Boolean,default=False)
    error=Column(Text,nullable=True)
    created_at=Column(DateTime,default=now)

class VoiceAudit(Base):
    __tablename__='voice_audit'
    id=Column(String(36),primary_key=True,default=uid)
    owner_id=Column(String(128),nullable=False,index=True)
    actor_id=Column(String(128),nullable=False)
    profile_id=Column(String(36),nullable=True,index=True)
    action=Column(String(60),nullable=False)
    detail=Column(Text,default='')
    created_at=Column(DateTime,default=now)
