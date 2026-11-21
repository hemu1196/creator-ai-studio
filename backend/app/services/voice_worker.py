from app.services.private_voice_storage import private_workspace
import json,re,tempfile,hashlib,os
from pathlib import Path
from datetime import datetime
from app.database import SessionLocal
from app.voice_models import VoiceProfile,NarrationAsset,VoiceAudit
from app.security import cloud_mode
from app.services.private_voice_storage import PRIVATE_DIR,read,remove
from app.services.audio_tools import normalize_audio,quality,extract_reference,audio_duration
from app.services.ai_transcription import transcribe_audio

def valid_profile(db,id,owner):
    p=db.get(VoiceProfile,id)
    if not p or p.owner_id!=owner or p.status!='verified' or p.revoked_at or p.deleted_at or not p.consent_at:
        raise PermissionError('Voice consent or independent ownership verification is not valid.')
    return p

def run_enrollment(id):
    PRIVATE_DIR.mkdir(parents=True,exist_ok=True,mode=0o700)
    with SessionLocal() as db:
        p=db.get(VoiceProfile,id)
        if not p or p.revoked_at or p.deleted_at:return
        try:
            with private_workspace() as tmp:
                tmp=Path(tmp);raw=tmp/'reference.upload';challenge=tmp/'challenge.upload'
                raw.write_bytes(read(p.reference_path,p.id,'reference',p.owner_id));challenge.write_bytes(read(p.challenge_audio_path,p.id,'challenge',p.owner_id))
                reference_wav=tmp/'reference.wav';challenge_wav=tmp/'challenge.wav'
                duration=normalize_audio(raw,reference_wav,300)
                if duration<float(os.getenv('VOICE_ENROLLMENT_MIN_SECONDS','120')):raise ValueError('Record approximately three minutes; at least two minutes of clean reference speech are required.')
                challenge_duration=normalize_audio(challenge,challenge_wav,30)
                if challenge_duration<4:raise ValueError('Challenge recording is too short.')
                qc=quality(reference_wav);quality(challenge_wav)
                digest=hashlib.sha256(reference_wav.read_bytes()).hexdigest()
                duplicate=db.query(VoiceProfile).filter(VoiceProfile.sample_sha256==digest,VoiceProfile.owner_id!=p.owner_id,VoiceProfile.deleted_at.is_(None)).first()
                if duplicate:raise ValueError('This recording needs additional ownership review. Submit a fresh personal recording.')
                heard=transcribe_audio(str(challenge_wav),'en','base')['full_text']
                normalize=lambda s:' '.join(re.findall(r'[a-z]+',s.lower()))
                expected=normalize(p.challenge_phrase)
                # Exact randomized phrase, one-use nonce and independent review are separate controls.
                if expected not in normalize(heard):raise ValueError('The randomized challenge did not match. Begin a new enrollment with a fresh recording.')
                snippet=tmp/'snippet.wav';extract_reference(reference_wav,snippet)
                reference_text=transcribe_audio(str(snippet),p.language,'base')['full_text'].strip()
                if not reference_text:raise ValueError('The reference segment could not be transcribed clearly.')
                p.sample_sha256=digest;p.reference_text=reference_text;p.quality_json=json.dumps(qc);p.status='pending_review';p.error=None
                db.add(VoiceAudit(owner_id=p.owner_id,actor_id='worker',profile_id=p.id,action='quality_and_challenge_passed',detail='Independent live-call/in-person ownership review is still required.'))
                db.commit()
        except Exception as exc:
            db.rollback();p=db.get(VoiceProfile,id)
            if p and not p.revoked_at:p.status='needs_new_recording';p.error=str(exc)[:500];db.commit()

def run_synthesis(id):
    from app.services.voice_synthesis import MayaNativeService,profile_prefix,request_voice_id
    from app.config import AUDIO_DIR
    PRIVATE_DIR.mkdir(parents=True,exist_ok=True,mode=0o700)
    with SessionLocal() as db:
        a=db.get(NarrationAsset,id)
        if not a:return
        try:
            a.status='generating';db.commit()
            with private_workspace() as tmp:
                tmp=Path(tmp);reference=None;reference_text=None;reference_language=None;provider_id=None
                if a.profile_id:
                    p=valid_profile(db,a.profile_id,a.owner_id)
                    raw=tmp/'owned.upload';raw.write_bytes(read(p.reference_path,p.id,'reference',p.owner_id))
                    normalized=tmp/'owned.wav';normalize_audio(raw,normalized,300)
                    snippet=tmp/'snippet.wav';extract_reference(normalized,snippet)
                    reference=snippet.read_bytes();reference_text=p.reference_text;reference_language=p.language;provider_id=request_voice_id(p.owner_id,p.id,a.id)
                output=tmp/'generated.wav'
                MayaNativeService().synthesize(a.text,a.language,output,provider_id,reference,reference_text,reference_language,a.narrator)
                duration=audio_duration(output);quality(output)
                transcript=transcribe_audio(str(output),a.language,'base')
                db.expire_all();a=db.get(NarrationAsset,id)
                if a.profile_id:valid_profile(db,a.profile_id,a.owner_id)
                final=AUDIO_DIR/(a.id+'.wav');normalize_audio(output,final,int(os.getenv("LONGFORM_MAX_SECONDS","3600")))
                if cloud_mode():
                    from app.services.object_storage import publish
                    publish(final,a.owner_id,'audio/wav')
                a.file_path=str(final);a.duration=duration;a.transcript_json=json.dumps(transcript,ensure_ascii=False);a.status='ready';a.error=None;db.commit()
                if a.project_id:
                    from app.models import Project
                    project=db.get(Project,a.project_id)
                    if project and project.creation_mode in ('script','audio') and not project.narration_asset_id:
                        project.narration_asset_id=a.id;project.status='awaiting_review';project.current_stage='Listen to generated narration and confirm final rendering';db.commit()
        except Exception as exc:
            db.rollback();a=db.get(NarrationAsset,id)
            if a:a.status='failed';a.error=str(exc)[:500];db.commit()

def run_delete(id):
    with SessionLocal() as db:
        p=db.get(VoiceProfile,id)
        if not p or not p.revoked_at:return
        remove(p)
        if os.getenv('VOICE_SERVICE_URL'):
            from app.services.voice_synthesis import MayaNativeService,profile_prefix,request_voice_id
            MayaNativeService().remove_voice(profile_prefix(p.owner_id,p.id))
        p.reference_path=None;p.challenge_audio_path=None;p.reference_text=None;p.sample_sha256=None;p.name='Deleted voice';p.status='deleted'
        db.add(VoiceAudit(owner_id=p.owner_id,actor_id='worker',profile_id=p.id,action='voice_deleted'));db.commit()

def dispatch_voice(kind,id,owner):
    if cloud_mode():
        from app.services.jobs import enqueue
        return enqueue(kind,id,owner)
    from app.services.jobs import schedule_local
    return schedule_local(kind,id,owner)
