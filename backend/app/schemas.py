from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from app.voice_schemas import VoiceSettings

class ProjectCreate(BaseModel):
    title: Optional[str] = None
    template_name: Optional[str] = "Podcast Shorts"
    target_shorts_count: Optional[int] = 5
    min_duration: Optional[float] = 75.0
    max_duration: Optional[float] = 90.0
    language: Optional[str] = "auto"
    caption_language: Optional[str] = "same"
    transcription_model: Optional[str] = "base"

class UrlInspectRequest(BaseModel):
    url: str

class UrlImportRequest(BaseModel):
    rights: Dict[str, Any] = Field(default_factory=dict)
    url: str
    title: Optional[str] = None
    template_name: Optional[str] = "Podcast Shorts"
    target_shorts_count: Optional[int] = 5
    min_duration: Optional[float] = 75.0
    max_duration: Optional[float] = 90.0
    language: Optional[str] = "auto"
    caption_language: Optional[str] = "same"
    transcription_model: Optional[str] = "base"

class WatermarkConfig(BaseModel):
    type: Literal["none", "text", "logo", "both"] = "none"
    logo_path: Optional[str] = None
    text: Optional[str] = Field("", max_length=240)
    position: str = "top_center"  # 3x3 positions
    pos_x: Optional[float] = None
    pos_y: Optional[float] = None
    scale: float = Field(0.18, ge=0.04, le=0.65)
    opacity: float = Field(0.85, ge=0, le=1)
    color: str = Field("#FFFFFF", pattern=r"^#[0-9a-fA-F]{6}$")
    font: str = "Montserrat-Bold"
    timing_mode: Literal["entire", "intro", "outro", "custom"] = "entire"
    timing_start: float = 0.0
    timing_end: float = 0.0
    shadow: bool = False
    shadow_opacity: float = Field(0.4, ge=0, le=1)
    top_margin: float = Field(0.045, ge=0.02, le=0.2)
    max_width: float = Field(0.84, ge=0.1, le=0.9)
    max_height: float = Field(0.13, ge=0.03, le=0.2)
    padding: float = Field(16, ge=0, le=60)
    background_color: str = Field("#111827", pattern=r"^#[0-9a-fA-F]{6}$")
    background_opacity: float = Field(0.55, ge=0, le=1)
    radius: float = Field(24, ge=0, le=120)
    border_color: str = Field("#ffffff", pattern=r"^#[0-9a-fA-F]{6}$")
    border_width: float = Field(0, ge=0, le=8)
    offset_x: float = Field(0, ge=-0.5, le=0.5)
    offset_y: float = Field(0, ge=-0.5, le=0.5)

class EngagementConfig(BaseModel):
    subscribe_enabled: bool = True
    like_enabled: bool = True
    subscribe_text: str = Field("SUBSCRIBE FOR MORE", max_length=120)
    like_text: str = Field("LIKE", max_length=80)
    subscribe_color: str = Field("#dc2626", pattern=r"^#[0-9a-fA-F]{6}$")
    like_color: str = Field("#172554", pattern=r"^#[0-9a-fA-F]{6}$")
    text_color: str = Field("#ffffff", pattern=r"^#[0-9a-fA-F]{6}$")
    opacity: float = Field(0.95, ge=0, le=1)
    scale: float = Field(1.0, ge=0.65, le=1.3)
    subscribe_x: float = Field(0.08, ge=0, le=1)
    like_x: float = Field(0.66, ge=0, le=1)
    y: float = Field(0.86, ge=0, le=1)

class CaptionConfig(BaseModel):
    position_y: float = Field(0.735,ge=0.55,le=0.76)
    font_scale: float = Field(1,ge=0.7,le=1.3)
    text_color_hex: Optional[str] = Field(None,pattern=r"^#[0-9a-fA-F]{6}$")
    highlight_color_hex: Optional[str] = Field(None,pattern=r"^#[0-9a-fA-F]{6}$")
    preset: str = "Modern Pop"
    font_family: str = "Montserrat"
    font_size: int = 24
    primary_color: str = "&H00FFFFFF"
    highlight_color: str = "&H002BF6FF"
    outline_color: str = "&H00000000"
    outline_width: int = 3
    shadow_offset: int = 2
    alignment: int = 2
    margin_v: int = 140

