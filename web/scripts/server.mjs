/** Local-only frontend server and fixed-upstream proxy. No client can select a proxy target. */
import http from 'node:http';
import path from 'node:path';
import {readFile,stat} from 'node:fs/promises';
import {createHash,timingSafeEqual} from 'node:crypto';
const types={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.svg':'image/svg+xml','.json':'application/json; charset=utf-8','.png':'image/png','.webmanifest':'application/manifest+json; charset=utf-8'};
// Archivos de la PWA sin datos ni secretos: el navegador los pide sin la cookie de acceso (íconos, manifiesto).
const PUBLICOS=p=>p.startsWith('/assets/')||['/manifest.webmanifest','/sw.js','/offline.html','/version.json'].includes(p);
// Radar del stack: revisar el correo o decidir sobre un servicio no mueve dinero, as\u00ed que pasa tambi\u00e9n con la API real.
const SIN_DINERO=/^\/(stack\/(lector\/(revisar|reconstruir)|suscripciones\/[^/]+\/decision)|agente\/(analisis|pulso|pulso\/feedback))$/;
const allowed=/^\/(?:salud|perfil|cuenta|economia|agente|grupos|consumo|captura|operaciones|simulado|stack|natilleras|eventos\/recientes|auth\/estado|belo\/herramientas|belo\/consultar)(?:\/|\?|$)/;
function targetBase(value){
 const u=new URL(value);
 if(u.username||u.password||u.search||u.hash||!(u.protocol==='https:'||u.protocol==='http:'&&['localhost','127.0.0.1','[::1]'].includes(u.hostname)))throw new Error('La API necesita HTTPS o una direccion local sin claves.');
 return u.href.replace(/\/$/,'');
}
/* Despliegue público: una clave de acceso compartida protege el sitio y el puente. Se entra con ?acceso=CLAVE
   (queda una cookie HttpOnly por 7 días) o con el formulario. Sin clave configurada no hay control (uso local). */
const huella=v=>createHash('sha256').update('belo-life:'+v).digest('hex');
function igual(a,b){const x=Buffer.from(String(a)),y=Buffer.from(String(b));return x.length===y.length&&timingSafeEqual(x,y);}
function cookieAcceso(req){const m=String(req.headers.cookie||'').match(/(?:^|;\s*)belo_acceso=([a-f0-9]{64})/);return m?m[1]:'';}
function paginaAcceso(res,error){res.writeHead(error?401:200,{'Content-Type':'text/html; charset=utf-8'});res.end(`<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#151515"><title>Belo Life | Acceso</title><style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#151515;color:#f4f4f4;font:16px/1.5 system-ui,sans-serif;padding:16px}form{width:100%;max-width:340px;display:grid;gap:12px}h1{font-size:1.4rem;margin:0}input,button{font:inherit;padding:12px 14px;border-radius:12px;border:1px solid #444;background:#222;color:inherit}button{background:#c6f36b;color:#151515;border:0;font-weight:600;cursor:pointer}p{margin:0;color:#aaa;font-size:.9rem}.e{color:#ff8a80}</style></head><body><form method="post" action="/acceso"><h1>Belo Life</h1><p>Prototipo del equipo para el Hackathon 30X. Ingresa la clave de acceso.</p>${error?'<p class="e">Clave incorrecta.</p>':''}<input name="clave" type="password" autocomplete="current-password" required autofocus aria-label="Clave de acceso"><button>Entrar</button></form></body></html>`);}
function reply(res,status,value){res.writeHead(status,{'Content-Type':'application/json; charset=utf-8'});res.end(JSON.stringify(value));}
async function requestBody(req){let size=0;const pieces=[];for await(const piece of req){size+=piece.length;if(size>12*1024*1024)throw Object.assign(new Error('El archivo supera 12 MB.'),{status:413});pieces.push(piece);}return pieces.length?Buffer.concat(pieces):undefined;}
export function createFrontendServer({root,publicConfig={},upstream,apiKey='',transport=globalThis.fetch,publico=false,acceso='',escriturasReales=false}={}){
 root=path.resolve(root);const base=targetBase(upstream||publicConfig.apiBase);
 return http.createServer(async(req,res)=>{
  for(const [k,v] of Object.entries({'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY'}))res.setHeader(k,v);
  try{
   if(!publico&&!/^(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?$/i.test(req.headers.host||'')){reply(res,403,{error:'host_invalido',mensaje:'Este iniciador solo acepta acceso local.'});return;}
   if(publico&&!/^[a-z0-9.-]+(?::\d+)?$/i.test(req.headers.host||'')){reply(res,400,{error:'host_invalido',mensaje:'Host no valido.'});return;}
   const localOrigin=`http://${req.headers.host}`,url=new URL(req.url,localOrigin),pathname=decodeURIComponent(url.pathname);
   const origenes=publico?[localOrigin,`https://${req.headers.host}`]:[localOrigin];
   if(acceso){
    const esperada=huella(acceso),seguro=publico?'; Secure':'',galleta=`belo_acceso=${esperada}; Path=/; HttpOnly; SameSite=Lax; Max-Age=604800${seguro}`;
    if(url.searchParams.has('acceso')){
     const ok=igual(url.searchParams.get('acceso'),acceso);url.searchParams.delete('acceso');
     if(!ok){paginaAcceso(res,true);return;}
     res.writeHead(303,{'Set-Cookie':galleta,Location:url.pathname+(url.search||'')});res.end();return;
    }
    if(pathname==='/acceso'&&req.method==='POST'){
     if(req.headers.origin&&!origenes.includes(req.headers.origin)){reply(res,403,{error:'origen_no_permitido',mensaje:'Origen no permitido.'});return;}
     const cuerpo=String(await requestBody(req)||''),clave=new URLSearchParams(cuerpo).get('clave')||'';
     if(!igual(clave,acceso)){paginaAcceso(res,true);return;}
     res.writeHead(303,{'Set-Cookie':galleta,Location:'/'});res.end();return;
    }
    if(!igual(cookieAcceso(req),esperada)){
     if(pathname.startsWith('/api/')){reply(res,401,{error:'sin_acceso',mensaje:'Ingresa la clave de acceso del sitio.'});return;}
     if(!PUBLICOS(pathname)){paginaAcceso(res,false);return;}
    }
   }
   if(/[\\\u0000-\u001f]/.test(pathname)||pathname.split('/').some(p=>p.startsWith('.'))){reply(res,403,{error:'ruta_protegida',mensaje:'Archivo privado o ruta no permitida.'});return;}
   if(pathname.startsWith('/api/')){
    if(req.headers.origin&&!origenes.includes(req.headers.origin)||req.headers['sec-fetch-site']==='cross-site'){reply(res,403,{error:'origen_no_permitido',mensaje:'Usa la interfaz local para acceder a este puente.'});return;}
    const route=pathname.slice(4)+url.search;
    if(!allowed.test(route)){reply(res,404,{error:'ruta_no_permitida',mensaje:'Esta ruta no esta expuesta por el puente.'});return;}
    const method=req.method||'GET';if(!['GET','HEAD','POST','PUT','PATCH','DELETE'].includes(method)){reply(res,405,{error:'metodo_no_permitido',mensaje:'Metodo no permitido.'});return;}
    const key=apiKey||String(req.headers['x-pulso-clave']||'');
    const headers={Accept:'application/json'};if(key)headers['X-Pulso-Clave']=key;
    if(req.headers['content-type'])headers['Content-Type']=req.headers['content-type'];
    if(req.headers['idempotency-key'])headers['Idempotency-Key']=req.headers['idempotency-key'];
    const controller=new AbortController();
    const duration=route.startsWith('/eventos/recientes')?40000:route.startsWith('/captura/')||route==='/agente/conversar'||route==='/agente/analisis'?280000:30000;
    const timer=setTimeout(()=>controller.abort(),duration);
    res.on('close',()=>{if(!res.writableEnded)controller.abort();});
    try{
     const body=await requestBody(req);
     const write=!['GET','HEAD'].includes(method)&&!route.startsWith('/belo/consultar/')&&!SIN_DINERO.test(route.split('?')[0]);
     if(write){
      const health=await transport(base+'/salud',{headers,signal:controller.signal,method:'GET',redirect:'manual'});
      if(health.status>=300&&health.status<400){reply(res,502,{error:'redireccion_bloqueada',mensaje:'La API devolvio una redireccion. Actualiza su URL.'});return;}
      if(!health.ok){res.writeHead(health.status,{'Content-Type':health.headers.get('content-type')||'application/json'});res.end(Buffer.from(await health.arrayBuffer()));return;}
      let data;try{data=await health.json();}catch{reply(res,502,{error:'salud_invalida',mensaje:'No se pudo verificar el entorno del servidor.'});return;}
      if(data?.modo!=='simulado'&&!(escriturasReales&&data?.modo==='real')){reply(res,403,{error:'solo_lectura',mensaje:'El puente bloquea escrituras en modo real o desconocido.'});return;}
     }
     const result=await transport(base+route,{method,headers,body,signal:controller.signal,redirect:'manual'});
     if(result.status>=300&&result.status<400){reply(res,502,{error:'redireccion_bloqueada',mensaje:'Se bloqueo una redireccion de la API para no reenviar la clave.'});return;}
     res.writeHead(result.status,{'Content-Type':result.headers.get('content-type')||'application/json'});
     res.end(method==='HEAD'?undefined:Buffer.from(await result.arrayBuffer()));
    }catch(error){if(!res.headersSent&&!res.destroyed)reply(res,error.status||502,{error:'proxy_sin_respuesta',mensaje:error.status===413?error.message:'No se pudo consultar la API desplegada. Verifica Internet y la URL vigente del tunel. No repitas movimientos con resultado incierto.'});}
    finally{clearTimeout(timer);}
    return;
   }
   if(!['GET','HEAD'].includes(req.method)){reply(res,405,{error:'metodo_no_permitido',mensaje:'Metodo no permitido.'});return;}
   if(pathname==='/config.js'){
    const config={...publicConfig,apiBase:'/api',upstreamApi:base,localProxy:true,serverCredential:!!apiKey};
    res.writeHead(200,{'Content-Type':'text/javascript; charset=utf-8'});res.end(req.method==='HEAD'?undefined:'window.BELO_CONFIG = '+JSON.stringify(config)+';\n');return;
   }
   if(!['/','/index.html','/app.js','/styles.css','/manifest.webmanifest','/sw.js','/offline.html','/version.json'].includes(pathname)&&!pathname.startsWith('/src/')&&!pathname.startsWith('/assets/')){reply(res,404,{error:'no_encontrado',mensaje:'Archivo no disponible.'});return;}
   const filename=path.resolve(root,'.'+(pathname==='/'?'/index.html':pathname));
   if(!filename.startsWith(root+path.sep)){reply(res,403,{error:'ruta_protegida',mensaje:'Ruta no permitida.'});return;}
   if(!(await stat(filename)).isFile())throw Object.assign(new Error('Not found'),{status:404});
   res.writeHead(200,{'Content-Type':types[path.extname(filename)]||'application/octet-stream'});res.end(req.method==='HEAD'?undefined:await readFile(filename));
  }catch(error){if(!res.headersSent)reply(res,error.status||404,{error:'no_encontrado',mensaje:'Archivo o ruta no disponible.'});}
 });
}
