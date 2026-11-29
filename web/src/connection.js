/** Public settings only. Secrets are never read from browser storage. */
import {safeUrl} from './domain.js';
function validBase(value){
 if(typeof value!=='string'||!value.trim())return null;
 const v=value.trim();
 if(v.startsWith('/')&&!v.startsWith('//')&&!/[\\?#\s]/.test(v))return v.replace(/\/$/,'');
 const url=safeUrl(v,true);if(!url)return null;
 const parsed=new URL(url);return parsed.search||parsed.hash?null:url.replace(/\/$/,'');
}
export function initialConnection(config={},saved=null,legacy=null){
 const base=validBase(config.apiBase)||'http://localhost:8760';
 if(config.forceDemo)return {mode:'demo',base};
 // v2 deliberately is not used: it pointed at a backend on localhost:8760.
 const candidate=saved&&typeof saved==='object'&&!Array.isArray(saved)?saved:null;
 return {mode:candidate?.mode==='demo'?'demo':candidate?.mode==='api'?'api':config.mode==='demo'?'demo':'api',base:validBase(candidate?.base)||base};
}
export function publicConnection(mode,base,origin){
 let value=base;try{const u=new URL(base,origin);if(u.origin===origin&&u.pathname==='/api')value='/api';}catch{}
 return {mode:mode==='demo'?'demo':'api',base:validBase(value)};
}
export function approvalUrl(value,upstream){
 try{
  const base=new URL(upstream),candidate=new URL(value,base.href+'/'),safe=safeUrl(candidate.href,true);
  if(!safe||candidate.origin!==base.origin||!value)return null;
  return safe;
 }catch{return null;}
}
export function isProxyConnection(config,base,pageUrl){
 try{return !!config.localProxy&&new URL(config.apiBase,pageUrl).href.replace(/\/$/,'')===base.replace(/\/$/,'');}catch{return false;}
}
