from app.asset_uploads import AssetFormRoute
"""Rights information and risk review, never an automated clearance certificate."""
import hashlib,json,os,uuid
from datetime import datetime
from pathlib import Path
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,UploadFile,File,Form
from pydantic import BaseModel,Field,ConfigDict,field_validator
from app.database import get_db,SessionLocal
from app.models import Project
from app.v6_models import RightsAsset,ContentReport,ReportAudit
from app.voice_api import owner
from app.security import cloud_mode
from app.config import STORAGE_DIR

router=APIRouter(prefix='/api',route_class=AssetFormRoute)
CATEGORIES=Literal['original','licensed_video','licensed_audio','public_domain','documented_permission']
class RightsDeclaration(BaseModel):
    model_config=ConfigDict(extra='forbid')
    category:CATEGORIES
    holder:str=Field(min_length=1,max_length=240)
    confirmed:bool
    source_url:str=Field(default='',max_length=2000)
    license_type:str=Field(default='',max_length=160)
    license_reference:str=Field(default='',max_length=2000)
    permission:str=Field(default='',max_length=4000)
    attribution:str=Field(default='',max_length=2000)
    attribution_required:bool=False
    platforms:str=Field(default='',max_length=1000)
    restrictions:str=Field(default='',max_length=4000)
    expires_at:datetime|None=None
    @field_validator('expires_at')
    @classmethod
    def expiry_utc(cls,value):
        if value and value.tzinfo:
            from datetime import timezone
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

def declaration(raw):
    try:d=RightsDeclaration.model_validate_json(raw) if isinstance(raw,str) else RightsDeclaration.model_validate(raw)
    except Exception as exc:raise HTTPException(422,'Provide an ownership/permission declaration and copyright holder.') from exc
    if not d.confirmed or not d.holder.strip():raise HTTPException(422,'Confirm ownership or necessary permissions before processing.')
    return d

def record_declaration(db,project,payload,kind='source'):
    data=payload.model_dump(exclude={'confirmed'})
    db.add(RightsAsset(owner_id=owner(),project_id=project.id,kind=kind,title=project.source_filename[:240],**data))
    project.rights_required=True

def project_owned(db,id):
    p=db.query(Project).filter(Project.id==id).first()
    if not p:raise HTTPException(404,'Project not found.')
    return p

def summary(db,p):
    assets=db.query(RightsAsset).filter(RightsAsset.project_id==p.id).order_by(RightsAsset.id).all();items=[]
    for a in assets:
        warnings=[]
        if a.category!='original' and not (a.license_reference or a.document_path or a.permission):warnings.append('License or permission evidence needs review.')
        if a.category!='original' and not a.platforms:warnings.append('Permitted publishing platforms are unspecified.')
        if a.attribution_required and not a.attribution:warnings.append('Required attribution is missing.')
        expired=bool(a.expires_at and a.expires_at<datetime.utcnow())
        if expired:warnings.append('License expiry date has passed.')
        status='Potential copyright risk' if expired or (a.attribution_required and not a.attribution) else 'License needs review' if warnings else 'Rights information provided'
        fields={key:getattr(a,key) for key in ['id','kind','category','title','holder','source_url','license_type','license_reference','permission','attribution','attribution_required','platforms','restrictions','duration']}
        fields.update(media_url=__import__('app.models',fromlist=['Clip']).Clip.media_url(a.media_path,a.owner_id) if a.media_path else None,expires_at=a.expires_at.isoformat() if a.expires_at else None,document_attached=bool(a.document_path),media_attached=bool(a.media_path),status=status,warnings=warnings)
        items.append(fields)
    state='Review incomplete' if not assets else 'Potential copyright risk' if any(i['status']=='Potential copyright risk' for i in items) else 'License needs review' if any(i['warnings'] for i in items) else 'Rights information provided'
    signature=hashlib.sha256(json.dumps([{k:v for k,v in item.items() if k!='media_url'} for item in items],sort_keys=True).encode()).hexdigest()
    return {'project_id':p.id,'status':state,'assets':items,'signature':signature,'acknowledged':p.rights_review_hash==signature,'matching':{'available':False,'checked':False,'reason':'No licensed recognition provider is configured. No Content ID access or automated match was performed.'},'notice':'Declarations and lack of matches are not copyright clearance. Review underlying music, visuals, text, logos, voice rights and platform restrictions.'}

