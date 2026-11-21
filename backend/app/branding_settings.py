import json
from fastapi import HTTPException

def validate_branding(raw,db):
    from app.schemas import ClipUpdate
    from app.api import validate_logo_reference
    try:p=ClipUpdate.model_validate_json(raw) if isinstance(raw,str) else ClipUpdate.model_validate(raw)
    except Exception as exc:raise HTTPException(422,'Invalid branding settings.') from exc
    if p.caption_preset and p.caption_preset not in ('Modern Pop','Minimal Clean','Neon Viral','Classic Subtitle','None'):raise HTTPException(422,'Choose a supported caption preset.')
    if p.watermark_config:validate_logo_reference(p.watermark_config.logo_path,db)
    return {'watermark_config':p.watermark_config.model_dump() if p.watermark_config else None,'engagement_config':p.engagement_config.model_dump() if p.engagement_config else None,'caption_preset':p.caption_preset or 'Modern Pop'}
