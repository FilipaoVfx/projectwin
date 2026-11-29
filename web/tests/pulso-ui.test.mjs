import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {agentPage} from '../src/pages/agent.js';
import {inflationPage} from '../src/pages/economy.js';
import {capturePage} from '../src/pages/capture.js';
import {renderDialog} from '../src/dialogs.js';
import {toUnits} from '../src/domain.js';
const f=JSON.parse(await readFile(new URL('./fixtures/pulso.json',import.meta.url),'utf8'));
const state={mode:'api',data:{perfil:f['/perfil'],permisos:f['/agente/permisos'],agente:f['/agente/estado'],salud:f['/salud']},errors:{},chat:[]};
test('COP balances with trailing zero precision from Belo can be compared without rounding',()=>{
 assert.equal(toUnits('380000.000000','COLt'),38000000n);assert.throws(()=>toUnits('1.001','COLt'));
});
test('API permissions expose supported per-currency limits, never fictitious daily limits',()=>{
 const html=agentPage({...state,agentTab:'permisos'});assert.match(html,/topes_USDT/);assert.doesNotMatch(html,/name="limite_diario"/);assert.match(html,/name="nivel_autonomia"/);assert.doesNotMatch(html,/<option value="autonomo"/);
});
test('API group contribution shows the group currency, not hard-coded pesos',()=>{
 const group={...f['/grupos'][0],ahorrado:'350',meta:'2000'};const html=renderDialog({...state,data:{...state.data,grupos:[group]},modal:{kind:'contribute',payload:{id:group.id}}});assert.match(html,/USDT/);assert.match(html,/apartado|custodio/i);assert.doesNotMatch(html,/Solo crear.*una propuesta/);
});
test('API receipt form discloses persistence and requires consent before calling backend',()=>{
 const html=capturePage({...state,data:{...state.data,facturas:[]}});assert.match(html,/name="consent"/);assert.match(html,/guardar comprobante/i);
});
test('API savings confirmation requires explicit permission',()=>{
 const html=renderDialog({...state,modal:{kind:'confirm-saving',payload:{target:'group',id:'g',nombre:'Familia',monto:'25',moneda:'USDT',custodio:true}}});assert.match(html,/data-form="confirm-saving"/);assert.match(html,/name="consent"/);assert.match(html,/USDT/);
});
test('API inflation presents reported index and does not fabricate fixed-basket costs',()=>{
 const html=inflationPage({...state,data:{...state.data,cesta:[],inflacion:{...f['/consumo/inflacion'],change:'11.06',products:6,periodo:'2026-08-25 a 2026-11-25'}}});assert.match(html,/111[,.]06/);assert.doesNotMatch(html,/Costo de la cesta base/);assert.doesNotMatch(html,/Cantidades fijas del periodo base/);
});
test('an autonomous backend is warned about, never presented as safely supervised',()=>{
 const html=agentPage({...state,data:{...state.data,agente:{...state.data.agente,activo:true,nivel_autonomia:'autonomo'}}});
 assert.match(html,/modo aut[o\u00f3]nomo/i);assert.doesNotMatch(html,/>Supervisado</);
});
