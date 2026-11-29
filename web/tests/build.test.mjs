import test from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
test('standalone preserves JavaScript dollar literals without replacement-token corruption',()=>{
 execFileSync(process.execPath,['scripts/build.mjs']);
 const html=readFileSync('belo-life-demo.html','utf8');
 const scripts=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
 assert.equal(scripts.length,2);
 for(const [,source] of scripts)assert.doesNotThrow(()=>new vm.Script(source));
 assert.ok(!/<script[^>]+src=/.test(html));
 assert.ok(!/<link[^>]+href="(?:src\/|assets\/)/.test(html));
});
