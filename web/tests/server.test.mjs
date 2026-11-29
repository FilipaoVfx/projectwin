import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,writeFile,rm} from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
const {createFrontendServer}=await import('../scripts/server.mjs').catch(()=>({}));
const json=(v,status=200)=>new Response(JSON.stringify(v),{status,headers:{'content-type':'application/json'}});
async function fixture(t,transport){
 assert.equal(typeof createFrontendServer,'function','server must export testable creation without auto-listen');
 const root=await mkdtemp(path.join(os.tmpdir(),'belo-proxy-'));
 await writeFile(path.join(root,'index.html'),'<html>Test</html>');await writeFile(path.join(root,'.env.local'),'PULSO_API_KEY=test-secret');
 const server=createFrontendServer({root,publicConfig:{mode:'api',apiBase:'https://deployed.example.test'},upstream:'https://deployed.example.test',apiKey:'test-secret',transport});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const base=`http://127.0.0.1:${server.address().port}`;
 t.after(async()=>{server.closeAllConnections();await new Promise(r=>server.close(r));await rm(root,{recursive:true,force:true});});return base;
}
test('private credential is attached server-side and is absent from runtime configuration',async t=>{
 const base=await fixture(t,async(url,init)=>{assert.equal(url,'https://deployed.example.test/perfil');assert.equal(init.headers['X-Pulso-Clave'],'test-secret');assert.equal(init.redirect,'manual');return json({nombre:'Demo'});});
 const config=await(await fetch(base+'/config.js')).text();assert.match(config,/\/api/);assert.doesNotMatch(config,/test-secret/);
 assert.deepEqual(await(await fetch(base+'/api/perfil')).json(),{nombre:'Demo'});
 assert.equal((await fetch(base+'/.env.local')).status,403);
});
test('proxy refuses cross-origin callers and unrecognized upstream paths',async t=>{
 let calls=0;const base=await fixture(t,async()=>{calls++;return json({});});
 assert.equal((await fetch(base+'/api/perfil',{headers:{Origin:'https://evil.test'}})).status,403);
 assert.equal((await fetch(base+'/api/anything-secret')).status,404);assert.equal(calls,0);
});
test('proxy rejects real-mode writes and does not send the mutation',async t=>{
 const calls=[];const base=await fixture(t,async(url,init)=>{calls.push([url,init.method]);return json({ok:true,modo:'real'});});
 const r=await fetch(base+'/api/operaciones',{method:'POST',headers:{'Content-Type':'application/json',Origin:base},body:JSON.stringify({monto:'100'})});
 assert.equal(r.status,403);assert.equal(calls.length,1);assert.ok(calls[0][0].endsWith('/salud'));
});
test('multipart uploads keep the boundary and are forwarded once, after simulated health check',async t=>{
 const calls=[];const base=await fixture(t,async(url,init)=>{calls.push([url,init]);if(url.endsWith('/salud'))return json({ok:true,modo:'simulado'});return json({guardado:true});});
 const form=new FormData();form.append('archivo',new Blob(['photo bytes'],{type:'image/png'}),'test.png');
 const r=await fetch(base+'/api/captura/factura',{method:'POST',body:form,headers:{Origin:base}});
 assert.equal(r.status,200);assert.equal(calls.length,2);assert.match(calls[1][1].headers['Content-Type'],/multipart\/form-data; boundary=/);assert.match(Buffer.from(calls[1][1].body).toString(),/photo bytes/);
});
test('proxy never follows an upstream redirect containing credentials',async t=>{
 let calls=0;const base=await fixture(t,async()=>{calls++;return new Response('',{status:302,headers:{location:'https://evil.test'}});});
 const r=await fetch(base+'/api/perfil');assert.equal(r.status,502);assert.equal(calls,1);assert.match((await r.json()).mensaje,/redirecci/i);
});
test('HTTP error codes and non-JSON tunnel errors survive proxy transport',async t=>{
 const base=await fixture(t,async()=>new Response('<html>tunnel</html>',{status:530,headers:{'content-type':'text/html'}}));
 const r=await fetch(base+'/api/salud');assert.equal(r.status,530);assert.match(await r.text(),/tunnel/);
});
