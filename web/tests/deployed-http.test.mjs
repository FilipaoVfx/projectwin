import test from 'node:test';
import assert from 'node:assert/strict';
import {Gateway} from '../src/api.js';
const response=(obj,status=200)=>new Response(JSON.stringify(obj),{status});
test('Cloudflare HTML 530 retains tunnel diagnosis and never returns demo data',async()=>{
 const api=new Gateway({mode:'api',base:'https://deployed.example.test',transport:async()=>new Response('<html>Cloudflare</html>',{status:530})});
 await assert.rejects(api.request('/salud'),e=>e.status===530&&e.code==='tunnel_unavailable'&&/URL vigente|t[u\u00fa]nel/i.test(e.message));
});
test('deployed JSON auth error retains its machine code',async()=>{
 const api=new Gateway({mode:'api',base:'https://deployed.example.test',transport:async()=>response({error:'clave_invalida',mensaje:'Clave incorrecta.'},401)});
 await assert.rejects(api.request('/perfil'),e=>e.status===401&&e.code==='clave_invalida');
});
test('long polling does not inherit a shorter normal request timeout',async()=>{
 const api=new Gateway({mode:'api',base:'https://deployed.example.test',timeout:10,transport:async(url,init)=>new Promise((resolve,reject)=>{
  const t=setTimeout(()=>resolve(response({eventos:[],cursor:2})),35);
  init.signal.addEventListener('abort',()=>{clearTimeout(t);reject(new DOMException('Aborted','AbortError'));},{once:true});
 })});
 assert.deepEqual(await api.request('/eventos/recientes?desde=0&espera=25'),{eventos:[],cursor:2});
});
test('explicitly cancelled read can be distinguished from connection failure',async()=>{
 const c=new AbortController();c.abort();
 const api=new Gateway({mode:'api',base:'https://deployed.example.test',transport:async(url,init)=>{init.signal.throwIfAborted();return response({});}});
 await assert.rejects(api.request('/eventos/recientes?desde=0&espera=25',{signal:c.signal}),e=>e.cancelled===true&&e.uncertain===false);
 assert.equal(api.pendingWrite,null);
});
test('authenticated fetch refuses redirects rather than leaking a custom auth header',async()=>{
 let options;const api=new Gateway({mode:'api',base:'https://deployed.example.test',transport:async(url,init)=>{options=init;return response({ok:true,modo:'simulado'});}});
 api.setCredentials({apiKey:'test-secret'});await api.request('/salud');assert.equal(options.redirect,'error');
});
test('malformed events are a protocol error, not an empty successful feed',async()=>{
 const api=new Gateway({mode:'api',base:'https://deployed.example.test',transport:async()=>response({eventos:'bad',cursor:4})});
 await assert.rejects(api.request('/eventos/recientes?desde=0&espera=25'),/formato|eventos|contrato/i);
});
