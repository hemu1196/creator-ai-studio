from typing import Literal
from pydantic import BaseModel,Field

class VoiceSettings(BaseModel):
    mode:Literal['original','uploaded','cloned','narrator']='original'
    profile_id:str|None=None
    narration_id:str|None=None
    narrator:str|None=None
    offset:float=Field(0,ge=0,le=15)
    volume:float=Field(1,ge=0,le=2)
    replacement_confirmed:bool=False
    preserve_video:bool=False

def validate_settings(settings,db,owner):
    from fastapi import HTTPException
    from app.voice_models import VoiceProfile,NarrationAsset
    from app.services.voice_synthesis import NAMED_NARRATORS
    if settings.mode in ('cloned','narrator'):raise HTTPException(422,'AI synthesis has been removed. Keep original audio or upload narration.')
    if settings.mode!='original' and not settings.replacement_confirmed:
        raise HTTPException(422,'Explicitly confirm voice replacement before saving it.')
    if settings.mode=='cloned':
        p=db.query(VoiceProfile).filter(VoiceProfile.id==settings.profile_id,VoiceProfile.owner_id==owner).first()
        if not p or p.status!='verified' or p.revoked_at or p.deleted_at:raise HTTPException(403,'Choose your own independently verified voice.')
    if settings.mode=='narrator' and settings.narrator not in NAMED_NARRATORS:raise HTTPException(422,'Choose an approved narrator.')
    if settings.narration_id:
        a=db.query(NarrationAsset).filter(NarrationAsset.id==settings.narration_id,NarrationAsset.owner_id==owner).first()
        if not a or a.status!='ready':raise HTTPException(404,'Ready narration not found in your account.')
        if settings.mode!=a.mode:raise HTTPException(422,'Narration mode does not match this recording.')
        if settings.mode=='cloned' and a.profile_id!=settings.profile_id:raise HTTPException(403,'Narration does not belong to the selected voice.')
    return settings
