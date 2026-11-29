import {DemoBank} from './demo.js';
import {PulsoAdapter} from './pulso.js';
import {safeUrl,uid} from './domain.js';

export const ROUTES=Object.freeze({
 health:'/salud',profile:'/cuenta/perfil',balances:'/cuenta/saldos',movements:'/cuenta/movimientos',contacts:'/cuenta/contactos',operations:'/operaciones',groups:'/grupos',invitations:'/grupos/invitaciones',goals:'/economia/metas',economy:'/economia/resumen',projection:'/economia/proyeccion',events:'/economia/eventos',obligations:'/economia/obligaciones',expectedIncome:'/economia/ingresos-esperados',agent:'/agente/estado',permissions:'/agente/permisos',audit:'/agente/auditoria',basket:'/consumo/cesta',inflation:'/consumo/inflacion',receipts:'/consumo/facturas'
});
/** Escrituras que no mueven dinero (radar del stack). Todo lo dem\u00e1s sigue bloqueado con la API real. */
export const SIN_DINERO=/^\/(stack\/(lector\/(revisar|reconstruir)|suscripciones\/[^/]+\/decision)|agente\/(analisis|pulso|pulso\/feedback))$/;
export class ApiError extends Error {
 constructor(message,status=0,path='',uncertain=false,code=''){super(message);this.name='ApiError';this.status=status;this.path=path;this.uncertain=uncertain;this.code=code;this.cancelled=false;}
}
function normalizeBase(base) {
 if(String(base).startsWith('/')&&!String(base).startsWith('//')){
   if(typeof location==='undefined'||location.protocol==='file:')throw new Error('La API relativa necesita que abras la web con un servidor local.');
   return new URL(base,location.origin).href.replace(/\/$/,'');
 }
 const valid=safeUrl(base,true);if(!valid)throw new Error('Utiliza HTTPS o http://localhost para desarrollo. No incluyas claves en la URL.');
 const parsed=new URL(valid);if(parsed.search||parsed.hash)throw new Error('La URL de la API no debe contener par\u00e1metros ni secretos.');return valid.replace(/\/$/,'');
}
function validateResponse(path,value){
 const p=path.split('?')[0];let valid=true;
 if(p==='/salud')valid=value&&typeof value.ok==='boolean'&&typeof value.modo==='string';
 if(p==='/cuenta/saldos')valid=Array.isArray(value)&&value.every(v=>typeof v.moneda==='string'&&typeof v.disponible==='string'&&/^\d+(\.\d+)?$/.test(v.disponible));
 if(p==='/eventos/recientes')valid=value&&Array.isArray(value.eventos)&&Number.isSafeInteger(value.cursor)&&value.cursor>=0;
 if(p==='/cuenta/movimientos')valid=value&&Array.isArray(value.movimientos);
 if(['/grupos','/economia/metas','/economia/eventos','/consumo/facturas','/agente/auditoria'].includes(p))valid=Array.isArray(value);
 if(!valid)throw new ApiError(`La respuesta de ${p} no tiene el formato del contrato esperado. No se usar\u00e1n datos de ejemplo.`,502,p);
 return value;
}
/** All network calls pass here. Secrets are kept in memory, never in config.js or localStorage. */
export class Gateway {
 constructor({mode='demo',base='http://localhost:8760',transport=globalThis.fetch?.bind(globalThis),demo,timeout=12000}={}){
  this.mode=mode;this.base=normalizeBase(base);this.transport=transport;this.demo=demo||new DemoBank();this.timeout=timeout;this.apiKey='';this.token='';this.health=null;this.uncertainWrites=new Map();try{this.uncertainWrites=new Map(JSON.parse(sessionStorage.getItem('belo-life-uncertain-v2')||'[]'));}catch{}this.adapter=new PulsoAdapter((path,options)=>this.http(path,options));
 }
 get pendingWrite(){return this.uncertainWrites.get(this.base)||null;}
 markUncertainWrite(path){this.uncertainWrites.set(this.base,{path,created:new Date().toISOString()});this.persistUncertainty();}
 persistUncertainty(){try{sessionStorage.setItem('belo-life-uncertain-v2',JSON.stringify([...this.uncertainWrites]));}catch{}}
 acknowledgeUncertainWrite(reviewed){if(!reviewed)throw new Error('Verifica los registros antes de desbloquear nuevas solicitudes.');this.uncertainWrites.delete(this.base);this.persistUncertainty();}
 setCredentials({apiKey='',token=''}={}){this.apiKey=apiKey;this.token=token;}
 setConfig({mode,base}){const next=normalizeBase(base);if(next!==this.base||mode!==this.mode)this.setCredentials();this.base=next;this.mode=mode==='api'?'api':'demo';this.health=null;}
 async testConnection(){this.health=await this.request('/salud');return this.health;}
 async request(path,options={}){
  if(this.mode==='demo')return this.demo.request((options.method||'GET').toUpperCase(),path,options.body,{'Idempotency-Key':options.idempotencyKey,...options.headers});
  return this.adapter.request(path,options);
 }
 async http(path,{method='GET',body,headers={},idempotencyKey,signal,timeoutMs}={}){
  method=method.toUpperCase();if(!path.startsWith('/')||path.startsWith('//'))throw new ApiError('Ruta de API no v\u00e1lida.');

  // Acciones del radar del stack que no mueven dinero: se permiten tambi\u00e9n con la API real.
  const readOnlyPost=method==='POST'&&(path.startsWith('/belo/consultar/')||SIN_DINERO.test(path.split('?')[0]));
  if(method!=='GET'&&method!=='HEAD'&&!readOnlyPost){
    if(this.pendingWrite)throw new ApiError('Hay una solicitud con resultado incierto. Revisa los registros y confirma la verificacion antes de crear otra.',409,path,true);
    // Never trust cached mode after a backend restart or configuration change.
    this.health=await this.http('/salud');
    if(this.health.modo!=='simulado')throw new ApiError('API real o entorno desconocido: modo de solo lectura. Este frontend de hackathon bloquea movimientos de dinero real.',403,path);
  }
  const isFeed=path.split('?')[0]==='/eventos/recientes';
  const duration=Math.max(this.timeout,Number(timeoutMs)||0,isFeed?35000:0,path.startsWith('/captura/')||path==='/agente/conversar'||path==='/agente/analisis'?240000:0);
  const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),duration);
  if(signal?.aborted)controller.abort();const abort=()=>controller.abort();signal?.addEventListener('abort',abort,{once:true});
  const allHeaders={Accept:'application/json',...headers};if(this.apiKey)allHeaders['X-Pulso-Clave']=this.apiKey;if(this.token)allHeaders.Authorization=`Bearer ${this.token}`;
  const isForm=typeof FormData!=='undefined'&&body instanceof FormData;
  if(body!==undefined&&!isForm)allHeaders['Content-Type']='application/json';
  if(method!=='GET'&&method!=='HEAD')allHeaders['Idempotency-Key']=idempotencyKey||uid('request');
  try {
    const response=await this.transport(`${this.base}${path}`,{method,headers:allHeaders,body:body===undefined?undefined:isForm?body:JSON.stringify(body),signal:controller.signal,credentials:'same-origin',cache:'no-store',redirect:'error'});
    if(response.status===204)return null;
    const text=await response.text();let data;
    try{data=text?JSON.parse(text):null;}catch{
      const tunnel=[502,503,504,530].includes(response.status);
      throw new ApiError(tunnel?'El t\u00fanel de la API no responde. Consulta el archivo URL vigente (simulado) con tu compa\u00f1ero y actualiza la conexi\u00f3n.':'El servidor devolvi\u00f3 una respuesta que no es JSON. Verifica la URL y el proxy.',response.status>=400?response.status:502,path,method!=='GET'&&method!=='HEAD',tunnel?'tunnel_unavailable':'invalid_json');
    }
    if(!response.ok){const detail=data?.detail;let message=data?.mensaje||(typeof detail==='object'&&!Array.isArray(detail)?detail.mensaje:null)||(typeof detail==='string'?detail:null);
      const code=data?.error||detail?.error||'';
      if(response.status===401&&!message)message='No se pudo autenticar la cuenta. Contacta al administrador.';
      if(response.status===530){message='El t\u00fanel no est\u00e1 disponible. Revisa la URL vigente de la API simulada.';}
      if(response.status===404)message=`La API ${method} ${path.split('?')[0]} todav\u00eda no est\u00e1 disponible. Revisa el contrato con el backend.`;
      if(Array.isArray(detail))message=detail.map(e=>`${(e.loc||[]).slice(1).join('.')}: ${e.msg}`).join('; ');
      throw new ApiError(message||`La solicitud no se complet\u00f3 (HTTP ${response.status}).`,response.status,path,response.status>=500&&method!=='GET'&&method!=='HEAD',response.status===530?'tunnel_unavailable':code);
    }
    if(method==='GET')validateResponse(path,data);if(path==='/salud')this.health=data;return data;
  }catch(error){
    if(error instanceof ApiError){if(error.uncertain)this.markUncertainWrite(path);throw error;}
    const write=method!=='GET'&&method!=='HEAD'&&!readOnlyPost;
    if(write)this.markUncertainWrite(path);
    if(signal?.aborted){const cancelled=new ApiError('Consulta cancelada.',0,path,write,'cancelled');cancelled.cancelled=true;throw cancelled;}
    if(typeof navigator!=='undefined'&&navigator.onLine===false)throw new ApiError(`Est\u00e1s sin conexi\u00f3n. Tu dinero no se mueve mientras tanto; vuelve a intentar cuando tengas internet.${write?' No repitas la operaci\u00f3n sin revisar su estado.':''}`,0,path,write,'offline');
    throw new ApiError(error.name==='AbortError'?`La API no respondi\u00f3 a tiempo.${write?' El resultado es incierto: revisa la actividad antes de volver a intentar.':''}`:`No se pudo conectar con la API. Revisa el servidor, la URL y CORS.${write?' No repitas la operaci\u00f3n sin revisar su estado.':''}`,0,path,write);
  }finally{clearTimeout(timer);signal?.removeEventListener('abort',abort);}
 }
}
