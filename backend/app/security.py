"""Cloud-only authentication. Local mode remains private, single-user and offline-capable."""
import os
import time
import hashlib
import httpx
from functools import lru_cache
from contextvars import ContextVar
from fastapi import HTTPException
import jwt

_confirmed = {}

principal = ContextVar('creator_principal', default=None)

def cloud_mode():
    return os.getenv('CREATOR_MODE','local') == 'cloud'

@lru_cache(maxsize=1)
def key_client():
    url=os.environ['SUPABASE_URL'].rstrip('/')
    return jwt.PyJWKClient(url+'/auth/v1/.well-known/jwks.json', cache_keys=True)

def verify_access(token):
    try:
        key=key_client().get_signing_key_from_jwt(token)
        claims=jwt.decode(token,key.key,algorithms=['RS256','ES256'],audience='authenticated',
            issuer=os.environ['SUPABASE_URL'].rstrip('/')+'/auth/v1',options={'require':['sub','exp','iat','aud','iss']})
        if claims.get('role') != 'authenticated' or not claims.get('email'):
            raise ValueError('Not an authenticated user')
        # Verification status comes from the auth service, not user-editable JWT metadata.
        cache_key=hashlib.sha256(token.encode()).hexdigest()
        if _confirmed.get(cache_key,0)<time.time():
            response=httpx.get(os.environ['SUPABASE_URL'].rstrip('/')+'/auth/v1/user',
                headers={'Authorization':'Bearer '+token,'apikey':os.environ['SUPABASE_ANON_KEY']},timeout=10)
            response.raise_for_status();user=response.json()
            if user.get('id')!=claims['sub'] or not user.get('email_confirmed_at'):
                raise HTTPException(403,'Verify your email before using the studio.')
            if len(_confirmed)>1000:_confirmed.clear()
            _confirmed[cache_key]=min(float(claims['exp']),time.time()+30)
        allowed={x.strip().lower() for x in os.getenv('CREATOR_ALLOWED_EMAILS','').split(',') if x.strip()}
        if allowed and claims['email'].lower() not in allowed:
            raise HTTPException(403,'This account has not been authorized by the studio owner.')
        return claims
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(401,'Please sign in with a verified account.') from exc

async def authenticate_request(request, call_next):
    from starlette.responses import JSONResponse
    if not cloud_mode() or request.method == 'OPTIONS' or request.url.path in {'/health','/api/health'}:
        return await call_next(request)
    if request.url.path.startswith('/storage'):
        return JSONResponse({'detail':'Private media requires authorized object-storage access.'},status_code=404)
    authorization=request.headers.get('authorization','')
    try:
        if not authorization.startswith('Bearer '):
            raise HTTPException(401,'Sign in to access your studio.')
        from starlette.concurrency import run_in_threadpool
        claims=await run_in_threadpool(verify_access, authorization[7:])
        from app.database import SessionLocal
        from app.v6_models import AccountDeletion
        if request.url.path not in {'/api/account/deletion','/api/account'}:
            with SessionLocal() as db:
                if db.query(AccountDeletion).filter(AccountDeletion.owner_id==claims['sub']).first():
                    raise HTTPException(403,'This account is disabled because deletion was requested.')
        # Reject legacy multipart bodies before FastAPI spools files to disk.
        if request.method == 'POST' and (request.url.path in {'/api/upload','/api/upload/signed','/api/upload/direct-ticket'} or request.url.path.startswith('/api/import/')):
            return JSONResponse({'detail':'Use direct private cloud uploads.'},status_code=409)
        context_token=principal.set(claims)
        try:
            return await call_next(request)
        finally:
            principal.reset(context_token)
    except HTTPException as exc:
        return JSONResponse({'detail':exc.detail},status_code=exc.status_code)

def configure_tenant_session(db, user_id):
    """Every ORM read/update/delete is scoped; new rows inherit the verified identity."""
    from sqlalchemy import event
    from sqlalchemy.orm import with_loader_criteria
    from app.models import Project, Clip, Transcript, BrandKit, WatermarkAsset, ApplicationSetting, ProcessingJob, UploadSession
    from app.voice_models import VoiceProfile, NarrationAsset, VoiceAudit
    from app.v6_models import RightsAsset,ContentReport,MediaDeletion,AccountDeletion,ReportAudit
    classes=(ReportAudit,AccountDeletion,RightsAsset,ContentReport,MediaDeletion,AccountDeletion,ReportAudit,Project,Clip,Transcript,BrandKit,WatermarkAsset,ApplicationSetting,ProcessingJob,UploadSession,VoiceProfile,NarrationAsset,VoiceAudit)
    db.info['owner_id']=user_id
    @event.listens_for(db,'do_orm_execute')
    def scope(execution):
        if execution.is_select or execution.is_update or execution.is_delete:
            for cls in classes:
                execution.statement=execution.statement.options(with_loader_criteria(cls,cls.owner_id==user_id,include_aliases=True))
    @event.listens_for(db,'before_flush')
    def stamp(session, context, instances):
        # Recheck at write time as well as middleware: an already-authenticated
        # request must not add account data after an erasure request commits.
        changed=list(session.new)+list(session.dirty)
        if any(isinstance(item,classes) and not isinstance(item,AccountDeletion) for item in changed):
            if session.query(AccountDeletion).filter(AccountDeletion.owner_id==user_id).first():
                raise HTTPException(403,'This account is disabled because deletion was requested.')
        for item in session.new:
            if isinstance(item,classes):
                item.owner_id=user_id
        for item in session.dirty:
            if isinstance(item,classes) and item.owner_id!=user_id:
                raise HTTPException(403,'Cannot modify another account.')
