import datetime
import uuid
from sqlalchemy import Column, String, Integer, Float, DateTime, Text, Boolean, ForeignKey, BigInteger
from sqlalchemy.orm import relationship
from app.database import Base

def generate_uuid():
    return str(uuid.uuid4())

class Project(Base):
    owner_id = Column(String(128), nullable=True, index=True)
    __tablename__ = "projects"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    title = Column(String(255), nullable=False)
    source_filename = Column(String(255), nullable=False)
    source_path = Column(String(1024), nullable=False)
    duration = Column(Float, default=0.0)
    width = Column(Integer, default=0)
    height = Column(Integer, default=0)
    fps = Column(Float, default=0.0)
    status = Column(String(50), default="uploaded")  # uploaded, processing, completed, failed
    progress = Column(Integer, default=0)
    current_stage = Column(String(100), default="Ready")
    error_message = Column(Text, nullable=True)
    template_name = Column(String(100), default="Podcast Shorts")
    target_shorts_count = Column(Integer, default=5)
    min_duration = Column(Float, default=75.0)
    max_duration = Column(Float, default=90.0)
    language = Column(String(20), default="auto")  # auto, en, te, hi
    detected_language = Column(String(20), default="en")  # en, te, hi
    caption_language = Column(String(20), default="same")  # same as original
    regenerate_transcript = Column(Boolean, default=False)
    transcription_model = Column(String(50), default="base")  # tiny, base, small
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    clips = relationship("Clip", back_populates="project", cascade="all, delete-orphan")
    creation_mode = Column(String(20), default="long")
    script_text = Column(Text, nullable=True)
    narration_asset_id = Column(String(36), nullable=True)
    voice_settings_json = Column(Text, nullable=True)

    branding_settings_json = Column(Text, nullable=True)
    rights_required = Column(Boolean, default=False)
    rights_review_hash = Column(String(64), nullable=True)
    edit_settings_json = Column(Text, nullable=True)
    source_deleted_at = Column(DateTime, nullable=True)
    exports_deleted_at = Column(DateTime, nullable=True)
    media_state = Column(String(40), default="available")
    retain_until = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    deletion_pending = Column(Boolean, default=False)
    transcript = relationship("Transcript", back_populates="project", uselist=False, cascade="all, delete-orphan")

class Transcript(Base):
    owner_id = Column(String(128), nullable=True, index=True)
    __tablename__ = "transcripts"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False, unique=True)
    language = Column(String(20), default="en")
    full_text = Column(Text, nullable=False, default="")
    segments_json = Column(Text, nullable=False, default="[]")  # List of {id, start, end, text, words: [{word, start, end}]}
    is_edited = Column(Boolean, default=False)
    original_text = Column(Text, nullable=True)
    automatic_segments_json = Column(Text, nullable=True)
    edited_text = Column(Text, nullable=True)
    edited_segments_json = Column(Text, nullable=True)
    active_version = Column(String(20), default="automatic")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    project = relationship("Project", back_populates="transcript")

class Clip(Base):
    owner_id = Column(String(128), nullable=True, index=True)
    __tablename__ = "clips"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id"), nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    hook = Column(String(255), nullable=True)
    start_time = Column(Float, nullable=False)
    end_time = Column(Float, nullable=False)
    duration = Column(Float, nullable=False)
    score = Column(Float, default=85.0)  # 0 - 100 quality score
    reasoning = Column(Text, nullable=True)
    status = Column(String(50), default="suggested")  # suggested, rendering, rendered, failed
    language = Column(String(20), default="en")
    
    # Framing & Crop Settings
    framing_style = Column(String(50), default="center")  # center, blur_background, face_track
    crop_x = Column(Float, nullable=True)
    crop_y = Column(Float, nullable=True)

    # Caption Settings
    caption_preset = Column(String(50), default="Modern Pop")  # Modern Pop, Minimal Clean, Neon Viral, Classic Subtitle, None
    caption_style_json = Column(Text, nullable=True)
    
    @property
    def caption_style(self):
        import json
        return json.loads(self.caption_style_json or "{}")

    # Watermark Settings
    watermark_type = Column(String(50), default="none")  # none, text, logo, both
    watermark_config_json = Column(Text, nullable=True)

    engagement_config_json = Column(Text, nullable=True)

    @property
    def engagement_config(self):
        import json
        from app.services.overlay_layout import DEFAULT_ENGAGEMENT
        return {**DEFAULT_ENGAGEMENT, **json.loads(self.engagement_config_json or "{}")}

    voice_settings_json = Column(Text, nullable=True)
    edit_settings_json = Column(Text, nullable=True)

    @property
    def voice_settings(self):
        import json
        return json.loads(self.voice_settings_json or '{"mode":"original"}')

    @property
    def creation_mode(self):
        return self.project.creation_mode or "long"

    @property
    def canvas_size(self):
        import json
        if self.edit_settings_json:
            from app.timeline import Timeline,output_size
            return output_size(Timeline.model_validate_json(self.edit_settings_json),self.project)
        if self.framing_style=='preserve' or self.voice_settings.get('preserve_video'):
            return self.project.width,self.project.height
        return (720,1280) if self.render_resolution=='720p' else (1080,1920)

    @property
    def canvas_width(self):return self.canvas_size[0]
    @property
    def canvas_height(self):return self.canvas_size[1]

    @property
    def source_width(self):
        return self.project.width

    @property
    def source_height(self):
        return self.project.height

    # Output paths
    thumbnail_path = Column(String(1024), nullable=True)
    preview_video_path = Column(String(1024), nullable=True)
    rendered_video_path = Column(String(1024), nullable=True)
    error_message = Column(Text, nullable=True)
    render_resolution = Column(String(20), default="1080p")  # 1080p, 720p

    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    project = relationship("Project", back_populates="clips")

    @staticmethod
    def media_url(path, owner_id=None):
        from app.security import cloud_mode
        if cloud_mode() and path:
            from app.services.object_storage import signed_get
            return signed_get(path, owner_id)
        from pathlib import Path
        from urllib.parse import quote
        from app.config import STORAGE_DIR
        if not path:
            return None
        try:
            file = Path(path).resolve()
            relative = file.relative_to(STORAGE_DIR.resolve())
            return "/storage/" + quote(relative.as_posix()) if file.is_file() else None
        except ValueError:
            return None

    @property
    def rendered_url(self):
        url = self.media_url(self.rendered_video_path, self.owner_id)
        return f"{url}?v={self.updated_at.isoformat()}" if url and self.updated_at and url.startswith("/storage/") else url

    @property
    def preview_url(self):
        if self.project.source_deleted_at and not self.preview_video_path:return None
        return self.media_url(self.project.source_path, self.owner_id)

    @property
    def thumbnail_url(self):
        return self.media_url(self.thumbnail_path, self.owner_id)

