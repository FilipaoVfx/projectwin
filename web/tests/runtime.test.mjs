import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp,writeFile,rm} from 'node:fs/promises';
import os from 'node:os';import path from 'node:path';
const {readRuntime}=await import('../scripts/settings.mjs').catch(()=>({}));
test('private .env is loaded on the server and separated from public configuration',async()=>{
 assert.equal(typeof readRuntime,'function');
 const dir=await mkdtemp(path.join(os.tmpdir(),'belo-env-'));
 try{await writeFile(path.join(dir,'config.js'),"window.BELO_CONFIG={mode:'api',apiBase:'https://default.test',timeout:20000}");
 await writeFile(path.join(dir,'.env'),'# private\nPULSO_API_URL=https://active.test\nPULSO_API_KEY=private-test\n');
 const r=await readRuntime(dir,{});assert.equal(r.upstream,'https://active.test');assert.equal(r.apiKey,'private-test');assert.ok(!JSON.stringify(r.publicConfig).includes('private-test'));
 const env=await readRuntime(dir,{PULSO_API_URL:'https://override.test',PULSO_API_KEY:'process-test'});assert.equal(env.upstream,'https://override.test');assert.equal(env.apiKey,'process-test');
 }finally{await rm(dir,{recursive:true,force:true});}
});
