// On a current supported Safari/Chromium, record the existing world canvas only, never the desktop.
export function chooseRecorder(canvas,fps=30) {
 if(!canvas?.captureStream||!globalThis.MediaRecorder)throw Error('This browser lacks game-canvas recording');
 const stream=canvas.captureStream(fps);if(!stream.getVideoTracks().length)throw Error('No video track');
 for(const m of ['video/mp4;codecs=avc1','video/mp4','video/webm;codecs=vp9','video/webm']){
  if(!MediaRecorder.isTypeSupported(m))continue;
  try{return {stream,rec:new MediaRecorder(stream,{mimeType:m,videoBitsPerSecond:Math.min(80000000,Math.max(24000000,Math.round(canvas.width*canvas.height*fps*.34)))})};}catch{}
 }
 stream.getTracks().forEach(t=>t.stop());throw Error('No supported video encoder');
}
export function nativeDimensions(canvas, requested){
 const resolution=[canvas.width,canvas.height];
 if(requested&&resolution.some((v,i)=>v!==requested[i]))throw Error('真实画布 '+resolution.join('×')+'，不等于申请的 '+requested.join('×')+'；不进行放大冒充');
 return resolution;
}
export const download=(blob,name)=>{
 const u=URL.createObjectURL(blob),a=document.createElement('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),10000);
};
export function beginCapture(canvas,fps){
 const {stream,rec}=chooseRecorder(canvas,fps),chunks=[];let aborted=false,resolve,reject;
 const result=new Promise((ok,no)=>{resolve=ok;reject=no;});
 rec.addEventListener('dataavailable',e=>{if(e.data.size)chunks.push(e.data);});
 rec.addEventListener('error',e=>{reject(e.error||Error('Browser recorder error'));});
 rec.addEventListener('stop',()=>{for(const t of stream.getTracks())t.stop();
   if(aborted){resolve(null);return;}const blob=new Blob(chunks,{type:rec.mimeType});if(blob.size<12000){reject(Error('Empty take'));return;}resolve(blob);
 });
 rec.start(500);return {end(abort=false){aborted=abort;if(rec.state!=='inactive')rec.stop();return result;},result};
}
// Optional deterministic CAMERA sampling. The actual native renderer still runs in real time;
// traffic, clocks and pedestrian simulation are not claimed deterministic. Each PNG is the
// actual visible canvas at its backing resolution, no scaled drawing or screenshots.
export async function capturePNGs(canvas,shot,{frames=12,fps=24,apply,sink,alive=()=>true}){
 if(!Number.isSafeInteger(frames)||frames<1||frames>1500||!(fps>=1&&fps<=60))throw Error('Bad frame plan');
 const width=canvas.width,height=canvas.height,metadata=[];
 for(let k=0;k<frames;k++){
  if(!alive()||width!==canvas.width||height!==canvas.height)throw Error('Capture interrupted or canvas resized');
  apply(k/fps);
  await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
  const blob=await new Promise((ok,no)=>canvas.toBlob(b=>b?ok(b):no(Error('Canvas readback is unavailable')),'image/png'));
  await sink(blob,k);metadata.push({i:k,t:k/fps,bytes:blob.size});
 }
 return {shot:shot.id,width,height,frames:metadata,deterministicCameraOnly:true,simulationLockstep:false};
}
