/** Authenticated long-polling for Cloudflare tunnels. No EventSource, no writes. */
export function abortableDelay(ms,signal){
 return new Promise((resolve,reject)=>{
  if(signal?.aborted){reject(new DOMException('Aborted','AbortError'));return;}
  const cleanup=()=>signal?.removeEventListener('abort',abort);
  const t=setTimeout(()=>{cleanup();resolve();},ms);
  const abort=()=>{clearTimeout(t);cleanup();reject(new DOMException('Aborted','AbortError'));};
  signal?.addEventListener('abort',abort,{once:true});
 });
}
export class LiveFeed{
 constructor({request,onEvents=()=>{},onStatus=()=>{},sleep=abortableDelay,wait=25}={}){
  this.request=request;this.onEvents=onEvents;this.onStatus=onStatus;this.sleep=sleep;
  this.wait=Math.max(1,Math.min(25,Number(wait)||25));this.cursor=0;this.seen=new Set();this.running=false;this.controller=null;this.promise=null;
 }
 start(){
  if(this.running)return this.promise;
  const controller=new AbortController();this.controller=controller;this.running=true;
  this.promise=this.run(controller).finally(()=>{if(this.controller===controller){this.running=false;this.promise=null;}});
  return this.promise;
 }
 stop(){this.controller?.abort();this.running=false;}
 async run(controller){
  const signal=controller.signal;let failures=0;this.onStatus('connecting');
  while(!signal.aborted){
   const started=Date.now();
   try{
    const r=await this.request(`/eventos/recientes?desde=${this.cursor}&espera=${this.wait}`,{signal,timeoutMs:(this.wait+10)*1000});
    if(signal.aborted)break;
    if(!r||!Array.isArray(r.eventos)||!Number.isSafeInteger(r.cursor)||r.cursor<0)throw new Error('El feed de eventos no cumple el contrato.');
    if(r.cursor<this.cursor)this.seen.clear(); // server restart: cursor is not globally monotonic
    const fresh=r.eventos.filter(ev=>ev&&ev.id!=null&&!this.seen.has(String(ev.id)));
    for(const ev of fresh)this.seen.add(String(ev.id));
    while(this.seen.size>512)this.seen.delete(this.seen.values().next().value);
    this.cursor=r.cursor;failures=0;this.onStatus('connected');
    if(fresh.length)await this.onEvents(fresh);
    if(!signal.aborted)await this.sleep(Math.max(0,300-(Date.now()-started)),signal);
   }catch(error){
    if(signal.aborted||error.cancelled)break;
    if([401,403].includes(error.status)){this.onStatus('auth-required',error);break;}
    if(error.status===404){this.onStatus('unavailable',error);break;}
    this.onStatus('reconnecting',error);
    try{await this.sleep(Math.min(30000,3000*2**Math.min(failures++,4)),signal);}catch{break;}
   }
  }
 }
}
export function liveLabel(status){return ({idle:'Pendiente de conexion',connecting:'Conectando eventos...',connected:'En vivo',reconnecting:'Reconectando con espera', 'auth-required':'Clave requerida',unavailable:'Feed no disponible',paused:'Pausado en segundo plano',local:'Demo local'})[status]||'Sin verificar';}
