import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,writeFile,rm} from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import http from 'node:http';
import {createFrontendServer} from '../scripts/server.mjs';
const json=(v,status=200)=>new Response(JSON.stringify(v),{status,headers:{'content-type':'application/json'}});
async function publico(t,transport,extra={}){
 const root=await mkdtemp(path.join(os.tmpdir(),'belo-publico-'));await writeFile(path.join(root,'index.html'),'<html>App</html>');
 const server=createFrontendServer({root,upstream:'http://127.0.0.1:9',apiKey:'clave-api',transport,publico:true,acceso:'clave-sitio',...extra});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const port=server.address().port;
 t.after(async()=>{server.closeAllConnections();await new Promise(r=>server.close(r));await rm(root,{recursive:true,force:true});});
 // Simula el túnel: el Host es el dominio público y el origen es https.
 return (ruta,{method='GET',headers={},body}={})=>new Promise((ok,mal)=>{const req=http.request({host:'127.0.0.1',port,path:ruta,method,headers:{Host:'demo.trycloudflare.com',...headers}},res=>{let d='';res.on('data',c=>d+=c);res.on('end',()=>ok({status:res.statusCode,headers:res.headers,body:d}));});req.on('error',mal);if(body)req.write(body);req.end();});
}
test('público: sin clave muestra la página de acceso y el puente responde 401',async t=>{
 let llamadas=0;const pedir=await publico(t,async()=>{llamadas++;return json({});});
 const r=await pedir('/');assert.equal(r.status,200);assert.match(r.body,/clave de acceso/i);assert.doesNotMatch(r.body,/App/);
 assert.equal((await pedir('/api/perfil')).status,401);assert.equal(llamadas,0);
});
test('público: ?acceso= correcto deja una cookie segura y da paso al sitio y al puente',async t=>{
 const pedir=await publico(t,async(url,init)=>{assert.equal(init.headers['X-Pulso-Clave'],'clave-api');return json({nombre:'Demo'});});
 const r=await pedir('/?acceso=clave-sitio');assert.equal(r.status,303);assert.equal(r.headers.location,'/');
 const galleta=r.headers['set-cookie'][0];assert.match(galleta,/HttpOnly/);assert.match(galleta,/Secure/);assert.doesNotMatch(galleta,/clave-sitio/);
 const cookie=galleta.split(';')[0];
 assert.match((await pedir('/',{headers:{Cookie:cookie}})).body,/App/);
 const api=await pedir('/api/perfil',{headers:{Cookie:cookie,Origin:'https://demo.trycloudflare.com'}});assert.equal(api.status,200);
 assert.equal((await pedir('/api/perfil',{headers:{Cookie:cookie,Origin:'https://evil.test'}})).status,403);
});
test('público: clave incorrecta no entra, y el formulario con la correcta sí',async t=>{
 const pedir=await publico(t,async()=>json({}));
 assert.equal((await pedir('/?acceso=otra')).status,401);
 const mal=await pedir('/acceso',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'clave=otra'});assert.equal(mal.status,401);
 const bien=await pedir('/acceso',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:'clave=clave-sitio'});assert.equal(bien.status,303);assert.ok(bien.headers['set-cookie']);
});
test('público: las escrituras a una API real siguen bloqueadas salvo que se habiliten',async t=>{
 const llamadas=[];const transporte=async(url,init)=>{llamadas.push(url);return url.endsWith('/salud')?json({modo:'real'}):json({ok:true});};
 const pedir=await publico(t,transporte);const cookie=(await pedir('/?acceso=clave-sitio')).headers['set-cookie'][0].split(';')[0];
 const op={method:'POST',headers:{Cookie:cookie,'Content-Type':'application/json',Origin:'https://demo.trycloudflare.com'},body:'{}'};
 assert.equal((await pedir('/api/operaciones',op)).status,403);
 const pedir2=await publico(t,transporte,{escriturasReales:true});const cookie2=(await pedir2('/?acceso=clave-sitio')).headers['set-cookie'][0].split(';')[0];
 assert.equal((await pedir2('/api/operaciones',{...op,headers:{...op.headers,Cookie:cookie2}})).status,200);
});

test('las acciones del radar que no mueven dinero pasan con la API real; el resto sigue bloqueado',async t=>{
 const llamadas=[];const pedir=await publico(t,async(url,init)=>{llamadas.push(url);return url.endsWith('/salud')?json({modo:'real'}):json({ok:true});});
 const cookie=(await pedir('/?acceso=clave-sitio')).headers['set-cookie'][0].split(';')[0];
 const post=ruta=>pedir(ruta,{method:'POST',headers:{Cookie:cookie,'Content-Type':'application/json',Origin:'https://demo.trycloudflare.com'},body:'{}'});
 assert.equal((await post('/api/stack/lector/revisar')).status,200);
 assert.equal((await post('/api/stack/suscripciones/godaddy:x-com/decision')).status,200);
 assert.equal((await post('/api/stack/demo/en-vivo')).status,403);
 assert.equal((await post('/api/operaciones')).status,403);
});
