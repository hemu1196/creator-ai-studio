"use client";
export const defaultEngagement = { subscribe_enabled: true, like_enabled: true, subscribe_text: "SUBSCRIBE FOR MORE", like_text: "LIKE", subscribe_color: "#dc2626", like_color: "#172554", text_color: "#ffffff", opacity: 0.95, scale: 1, subscribe_x: 0.08, like_x: 0.66, y: 0.86 };
export default function SocialOverlayControls({value,onChange}: {value: typeof defaultEngagement; onChange:(value: typeof defaultEngagement)=>void}) {
  const update = (key: string, next: string|number|boolean) => onChange({...value,[key]:next});
  return <section className="saas-card space-y-5 rounded-2xl p-6">
    <h2 className="text-lg font-semibold">Social Engagement Overlays</h2>
    <p className="text-sm text-gray-400">Decorative graphics burned into the full video. They do not register likes or subscriptions.</p>
    {([['subscribe_enabled','Show Subscribe for more'],['like_enabled','Show Like graphic']] as const).map(([key,label])=><label key={key} className="flex gap-3"><input type="checkbox" checked={value[key]} onChange={e=>update(key,e.target.checked)}/>{label}</label>)}
    {([['subscribe_text','Subscribe text'],['like_text','Like label']] as const).map(([key,label])=><label key={key} className="block space-y-2"><span>{label}</span><input className="saas-input w-full" value={value[key]} maxLength={80} onChange={e=>update(key,e.target.value)}/></label>)}
    <div className="flex flex-wrap gap-5">{([['subscribe_color','Subscribe color'],['like_color','Like color'],['text_color','Text color']] as const).map(([key,label])=><label key={key} className="space-y-2"><span className="block text-sm">{label}</span><input type="color" value={value[key]} onChange={e=>update(key,e.target.value)}/></label>)}</div>
    {([['scale','Graphic size',0.65,1.3],['opacity','Graphic opacity',0,1],['subscribe_x','Subscribe horizontal position',0,1],['like_x','Like horizontal position',0,1],['y','Bottom safe-area position',0.84,0.91]] as const).map(([key,label,min,max])=><label className="block" key={key}><span>{label}: {value[key].toFixed(2)}</span><input className="block w-full" type="range" min={min} max={max} step="0.01" value={value[key]} onChange={e=>update(key,Number(e.target.value))}/></label>)}
    <p className="text-sm text-gray-400">Positions are kept inside the video. Overlapping buttons are separated automatically.</p>
  </section>;
}
