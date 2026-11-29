import test from 'node:test';
import assert from 'node:assert/strict';
import {toUnits, fromUnits, addAmounts, evaluateOperation, calculateBasket, simulatePlan, safeUrl} from '../src/domain.js';

test('exact money addition does not accumulate binary float errors',()=>assert.equal(addAmounts('0.10','0.20','COLt'),'0.30'));
test('token precision is retained',()=>assert.equal(fromUnits(toUnits('1.123456','USDT'),'USDT'),'1.123456'));
test('negative, nonfinite, exponent and excessive precision are rejected',()=>{
 for(const v of ['-1','NaN','Infinity','1e6','0.0000001','','1,000','900000000000000000000']) assert.throws(()=>toUnits(v,'USDT'));
});
test('every valid movement remains approval-required',()=>{
 const r=evaluateOperation({monto:'100000',moneda:'COLt',destino:'ana.demo'}, {pausado:false,tope:'500000',reserva:'2000000',destinos:['ana.demo']},'5000000');
 assert.equal(r.requiresApproval,true); assert.equal(r.blocked,false); assert.equal(r.risk,'bajo');
});
test('unknown recipient triggers extra review without clearing an approval',()=>{
 const r=evaluateOperation({monto:'100000',moneda:'COLt',destino:'unknown'}, {pausado:false,tope:'500000',reserva:'2000000',destinos:['ana.demo']},'5000000');
 assert.equal(r.risk,'alto'); assert.equal(r.requiresApproval,true);
});
test('reserve and paused policy are hard guards',()=>{
 assert.equal(evaluateOperation({monto:'400000',moneda:'COLt'}, {tope:'500000',reserva:'2000000'},'2100000').blocked,true);
 assert.equal(evaluateOperation({monto:'1',moneda:'COLt'}, {pausado:true,tope:'500000',reserva:'0'},'5000000').blocked,true);
});
test('basket index uses fixed quantities and only comparable items',()=>{
 const r=calculateBasket([{p0:4000,pt:4500,q:10},{p0:4200,pt:4600,q:12}]);
 assert.equal(r.base,90400); assert.equal(r.current,100200); assert.ok(Math.abs(r.change-10.84070796)<1e-6);
 assert.throws(()=>calculateBasket([{p0:0,pt:10,q:1}]));
});
test('an expected income does not count as spendable cash',()=>{
 const r=simulatePlan({saldo:6000000,obligaciones:2000000,reserva:2000000,metas:1500000,compra:700000,ingresoEsperado:20000000});
 assert.equal(r.libreAntes,500000); assert.equal(r.deficit,200000); assert.equal(r.metaAjustada,1300000);
});
test('untrusted redirect schemes and credential-bearing links are rejected',()=>{
 assert.equal(safeUrl('javascript:alert(1)'),null);
 assert.equal(safeUrl('https://user:pass@belo.app'),null);
 assert.equal(safeUrl('https://belo.app/approval'),'https://belo.app/approval');
});

test('calendar due dates retain their day in Colombia instead of shifting to the previous day',async()=>{
 const {dayLabel}=await import('../src/domain.js');
 assert.match(dayLabel('2026-12-01'),/^1\b/);
 assert.match(dayLabel('2026-11-28T02:00:00Z'),/^27\b/);
});
