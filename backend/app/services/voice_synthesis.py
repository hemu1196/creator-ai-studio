"""Provider-independent synthesis. No fallback audio, no inference from arbitrary source-video voices."""
import os
import base64
import hashlib
from abc import ABC,abstractmethod
from pathlib import Path
import httpx

DECLARED_LANGUAGES=('en','te','hi')
NAMED_NARRATORS=('Sreekar','Ahana','Siddhant')

def profile_prefix(owner_id,profile_id):
    return 'pv_'+hashlib.sha256((owner_id+'|'+profile_id).encode()).hexdigest()[:32]

def request_voice_id(owner_id,profile_id,request_id):
    return profile_prefix(owner_id,profile_id)+'_'+hashlib.sha256(request_id.encode()).hexdigest()[:20]

class VoiceSynthesisService(ABC):
    @abstractmethod
    def synthesize(self,text,language,output,voice_id=None,reference=None,reference_text=None,reference_language=None,narrator=None):...
    @abstractmethod
    def remove_voice(self,voice_id):...

class MayaNativeService(VoiceSynthesisService):
    def __init__(self):
        self.url=os.getenv('VOICE_SERVICE_URL','').rstrip('/')
        if not self.url:raise RuntimeError('A validated private Maya GPU service has not been configured.')
        if not self.url.startswith('https://') and not (os.getenv('VOICE_ALLOW_PRIVATE_HTTP')=='true' and self.url.startswith('http://')):
            raise RuntimeError('Use HTTPS or an explicitly configured isolated private model network.')
        self.headers={'Authorization':'Bearer '+os.getenv('VOICE_SERVICE_TOKEN','')}
    def synthesize(self,text,language,output,voice_id=None,reference=None,reference_text=None,reference_language=None,narrator=None):
        validated=set(os.getenv('VOICE_VALIDATED_LANGUAGES','').split(','))
        if language not in DECLARED_LANGUAGES or language not in validated:
            raise ValueError('This language has not passed deployment voice-quality validation.')
        if not text.strip() or len(text)>5000:raise ValueError('Narration must contain 1–5000 characters.')
        with httpx.Client(timeout=600,headers=self.headers,follow_redirects=False) as client:
            if not voice_id and narrator not in NAMED_NARRATORS:
                raise ValueError('Choose a supported Studio narrator.')
            if voice_id and (not reference or not reference_text):
                raise ValueError('A verified reference and exact transcript are required.')
            try:
                if voice_id:
                    response=client.post(self.url+'/v1/voices',json={'voice_id':voice_id,'ref_audio_b64':base64.b64encode(reference).decode(),'ref_text':reference_text,'lang':reference_language,'mode':'icl_spk','replace':True})
                    response.raise_for_status()
                with client.stream('POST',self.url+'/v1/audio/speech',json={'input':text,'language':language,'voice':voice_id or narrator,'response_format':'wav'}) as response:
                    response.raise_for_status();total=0
                    with open(output,'wb') as f:
                        for chunk in response.iter_bytes():
                            from app.services.processes import check_cancel
                            check_cancel()
                            total+=len(chunk)
                            if total>100*1024*1024:raise ValueError('Generated audio exceeded the output limit.')
                            f.write(chunk)
            finally:
                # Do not retain private speaker embeddings in a shared inference registry.
                if voice_id:
                    response=client.delete(self.url+'/v1/voices/'+voice_id)
                    if response.status_code not in (200,204,404):raise RuntimeError('Private model voice cleanup failed.')
    def remove_voice(self,voice_id):
        with httpx.Client(timeout=30,headers=self.headers) as client:
            listing=client.get(self.url+'/v1/voices');listing.raise_for_status()
            ids=[v['id'] for v in listing.json().get('voices',[]) if v.get('id')==voice_id or v.get('id','').startswith(voice_id+'_')]
            for id in ids:
                r=client.delete(self.url+'/v1/voices/'+id)
                if r.status_code not in (200,204,404):r.raise_for_status()

def capabilities():
    configured=bool(os.getenv('VOICE_SERVICE_URL'))
    tested=[lang for lang in os.getenv('VOICE_VALIDATED_LANGUAGES','').split(',') if lang in DECLARED_LANGUAGES]
    return {'provider':'maya2-native','model':'maya-research/maya2-native','license':'Apache-2.0; upstream component notices also apply',
        'configured':configured,'declared_languages':list(DECLARED_LANGUAGES),'validated_languages':tested,
        'available':configured and bool(tested),'narrators':list(NAMED_NARRATORS) if configured and tested else [],
        'reason':None if configured and tested else 'Cloning needs a private Linux/NVIDIA service and deployment language benchmarks.'}
