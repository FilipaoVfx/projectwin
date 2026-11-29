import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {manejar} from '../api/proxy.js';
import middleware, {config} from '../middleware.js';

const json=(v,status=200)=>new Response(JSON.stringify(v),{status,headers:{'content-type':'application/json'}});
const ENV={PULSO_API_URL:'https://api.ejemplo.test',PULSO_API_KEY:'clave-api',BELO_ACCESO:'clave-sitio'};
const huella=async v=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode('belo-life:'+v)))].map(b=>b.toString(16).padStart(2,'0')).join('');
const SITIO='https://belo.vercel.app';
async function pedir(ruta,{method='GET',headers={},body,env=ENV,transporte}={}){
 const cookie=`belo_acceso=${await huella('clave-sitio')}`;
 return manejar(new Request(`${SITIO}/api/proxy?__ruta=${ruta}`,{method,headers:{cookie,...headers},body}),env,transporte);
}

test('vercel: la clave de la API va solo del lado del servidor y la ruta se reconstruye',async()=>{
 const llamadas=[];const r=await pedir('stack/recibos&limite=5',{transporte:async(url,init)=>{llamadas.push([url,init]);return json([{id:1}]);}});
 assert.equal(r.status,200);assert.equal(llamadas[0][0],'https://api.ejemplo.test/stack/recibos?limite=5');
 assert.equal(llamadas[0][1].headers['X-Pulso-Clave'],'clave-api');assert.equal(llamadas[0][1].redirect,'manual');
 assert.doesNotMatch(await r.text(),/clave-api/);
});
test('vercel: sin cookie, de otro origen o a rutas desconocidas no pasa',async()=>{
 const nunca=async()=>{throw new Error('no debía llamar a la API');};
 assert.equal((await manejar(new Request(`${SITIO}/api/proxy?__ruta=perfil`),ENV,nunca)).status,401);
 assert.equal((await pedir('perfil',{headers:{origin:'https://malo.test'},transporte:nunca})).status,403);
 assert.equal((await pedir('auth/conectar',{transporte:nunca})).status,404);
 assert.equal((await pedir('stack/../auth/conectar',{transporte:nunca})).status,404);
});
test('vercel: con la API real solo pasan las acciones del radar sin dinero',async()=>{
 const escrituras=[];const t=async(url,init)=>{if(url.endsWith('/salud'))return json({modo:'real'});escrituras.push(url);return json({ok:true});};
 const post=ruta=>pedir(ruta,{method:'POST',headers:{origin:SITIO,'content-type':'application/json'},body:'{}',transporte:t});
 assert.equal((await post('stack/lector/revisar')).status,200);
 assert.equal((await post('operaciones')).status,403);
 assert.deepEqual(escrituras,['https://api.ejemplo.test/stack/lector/revisar']);
});
test('vercel: nunca sigue una redirección de la API',async()=>{
 const r=await pedir('perfil',{transporte:async()=>new Response('',{status:302,headers:{location:'https://malo.test'}})});
 assert.equal(r.status,502);
});
test('vercel: el middleware pide la clave, deja una cookie segura y no frena la PWA',async()=>{
 process.env.BELO_ACCESO='clave-sitio';
 try{
  const sin=await middleware(new Request(`${SITIO}/`));assert.equal(sin.status,200);assert.match(await sin.text(),/clave de acceso/);
  const api=await middleware(new Request(`${SITIO}/api/perfil`));assert.equal(api.status,401);
  const mal=await middleware(new Request(`${SITIO}/?acceso=otra`));assert.equal(mal.status,401);
  const ok=await middleware(new Request(`${SITIO}/?acceso=clave-sitio`));assert.equal(ok.status,303);assert.equal(ok.headers.get('location'),'/');
  const galleta=ok.headers.get('set-cookie');assert.match(galleta,/HttpOnly/);assert.match(galleta,/Secure/);assert.doesNotMatch(galleta,/clave-sitio/);
  const dentro=await middleware(new Request(`${SITIO}/#stack`,{headers:{cookie:galleta.split(';')[0]}}));assert.equal(dentro.headers.get('x-middleware-next'),'1');
  const re=new RegExp('^'+config.matcher[0].replace('/((','/(?:(').replace(/\(\?!/,'(?!')+'$');
  for(const libre of ['/assets/icons/icon-192.png','/manifest.webmanifest','/sw.js','/offline.html'])assert.ok(!re.test(libre),libre);
  assert.ok(re.test('/')&&re.test('/api/perfil'));
 }finally{delete process.env.BELO_ACCESO;}
});
test('pwa: el manifiesto es instalable',()=>{
 const m=JSON.parse(readFileSync('manifest.webmanifest','utf8'));
 assert.equal(m.display,'standalone');assert.ok(m.start_url&&m.name&&m.short_name);
 assert.ok(m.icons.some(i=>i.sizes==='192x192')&&m.icons.some(i=>i.sizes==='512x512')&&m.icons.some(i=>i.purpose==='maskable'));
 assert.match(readFileSync('index.html','utf8'),/rel="manifest"/);
 assert.match(readFileSync('sw.js','utf8'),/startsWith\('\/api\/'\)/);
});
