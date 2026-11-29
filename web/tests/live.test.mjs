import test from 'node:test';
import assert from 'node:assert/strict';
const {LiveFeed}=await import('../src/live.js').catch(()=>({}));
const tick=()=>new Promise(r=>setImmediate(r));
function available(){assert.equal(typeof LiveFeed,'function','LiveFeed must implement authenticated polling');}
test('one live loop uses the returned cursor and deduplicates replayed events',async()=>{
 available();let feed;const urls=[],received=[],statuses=[];
 feed=new LiveFeed({request:async(path,options)=>{
  urls.push(path);assert.ok(options.timeoutMs>=35000);
  return urls.length===1?{cursor:7,eventos:[{id:7,tipo:'saldos'}]}:{cursor:8,eventos:[{id:7,tipo:'saldos'},{id:8,tipo:'grupo'}]};
 },onEvents:evs=>{received.push(...evs);if(received.length===2)feed.stop();},onStatus:s=>statuses.push(s),sleep:async()=>{}});
 await feed.start();assert.equal(urls.length,2);assert.match(urls[0],/desde=0&espera=25/);assert.match(urls[1],/desde=7&espera=25/);assert.deepEqual(received.map(e=>e.id),[7,8]);
});
test('starting twice does not create overlapping event requests and stop aborts the pending read',async()=>{
 available();let calls=0,signal;const feed=new LiveFeed({request:async(p,o)=>{calls++;signal=o.signal;return new Promise((resolve,reject)=>signal.addEventListener('abort',()=>reject(new DOMException('Aborted','AbortError')),{once:true}));}});
 const a=feed.start(),b=feed.start();await tick();assert.equal(calls,1);feed.stop();await Promise.all([a,b]);assert.equal(signal.aborted,true);assert.equal(feed.running,false);
});
test('invalid authentication stops the feed instead of retrying endlessly',async()=>{
 available();let calls=0;const statuses=[];const feed=new LiveFeed({request:async()=>{calls++;throw Object.assign(new Error('Clave'),{status:401});},onStatus:s=>statuses.push(s),sleep:async()=>{}});
 await feed.start();assert.equal(calls,1);assert.ok(statuses.includes('auth-required'));assert.equal(feed.running,false);
});
test('network failure backs off before a read retry; restarting a cursor can emit new events',async()=>{
 available();let n=0,feed;const waits=[],events=[];
 feed=new LiveFeed({request:async()=>{n++;if(n===1)throw new Error('offline');return n===2?{cursor:10,eventos:[{id:10,tipo:'saldos'}]}:{cursor:1,eventos:[{id:1,tipo:'conexion'}]};},sleep:async ms=>waits.push(ms),onEvents:evs=>{events.push(...evs);if(events.length===2)feed.stop();}});
 await feed.start();assert.ok(waits.includes(3000));assert.deepEqual(events.map(e=>e.id),[10,1]);
});
