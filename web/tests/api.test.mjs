import test from 'node:test';
import assert from 'node:assert/strict';
import {Gateway} from '../src/api.js';
const response=(obj,status=200)=>new Response(JSON.stringify(obj),{status,headers:{'Content-Type':'application/json'}});

test('HTTP adapter sends decimal strings and in-memory authentication headers',async()=>{
 const calls=[];const api=new Gateway({mode:'api',base:'http://localhost:8760',transport:async(url,init)=>{calls.push([url,init]);return url.endsWith('/salud')?response({ok:true,modo:'simulado'}):response({id:'op1',estado:'esperando_tu_ok'});}});
 api.setCredentials({apiKey:'test-only'});await api.request('/operaciones',{method:'POST',body:{tipo:'transferencia',moneda:'COLt',monto:'100000'},idempotencyKey:'key-1'});
 const [,init]=calls.at(-1);assert.equal(JSON.parse(init.body).monto,'100000');assert.equal(init.headers['X-Pulso-Clave'],'test-only');assert.equal(init.headers['Idempotency-Key'],'key-1');
});
test('real backend cannot receive write requests in this hackathon frontend',async()=>{
 let writes=0;const api=new Gateway({mode:'api',base:'http://localhost:8760',transport:async(url,init)=>{if(init.method!=='GET')writes++;return response({ok:true,modo:'real'});}});
 await assert.rejects(api.request('/operaciones',{method:'POST',body:{monto:'1'}}),/real|lectura/i);assert.equal(writes,0);
});
test('an unreachable API never silently returns demo money',async()=>{
 const api=new Gateway({mode:'api',base:'http://localhost:8760',transport:async()=>{throw new TypeError('Network error');}});
 await assert.rejects(api.request('/cuenta/saldos'),/conectar|conexi/i);
});
test('missing feature endpoint returns an actionable unavailable error',async()=>{
 const api=new Gateway({mode:'api',base:'http://localhost:8760',transport:async()=>response({detail:'Not Found'},404)});
 await assert.rejects(api.request('/grupos'),e=>e.status===404&&/disponible/i.test(e.message));
});
test('FastAPI nested errors are surfaced to the user',async()=>{
 const api=new Gateway({mode:'api',base:'http://localhost:8760',transport:async()=>response({detail:{error:'clave_invalida',mensaje:'Falta la clave de la API.'}},401)});
 await assert.rejects(api.request('/cuenta/saldos'),/Falta la clave/);
});
test('malformed balance responses are not displayed as confirmed balances',async()=>{
 const api=new Gateway({mode:'api',base:'http://localhost:8760',transport:async()=>response({balance:'invented'})});
 await assert.rejects(api.request('/cuenta/saldos'),/formato|contrato/i);
});
test('API base rejects executable and credential-bearing URLs',()=>{
 assert.throws(()=>new Gateway({mode:'api',base:'javascript:alert(1)'}));
 assert.throws(()=>new Gateway({mode:'api',base:'https://user:secret@api.example.test'}));
});
test('a non-JSON server response is an error, not a successful mutation',async()=>{
 const api=new Gateway({mode:'api',base:'http://localhost:8760',transport:async()=>new Response('<html>error</html>',{status:200})});
 await assert.rejects(api.request('/cuenta/saldos'),/JSON|formato/i);
});
test('changing API origin clears credentials instead of sending them to another server',()=>{
 const api=new Gateway({mode:'api',base:'https://api.example.test'});
 api.setCredentials({token:'PRIVATE-TOKEN',apiKey:'PRIVATE-KEY'});
 api.setConfig({mode:'api',base:'https://different.example.test'});
 assert.equal(api.token,'');assert.equal(api.apiKey,'');
});

test('an uncertain write locks further mutations but leaves reads available until explicit review',async()=>{
 let writes=0;
 const api=new Gateway({mode:'api',base:'http://localhost:8760',transport:async(url,init)=>{
  if(url.endsWith('/salud'))return response({ok:true,modo:'simulado'});
  if(init.method==='GET')return response([]);
  writes++;if(writes===1)throw new TypeError('Connection lost after request');
  return response({id:'op2',estado:'esperando_tu_ok'});
 }});
 await assert.rejects(api.request('/operaciones',{method:'POST',body:{monto:'1'}}),e=>e.uncertain);
 assert.deepEqual(await api.request('/operaciones'),[]);
 await assert.rejects(api.request('/operaciones',{method:'POST',body:{monto:'1'}}),/revis|inciert/i);
 assert.equal(writes,1);
 assert.throws(()=>api.acknowledgeUncertainWrite(false),/verific|revis/i);
 api.acknowledgeUncertainWrite(true);assert.equal(writes,1);
 await api.request('/operaciones',{method:'POST',body:{monto:'2'}});assert.equal(writes,2);
});

test('a restarted backend cannot reuse a cached simulated mode to permit real writes',async()=>{
 let real=false,writes=0;
 const api=new Gateway({mode:'api',base:'http://localhost:8760',transport:async(url,init)=>{
  if(url.endsWith('/salud'))return response({ok:true,modo:real?'real':'simulado'});
  if(init.method!=='GET')writes++;
  return response({id:'op1'});
 }});
 await api.testConnection();real=true;
 await assert.rejects(api.request('/operaciones',{method:'POST',body:{monto:'1'}}),/real|lectura/i);
 assert.equal(writes,0);
});
test('con la API real solo pasan las acciones del radar que no mueven dinero',async()=>{
 const writes=[];const api=new Gateway({mode:'api',base:'http://localhost:8760',transport:async(url,init)=>{if(init.method!=='GET')writes.push(new URL(url).pathname);return response({ok:true,modo:'real',nuevos:0,procesados:0});}});
 await api.request('/stack/lector/revisar',{method:'POST',body:{}});
 await api.request('/stack/suscripciones/godaddy%3Ax-com/decision',{method:'POST',body:{decision:'dejar_vencer'}});
 await assert.rejects(api.request('/stack/demo/en-vivo',{method:'POST',body:{}}),/real|lectura/i);
 await assert.rejects(api.request('/operaciones',{method:'POST',body:{monto:'1'}}),/real|lectura/i);
 assert.deepEqual(writes,['/stack/lector/revisar','/stack/suscripciones/godaddy%3Ax-com/decision']);
});
