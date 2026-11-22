import requests,subprocess,time,json
from pathlib import Path
import argparse
parser=argparse.ArgumentParser(description='Real five-mode media verification against an isolated local engine.')
parser.add_argument('--base-url',default='http://127.0.0.1:8011')
parser.add_argument('--storage-dir',type=Path)
parser.add_argument('--output-dir',type=Path)
args=parser.parse_args()
root=Path(__file__).resolve().parents[1]
fixtures=root/'.repair-test'
base=args.base_url.rstrip('/')
expected=(args.storage_dir or fixtures/'final-storage').resolve()
normal=(root/'storage').resolve()
assert expected != normal, 'Never run destructive acceptance against the normal media library.'
assert requests.get(base+'/api/settings',timeout=10).json()['storage_root'] == str(expected), 'Engine storage does not match the explicitly isolated test storage.'
out=args.output_dir or fixtures/'downloads'
out.mkdir(parents=True,exist_ok=True)
def call(method,path,**kw):
 r=requests.request(method,base+path,timeout=180,**kw)
 if not r.ok:raise RuntimeError(f'{method} {path}: {r.status_code} {r.text[:900]}')
 return r.json()
def wait(pid):
 end=time.time()+1200;previous=None
 while time.time()<end:
  p=call('GET','/api/projects/'+pid)
  if p.get('current_stage')!=previous:print(p.get('current_stage'),p.get('progress'),flush=True);previous=p.get('current_stage')
  if p['status']=='completed':return p
  if p['status'] in ('failed','cancelled'):raise RuntimeError(str(p.get('error_message')))
  time.sleep(2)
 raise RuntimeError('Timed out')
def review(pid):
 r=call('GET',f'/api/projects/{pid}/rights');call('POST',f'/api/projects/{pid}/rights/acknowledge',json={'reviewed':True,'signature':r['signature']})
def verify(p,mode):
 assert p['clips']
 c=p['clips'][0];assert c['status']=='rendered',c
 transcript=call('GET',f"/api/projects/{p['id']}/transcript")
 assert transcript['segments'] and transcript['full_text'].strip(), 'Actual speech captions missing'
 if mode in ('script','audio'):
  call('PATCH',f"/api/clips/{c['id']}",json={'caption_preset':'Classic Subtitle','watermark_config':json.loads(branding)['watermark_config']})
  call('POST',f"/api/clips/{c['id']}/render")
  end=time.time()+300
  while time.time()<end:
   c=call('GET',f"/api/clips/{c['id']}")
   if c['status']=='rendered':break
   if c['status']=='failed':raise RuntimeError(c.get('error_message'))
   time.sleep(1)
  assert c['status']=='rendered'
 assert c['watermark_config']['text']=='HEMLLM REGRESSION'
 assert c['caption_preset']=='Classic Subtitle'
 content=requests.get(base+c['rendered_url'],timeout=120);assert content.ok
 path=out/(mode+'-verified.mp4');path.write_bytes(content.content)
 probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)]))
 v=next(s for s in probe['streams'] if s['codec_type']=='video');a=next(s for s in probe['streams'] if s['codec_type']=='audio')
 assert v['codec_name']=='h264' and a['codec_name']=='aac' and v['r_frame_rate']=='30/1'
 if mode=='long':assert (v['width'],v['height'])==(1080,1920) and 75<=float(probe['format']['duration'])<=90 and len(p['clips'])==1
 assert requests.get(base+c['rendered_url'],headers={'Range':'bytes=0-1023'}).status_code==206
 review(p['id']);ticket=call('GET',f"/api/clips/{c['id']}/download-token");assert requests.get(base+ticket['download_url']).content==content.content
 ticket=call('POST',f"/api/projects/{p['id']}/export-ticket");z=requests.get(base+ticket['download_url']);assert z.ok and z.content[:2]==b'PK'
 return {'mode':mode,'project':p['id'],'clip':c['id'],'duration':probe['format']['duration'],'width':v['width'],'height':v['height'],'fps':v['r_frame_rate'],'bytes':len(content.content),'rendered_url':c['rendered_url'],'download':'PASS','zip':'PASS','audio_codec':a['codec_name']}
rights=json.dumps({'category':'original','holder':'Generated local test fixture','confirmed':True})
branding=json.dumps({'caption_preset':'Classic Subtitle','watermark_config':{'type':'text','text':'HEMLLM REGRESSION','position':'top_right','scale':0.18,'opacity':0.85,'color':'#ffffff'}})
results=[]
for mode in ('long','short','longform'):
 source=fixtures/'source90.mp4' if mode=='long' else root/'.local-test/source.mp4'
 with source.open('rb') as f:r=call('POST','/api/upload',files={'file':(source.name,f,'video/mp4')},data={'title':'Real repair test '+mode,'creation_mode':mode,'rights_json':rights,'branding_json':branding,'transcription_model':'tiny','language':'auto','min_duration':'75','max_duration':'90','target_shorts_count':'7'})
 print('QUEUED',mode,r['project_id'],flush=True);results.append(verify(wait(r['project_id']),mode));(out/'acceptance.json').write_text(json.dumps(results,indent=2));print('PASS',mode,flush=True)
speech='Welcome to our local creator studio. Today we are testing real video editing. Clear captions help people understand your story. Keep your videos useful and share what you have learned. This project runs privately on your computer.'
for mode in ('script','audio'):
 with (root/'.local-test/visual.png').open('rb') as v,(root/'.local-test/speech.wav').open('rb') as a:r=call('POST','/api/creations',files={'visual':('visual.png',v,'image/png'),'audio':('speech.wav',a,'audio/wav')},data={'mode':mode,'title':'Real repair test '+mode,'language':'auto','script':speech if mode=='script' else '','voice_mode':'uploaded','replacement_confirmed':'true','rights_json':rights})
 pid=r['project_id'];review(pid);call('POST',f'/api/creations/{pid}/render',json={'narration_reviewed':True});results.append(verify(wait(pid),mode));(out/'acceptance.json').write_text(json.dumps(results,indent=2));print('PASS',mode,flush=True)
