import requests,json,time,subprocess,io,base64
from pathlib import Path
from PIL import Image,ImageDraw
import argparse,tempfile
parser=argparse.ArgumentParser(description='Verify transcript versions and eight text/logo watermark exports in isolated storage.')
parser.add_argument('--base-url',default='http://127.0.0.1:8011')
parser.add_argument('--storage-dir',type=Path)
parser.add_argument('--output-dir',type=Path)
args=parser.parse_args()
root=Path(__file__).resolve().parents[1]
out=args.output_dir or Path(tempfile.mkdtemp(prefix='hemllm-persistence-'))
out.mkdir(parents=True,exist_ok=True)
base=args.base_url.rstrip('/')
expected=(args.storage_dir or root/'.local-release/persistence/storage').resolve()
assert expected != (root/'storage').resolve(), 'Never run acceptance against the user media library.'
assert requests.get(base+'/api/settings',timeout=10).json()['storage_root']==str(expected), 'Engine storage does not match isolated test storage.'
assert (root/'.local-test/speech.wav').is_file(), 'Generate the local speech fixture first; see LOCAL_SETUP.md.'

def call(method,path,**kw):
 r=requests.request(method,base+path,timeout=120,**kw)
 if not r.ok:raise RuntimeError(f'{method} {path}: {r.status_code} {r.text[:700]}')
 return r.json()
def wait(path,success):
 until=time.time()+600
 while time.time()<until:
  data=call('GET',path)
  if data['status']==success:return data
  if data['status'] in ('failed','cancelled'):raise RuntimeError(str(data))
  time.sleep(1)
 raise RuntimeError('Timed out '+path)
logo=Image.new('RGBA',(100,60),'#ff0088');ImageDraw.Draw(logo).rectangle((8,8,91,51),fill='#00ff55');logo.save(out/'logo.png')
with (out/'logo.png').open('rb') as f:asset=call('POST','/api/watermark/upload-logo',files={'file':('logo.png',f,'image/png')})
rights=json.dumps({'category':'original','holder':'Generated persistence fixture','confirmed':True});rows=[];projects=[]
for aspect,size in [('portrait','360x640'),('landscape','640x360')]:
 source=out/(aspect+'.mp4')
 subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',f'color=c=0x202030:s={size}:r=30','-i',str(root/'.local-test/speech.wav'),'-t','13','-c:v','libx264','-preset','ultrafast','-c:a','aac','-pix_fmt','yuv420p',str(source)],check=True)
 with source.open('rb') as f:p=call('POST','/api/upload',files={'file':(source.name,f,'video/mp4')},data={'creation_mode':'short','transcription_model':'tiny','rights_json':rights,'title':'Persistence '+aspect})
 pid=p['project_id'];p=wait('/api/projects/'+pid,'completed');cid=p['clips'][0]['id'];projects.append({'aspect':aspect,'project':pid,'clip':cid})
 automatic=call('GET',f'/api/projects/{pid}/transcript');assert automatic['automatic']['segments']
 edited=[{'start':0,'end':12.5,'text':'MY SAVED CAPTION'}]
 t=call('PATCH','/api/transcripts/'+pid,json={'segments':edited});assert t['full_text']=='MY SAVED CAPTION'
 assert call('GET',f'/api/projects/{pid}/transcript')['edited']['full_text']=='MY SAVED CAPTION'
 assert call('PATCH','/api/transcripts/'+pid,json={'active_version':'automatic'})['full_text']==automatic['automatic']['full_text']
 assert call('PATCH','/api/transcripts/'+pid,json={'active_version':'edited'})['full_text']=='MY SAVED CAPTION'
 # Real explicit Whisper regeneration must preserve manual edits and selection.
 call('POST',f'/api/projects/{pid}/retranscribe',json={'language':'auto','model_size':'tiny'});wait('/api/projects/'+pid,'completed')
 assert call('GET',f'/api/projects/{pid}/transcript')['full_text']=='MY SAVED CAPTION'
 review=call('GET',f'/api/projects/{pid}/rights');call('POST',f'/api/projects/{pid}/rights/acknowledge',json={'reviewed':True,'signature':review['signature']})
 for kind in ('text','logo'):
  config={'type':kind,'text':'PERSIST','logo_path':asset['logo_path'] if kind=='logo' else None,'position':'top_center','opacity':1,'scale':0.18,'color':'#ffffff','background_opacity':0}
  call('PATCH','/api/clips/'+cid,json={'caption_preset':'Classic Subtitle','watermark_config':config,'engagement_config':{'subscribe_enabled':False,'like_enabled':False}})
  for position in ('top_left','top_right'):
   before=call('GET','/api/clips/'+cid)['watermark_config'];call('PATCH',f'/api/clips/{cid}/watermark-position',json={'position':position})
   after=call('GET','/api/clips/'+cid);assert after['watermark_config']=={**before,'position':position}
   preview=call('POST',f'/api/clips/{cid}/overlay-preview',json={})
   img=Image.open(io.BytesIO(base64.b64decode(preview['watermark_image'].split(',')[1]))).convert('RGBA');box=img.getbbox();assert box
   assert (box[0]<img.width*.3) if position=='top_left' else (box[2]>img.width*.7)
   call('POST',f'/api/clips/{cid}/render');rendered=wait('/api/clips/'+cid,'rendered')
   ticket=call('GET',f'/api/clips/{cid}/download-token');data=requests.get(base+ticket['download_url'],timeout=120);assert data.ok
   path=out/f'{aspect}-{kind}-{position}.mp4';path.write_bytes(data.content)
   frame=path.with_suffix('.png');subprocess.run(['ffmpeg','-v','error','-y','-ss','1','-i',str(path),'-frames:v','1',str(frame)],check=True)
   actual=Image.open(frame).convert('RGB');a=__import__('numpy').array(actual);mask=(a[:round(actual.height*.25)].max(axis=2)-a[:round(actual.height*.25)].min(axis=2)>35) if kind=='logo' else (a[:round(actual.height*.25)].min(axis=2)>140)
   ys,xs=__import__('numpy').where(mask);assert len(xs)>20
   observed=float(xs.mean());assert observed<actual.width*.35 if position=='top_left' else observed>actual.width*.65,(aspect,kind,position,observed)
   rows.append({'aspect':aspect,'kind':kind,'position':position,'preview_bbox':box,'rendered_x_mean':observed,'download_bytes':len(data.content),'path':str(path),'edited_subtitles':'MY SAVED CAPTION'})
   print('PASS',aspect,kind,position,flush=True)
 (out/'projects.json').write_text(json.dumps(projects,indent=2));(out/'renders.json').write_text(json.dumps(rows,indent=2))
print('All persistence / explicit regeneration / eight downloaded render checks passed',flush=True)
