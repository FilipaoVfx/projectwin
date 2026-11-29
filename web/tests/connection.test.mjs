import test from 'node:test';
import assert from 'node:assert/strict';
const {initialConnection,publicConnection,approvalUrl}=await import('../src/connection.js').catch(()=>({}));
const config={mode:'api',apiBase:'https://deployed.example.test',proxyBase:'/api',upstreamApi:'https://deployed.example.test',revision:'remote-v3'};
test('obsolete localhost settings do not override the first deployed connection',()=>{
 assert.equal(typeof initialConnection,'function');
 assert.equal(initialConnection(config,null,{mode:'api',base:'http://localhost:8760'}).base,config.apiBase);
});
test('saved v3 connection is sanitized and never loads credentials from storage',()=>{
 assert.equal(typeof initialConnection,'function');
 assert.deepEqual(initialConnection(config,{mode:'api',base:'https://team.example.test',apiKey:'secret',token:'secret'}),{mode:'api',base:'https://team.example.test'});
 assert.equal(initialConnection(config,{mode:'api',base:'javascript:alert(1)'}).base,config.apiBase);
});
test('standalone local demo still starts in demo mode and persisted proxy is relative',()=>{
 assert.equal(typeof publicConnection,'function');
 assert.equal(initialConnection({...config,forceDemo:true},{mode:'api',base:'https://x.test'}).mode,'demo');
 assert.deepEqual(publicConnection('api','http://localhost:5173/api','http://localhost:5173'),{mode:'api',base:'/api'});
});
test('simulator approval links are only offered for the known upstream origin',()=>{
 assert.equal(typeof approvalUrl,'function');
 assert.equal(approvalUrl('https://deployed.example.test/simulado/t','https://deployed.example.test'),'https://deployed.example.test/simulado/t');
 assert.equal(approvalUrl('https://bad.test/approve','https://deployed.example.test'),null);
 assert.equal(approvalUrl('javascript:alert(1)','https://deployed.example.test'),null);
 assert.equal(approvalUrl('http://localhost:8760/simulado/t','https://deployed.example.test'),null);
});
test('proxy metadata remains correct when the runtime supplies an absolute proxy address',async()=>{
 const {isProxyConnection}=await import('../src/connection.js');assert.equal(typeof isProxyConnection,'function');
 assert.equal(isProxyConnection({localProxy:true,apiBase:'/api'},'http://localhost:5173/api','http://localhost:5173/'),true);
 assert.equal(isProxyConnection({localProxy:true,apiBase:'http://localhost:5173/api'},'http://localhost:5173/api','about:blank'),true);
 assert.equal(isProxyConnection({localProxy:true,apiBase:'/api'},'https://different.test','http://localhost:5173/'),false);
});
