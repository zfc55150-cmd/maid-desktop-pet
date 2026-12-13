(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.LabFrameGuard=api;})(globalThis,()=>{
 'use strict';
 class FrameGuard {
  constructor(canvas,makeCanvas=()=>document.createElement('canvas')){this.canvas=canvas;this.makeCanvas=makeCanvas;this.scratch=makeCanvas();this.compose=null;this.probeSize=64;this.active=false;canvas.width=canvas.height=384;this.scratch.width=this.scratch.height=this.probeSize;canvas.style.opacity='0';this.scratch.getContext('2d',{willReadFrequently:true});}
  hasPixels(context,w=this.probeSize,h=this.probeSize){const bytes=context.getImageData(0,0,w,h).data;for(let n=3;n<bytes.length;n+=4)if(bytes[n]>0)return true;return false;}
  canRelease(video){if(!video||video.readyState<2||video.seeking)return false;try{const source=this.scratch.getContext('2d');source.clearRect(0,0,this.probeSize,this.probeSize);source.drawImage(video,0,0,this.probeSize,this.probeSize);return this.hasPixels(source);}catch{return false;}}
  copyVideo(video,{skipProbe=false}={}){
   if(!video||video.readyState<2||video.seeking)return false;
   try{
    if(!skipProbe){const source=this.scratch.getContext('2d');source.clearRect(0,0,this.probeSize,this.probeSize);source.drawImage(video,0,0,this.probeSize,this.probeSize);if(!this.hasPixels(source))return false;}
    const w=video.videoWidth||384,h=video.videoHeight||384;
    if(this.canvas.width!==w)this.canvas.width=w;
    if(this.canvas.height!==h)this.canvas.height=h;
    const target=this.canvas.getContext('2d');target.globalCompositeOperation='copy';target.drawImage(video,0,0,w,h);
    this.canvas.style.opacity='1';return true;
   }catch{return false;/* Leave the previous valid presentation intact. */}
  }
  present(video,options={}){if(!this.copyVideo(video,options))return false;this.persistent=true;this.active=false;return true;}
  capture(video){
   // Preserve the exact last displayed frame, rather than a decoder that may
   // already have advanced while a press/action acknowledgement was in flight.
   if(this.persistent||this.copyVideo(video))this.active=true;
   return this.active;
  }
  release(){if(!this.persistent)this.canvas.style.opacity='0';this.active=false;}
  clear(){this.persistent=false;this.canvas.style.opacity='0';this.active=false;}
  capturePresentation(videos,opacity){
   if(this.persistent){this.active=true;return true;}
   const layers=videos.filter(v=>v.readyState>=2&&!v.seeking).map(v=>({image:v,opacity:opacity(v),z:Number(v.style.zIndex||0)})).filter(l=>l.opacity>0);
   if(this.active)layers.push({image:this.canvas,opacity:1,z:2});
   if(!layers.length)return false;
   try{
    const w=Math.max(384,...layers.map(l=>l.image.videoWidth||l.image.width||0)),h=Math.max(384,...layers.map(l=>l.image.videoHeight||l.image.height||0));
    this.compose=this.compose||this.makeCanvas();
    if(this.compose.width!==w)this.compose.width=w;
    if(this.compose.height!==h)this.compose.height=h;
    const comp=this.compose.getContext('2d');comp.globalCompositeOperation='source-over';comp.clearRect(0,0,w,h);
    for(const layer of layers.sort((a,b)=>a.z-b.z)){comp.globalAlpha=layer.opacity;comp.drawImage(layer.image,0,0,w,h);}comp.globalAlpha=1;
    const probe=this.scratch.getContext('2d');probe.clearRect(0,0,this.probeSize,this.probeSize);probe.drawImage(this.compose,0,0,this.probeSize,this.probeSize);
    if(!this.hasPixels(probe))return this.active;
    if(this.canvas.width!==w)this.canvas.width=w;
    if(this.canvas.height!==h)this.canvas.height=h;
    const target=this.canvas.getContext('2d');target.globalCompositeOperation='copy';target.drawImage(this.compose,0,0);this.canvas.style.opacity='1';this.active=true;
   }catch{/* Retain an existing valid snapshot if a decoder surface disappears. */}
   return this.active;
  }
 }
 return {FrameGuard};
});