def require_export_review(db,p):
    if p.rights_required and not summary(db,p)['acknowledged']:raise ValueError('Review and acknowledge the current copyright summary before exporting.')

@router.get('/projects/{id}/rights')
def get_rights(id:str,db=Depends(get_db)):return summary(db,project_owned(db,id))

class AddAsset(RightsDeclaration):
    kind:Literal['source','music','video','image','logo','text','voice','ai_media','other']='other'
    title:str=Field(min_length=1,max_length=240)

@router.post('/projects/{id}/rights')
def add_rights(id:str,payload:AddAsset,db=Depends(get_db)):
    p=project_owned(db,id);declaration(payload.model_dump(exclude={'title','kind'}))
    asset=RightsAsset(project_id=id,owner_id=owner(),**payload.model_dump(exclude={'confirmed'}));db.add(asset)
    p.rights_required=True;p.rights_review_hash=None;db.commit();return {**summary(db,p),'added_asset_id':asset.id}

@router.patch('/rights/{asset_id}')
def change_rights(asset_id:str,payload:RightsDeclaration,db=Depends(get_db)):
    a=db.query(RightsAsset).filter(RightsAsset.id==asset_id).first()
    if not a:raise HTTPException(404,'Rights record not found.')
    declaration(payload.model_dump())
    for key,value in payload.model_dump(exclude={'confirmed'}).items():setattr(a,key,value)
    db.commit();return summary(db,project_owned(db,a.project_id))

@router.post('/projects/{id}/rights/acknowledge')
def acknowledge(id:str,payload:dict,db=Depends(get_db)):
    p=project_owned(db,id);review=summary(db,p)
    if not review['assets']:raise HTTPException(422,'Record rights information before acknowledging it.')
    if payload.get('signature')!=review['signature'] or payload.get('reviewed') is not True:raise HTTPException(409,'Review the latest rights summary and acknowledge its limitations.')
    p.rights_review_hash=review['signature'];db.commit();return {'acknowledged':True,'clearance':False}

@router.post('/rights/{asset_id}/file')
async def attach_rights_file(asset_id:str,file:UploadFile=File(...),purpose:str=Form('document'),db=Depends(get_db)):
    from starlette.concurrency import run_in_threadpool
    a=db.query(RightsAsset).filter(RightsAsset.id==asset_id).first()
    if not a:raise HTTPException(404,'Rights record not found.')
    if purpose not in ('document','media'):raise HTTPException(422,'Choose license document or media.')
    limit=32*1024**2 if purpose=='document' else 200*1024**2
    data=await file.read(limit+1)
    if not data or len(data)>limit:raise HTTPException(413,'File exceeds the supported attachment size.')
    suffix=Path(file.filename or '').suffix.lower()
    if purpose=='document' and (suffix not in ('.pdf','.txt') or (suffix=='.pdf' and not data.startswith(b'%PDF-'))):raise HTTPException(422,'Attach a PDF license document or plain text permission.')
    if purpose=='media' and (a.kind not in ('music','video') or suffix not in (('.wav','.mp3','.m4a','.ogg','.flac') if a.kind=='music' else ('.mp4','.mov','.webm'))):raise HTTPException(422,'Attach supported music audio or an authorized video scene.')
    directory=STORAGE_DIR/'rights';directory.mkdir(exist_ok=True);path=directory/(str(uuid.uuid4())+suffix);path.write_bytes(data)
    try:
        if purpose=='media':
            if a.kind=='music':
                from app.services.audio_tools import normalize_audio
                normalized=path.with_name(path.stem+'.normalized.wav');a.duration=await run_in_threadpool(normalize_audio,path,normalized,int(os.getenv('LONGFORM_MAX_SECONDS','3600')))
                if normalized!=path:path.unlink(missing_ok=True)
                path=normalized
            else:
                from app.services.video_engine import ffprobe_metadata
                a.duration=(await run_in_threadpool(ffprobe_metadata,str(path)))['duration']
            a.media_path=str(path)
        else:a.document_path=str(path)
        if cloud_mode():
            from app.services.object_storage import publish
            await run_in_threadpool(publish,path,owner(),'application/pdf' if purpose=='document' and suffix=='.pdf' else 'text/plain' if purpose=='document' else 'audio/wav' if a.kind=='music' else 'video/mp4')
        p=project_owned(db,a.project_id);p.rights_review_hash=None;db.commit()
    except Exception:path.unlink(missing_ok=True);raise
    return summary(db,p)

