import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {Gateway} from '../src/api.js';
const fixtures=JSON.parse(await readFile(new URL('./fixtures/pulso.json',import.meta.url),'utf8'));
const json=(data,status=200)=>new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json'}});
function client(overrides={}){
 const calls=[];
 const api=new Gateway({mode:'api',base:'http://localhost:8760',transport:async(url,init)=>{
  const path=new URL(url).pathname, key=init.method==='GET'?path:`${init.method} ${path}`;calls.push({path,method:init.method,body:init.body});
  const found=key in overrides?overrides[key]:fixtures[key];
  return found===undefined?json({mensaje:'Route absent'},404):typeof found==='function'?found(init):json(found);
 }});
 return {api,calls};
}
test('Pulso profile uses /perfil rather than a nonexistent account endpoint',async()=>{
 const {api,calls}=client();const p=await api.request('/cuenta/perfil');assert.equal(p.nombre,'Valentina R\u00edos');assert.equal(calls.at(-1).path,'/perfil');
});
test('economic view uses consolidated total and server commitments, not the COP wallet only',async()=>{
 const {api}=client();const r=await api.request('/economia/resumen');assert.equal(r.saldo,'6897500.00');assert.equal(r.libre,'4847850.00');assert.equal(r.reserva,'300000.00');assert.equal(r.metas,'316000.00');assert.equal(r.ingresos_esperados,'6000000.00');
});
test('personal goals preserve USDT and expose target/date for existing cards',async()=>{
 const {api}=client();const r=await api.request('/economia/metas');const usd=r.find(x=>x.moneda==='USDT');assert.equal(usd.meta,usd.monto_objetivo);assert.equal(usd.fecha,usd.fecha_objetivo);
});
test('group total comes from custody book, pending member is not an active account',async()=>{
 const {api}=client();const [g]=await api.request('/grupos');assert.equal(g.ahorrado,'350.00');assert.equal(g.meta,'2000.000000');assert.equal(g.custodia,'custodio');assert.equal(g.aportes[0].nombre,'Valentina R\u00edos');assert.equal(g.aportes[0].estado,'apartado');assert.equal(g.miembros.filter(x=>x.estado==='activo').length,3);
});
test('basket normalizes observed unit prices without inventing base quantities',async()=>{
 const {api}=client();const rows=await api.request('/consumo/cesta');const r=rows.find(x=>x.producto==='cafe');assert.equal(r.p0,'21000.00');assert.equal(r.pt,'23900.00');assert.equal(r.q,null);assert.equal(r.observaciones,4);
});
test('inflation retains server index, observation period and coverage',async()=>{
 const {api}=client();const r=await api.request('/consumo/inflacion');assert.equal(r.change,'11.06');assert.equal(r.indice,'111.06');assert.equal(r.base,undefined);assert.equal(r.products,6);assert.match(r.periodo,/2026-08-25/);
});
test('new group sends nested goal and custody fields accepted by backend',async()=>{
 const {api}=client({'POST /grupos':init=>{
  const b=JSON.parse(init.body);assert.equal(b.meta.monto_objetivo,'500');assert.equal(b.meta.fecha_objetivo,'2027-01-15');assert.equal(b.custodio_belotag,'ana.demo');return json({...fixtures['/grupos'][0],id:'new'},201);
 }});
 const g=await api.request('/grupos',{method:'POST',body:{nombre:'Viaje',meta:'500',fecha:'2027-01-15',moneda:'USDT',custodio_belotag:'ana.demo'}});assert.equal(g.id,'new');
});
test('new personal goal uses monto_objetivo and fecha_objetivo',async()=>{
 const {api}=client({'POST /economia/metas':init=>{
 const b=JSON.parse(init.body);assert.equal(b.monto_objetivo,'100');assert.equal(b.fecha_objetivo,'2027-01-15');return json({id:'g1',...b,ahorrado:'0'});
 }});const r=await api.request('/economia/metas',{method:'POST',body:{nombre:'Meta',meta:'100',fecha:'2027-01-15',moneda:'USDT'}});assert.equal(r.meta,'100');
});
test('obligations map date to vence and preserve monetary currency',async()=>{
 const {api}=client({'POST /economia/obligaciones':init=>{const b=JSON.parse(init.body);assert.equal(b.vence,'2026-12-10');assert.equal(b.moneda,'USDT');return json({id:'o1',...b});}});
 const r=await api.request('/economia/obligaciones',{method:'POST',body:{nombre:'Seguro',monto:'25',moneda:'USDT',fecha:'2026-12-10'}});assert.equal(r.fecha,'2026-12-10');
});
test('text interpretation explicitly disables server-side automatic application',async()=>{
 const {api}=client({'POST /captura/texto':init=>{assert.equal(JSON.parse(init.body).aplicar,false);return json(fixtures['POST /captura/texto']);}});
 const r=await api.request('/captura/texto',{method:'POST',body:{texto:'Debo pagar 120000 COP de internet el 10/12/2026'}});assert.equal(r.aplicado,false);assert.equal(r.hechos.length,1);assert.equal(r.hechos[0].moneda,'COLt');
});
test('scenario uses /agente/simular and maps independently computed results',async()=>{
 const {api}=client({'POST /agente/simular':init=>{const b=JSON.parse(init.body);assert.equal(b.accion.tipo,'gasto');assert.equal(b.accion.monto,'700000');return json(fixtures['POST /agente/simular']);}});
 const r=await api.request('/economia/escenarios',{method:'POST',body:{compra:'700000',moneda:'COLt'}});assert.equal(r.libreAntes,'4847850.00');assert.equal(r.libreDespues,'4147850.00');assert.equal(r.viable,true);
});
test('autonomous configuration cannot be enabled by this frontend',async()=>{
 const {api,calls}=client();await assert.rejects(api.request('/agente/permisos',{method:'PUT',body:{nivel_autonomia:'autonomo'}}),/autonom|permiso/i);assert.equal(calls.filter(x=>x.method==='PUT').length,0);
});
test('API mode rejects nonexistent personal contribution route before any write',async()=>{
 const {api,calls}=client();await assert.rejects(api.request('/economia/metas/g1/aportes',{method:'POST',body:{monto:'10'}}),/apart|autoriz|soport|confirm|meta/i);assert.equal(calls.filter(x=>x.method==='POST').length,0);
});

test('ISO currencies in unapplied AI facts never silently become Colombian pesos',async()=>{
 const {captureView}=await import('../src/pulso.js');
 const r=captureView({aplicado:false,interpretacion:{hechos:[{moneda:'USD',monto:'50'},{moneda:'BRL',monto:'20'}]}});
 assert.equal(r.hechos[0].moneda,'USDT');assert.equal(r.hechos[0].moneda_original,'USD');assert.equal(r.hechos[1].moneda,'BRAt');
});
test('persisted event-origin notes prevent offering the same obligation again after reload',async()=>{
 const {linkEventsToObligations}=await import('../src/pulso.js');
 const r=linkEventsToObligations([{id:'e1',titulo:'Repair'}],[{id:'o1',notas:'Reviewed\nBeloLife:event:e1'}]);
 assert.equal(r[0].estado,'incorporado');assert.equal(r[0].obligacion_id,'o1');
});
