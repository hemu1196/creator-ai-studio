"""Private rights records, complaints, and retryable media lifecycle requests."""
from sqlalchemy import Column,String,Text,DateTime,Float,Boolean
from app.database import Base
from app.models import generate_uuid
from datetime import datetime

class RightsAsset(Base):
    __tablename__='rights_assets'
    id=Column(String(36),primary_key=True,default=generate_uuid)
    owner_id=Column(String(128),index=True,nullable=False)
    project_id=Column(String(36),index=True,nullable=False)
    kind=Column(String(30),nullable=False)
    category=Column(String(40),nullable=False)
    title=Column(String(240),nullable=False)
    holder=Column(String(240),nullable=False)
    source_url=Column(Text,default='')
    license_type=Column(String(160),default='')
    license_reference=Column(Text,default='')
    permission=Column(Text,default='')
    attribution=Column(Text,default='')
    attribution_required=Column(Boolean,default=False)
    platforms=Column(Text,default='')
    restrictions=Column(Text,default='')
    expires_at=Column(DateTime,nullable=True)
    document_path=Column(Text,nullable=True)
    media_path=Column(Text,nullable=True)
    duration=Column(Float,nullable=True)
    declared_at=Column(DateTime,default=datetime.utcnow)

class ContentReport(Base):
    __tablename__='content_reports'
    id=Column(String(36),primary_key=True,default=generate_uuid)
    owner_id=Column(String(128),index=True,nullable=False)
    project_id=Column(String(36),index=True,nullable=True)
    kind=Column(String(30),nullable=False)
    description=Column(Text,nullable=False)
    contact=Column(String(320),nullable=False)
    reference=Column(Text,default='')
    status=Column(String(30),default='submitted')
    decision=Column(Text,nullable=True)
    reviewed_by=Column(String(128),nullable=True)
    created_at=Column(DateTime,default=datetime.utcnow)

class MediaDeletion(Base):
    __tablename__='media_deletions'
    id=Column(String(36),primary_key=True,default=generate_uuid)
    owner_id=Column(String(128),index=True,nullable=True)
    project_id=Column(String(36),index=True,nullable=False)
    scope=Column(String(30),nullable=False)
    reason=Column(String(30),default='deleted')
    status=Column(String(30),default='pending')
    error=Column(Text,nullable=True)
    created_at=Column(DateTime,default=datetime.utcnow)

class AccountDeletion(Base):
    __tablename__='account_deletions'
    id=Column(String(36),primary_key=True,default=generate_uuid)
    owner_id=Column(String(128),nullable=False,index=True,unique=True)
    status=Column(String(40),default='requested')
    error=Column(Text,nullable=True)
    created_at=Column(DateTime,default=datetime.utcnow)

class ReportAudit(Base):
    __tablename__='report_audits'
    id=Column(String(36),primary_key=True,default=generate_uuid)
    owner_id=Column(String(128),nullable=False,index=True)
    report_id=Column(String(36),nullable=True,index=True)
    actor_id=Column(String(128),nullable=False)
    action=Column(String(40),nullable=False)
    detail=Column(Text,nullable=True)
    created_at=Column(DateTime,default=datetime.utcnow)