@router.get('/rights/{asset_id}/document')
def download_document(asset_id:str,db=Depends(get_db)):
    from fastapi.responses import FileResponse,RedirectResponse
    a=db.query(RightsAsset).filter(RightsAsset.id==asset_id).first()
    if not a or not a.document_path:raise HTTPException(404,'Document not found.')
    if cloud_mode():
        from app.services.object_storage import signed_get
        return RedirectResponse(signed_get(a.document_path,owner(),'license'+Path(a.document_path).suffix))
    return FileResponse(a.document_path,filename='license'+Path(a.document_path).suffix,headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})

class ReportInput(BaseModel):
    project_id:str|None=None
    kind:Literal['copyright','takedown','counter_notice','appeal','abuse']
    description:str=Field(min_length=30,max_length=10000)
    contact:str=Field(min_length=3,max_length=320)
    reference:str=Field(default='',max_length=4000)

@router.post('/reports')
def create_report(payload:ReportInput,db=Depends(get_db)):
    # A report may cite another user's visible public URL; it never grants access to private data.
    recent=db.query(ContentReport).filter(ContentReport.owner_id==owner()).count()
    if recent>=100:raise HTTPException(429,'Report allowance reached; contact the service operator.')
    report=ContentReport(owner_id=owner(),**payload.model_dump());db.add(report);db.commit();return {'id':report.id,'status':report.status}

@router.get('/reports')
def my_reports(db=Depends(get_db)):
    return [{'id':r.id,'kind':r.kind,'status':r.status,'decision':r.decision,'created_at':r.created_at} for r in db.query(ContentReport).filter(ContentReport.owner_id==owner()).all()]

def admin():
    if not cloud_mode() or owner() not in os.getenv('CREATOR_ADMIN_IDS','').split(','):raise HTTPException(403,'Administrator access required.')

@router.get('/admin/reports')
def admin_reports():
    admin()
    with SessionLocal() as db:return [{k:getattr(r,k) for k in ['id','owner_id','project_id','kind','description','contact','reference','status','decision']} for r in db.query(ContentReport).order_by(ContentReport.created_at.desc()).limit(200)]

@router.patch('/admin/reports/{id}')
def review_report(id:str,payload:dict):
    admin()
    if payload.get('status') not in ('under_review','actioned','declined','appealed','resolved') or len(str(payload.get('decision','')))<20:raise HTTPException(422,'Record a meaningful review decision and valid state.')
    with SessionLocal() as db:
        r=db.get(ContentReport,id)
        if not r:raise HTTPException(404,'Report not found.')
        r.status=payload['status'];r.decision=str(payload['decision'])[:10000];r.reviewed_by=owner();db.add(ReportAudit(owner_id=r.owner_id,report_id=r.id,actor_id=owner(),action=payload['status'],detail=r.decision));db.commit()
    return {'status':payload['status']}


@router.get('/admin/projects/{id}/rights')
def inspect_project_rights(id:str):
    admin()
    with SessionLocal() as db:
        p=db.get(Project,id)
        if not p:raise HTTPException(404,'Project not found.')
        db.add(ReportAudit(owner_id=p.owner_id or 'local-owner',actor_id=owner(),action='rights_review_opened',detail=p.id));db.commit()
        return summary(db,p)