class BrandKit(Base):
    owner_id = Column(String(128), nullable=True, index=True)
    __tablename__ = "brand_kits"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(255), nullable=False)
    logo_path = Column(String(1024), nullable=True)
    text_watermark = Column(String(255), nullable=True)
    watermark_type = Column(String(50), default="both")  # none, logo, text, both
    position = Column(String(50), default="top_center")  # 3x3 positions
    pos_x = Column(Float, default=0.85)  # normalized 0-1
    pos_y = Column(Float, default=0.05)
    scale = Column(Float, default=0.18)  # relative to video width
    opacity = Column(Float, default=0.85)
    color = Column(String(50), default="#FFFFFF")
    font = Column(String(100), default="Montserrat-Bold")
    timing_mode = Column(String(50), default="entire")  # entire, intro, outro, custom
    timing_start = Column(Float, default=0.0)
    timing_end = Column(Float, default=0.0)
    caption_preset = Column(String(50), default="Modern Pop")
    brand_primary_color = Column(String(50), default="#FF0055")
    brand_secondary_color = Column(String(50), default="#00F0FF")
    is_default = Column(Boolean, default=False)
    engagement_config_json = Column(Text, nullable=True)
    watermark_style_json = Column(Text, nullable=True)

    @property
    def engagement_config(self):
        import json
        from app.services.overlay_layout import DEFAULT_ENGAGEMENT
        return {**DEFAULT_ENGAGEMENT, **json.loads(self.engagement_config_json or "{}")}

    @property
    def watermark_style(self):
        import json
        return json.loads(self.watermark_style_json or "{}")

    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

class WatermarkAsset(Base):
    owner_id = Column(String(128), nullable=True, index=True)
    __tablename__ = "watermark_assets"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(255), nullable=False)
    file_path = Column(String(1024), nullable=False)
    file_type = Column(String(50), nullable=False)  # png, jpeg, svg
    width = Column(Integer, default=0)
    height = Column(Integer, default=0)
    has_alpha = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class ApplicationSetting(Base):
    owner_id = Column(String(128), nullable=True, index=True)
    __tablename__ = "settings"

    key = Column(String(100), primary_key=True)
    value = Column(Text, nullable=False)


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"
    id = Column(String(36), primary_key=True, default=generate_uuid)
    owner_id = Column(String(128), nullable=True, index=True)
    kind = Column(String(30), nullable=False)
    target_id = Column(String(36), nullable=False, index=True)
    status = Column(String(30), default="queued", index=True)
    attempts = Column(Integer, default=0)
    worker_id = Column(String(36), nullable=True)
    lease_until = Column(DateTime, nullable=True)
    error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class UploadSession(Base):
    __tablename__ = "upload_sessions"
    id = Column(String(36), primary_key=True, default=generate_uuid)
    owner_id = Column(String(128), nullable=True, index=True)
    project_id = Column(String(36), nullable=False)
    filename = Column(String(255), nullable=False)
    file_size = Column(BigInteger, nullable=False)
    object_key = Column(String(1024), nullable=False)
    upload_id = Column(String(1024), nullable=False)
    local_path = Column(String(1024), nullable=False)
    settings_json = Column(Text, nullable=False)
    status = Column(String(30), default="uploading")
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
