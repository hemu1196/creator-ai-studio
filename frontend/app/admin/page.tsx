"use client";
import AdminReports from "@/components/AdminReports";
import {useEffect,useState} from "react";
import {api} from "@/lib/api";
export default function AdminPage(){
 const [status,setStatus]=useState<Record<string,number>|null>(null);
 const [error,setError]=useState("");const [loading,setLoading]=useState(true);
 async function refresh(){setLoading(true);const res=await api.get<Record<string,number>>("/api/admin/status");if(res.ok){setStatus(res.data);setError("");}else setError(res.error||"Unable to load administrator status.");setLoading(false);}
 useEffect(()=>{refresh();},[]);
 return <div className="mx-auto max-w-5xl space-y-6 p-6"><h1 className="text-3xl font-bold">Studio administration</h1><p className="text-gray-400">Only explicitly authorized administrators can view system-wide processing counts.</p><button onClick={refresh} disabled={loading} className="saas-btn-secondary">{loading?"Loading…":"Refresh status"}</button>{error&&<p role="alert" className="text-red-300">{error}</p>}{status&&<div className="grid gap-4 sm:grid-cols-2">{Object.entries(status).map(([key,value])=><section key={key} className="saas-card rounded-2xl p-6"><h2 className="text-gray-400">{key.replaceAll("_"," ")}</h2><p className="mt-2 text-3xl font-semibold">{value}</p></section>)}</div>}{status&&<AdminReports/>}</div>;
}
