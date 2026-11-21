const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict'),path=require('node:path'),test=require('node:test');
const crypto=require('node:crypto').webcrypto;
const ts=require('typescript');
const code=ts.transpileModule(fs.readFileSync(path.join(__dirname,'../lib/cloud-upload.ts'),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
let calls=[],puts=[],aborts=[],session=0;
const api={post:async(path,body)=>{calls.push({path,body});if(path.endsWith('initialize'))return{ok:true,data:{id:String(++session),part_size:16*1024**2,parts:Math.ceil(body.size/(16*1024**2))}};return{ok:true,data:{status:'ready'}};},get:async(path)=>({ok:true,data:{url:'https://storage.example.test/private-part'}}),delete:async(id)=>{aborts.push(id);return{ok:true};}};
class XHR{open(method,url){this.method=method;this.url=url;}upload={};status=200;send(blob){puts.push({url:this.url,blob});queueMicrotask(()=>this.onload());}abort(){this.onabort?.();}}
const context={exports:{},require:name=>{if(name==='./api')return{api};throw Error(name);},XMLHttpRequest:XHR,Blob,File,FormData,AbortController,DOMException,Uint8Array,crypto,btoa,queueMicrotask,localStorage:{getItem:()=>null,setItem:()=>{},removeItem:()=>{}}};
vm.runInNewContext(code,context);
test('large assets bypass the application API and private voice bytes use AES-GCM',async()=>{
 let form=new FormData();form.set('visual',new File([Buffer.alloc(20*1024**2,7)],'owned.mp4'));form.set('mode','audio');
 const uploaded=await context.exports.uploadCloudForm('/api/creations',form,new AbortController().signal);
 assert.equal(puts.length,2);assert.equal(puts.reduce((n,p)=>n+p.blob.size,0),20*1024**2);
 assert(puts.every(p=>p.url.startsWith('https://storage.example.test/')));assert(calls.every(c=>JSON.stringify(c.body||{}).length<2000));
 assert.equal(uploaded.payload._asset_form.fields.mode,'audio');assert.equal(typeof uploaded.payload._asset_form.files.visual,'string');await uploaded.cleanup();
 calls=[];puts=[];form=new FormData();const speech='private owned reference speech';form.set('reference',new File([speech],'reference.webm'));form.set('consent','true');form.set('consent_version','owned-voice-v1');
 await context.exports.uploadCloudForm('/api/voices/profile/recordings',form,new AbortController().signal);
 const init=calls[0].body;const key=await crypto.subtle.importKey('raw',Buffer.from(init.key,'base64'),'AES-GCM',false,['decrypt']);
 const ciphertext=await puts[0].blob.arrayBuffer();assert(!Buffer.from(ciphertext).includes(Buffer.from(speech)));
 const clear=await crypto.subtle.decrypt({name:'AES-GCM',iv:Buffer.from(init.nonce,'base64')},key,ciphertext);assert.equal(Buffer.from(clear).toString(),speech);
 console.log(JSON.stringify({result:'PASS',metadata_only_api_requests:true,direct_multipart_parts:2,twenty_MiB_transferred_to_storage_only:true,real_webcrypto_voice_encryption_roundtrip:true}));
});


test('expired sessions never fall back to raw file uploads through the app host',async()=>{
 const source=ts.transpileModule(fs.readFileSync(path.join(__dirname,'../lib/api.ts'),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
 const requests=[];
 const env={exports:{},require:name=>{if(name==='./auth')return{accessToken:async()=>null};throw Error('Unexpected transport import');},process:{env:{}},Headers,Response,FormData,AbortController,DOMException,setTimeout,clearTimeout,
  fetch:async(url,options)=>{requests.push({url,options});return new Response(JSON.stringify({detail:'Sign in'}),{status:401,headers:{'Content-Type':'application/json'}});},
  XMLHttpRequest:class{constructor(){throw Error('Raw file transport must not start without local-mode confirmation');}}};
 vm.runInNewContext(source,env);
 const body=new FormData();body.set('file',new File([Buffer.alloc(6*1024**2)],'owned.mp4'));
 const response=await env.exports.safeFetch('/api/creations',{method:'POST',body});
 assert.equal(response.ok,false);assert.equal(requests.length,1);assert.equal(requests[0].url,'/api/account');assert.equal(requests[0].options.method,'GET');assert.equal(requests[0].options.body,undefined);
 requests.length=0;
 const progress=await env.exports.uploadWithProgress('/api/upload',body);
 assert.equal(progress.ok,false);assert.equal(requests.length,1);assert.equal(requests[0].options.body,undefined);
});
