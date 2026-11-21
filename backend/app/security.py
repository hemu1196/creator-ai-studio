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
    if not cloud_mode():
        # Single-user mode must not be exposed via DNS rebinding or cross-site requests.
        host=request.url.hostname
        local_hosts={'localhost','127.0.0.1','::1'}
        if os.getenv('PYTEST_CURRENT_TEST'):local_hosts.add('testserver')
        if host not in local_hosts:
            return JSONResponse({'detail':'Local Mode accepts loopback hosts only.'},status_code=403)
        origin=request.headers.get('origin')
        allowed={x.strip() for x in os.getenv('CREATOR_ALLOWED_ORIGINS','http://localhost:3000,http://127.0.0.1:3000').split(',')}
        if origin and origin not in allowed:
            return JSONResponse({'detail':'This origin cannot access the local studio.'},status_code=403)
        if request.headers.get('sec-fetch-site')=='cross-site':
            return JSONResponse({'detail':'Cross-site access is disabled in Local Mode.'},status_code=403)
        if request.method in {'POST','PUT','PATCH'}:
            try:
                length=int(request.headers.get('content-length','0'))
                from app.config import MAX_UPLOAD_SIZE_BYTES
                if length>MAX_UPLOAD_SIZE_BYTES+1024**2:return JSONResponse({'detail':'Upload exceeds the configured local size limit.'},status_code=413)
                from app.services.local_storage import require_space
                require_space(length*2)
            except ValueError as exc:return JSONResponse({'detail':str(exc)},status_code=507)
        return await call_next(request)
    if request.method == 'OPTIONS'  or request.url.path in {'/health','/api/health','/api/ready'}:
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
        if request.method in ('POST','PATCH','PUT') and request.headers.get('content-type','').startswith('multipart/form-data'):
            return JSONResponse({'detail':'Upload file bytes directly to private storage, then submit asset tickets.'},status_code=409)
        try:
            if int(request.headers.get('content-length','0'))>1024**2:
                return JSONResponse({'detail':'API metadata exceeds its size limit. Use direct storage uploads.'},status_code=413)
        except ValueError:return JSONResponse({'detail':'Invalid content length.'},status_code=400)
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
