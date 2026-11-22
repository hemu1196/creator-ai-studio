import {api} from './api';
function putPart(url:string,blob:Blob,signal:AbortSignal,progress:(loaded:number)=>void):Promise<void>{
 return new Promise((resolve,reject)=>{const xhr=new XMLHttpRequest();xhr.open('PUT',url);xhr.timeout=600000;
 const abort=()=>xhr.abort();signal.addEventListener('abort',abort,{once:true});
 xhr.upload.onprogress=e=>progress(e.loaded);
 const cleanup=()=>signal.removeEventListener('abort',abort);
 xhr.onload=()=>{cleanup();xhr.status>=200&&xhr.status<300?resolve():reject(new Error(`Storage upload failed (${xhr.status}).`));};
 xhr.onerror=()=>{cleanup();reject(new Error('Storage connection failed.'));};xhr.ontimeout=()=>{cleanup();reject(new Error('Storage upload timed out.'));};xhr.onabort=()=>{cleanup();reject(new DOMException('Upload cancelled','AbortError'));};
 if(signal.aborted){reject(new DOMException('Upload cancelled','AbortError'));return;}xhr.send(blob);});
}
export async function uploadCloudVideo(file:File,settings:Record<string,unknown>,onProgress:(percent:number)=>void,signal:AbortSignal){
 const key='creator-upload:'+file.name+':'+file.size+':'+file.lastModified;
 let id=localStorage.getItem(key);let session:any;
 if(id){const resume=await api.get(`/api/uploads/${id}`);if(resume.ok)session=resume.data;else{id=null;localStorage.removeItem(key);}}
 if(!id){const result=await api.post('/api/uploads/initialize',{filename:file.name,size:file.size,...settings});if(!result.ok)throw new Error(result.error);session=result.data;id=session.id;localStorage.setItem(key,id!);}
 const finished=new Set<number>(session.completed_parts||[]);let completedBytes=0;
 try{
  for(let part=1;part<=session.parts;part++){
   const blob=file.slice((part-1)*session.part_size,Math.min(file.size,part*session.part_size));
   if(!finished.has(part)){
    let lastError:unknown;
    for(let attempt=0;attempt<3;attempt++){
     try{if(signal.aborted)throw new DOMException('Upload cancelled','AbortError');const signed=await api.get(`/api/uploads/${id}/parts/${part}`);if(!signed.ok)throw new Error(signed.error);await putPart(signed.data.url,blob,signal,loaded=>onProgress(Math.min(99,Math.floor((completedBytes+loaded)/file.size*100))));lastError=null;break;}
     catch(error){lastError=error;if(signal.aborted)throw error;}
    }
    if(lastError)throw lastError;
   }
   completedBytes+=blob.size;onProgress(Math.min(99,Math.floor(completedBytes/file.size*100)));
  }
  const complete=await api.post(`/api/uploads/${id}/complete`);if(!complete.ok)throw new Error(complete.error);
  onProgress(100);localStorage.removeItem(key);return complete.data;
 }catch(error){if(signal.aborted){await api.delete(`/api/uploads/${id}`);localStorage.removeItem(key);}throw error;}
}


/** Small metadata requests stay on the application API; file bytes go only to private S3. */
export async function uploadCloudForm(target:string,form:FormData,signal:AbortSignal,onProgress?:(percent:number)=>void){
 const fields:Record<string,string>={},files:Record<string,string>={},created:string[]=[];
 const base64=(bytes:Uint8Array)=>btoa(Array.from(bytes,b=>String.fromCharCode(b)).join(''));
 try{
  for(const [field,value] of form.entries()){
   if(typeof value==='string'){fields[field]=value;continue;}
   let blob:Blob=value;let encryption:Record<string,string>={};
   if(/^\/api\/voices\/[^/]+\/recordings$/.test(target)){
    const key=await crypto.subtle.generateKey({name:'AES-GCM',length:256},true,['encrypt']);
    const nonce=crypto.getRandomValues(new Uint8Array(12));
    const ciphertext=await crypto.subtle.encrypt({name:'AES-GCM',iv:nonce},key,await value.arrayBuffer());
    blob=new Blob([ciphertext],{type:'application/octet-stream'});
    encryption={key:base64(new Uint8Array(await crypto.subtle.exportKey('raw',key))),nonce:base64(nonce)};
   }
   const start=await api.post('/api/assets/initialize',{target,field,filename:value.name,size:blob.size,content_type:value.type||'application/octet-stream',consent:form.get('consent')==='true',consent_version:String(form.get('consent_version')||''),...encryption});
   if(!start.ok)throw new Error(start.error||'Could not start asset upload.');
   const session=start.data;created.push(session.id);
   for(let part=1;part<=session.parts;part++){
    const chunk=blob.slice((part-1)*session.part_size,Math.min(blob.size,part*session.part_size));
    let uploaded=false;
    for(let attempt=0;attempt<3;attempt++){
     if(signal.aborted)throw new DOMException('Upload cancelled','AbortError');
     const signed=await api.get(`/api/uploads/${session.id}/parts/${part}`);
     if(!signed.ok)throw new Error(signed.error||'Could not authorize upload part.');
     try{await putPart(signed.data.url,chunk,signal,loaded=>onProgress?.(Math.floor(((part-1)*session.part_size+loaded)/blob.size*99)));uploaded=true;break;}
     catch(error){if(signal.aborted||attempt===2)throw error;}
    }
    if(!uploaded)throw new Error('Asset upload incomplete.');
   }
   const complete=await api.post(`/api/uploads/${session.id}/complete`);
   if(!complete.ok)throw new Error(complete.error||'Could not finish asset upload.');
   files[field]=session.id;
  }
  return {payload:{_asset_form:{fields,files}},cleanup:async()=>{await Promise.allSettled(created.map(id=>api.delete(`/api/assets/${id}`)));}};
 }catch(error){await Promise.allSettled(created.map(id=>api.delete(`/api/assets/${id}`)));throw error;}
}
