'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),{Player}=require('./app/video-player.js');
class Video extends EventTarget{constructor(){super();this.style={opacity:'1'};this.callbacks=new Map();this.next=0;this.seeking=false;}pause(){}removeAttribute(){}load(){}requestVideoFrameCallback(fn){this.callbacks.set(++this.next,fn);return this.next;}cancelVideoFrameCallback(id){this.callbacks.delete(id);}frame(){const f=[...this.callbacks.values()];this.callbacks.clear();for(const fn of f)fn(0,{mediaTime:.1,presentedFrames:1});}}
function fixture(){const videos=[new Video(),new Video()],guard={active:true,ready:false,canRelease(){return this.ready;},release(){this.active=false;}},player=new Player(videos,x=>x,{guard,opacity:()=>1});player.generation=player.activeGeneration=player.presentation=1;player.front=0;player.retiring={old:videos[1],target:videos[0],presentation:1};player.monitor(videos[0],{clip:'old',frames:180,fps:30,owner:{}},1,1);return {videos,guard,player};}
test('retaining a new press invalidates every queued monitor of the old generation',()=>{const {videos,guard,player}=fixture();guard.ready=true;player.retain();videos[0].frame();assert(guard.active);assert.equal(player.frames.length,0);player.dispose();});
test('empty decoded surface keeps the visible guard and cannot certify a new silhouette',()=>{const {videos,guard,player}=fixture(),frames=[];player.onFrame=f=>frames.push(f);videos[0].frame();assert(guard.active);assert.equal(frames.at(-1).visible,false);guard.ready=true;videos[0].frame();assert(!guard.active);assert.equal(frames.at(-1).visible,true);player.dispose();});
test('a completed held takeoff keeps its decoded final surface and rejects stale end callbacks',async()=>{const videos=[new Video(),new Video()];for(const v of videos)v.play=()=>Promise.resolve();const player=new Player(videos,x=>x,{opacity:()=>1}),ended=[];player.onEnd=f=>ended.push(f.clip);const pending=player.playSequence([{clip:'flutter',frames:180,fps:30,holdLast:true}],{requestId:1});videos[0].frame();await pending;const end=videos[0].onended;end();assert.equal(player.clip,'flutter');assert.equal(player.trace.filter(r=>r.event==='request').length,1);assert.equal(videos[0].style.opacity,'1');player.freeze();end();assert.deepEqual(ended,['flutter']);player.dispose();});

test('a known return is decoded in standby and used without reloading at the seam',async()=>{
 const videos=[new Video(),new Video()];
 for(const video of videos){
  video.play=()=>Promise.resolve();
  video.currentTime=0;
  video.loads=0;
  video.load=function(){this.loads++;};
 }
 const player=new Player(videos,clip=>clip,{idleClip:'idle'});
 const step=clip=>({clip,frames:180,fps:30});
 const pending=player.playSequence([step('show'),step('return'),{...step('idle'),loop:true}]);
 videos[0].frame();
 assert(await pending);
 assert.equal(videos[1].src,'return');
 assert.equal(videos[1].loads,1);
 videos[1].readyState=2;
 videos[0].onended();
 assert.equal(player.clip,'return');
 assert.equal(videos[1].loads,1);
 assert.equal(videos[0].src,'idle');
 player.dispose();
});

test('persistent guard probes on commit once and uses skipProbe during steady monitor while bounding frames',async()=>{
 const videos=[new Video(),new Video()];
 for(const video of videos){
  video.play=()=>Promise.resolve();
  video.currentTime=0;
  video.loads=0;
  video.load=function(){this.loads++;};
 }
 let canReleaseCalls=0;
 const presentCalls=[];
 const guard={
  active:false,
  persistent:false,
  canRelease(){canReleaseCalls++;return true;},
  present(_v,opts){presentCalls.push(Boolean(opts?.skipProbe));this.persistent=true;this.active=false;return true;},
  capture(){this.active=true;return true;},
  release(){this.active=false;}
 };
 const player=new Player(videos,clip=>clip,{guard,opacity:v=>Number(v.style.opacity)});
 const pending=player.playSequence([{clip:'frontidle',frames:180,fps:30,loop:true}],{requestId:1});
 videos[0].frame();
 assert(await pending);
 assert.equal(canReleaseCalls,0);
 assert.deepEqual(presentCalls,[false]);
 assert.equal(videos[0].style.opacity,'0');
 for(let i=0;i<90;i++)videos[0].frame();
 assert.equal(presentCalls.length,91);
 assert(presentCalls.slice(1).every(v=>v===true));
 assert.equal(player.frames.length,64);
 player.dispose();
});
