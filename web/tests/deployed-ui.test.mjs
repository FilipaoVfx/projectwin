import test from 'node:test';
import assert from 'node:assert/strict';
import {morePage} from '../src/pages/more.js';
import {renderDialog} from '../src/dialogs.js';
const base={mode:'api',apiBase:'http://localhost:5173/api',upstreamApi:'https://deployed.example.test',deployedBase:'/api',localProxy:true,serverCredential:false,hasApiKey:false,liveStatus:'auth-required',data:{salud:{ok:true,modo:'simulado'}},errors:{perfil:{status:401,message:'Clave invalida'}},connectionReport:'Introduce la clave.'};
test('More page has no connection settings or demo selector',()=>{
 const html=morePage(base);assert.doesNotMatch(html,/configuracion|name="apiKey"|data-form="connection"/);assert.match(html,/Mi agente/);
});
const op={id:'q1',tipo:'transferencia',estado:'esperando_belo',cotizacion:{sale:[{moneda:'USDT',monto:'1'}],entra:{destino:'ana'},comision:'0'},belo:{transaction_id:'tx1',enlace_aprobacion:'https://deployed.example.test/simulado/transacciones/tx1'}};
test('approved proposal offers the actual simulator link without marking it completed',()=>{
 const html=renderDialog({...base,modal:{kind:'operation',op}});
 assert.match(html,/href="https:\/\/deployed.example.test\/simulado\/transacciones\/tx1"/);
 assert.match(html,/noopener noreferrer/);assert.match(html,/data-action="sync-operation"/);assert.doesNotMatch(html,/completed-hero/);
});
test('an unrelated approval host is not opened by the dialog',()=>{
 const html=renderDialog({...base,modal:{kind:'operation',op:{...op,belo:{...op.belo,enlace_aprobacion:'https://malicious.example.test/approval'}}}});
 assert.doesNotMatch(html,/href="https:\/\/malicious/);
});
