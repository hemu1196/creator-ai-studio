"""Account erasure orchestration. Auth identity deletion is explicit and may require operator configuration."""
import os
from datetime import datetime
from fastapi import APIRouter,Depends,HTTPException
from app.database import SessionLocal,get_db
from app.models import Project,BrandKit,WatermarkAsset,ApplicationSetting
from app.v6_models import AccountDeletion
from app.voice_models import VoiceProfile
from app.voice_api import owner
from app.security import cloud_mode
router=APIRouter(prefix='/api')

@router.post('/account/delete')
def request_delete(payload:dict,db=Depends(get_db)):
    if not cloud_mode():raise HTTPException(409,'Cloud account deletion does not apply to the local shared studio.')
    if payload.get('confirmation')!='DELETE MY ACCOUNT':raise HTTPException(422,'Type DELETE MY ACCOUNT to confirm permanent deletion.')
    from app.media_lifecycle import active
    if any(active(db,p) for p in db.query(Project).all()):raise HTTPException(409,'Finish or cancel all active processing before deleting your account.')
    existing=db.query(AccountDeletion).filter(AccountDeletion.owner_id==owner()).first()
    if existing:return {'id':existing.id,'status':existing.status}
    request=AccountDeletion(owner_id=owner(),status='requested');db.add(request);db.commit()
    from app.services.jobs import enqueue
    enqueue('account_delete',request.id,owner())
    return {'id':request.id,'status':'requested','message':'Studio access is being disabled and your data queued for deletion. Authentication removal may require operator completion.'}

@router.get('/account/deletion')
def get_deletion(db=Depends(get_db)):
    r=db.query(AccountDeletion).filter(AccountDeletion.owner_id==owner()).first()
    return {'status':r.status if r else 'none','error':r.error if r else None}

def run_delete(id):
    from app.media_lifecycle import request_deletion,run_delete as delete_media,_remove
    from app.services.voice_worker import run_delete as delete_voice
    with SessionLocal() as db:
        request=db.get(AccountDeletion,id)
        if not request:return
        user=request.owner_id
        for p in db.query(Project).filter(Project.owner_id==user).all():
            deletion=request_deletion(db,p,'project');delete_media(deletion)
            from app.v6_models import MediaDeletion
            if db.get(MediaDeletion,deletion).status!='completed':raise RuntimeError('Project media deletion is still pending.')
        for voice in db.query(VoiceProfile).filter(VoiceProfile.owner_id==user).all():
            voice.revoked_at=datetime.utcnow();voice.deleted_at=datetime.utcnow();voice.status='deletion_pending';db.commit();delete_voice(voice.id)
        for asset in db.query(WatermarkAsset).filter(WatermarkAsset.owner_id==user).all():
            # Delete only files referenced by this authenticated account.
            if asset.file_path:
                from types import SimpleNamespace
                _remove(asset.file_path,SimpleNamespace(owner_id=user))
            db.delete(asset)
        db.query(BrandKit).filter(BrandKit.owner_id==user).delete(synchronize_session=False)
        db.query(ApplicationSetting).filter(ApplicationSetting.owner_id==user).delete(synchronize_session=False)
        if cloud_mode():
            from app.services.object_storage import delete_prefix,abort_session
            from app.models import UploadSession
            for upload in db.query(UploadSession).filter(UploadSession.owner_id==user,UploadSession.status=='uploading').all():
                abort_session(upload);upload.status='cancelled'
            db.commit()
            delete_prefix(f'users/{user}/')
            if os.getenv('S3_VOICE_BUCKET'):delete_prefix(f'voices/{user}/',voice=True)
        request=db.get(AccountDeletion,id);key=os.getenv('SUPABASE_SERVICE_ROLE_KEY')
        if key:
            import httpx
            response=httpx.delete(os.environ['SUPABASE_URL'].rstrip('/')+'/auth/v1/admin/users/'+user,headers={'Authorization':'Bearer '+key,'apikey':key},timeout=30)
            if response.status_code not in (200,204,404):raise RuntimeError('Authentication account removal failed; Studio access remains disabled.')
            request.status='completed';request.error=None
        else:
            request.status='awaiting_identity_deletion';request.error='Application data removed. Operator must remove the Supabase Auth identity or configure the protected server-side deletion key.'
        db.commit()
