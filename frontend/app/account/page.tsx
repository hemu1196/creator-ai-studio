'use client';
import {useEffect,useState} from 'react';
import {authClient} from '@/lib/auth';
import {api} from '@/lib/api';
export default function AccountPage(){
 const [displayName,setDisplayName]=useState('');
 const [email,setEmail]=useState('');const [password,setPassword]=useState('');
 const [message,setMessage]=useState('');const [busy,setBusy]=useState(false);
 const [account,setAccount]=useState<any>(null);const [jobs,setJobs]=useState<any[]>([]);
 const client=authClient();
 useEffect(()=>{api.get('/api/account').then(r=>r.ok&&setAccount(r.data));api.get('/api/jobs').then(r=>r.ok&&setJobs(r.data));},[]);
 async function action(kind:string){
  if(!client)return;setBusy(true);setMessage('');
  try{
   const redirectTo=window.location.origin+'/account';
   const result=kind==='signup'?await client.auth.signUp({email,password,options:{emailRedirectTo:redirectTo}}):kind==='reset'?await client.auth.resetPasswordForEmail(email,{redirectTo}):kind==='password'?await client.auth.updateUser({password}):kind==='logout'?await client.auth.signOut():await client.auth.signInWithPassword({email,password});
   if(result.error)throw result.error;
   setMessage(kind==='signup'?'Check your email to verify your account.':kind==='reset'?'Check your email for a recovery link.':kind==='password'?'Password updated.':'Saved.');
   if(kind==='login')window.location.assign('/dashboard');
   if(kind==='logout'){setAccount(null);window.location.assign('/account');}
  }catch(error){setMessage(error instanceof Error?error.message:'Unable to complete request.');}finally{setBusy(false);}
 }
 return <div className="mx-auto max-w-3xl space-y-6 p-6"><p className="text-sm text-indigo-300">HEMLLM CREATOR STUDIO</p><h1 className="text-3xl font-bold">Your account</h1>{account?.mode==='cloud'&&<a href="/admin" className="text-indigo-300">Administrator status</a>}
 {!client&&<p className="saas-card p-5">Local Mode is a private single-user workspace. No registration or cloud account is required.</p>}
 {account&&<section className="saas-card space-y-3 p-6"><h2 className="text-xl">{account.email}</h2><p>Storage: {(account.storage_bytes/1024**3).toFixed(2)} GiB{account.mode==='cloud'?` / ${(account.quota_bytes/1024**3).toFixed(0)} GiB`:" locally · see Settings for free disk and cleanup"}</p><button disabled={!client||busy} onClick={()=>action('logout')}>Sign out</button></section>}
 {client&&<form className="saas-card space-y-5 p-6" onSubmit={e=>{e.preventDefault();action('login');}}><label className="block">Email<input className="saas-input mt-2 w-full" type="email" required value={email} onChange={e=>setEmail(e.target.value)} autoComplete="email"/></label><label className="block">Password<input className="saas-input mt-2 w-full" type="password" minLength={12} value={password} onChange={e=>setPassword(e.target.value)} autoComplete="current-password"/></label><div className="flex flex-wrap gap-4"><button className="saas-btn-primary" disabled={busy}>Sign in</button><button type="button" onClick={()=>action('signup')} disabled={busy}>Create account</button><button type="button" onClick={()=>action('reset')} disabled={busy}>Recover password</button><button type="button" onClick={()=>action('password')} disabled={busy}>Save new password</button></div></form>}
 {client&&account?.mode==='cloud'&&<section className="saas-card p-6 space-y-4"><h2 className="text-xl font-semibold">Profile & data</h2><label className="block">Display name<input className="saas-input w-full" maxLength={100} value={displayName} onChange={e=>setDisplayName(e.target.value)}/></label><button onClick={async()=>{const r=await client.auth.updateUser({data:{display_name:displayName}});setMessage(r.error?r.error.message:'Display name saved.');}}>Save display name</button><button className="block text-red-300" disabled={busy} onClick={async()=>{const confirmation=prompt('This permanently removes your Studio projects, media, voices and settings. Type DELETE MY ACCOUNT to confirm.');if(!confirmation)return;const r=await api.post('/api/account/delete',{confirmation});setMessage(r.ok?r.data.message||r.data.status:r.error||'Deletion request failed.');}}>Delete account and Studio data</button><p className="text-xs text-gray-400">Authentication identity removal may remain pending operator completion. Backups and required complaint/consent audits follow the published retention policy.</p></section>}
 {message&&<p role="status">{message}</p>}
 <section className="saas-card space-y-4 p-6"><h2 className="text-xl font-semibold">Processing history</h2>{jobs.length?jobs.map(j=><div key={j.id} className="border-b border-white/10 pb-3"><p>{j.kind} · {j.status} · Attempt {j.attempts}</p>{j.error&&<p className="text-red-300">{j.error}</p>}{['queued','running'].includes(j.status)&&!['voice_delete','media_delete','account_delete'].includes(j.kind)&&<button className="text-sm text-indigo-300" onClick={async()=>{const r=await api.post(`/api/jobs/${j.id}/cancel`);setMessage(r.ok?r.data.message||'Cancellation requested.':r.error||'Unable to cancel.');const updated=await api.get('/api/jobs');if(updated.ok)setJobs(updated.data);}}>Cancel processing</button>}</div>):<p>No processing jobs yet.</p>}</section>
 </div>;
}
