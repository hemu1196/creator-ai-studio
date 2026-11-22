'use client';
import {forwardRef,useEffect,useRef,useState,VideoHTMLAttributes} from 'react';
import {api,mediaUrl} from '@/lib/api';
type Props=VideoHTMLAttributes<HTMLVideoElement>&{clipId:string;mediaField?:'rendered_url'|'preview_url'};
/** Refresh one expiring signed source without creating an infinite error/retry loop. */
const RecoverableVideo=forwardRef<HTMLVideoElement,Props>(function RecoverableVideo({clipId,mediaField='rendered_url',src,onError,onLoadedMetadata,...props},ref){
 const [source,setSource]=useState(src);const attempted=useRef(false);const resume=useRef<{time:number;playing:boolean}|null>(null);
 useEffect(()=>{setSource(src);attempted.current=false;resume.current=null;},[src,clipId,mediaField]);
 return <video {...props} ref={ref} src={source} onError={async event=>{
  const element=event.currentTarget;
  if(attempted.current){onError?.(event);return;}attempted.current=true;
  const position={time:element.currentTime||0,playing:!element.paused};
  const result=await api.get(`/api/clips/${clipId}`);const fresh=result.ok&&result.data?.[mediaField];
  if(!fresh||mediaUrl(fresh)===source){onError?.(event);return;}
  resume.current=position;setSource(mediaUrl(fresh));
 }} onLoadedMetadata={event=>{onLoadedMetadata?.(event);if(resume.current){const state=resume.current;resume.current=null;event.currentTarget.currentTime=Math.min(state.time,event.currentTarget.duration||state.time);if(state.playing)event.currentTarget.play().catch(()=>{});}}}/>;
});
export default RecoverableVideo;
