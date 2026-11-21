from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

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
    type: str = "none"  # none, text, logo, both
    logo_path: Optional[str] = None
    text: Optional[str] = ""
    position: str = "top_right"  # 3x3 positions
    pos_x: Optional[float] = None
    pos_y: Optional[float] = None
    scale: float = 0.18
    opacity: float = 0.85
    color: str = "#FFFFFF"
    font: str = "Montserrat-Bold"
    timing_mode: str = "entire"  # entire, intro, outro, custom
    timing_start: float = 0.0
    timing_end: float = 0.0

class CaptionConfig(BaseModel):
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
    title: Optional[str] = None
    description: Optional[str] = None
    hook: Optional[str] = None
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    framing_style: Optional[str] = None
    caption_preset: Optional[str] = None
    caption_style: Optional[CaptionConfig] = None
    watermark_config: Optional[WatermarkConfig] = None
    render_resolution: Optional[str] = "1080p"

class ClipResponse(BaseModel):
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
    is_edited: Optional[bool] = False
    segments: List[Dict[str, Any]]

class ProjectResponse(BaseModel):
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
    language: str = "auto"
    model_size: str = "base"

class TranscriptUpdateRequest(BaseModel):
    full_text: Optional[str] = None
    segments: Optional[List[Dict[str, Any]]] = None

class BrandKitCreate(BaseModel):
    name: str
    logo_path: Optional[str] = None
    text_watermark: Optional[str] = None
    watermark_type: str = "both"
    position: str = "top_right"
    pos_x: float = 0.85
    pos_y: float = 0.05
    scale: float = 0.18
    opacity: float = 0.85
    color: str = "#FFFFFF"
    font: str = "Montserrat-Bold"
    timing_mode: str = "entire"
    timing_start: float = 0.0
    timing_end: float = 0.0
    caption_preset: str = "Modern Pop"
    brand_primary_color: str = "#FF0055"
    brand_secondary_color: str = "#00F0FF"
    is_default: bool = False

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
