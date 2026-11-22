"""Operator-only listening benchmark; does not enable languages in the deployed API."""
from app.services.private_voice_storage import private_workspace
import argparse,json,os,tempfile
from pathlib import Path
from app.database import SessionLocal
from app.services.voice_worker import valid_profile
from app.services.voice_synthesis import MayaNativeService,request_voice_id
from app.services.private_voice_storage import read,PRIVATE_DIR
from app.services.audio_tools import normalize_audio,extract_reference,audio_duration,quality
from app.services.ai_transcription import transcribe_audio

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile-id',required=True);parser.add_argument('--owner-id',required=True)
    parser.add_argument('--output-dir',required=True);args=parser.parse_args()
    out=Path(args.output_dir).resolve();out.mkdir(parents=True,exist_ok=True,mode=0o700)
    PRIVATE_DIR.mkdir(parents=True,exist_ok=True,mode=0o700)
    texts={'en':'Hello, this is a private test of my authorized voice. Please listen carefully to pronunciation and speaker similarity.',
           'te':'నమస్కారం. ఇది నా అనుమతితో చేస్తున్న స్వర పరీక్ష. దయచేసి ఉచ్చారణను జాగ్రత్తగా వినండి.',
           'hi':'नमस्ते। यह मेरी अनुमति से की जा रही आवाज़ की जाँच है। कृपया उच्चारण ध्यान से सुनें।'}
    # This process is private; this flag is never persisted to the API/worker deployment.
    os.environ['VOICE_VALIDATED_LANGUAGES']='en,te,hi'
    with SessionLocal() as db,private_workspace() as tmp:
        p=valid_profile(db,args.profile_id,args.owner_id);tmp=Path(tmp)
        raw=tmp/'reference.upload';raw.write_bytes(read(p.reference_path,p.id,'reference',p.owner_id))
        wav=tmp/'reference.wav';normalize_audio(raw,wav,300);snippet=tmp/'snippet.wav';extract_reference(wav,snippet)
        results=[]
        for lang,text in texts.items():
            db.expire_all();p=valid_profile(db,args.profile_id,args.owner_id)
            output=out/(lang+'.wav');provider_id=request_voice_id(p.owner_id,p.id,'benchmark-'+lang)
            MayaNativeService().synthesize(text,lang,output,provider_id,snippet.read_bytes(),p.reference_text,p.language)
            db.expire_all();valid_profile(db,args.profile_id,args.owner_id)
            results.append({'language':lang,'requested_text':text,'heard_text':transcribe_audio(str(output),lang,'base')['full_text'],'duration':audio_duration(output),'signal_quality':quality(output),'speaker_similarity':'UNTESTED — requires owned-reference listening comparison','human_review':'PENDING'})
        (out/'results.json').write_text(json.dumps(results,indent=2,ensure_ascii=False))
    print('Private benchmark files written. Listen and review every language before configuring VOICE_VALIDATED_LANGUAGES.')
if __name__=='__main__':main()
