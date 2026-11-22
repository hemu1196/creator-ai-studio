import requests,time,json,subprocess,os
from pathlib import Path
root=Path(__file__).resolve().parents[1];out=root/'.local-test';out.mkdir(exist_ok=True)
base='http://127.0.0.1:3000'
assert requests.get(base+'/api/settings',timeout=10).json()['storage_root']==str(out/'storage'), 'Start with isolated .local-test/storage before this acceptance test; normal user data is never a test target.'
speech='Welcome to our local creator studio. Today we are testing real video editing. Clear captions help people understand your story. Keep your videos useful and share what you have learned. This project runs privately on your computer.'
subprocess.run(['say','-v','Samantha','-o',str(out/'speech.aiff'),speech],check=True)
subprocess.run(['ffmpeg','-v','error','-y','-i',str(out/'speech.aiff'),'-ar','16000','-ac','1',str(out/'speech.wav')],check=True)
duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(out/'speech.wav')]))
subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=640x360:rate=30','-i',str(out/'speech.wav'),'-t',str(duration),'-c:v','libx264','-preset','ultrafast','-crf','30','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',str(out/'source.mp4')],check=True)
from PIL import Image
Image.new('RGB',(640,360),(35,40,90)).save(out/'visual.png')
def call(method,path,**kw):
 r=requests.request(method,base+path,timeout=180,**kw)
 if not r.ok:raise RuntimeError(f'{method} {path}: {r.status_code} {r.text[:600]}')
 return r.json()
def wait(path,terminal=('completed','rendered'),timeout=300):
 end=time.time()+timeout
 while time.time()<end:
  r=call('GET',path)
  if r.get('status') in terminal:return r
  if r.get('status') in ('failed','cancelled'):raise RuntimeError(json.dumps(r)[:2000])
  time.sleep(1)
 raise RuntimeError('Timed out '+path)
def review(pid):
 r=call('GET',f'/api/projects/{pid}/rights');call('POST',f'/api/projects/{pid}/rights/acknowledge',json={'reviewed':True,'signature':r['signature']})
def verify(clip,mode):
 cid=clip['id'];url=clip['rendered_url'];r=requests.get(base+url,timeout=120);assert r.status_code==200 and r.headers['Content-Type'].startswith('video/mp4')
 path=out/(mode+'.mp4');path.write_bytes(r.content)
 data=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(path)]))
 v=next(s for s in data['streams'] if s['codec_type']=='video');assert v['codec_name']=='h264' and v['pix_fmt']=='yuv420p'
 assert any(s['codec_name']=='aac' for s in data['streams'])
 assert r.content.index(b'moov')<r.content.index(b'mdat')
 seek=requests.get(base+url,headers={'Range':'bytes=0-1023'});assert seek.status_code==206 and len(seek.content)==1024
 assert requests.head(base+url).status_code==200
 assert requests.get(base+url,headers={'Range':'bytes=999999999-'}).status_code==416
 ticket=call('GET',f'/api/clips/{cid}/download-token');dl=requests.get(base+ticket['download_url']);assert dl.status_code==200 and dl.content==r.content
 return {'mode':mode,'project_id':clip['project_id'],'clip_id':cid,'bytes':len(r.content),'url':url,'codec':'h264/aac/yuv420p','ranges':'200/206/416/HEAD PASS'}
results=[]
rights=json.dumps({'category':'original','holder':'Local synthetic test fixture','confirmed':True})
for mode in ['long','short','longform']:
 with (out/'source.mp4').open('rb') as f:r=call('POST','/api/upload',files={'file':('source.mp4',f,'video/mp4')},data={'creation_mode':mode,'title':'Local verification '+mode,'transcription_model':'tiny','language':'en','target_shorts_count':'2','min_duration':'5','max_duration':'10','rights_json':rights})
 pid=r['project_id'];p=wait('/api/projects/'+pid);review(pid)
 clips=p['clips'];assert clips, p
 for i,c in enumerate(clips[:2] if mode=='long' else clips[:1]):
  call('PATCH','/api/clips/'+c['id'],json={'resolution':'720p','caption_preset':'Modern Pop','watermark_type':'text','watermark_config':{'type':'text','text':'LOCAL TEST','position':'top_right','opacity':0.8,'scale':0.2},'engagement_config':{'enabled':True,'like_enabled':True,'subscribe_enabled':True}})
  call('POST','/api/clips/'+c['id']+'/render');rendered=wait('/api/clips/'+c['id'],('rendered',));results.append(verify(rendered,mode+str(i)))
 ticket=call('POST',f'/api/projects/{pid}/export-ticket');z=requests.get(base+ticket['download_url']);assert z.status_code==200
 zip_path=out/(mode+'.zip');zip_path.write_bytes(z.content);subprocess.run(['unzip','-t',str(zip_path)],check=True,stdout=subprocess.DEVNULL)
 print(mode+' PASS',flush=True)
for mode in ['script','audio']:
 with (out/'visual.png').open('rb') as v,(out/'speech.wav').open('rb') as a:
  r=call('POST','/api/creations',files={'visual':('visual.png',v,'image/png'),'audio':('speech.wav',a,'audio/wav')},data={'mode':mode,'title':'Local verification '+mode,'language':'en','script':speech if mode=='script' else '', 'voice_mode':'uploaded','replacement_confirmed':'true','rights_json':rights})
 pid=r['project_id'];review(pid);call('POST',f'/api/creations/{pid}/render',json={'narration_reviewed':True});p=wait('/api/projects/'+pid);results.append(verify(p['clips'][0],mode));print(mode+' PASS',flush=True)
(out/'results.json').write_text(json.dumps(results,indent=2));print('All five modes PASS',flush=True)
