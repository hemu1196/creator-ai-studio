import math
import subprocess
from app.services.processes import run_process
import wave
import numpy as np
from pathlib import Path
from app.config import FFMPEG_PATH,FFPROBE_PATH

def audio_duration(path):
    import json
    r=run_process([FFPROBE_PATH,'-v','error','-show_entries','format=duration','-of','json',str(path)],capture_output=True,text=True,timeout=30,check=True)
    duration=float(json.loads(r.stdout)['format']['duration'])
    if not math.isfinite(duration) or duration<=0:raise ValueError('Recording has no valid duration.')
    return duration

def normalize_audio(source,output,max_seconds=600):
    duration=audio_duration(source)
    if duration>max_seconds:raise ValueError(f'Audio is longer than {max_seconds} seconds.')
    run_process([FFMPEG_PATH,'-v','error','-y','-i',str(source),'-vn','-ac','1','-ar','16000','-c:a','pcm_s16le',str(output)],capture_output=True,timeout=120,check=True)
    return duration

def quality(path):
    with wave.open(str(path),'rb') as f:
        rate=f.getframerate();samples=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(np.float32)/32768
    if not len(samples):raise ValueError('Recording is empty.')
    step=max(1,rate//20);frames=[samples[i:i+step] for i in range(0,len(samples),step)]
    rms=np.array([np.sqrt(np.mean(frame*frame)) for frame in frames if len(frame)])
    voice_fraction=float(np.mean(rms>0.012));clipping=float(np.mean(np.abs(samples)>0.985))
    if voice_fraction<0.30:raise ValueError('Too little audible speech. Record in a quiet room and speak clearly.')
    if clipping>0.01:raise ValueError('Audio is clipping. Lower the microphone level and record again.')
    return {'duration':round(len(samples)/rate,2),'audible_fraction':round(voice_fraction,3),'clipped_fraction':round(clipping,5),
        'identity_proof':False,'note':'Energy checks are quality heuristics, not speaker identity or liveness verification.'}

def extract_reference(source,output,start=0.5):
    run_process([FFMPEG_PATH,'-v','error','-y','-ss',str(start),'-i',str(source),'-t','8','-ac','1','-ar','16000','-c:a','pcm_s16le',str(output)],capture_output=True,timeout=30,check=True)

def align_audio(source,output,target_duration=None,offset=0,volume=1):
    duration=audio_duration(source)
    if target_duration and duration+offset>target_duration+0.05:
        raise ValueError(f'Narration is {duration:.2f}s plus {offset:.2f}s offset, longer than the {target_duration:.2f}s clip. Edit the script or supply a shorter recording; speech was not cut or accelerated.')
    filters=f'loudnorm=I=-16:TP=-1.5:LRA=11,volume={volume},adelay={round(offset*1000)}:all=1'
    if target_duration:filters+=',apad'
    cmd=[FFMPEG_PATH,'-v','error','-y','-i',str(source),'-af',filters,'-ac','1','-ar','48000']
    if target_duration:cmd+=['-t',str(target_duration)]
    run_process(cmd+[str(output)],capture_output=True,timeout=120,check=True)
    return duration
