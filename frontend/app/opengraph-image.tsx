import {ImageResponse} from 'next/og';
export const alt='HemLLM Creator Studio — Create Your Story. Your Voice. Your Way.';
export const size={width:1200,height:630};
export const contentType='image/png';
export default function Image(){return new ImageResponse(<div style={{display:'flex',flexDirection:'column',justifyContent:'center',width:'100%',height:'100%',background:'#090a10',padding:80,color:'#f3f4f6'}}><div style={{display:'flex',fontSize:28,color:'#a5b4fc',marginBottom:32}}>Powered by HemLLM</div><div style={{display:'flex',fontSize:72,fontWeight:700}}>HemLLM Creator Studio</div><div style={{display:'flex',fontSize:36,marginTop:28,color:'#cbd5e1'}}>Create Your Story. Your Voice. Your Way.</div></div>,size);}
