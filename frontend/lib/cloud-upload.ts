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
