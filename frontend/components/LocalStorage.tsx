"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
const gib=(n:number)=>(n/1024**3).toFixed(2)+" GiB";
export default function LocalStorage(){
 const [state,setState]=useState<any>(null);const [message,setMessage]=useState("");const [busy,setBusy]=useState(false);
 const refresh=()=>api.get("/api/local/status").then(r=>{if(r.ok)setState(r.data);});
 useEffect(()=>{refresh();},[]);
 if(!state)return null;
 const cleanup=async()=>{if(!window.confirm(`Delete only the ${state.cleanup.candidates.length} temporary workspaces / expired ZIP copies in this preview? Originals, projects and completed MP4s are preserved.`))return;
 setBusy(true);const r=await api.post("/api/local/cleanup",{confirmed:true,confirmation:state.cleanup.confirmation});setMessage(r.ok?"Cleanup completed.":r.error||"Cleanup failed.");await refresh();setBusy(false);};
 return <section className="saas-card rounded-2xl p-6 space-y-3 text-sm text-gray-300">
 <h2 className="font-bold text-white">Local Mode · Storage & cleanup</h2>
 <p>Free: {gib(state.resources.disk_free_bytes)} · Safety reserve: {gib(state.minimum_free_bytes)} · Upload limit: {gib(state.max_upload_bytes)}</p>
 {!state.resources.disk_ready&&<p role="alert" className="text-amber-300">Low disk space. Processing is blocked until enough space is available.</p>}
 <p>Local worker: {state.resources.live_workers > 0 ? "Available" : "Not ready"} ({state.resources.worker_mode || "background worker"})</p>
 <p>Cached transcription models: {state.cached_models.join(", ")||"None — run ./download-model.sh tiny before transcribing."}</p>
 <p>FFmpeg: {state.ffmpeg_available?"Available":"Missing — see LOCAL_SETUP.md"}. {state.voice_note}</p>
 <p>Cleanup preview: {gib(state.cleanup.reclaimable_bytes)} in {state.cleanup.candidates.length} items. Originals, saved projects, completed MP4s, databases, models and keys are excluded.</p>
 <ul className="max-h-36 overflow-auto text-xs">{state.cleanup.candidates.map((c:any)=><li key={c.path}>{c.kind}: {c.path} ({gib(c.bytes)})</li>)}</ul>
 <p className="text-xs">New temporary workspaces auto-clean: {state.cleanup.policy.auto_new_temporary?"on":"off"}. ZIP preview retention: {state.cleanup.policy.export_days||"keep indefinitely"}. Change LOCAL_TEMP_CLEANUP, LOCAL_TEMP_RETENTION_HOURS and LOCAL_EXPORT_RETENTION_DAYS in .env.local, then restart. Defaults never remove existing files.</p>
 <button onClick={cleanup} disabled={busy||!state.cleanup.candidates.length} className="btn-secondary disabled:opacity-40">Review and confirm cleanup</button>
 <p role="status">{message}</p>
 </section>;
}
