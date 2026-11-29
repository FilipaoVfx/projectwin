import test from 'node:test';
import assert from 'node:assert/strict';
import {DemoBank} from '../src/demo.js';
const make=()=>new DemoBank({persist:false});
const req=(b,m,p,x)=>b.request(m,p,x);

test('a savings proposal does not increase the group total until explicit approval and confirmation',async()=>{
 const b=make(), g=await req(b,'GET','/grupos/g1');
 const o=await req(b,'POST','/grupos/g1/aportes',{monto:'150000',moneda:'COLt'});
 assert.equal(o.estado,'esperando_tu_ok');
 assert.equal((await req(b,'GET','/grupos/g1')).ahorrado,g.ahorrado);
 const approved=await req(b,'POST',`/operaciones/${o.id}/aprobar`,{});
 assert.equal(approved.estado,'esperando_belo');
 assert.equal((await req(b,'GET','/grupos/g1')).ahorrado,g.ahorrado);
 await req(b,'POST',`/simulado/transacciones/${approved.belo.transaction_id}/aprobar`,{});
 assert.equal((await req(b,'GET','/grupos/g1')).ahorrado,'2000000.00');
});
test('repeat confirmations never count contributions twice',async()=>{
 const b=make(); const o=await req(b,'POST','/grupos/g1/aportes',{monto:'100000',moneda:'COLt'});
 const a=await req(b,'POST',`/operaciones/${o.id}/aprobar`,{});
 const path=`/simulado/transacciones/${a.belo.transaction_id}/aprobar`;
 await req(b,'POST',path,{}); await req(b,'POST',path,{});
 assert.equal((await req(b,'GET','/grupos/g1')).ahorrado,'1950000.00');
});
test('unknown destination requires extra review before approval',async()=>{
 const b=make(); const o=await req(b,'POST','/operaciones',{tipo:'transferencia',destino:'nuevo.demo',tipo_destino:'BELOTAG',moneda:'COLt',monto:'100000'});
 await assert.rejects(req(b,'POST',`/operaciones/${o.id}/aprobar`,{}),/revisi/i);
 assert.equal((await req(b,'GET',`/operaciones/${o.id}`)).estado,'esperando_tu_ok');
});
test('rejecting an operation leaves savings and balance unchanged',async()=>{
 const b=make(); const o=await req(b,'POST','/grupos/g1/aportes',{monto:'100000',moneda:'COLt'});
 await req(b,'POST',`/operaciones/${o.id}/rechazar`,{});
 assert.equal((await req(b,'GET','/grupos/g1')).ahorrado,'1850000.00');
});
test('another demo persona cannot approve a private operation',async()=>{
 const b=make(); const o=await req(b,'POST','/grupos/g1/aportes',{monto:'100000',moneda:'COLt'});
 b.setUser('ana'); await assert.rejects(req(b,'POST',`/operaciones/${o.id}/aprobar`,{}),/pertenece|encontrada/i);
 assert.equal((await req(b,'GET','/cuenta/perfil')).id,'ana');
});
test('pausing after quotation blocks confirmation',async()=>{
 const b=make(); const o=await req(b,'POST','/grupos/g1/aportes',{monto:'100000',moneda:'COLt'});
 await req(b,'POST','/agente/pausar',{});
 const approved=await req(b,'POST',`/operaciones/${o.id}/aprobar`,{});
 assert.equal(approved.estado,'bloqueada');
});
test('a duplicate idempotency key returns the same operation',async()=>{
 const b=make(), payload={monto:'100000',moneda:'COLt'};
 const o=await b.request('POST','/grupos/g1/aportes',payload,{'Idempotency-Key':'same'});
 const p=await b.request('POST','/grupos/g1/aportes',payload,{'Idempotency-Key':'same'});
 assert.equal(o.id,p.id);
});
test('a completed savings allocation is visible to all members without exposing private accounts',async()=>{
 const b=make();const o=await req(b,'POST','/grupos/g1/aportes',{monto:'100000',moneda:'COLt'});const a=await req(b,'POST',`/operaciones/${o.id}/aprobar`,{});await req(b,'POST',`/simulado/transacciones/${a.belo.transaction_id}/aprobar`,{});
 b.setUser('ana');const g=await req(b,'GET','/grupos/g1');assert.equal(g.ahorrado,'1950000.00');assert.equal('saldos' in g.miembros[0],false);
});
test('incorporating an event protects the expense once and marks the source',async()=>{
 const b=make();const event=await req(b,'POST','/economia/eventos',{titulo:'Luz',tipo:'factura',monto:'120000',fecha:'2026-12-02'});
 const body={evento_id:event.id,nombre:'Luz',monto:'120000',fecha:'2026-12-02'};
 const first=await req(b,'POST','/economia/obligaciones',body);
 const second=await req(b,'POST','/economia/obligaciones',body);
 assert.equal(first.id,second.id);
 assert.equal((await req(b,'GET','/economia/eventos')).find(x=>x.id===event.id).estado,'incorporado');
});
test('one extracted receipt cannot silently create duplicate life events',async()=>{
 const b=make(),body={titulo:'Compra',monto:'100000',origen_captura_id:'receipt-fixture'};
 const first=await req(b,'POST','/economia/eventos',body);
 const second=await req(b,'POST','/economia/eventos',body);
 assert.equal(first.id,second.id);
});
test('concurrent requests with one idempotency key create only one proposal',async()=>{
 const b=make(),headers={'Idempotency-Key':'simultaneous'};
 const body={monto:'100000',moneda:'COLt'};
 const results=await Promise.all([b.request('POST','/grupos/g1/aportes',body,headers),b.request('POST','/grupos/g1/aportes',body,headers)]);
 assert.equal(results[0].id,results[1].id);
});