class ClipUpdate(BaseModel):
    voice_settings: Optional[VoiceSettings] = None
    title: Optional[str] = None
    description: Optional[str] = None
    hook: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    framing_style: Optional[str] = None
    caption_preset: Optional[str] = None
    caption_style: Optional[CaptionConfig] = None
    watermark_config: Optional[WatermarkConfig] = None
    engagement_config: Optional[EngagementConfig] = None
    render_resolution: Optional[str] = "1080p"

class ClipResponse(BaseModel):
    caption_style: Dict[str, Any] = Field(default_factory=dict)
    error_message: Optional[str] = None
    canvas_width: int = 1080
    canvas_height: int = 1920
    voice_settings: Dict[str, Any] = Field(default_factory=lambda: {"mode":"original"})
    creation_mode: str = "long"
    source_width: int = 0
    source_height: int = 0
    id: str
    project_id: str
    title: str
    description: Optional[str] = None
    hook: Optional[str] = None
    start_time: float
    end_time: float
    duration: float
    score: float
    reasoning: Optional[str] = None
    status: str
    language: Optional[str] = "en"
    framing_style: str
    caption_preset: str
    watermark_type: str
    watermark_config: Optional[Dict[str, Any]] = None
    engagement_config: Dict[str, Any] = Field(default_factory=dict)
    thumbnail_url: Optional[str] = None
    preview_url: Optional[str] = None
    rendered_url: Optional[str] = None
    render_resolution: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class TranscriptResponse(BaseModel):
    id: str
    project_id: str
    language: str
    full_text: str
    transcription_model: str = "base"
    active_version: str = "automatic"
    automatic: Dict[str, Any] = Field(default_factory=dict)
    edited: Dict[str, Any] = Field(default_factory=dict)
    has_edited: bool = False
    is_edited: Optional[bool] = False
    segments: List[Dict[str, Any]]

class ProjectResponse(BaseModel):
    narration_asset_id: Optional[str] = None
    media_state: str = "available"
    source_deleted_at: Optional[datetime] = None
    exports_deleted_at: Optional[datetime] = None
    deletion_pending: bool = False
    rights_required: bool = False
    creation_mode: str = "long"
    id: str
    title: str
    source_filename: str
    duration: float
    width: int
    height: int
    fps: float
    status: str
    progress: int
    current_stage: str
    error_message: Optional[str] = None
    template_name: str
    target_shorts_count: int
    min_duration: float
    max_duration: float
    language: Optional[str] = "auto"
    detected_language: Optional[str] = "en"
    caption_language: Optional[str] = "same"
    transcription_model: Optional[str] = "base"
    clips: List[ClipResponse] = []
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class RetranscribeRequest(BaseModel):
    language: Literal["auto", "en", "te", "hi"] = "auto"
    model_size: Literal["tiny", "base", "small"] = "base"

class TranscriptUpdateRequest(BaseModel):
    active_version: Optional[Literal["automatic", "edited"]] = None
    full_text: Optional[str] = None
    segments: Optional[List[Dict[str, Any]]] = None

class BrandKitCreate(BaseModel):
    name: str
    logo_path: Optional[str] = None
    text_watermark: Optional[str] = None
    watermark_type: str = "both"
    position: str = "top_center"
    pos_x: Optional[float] = None
    pos_y: Optional[float] = None
    scale: float = 0.18
    opacity: float = 0.85
    color: str = Field("#FFFFFF", pattern=r"^#[0-9a-fA-F]{6}$")
    font: str = "Montserrat-Bold"
    timing_mode: str = "entire"
    timing_start: float = 0.0
    timing_end: float = 0.0
    caption_preset: str = "Modern Pop"
    brand_primary_color: str = "#FF0055"
    brand_secondary_color: str = "#00F0FF"
    is_default: bool = False
    engagement_config: EngagementConfig = Field(default_factory=EngagementConfig)
    watermark_style: Dict[str, Any] = Field(default_factory=dict)

class BrandKitResponse(BrandKitCreate):
    id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class BatchApplyBrandKit(BaseModel):
    brand_kit_id: str
    apply_to_all_clips: bool = True

class UploadTicketRequest(BaseModel):
    filename: str
    file_size: int
    content_type: Optional[str] = "video/mp4"

class UploadTicketResponse(BaseModel):
    project_id: str
    upload_url: str
    token: str
    max_size_bytes: int
    expires_at: int
    filename: str
