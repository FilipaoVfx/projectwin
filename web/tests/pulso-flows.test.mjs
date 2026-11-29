import test from 'node:test';
import assert from 'node:assert/strict';
// These functions coordinate real Gateway calls; the fake represents only the HTTP boundary.
const load=()=>import('../src/pulso-flows.js');
function apiFor({custodian=true,balance='1000',changed=false}={}){
 let goal={id:'m1',nombre:'Meta',moneda:'USDT',ahorrado:changed?'21':'20'},written=0;
 const group={id:'g1',nombre:'Grupo',moneda:'USDT',custodio_soy_yo:custodian,custodio_belotag:custodian?'yo.demo':'ana.demo',saldo:'100',ahorrado:'100',miembros:[{id:'yo',es_yo:true,estado:'activo'}]};
 const api={mode:'api',request:async(path,opt={})=>{
  if(!opt.method||opt.method==='GET'){
   if(path==='/salud')return {ok:true,modo:'simulado'};
   if(path==='/grupos/g1')return group;
   if(path==='/grupos')return [group];
   if(path==='/economia/metas')return [goal];
   if(path==='/cuenta/saldos')return [{moneda:'USDT',disponible:balance}];
   if(path==='/operaciones/op1')return {id:'op1',estado:'esperando_tu_ok'};
  }
  if(path==='/economia/metas/m1'&&opt.method==='PUT'){written++;goal={...goal,...opt.body};return goal;}
  if(path==='/grupos/g1/aportes'&&opt.method==='POST'){written++;return {aporte:{id:'ap1',estado:custodian?'apartado':'esperando_tu_ok',operacion_id:custodian?null:'op1'},mensaje:'Estado del servidor'};}
  throw new Error(`Unexpected ${opt.method||'GET'} ${path}`);
 }};
 return {api,goal:()=>goal,written:()=>written};
}
test('book mutation requires explicit confirmation before even preparing a financial request',async()=>{
 const {confirmBookEntry}=await load();const a=apiFor();await assert.rejects(confirmBookEntry(a.api,{target:'personal',id:'m1',monto:'5',moneda:'USDT',base_ahorrado:'20'},false,'k'),/autoriz|permiso|confirma/i);assert.equal(a.written(),0);
});
test('personal book confirmation uses decimal increment through PUT, not an invented transfer',async()=>{
 const {confirmBookEntry}=await load();const a=apiFor();await confirmBookEntry(a.api,{target:'personal',id:'m1',monto:'5',moneda:'USDT',base_ahorrado:'20'},true,'k');assert.equal(a.goal().ahorrado,'25.000000');assert.equal(a.written(),1);
});
test('concurrent goal update forces the person to review again',async()=>{
 const {confirmBookEntry}=await load();const a=apiFor({changed:true});await assert.rejects(confirmBookEntry(a.api,{target:'personal',id:'m1',monto:'5',moneda:'USDT',base_ahorrado:'20'},true,'k'),/cambi|revis/i);assert.equal(a.written(),0);
});
test('an own-custodian contribution remains an accounting result, never a fabricated bank approval',async()=>{
 const {confirmBookEntry}=await load();const a=apiFor();const r=await confirmBookEntry(a.api,{target:'group',id:'g1',monto:'5',moneda:'USDT',custodio:true,custodio_belotag:'yo.demo'},true,'k');assert.equal(r.aporte.estado,'apartado');assert.equal(r.operacion,undefined);
});
test('contribution to another custodian obtains the actual operation by its returned id',async()=>{
 const {confirmBookEntry}=await load();const a=apiFor({custodian:false});const r=await confirmBookEntry(a.api,{target:'group',id:'g1',monto:'5',moneda:'USDT',custodio:false,custodio_belotag:'ana.demo'},true,'k');assert.equal(r.operacion.id,'op1');assert.equal(r.operacion.estado,'esperando_tu_ok');
});
test('a new accounting allocation cannot reuse money already assigned to goals and custody groups',async()=>{
 const {confirmBookEntry}=await load();const a=apiFor({balance:'121'});await assert.rejects(confirmBookEntry(a.api,{target:'personal',id:'m1',monto:'5',moneda:'USDT',base_ahorrado:'20'},true,'k'),/saldo|asign|alcanz/i);assert.equal(a.written(),0);
});
test('a saving recommendation cannot allocate more of its currency than is actually available',async()=>{
 const {acceptReviewedRecommendation}=await load();let writes=0;
 const rec={id:'r1',estado:'pendiente',accion:{tipo:'registrar_ahorro',meta_id:'m1',monto:'500',moneda:'USDT'}};
 const a=apiFor({balance:'125'}),raw=a.api.request;
 a.api.request=async(path,options={})=>{if(path==='/agente/recomendaciones')return [rec];if(options.method==='POST'){writes++;return {};}return raw(path,options);};
 await assert.rejects(acceptReviewedRecommendation(a.api,rec,true,'k'),/saldo|asign|alcanz/i);assert.equal(writes,0);
});

function copRecommendationCase(balance, amount) {
 const rec={id:'cop-rec',estado:'pendiente',accion:{tipo:'registrar_ahorro',meta_id:'cop-meta',monto:amount,moneda:'COLt'}};
 let writes=0;
 const api={mode:'api',request:async(path,options={})=>{
  if(path==='/agente/recomendaciones')return [rec];
  if(path==='/economia/metas')return [{id:'cop-meta',moneda:'COLt',ahorrado:'300000'}];
  if(path==='/cuenta/saldos')return [{moneda:'COLt',disponible:balance}];
  if(path==='/grupos')return [];
  if(path==='/agente/recomendaciones/cop-rec/aceptar'&&options.method==='POST'){writes++;return {...rec,estado:'aceptada'};}
  throw new Error(`Unexpected ${path}`);
 }};
 return {api,rec,writes:()=>writes};
}
test('backend sub-cent balances after conversion do not invalidate a two-decimal savings recommendation',async()=>{
 const {acceptReviewedRecommendation}=await load();
 const a=copRecommendationCase('1387880.466684','616666.67');
 const result=await acceptReviewedRecommendation(a.api,a.rec,true,'precision-ok');
 assert.equal(result.estado,'aceptada');assert.equal(a.writes(),1);
});
test('backend balances are compared exactly, never rounded up to cover an unfunded cent',async()=>{
 const {acceptReviewedRecommendation}=await load();
 const a=copRecommendationCase('300005.009999','5.01');
 await assert.rejects(acceptReviewedRecommendation(a.api,a.rec,true,'precision-low'),/saldo|asign|alcanz/i);
 assert.equal(a.writes(),0);
});
