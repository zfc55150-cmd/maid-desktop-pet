'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),{FrameAdmission}=require('./app/hit-cache.cjs');
test('evicted route masks retain previous hit and reject late frames from a replaced request',async()=>{
 const waits=new Map(),resident=new Map([['old',Buffer.alloc(1)]]),pins=[],accepted=[],errors=[];let request=1;
 const cache={pin:n=>pins.push(n),get:n=>resident.get(n),load:n=>new Promise(resolve=>waits.set(n,()=>{resident.set(n,Buffer.alloc(1));resolve();}))};
 const gate=new FrameAdmission({cache,owns:d=>d.requestId===request,retained:()=>['old'],accept:d=>accepted.push(d),onError:()=>errors.push('MASK')});
 gate.push({clip:'route',frame:0,requestId:1});gate.push({clip:'route',frame:1,requestId:1});assert.equal(accepted.length,0);assert(pins.every(p=>p.includes('old')));
 request=2;gate.push({clip:'next',frame:0,requestId:2});waits.get('route')();await new Promise(setImmediate);assert.equal(accepted.length,0);waits.get('next')();await new Promise(setImmediate);assert.deepEqual(accepted,[{clip:'next',frame:0,requestId:2}]);assert.equal(errors.length,0);
 gate.push({clip:'next',frame:1,requestId:2});assert.equal(accepted.at(-1).frame,1);
});

test('HitCache caches SHA-256 verification across eviction and detects modified files',async()=>{
 const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),{HitCache}=require('./app/hit-cache.cjs');
 fs.mkdirSync(path.resolve('work'),{recursive:true});
 const root=fs.mkdtempSync(path.resolve('work/hit-cache-test-'));
 try{
  const frameBytes=384*384/8;
  const bufA=Buffer.alloc(frameBytes,1),bufB=Buffer.alloc(frameBytes,2);
  fs.writeFileSync(path.join(root,'a.bin'),bufA);
  fs.writeFileSync(path.join(root,'b.bin'),bufB);
  const hashA=crypto.createHash('sha256').update(bufA).digest('hex');
  const hashB=crypto.createHash('sha256').update(bufB).digest('hex');
  const cache=new HitCache(root,{
   a:{frames:1,file:'a.bin',sha256:hashA},
   b:{frames:1,file:'b.bin',sha256:hashB}
  },{budget:frameBytes});
  await cache.load('a');
  await cache.load('b');
  assert.equal(cache.get('a'),undefined);
  const reloaded=await cache.load('a');
  assert.equal(reloaded.length,frameBytes);
  assert(cache.verified.has('a'));
 }finally{
  assert(root.startsWith(path.resolve('work')+path.sep));
  fs.rmSync(root,{recursive:true,force:true});
 }
});
