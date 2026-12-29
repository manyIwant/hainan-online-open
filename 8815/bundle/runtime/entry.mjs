import {reviewAspect} from './frame-context.mjs';
import {PIN,validCatalog,wgs,interpolateShot,geoShot} from './core.mjs';
import {LandmarkRuntime} from './city.mjs';
import {beginCapture,capturePNGs,download,nativeDimensions} from './capture.mjs';
const delay=ms=>new Promise(r=>setTimeout(r,ms));
const receiptHeader=x=>JSON.stringify(x).replace(/[\u007f-\uffff]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'));
const poseOf=p=>Object.fromEntries(['x','y','z','viewYaw','bodyYaw'].filter(k=>Number.isFinite(p?.[k])).map(k=>[k,p[k]]));
const int=n=>Number.isInteger(n)&&n>0;
function text(tag,value){const elem=document.createElement(tag);elem.textContent=value;return elem;}
const panel=document.createElement('aside');panel.id='hainan-icons-control';panel.style.cssText='position:fixed;right:14px;top:14px;z-index:2147483646;background:#1a2528ed;color:#fff;padding:11px 13px;border:1px solid #a7bbaf;border-radius:8px;font:13px system-ui;max-width:min(96vw,550px);box-sizing:border-box';
const summary=text('summary','海口城市名片 · 摄影'),details=document.createElement('details');details.open=true;details.append(summary);panel.append(details);
const line=text('p','等待校对 8815…');details.append(line);document.body.append(panel);
const status=t=>line.textContent=t;
const button=(label,fn)=>{const b=text('button',label);b.type='button';b.style.margin='3px';b.onclick=()=>Promise.resolve().then(fn).catch(e=>status('未完成：'+e.message));details.append(b);return b;};
const select=()=>{const s=document.createElement('select');s.style.margin='3px';details.append(s);return s;};
const option=(el,id,name)=>{const o=text('option',name);o.value=id;el.append(o);};
function restoreHUD(style){style?.remove();}
function hideHUD(){const style=document.createElement('style');style.textContent='body * {visibility:hidden !important;} body canvas#world {visibility:visible !important;}';document.head.append(style);return style;}
async function start(){
 if(!['127.0.0.1','localhost'].includes(location.hostname)||location.port!=='8818')throw Error('只支持私有本机 8818');
 const proof=await fetch('/assets/GLTFLoader-6nDolQch.js',{method:'HEAD',cache:'no-store',mode:'same-origin'});
 if(!proof.ok||proof.headers.get('X-HO-Dev-Overlay-SHA256')!==PIN)throw Error('未验证 8815 资产响应，拒绝接入');
 const m=validCatalog(await (await fetch('/__icons/manifest.json',{mode:'same-origin',redirect:'error',cache:'no-store'})).json());
 // Change only independent 8818 origin settings, through the existing engine controls.
 const settings=await import('/assets/main-DiIRlPxv.js');if(typeof settings.eP!=='function'||typeof settings.e2!=='function')throw Error('缺原生画质接口');
 settings.eP('high');settings.e2({renderResolution:1.25,viewDistance:1.5,detailDistance:1.25,foliageDistance:1.25,shadowDistance:1,shadows:true,reflections:true,shadowQuality:'high',reflectionQuality:'high',cloudQuality:'high',sunShafts:true,frameCap:60,grain:false,speedFx:0});
 const rt=new LandmarkRuntime(m.icons),state=()=>globalThis.__hoBridge?.state;
 const controls={busy:false,cancel:false,last:null,error:null};
 const a=select(),b=select(),aspect=select(),dims=select();
 for(const row of m.icons)option(a,row.id,row.name);
 option(aspect,'landscape','横屏构图');option(aspect,'portrait','独立竖屏构图');
 option(dims,'native','按实际画布');option(dims,'1080','严格原生 1080p');option(dims,'2160','严格原生 4K');
 const populate=()=>{b.replaceChildren();for(const s of m.icons.find(r=>r.id===a.value).shots)option(b,s.id,s.name);};a.onchange=populate;populate();
 let tickId=setInterval(()=>rt.tick().catch(e=>{controls.error=e.message;}),300);
 const find=(id,shotId)=>{const row=m.icons.find(r=>r.id===id),shot=row?.shots.find(s=>s.id===shotId);if(!shot)throw Error('机位不存在');return {row,shot};};
 async function jump(id,shotId){
  if(controls.busy)throw Error('摄影中');
  const {row,shot}=find(id,shotId),ex=state()?.explorer;if(!ex?.playing||typeof ex.travel!=='function'||!ex.collision?.safeSpawn)throw Error('请先从完整城市正常入口开始漫游');
  if(ex.overlay||ex.photoMode||ex.simulationPaused)throw Error('请先关闭游戏内菜单');
  if(state().mode!=='pedestrian'||ex.inVehicleTransition===true||ex.driving===true)throw Error('请下车再换位置，以免移动原车');
  const [x,z]=wgs(row.anchor),[dx,dz]=shot.approach||row.approach||[10,10];
  const spawn=ex.collision.safeSpawn([x+dx,z+dz]);if(!Array.isArray(spawn)||spawn.length<2||!spawn.every(Number.isFinite)||Math.hypot(spawn[0]-x,spawn[1]-z)>row.loadRadiusM)throw Error('原生安全落点不在地标周围；本次不移动玩家');
  const prior=rt.pinned;rt.pinned=id;try{await ex.travel(spawn,'portal');ex.skipArrival?.();await rt.awaitReady(id);return {ok:true,id,spot:poseOf(state().pose)};}finally{rt.pinned=prior;}
 }
 function enforceAspect(canvas,portrait,strict,willRecord){
  const w=canvas.width,h=canvas.height;
  if(willRecord&&(portrait?(h<=w):(w<=h)))throw Error('游戏实际画布方向不符；请调整录制窗口宽高后再录。不会裁切横画面伪装竖屏');
  if(strict){const size=strict===2160?[3840,2160]:[1920,1080];return nativeDimensions(canvas,portrait?size.reverse():size);}
  return nativeDimensions(canvas);
 }
 async function play(id,shotId,{record=false,portrait=false,resolution=0,upload=true,frames=null,frameSink=null,reviewStation=null}={}){
  if(m.manualVisualApprovalRequiredBeforeFilming && (record || frames))throw Error('实景核对期间暂不录制');
  const {row,shot}=find(id,shotId);if(reviewStation!==null && (![0,.5,1].includes(reviewStation)||record||frames||['walking','driving'].includes(shot.type)))throw Error('定格对照仅限未录制的脚本机位；步行/驾驶须实机操作');if(controls.busy)throw Error('已有摄影任务');controls.busy=true;controls.cancel=false;
  let rig,previous,hud,rec,take,env,camera,oldWeather,oldHour,oldFov,instant,oldTransform;
  const stream=state(),e=stream?.explorer,canvas=document.querySelector('canvas#world'),origPinned=rt.pinned;
  try{
   if(!e?.playing||e.overlay||e.simulationPaused||!canvas||document.hidden)throw Error('需要可见的完整城市游戏画面');
   if(!Number.isFinite(stream.pose?.x))throw Error('角色位置未就绪');
   const [cx,cz]=wgs(row.anchor),range=Math.hypot(stream.pose.x-cx,stream.pose.z-cz);
   if(range>row.loadRadiusM)throw Error('尚未到达该地标，请先定位或正常驶近');
   const size=enforceAspect(canvas,portrait,resolution,record||frames); const aspectProof=reviewAspect(...size,portrait);
   if(shot.type==='driving'&&!/vehicle|car|driv|motor|scooter|ride|bike|trike|suv|miniev/i.test(String(stream.mode)))throw Error('此镜头要求玩家真实上车驾驶；相机移动不能代替');
   rt.pinned=id;const part=await rt.awaitReady(id);
   env=globalThis.hainan?.environment;camera=globalThis.hainan?.camera;
   if(!env||!camera||typeof env.updateWeatherEffects!=='function')throw Error('缺少 8815 review 模式实机镜头接口');
   oldWeather=env.weatherChoice?.();oldHour=env.displayTimeOverridden?.()?env.displayHours():null;
   oldFov=camera.fov;oldTransform={p:camera.position.clone(),q:camera.quaternion.clone(),up:camera.up.clone()};
   env.setDisplayHourOverride?.(shot.hour);env.setWeather?.(shot.weather||'clear',true);
   if(shot.type==='walking'&&stream.mode!=='pedestrian')throw Error('此镜头要求下车实际步行');
   if(shot.id==='bridge-04'&&!e.firstPersonView)throw Error('此拍摄需先切换原游戏驾驶第一人称视角');
   const nativeCamera=shot.type==='driving'||shot.type==='walking';
   let seconds=0,rigUpdates=0;instant=t=>{seconds=t;};
   if(!nativeCamera){
    previous=env.updateWeatherEffects;
    rig=function(...args){
     rigUpdates++;const v=previous.apply(this,args),k=interpolateShot(shot,reviewStation===null?seconds:reviewStation*shot.duration,portrait);
     camera.position.set(part.x+k.eye[0],part.y+k.eye[1],part.z+k.eye[2]);camera.up.set(0,1,0);camera.lookAt(part.x+k.target[0],part.y+k.target[1],part.z+k.target[2]);camera.fov=k.fov;camera.updateProjectionMatrix();return v;
    };env.updateWeatherEffects=rig;
   }
   status('预载地标与拍摄管线…');await delay(3000);
   if(document.hidden||controls.cancel)throw Error('摄影已取消');if(!nativeCamera&&rigUpdates<1)throw Error('原生渲染尚未消费机位，不录制');if(reviewStation===null)hud=hideHUD();else status((aspectProof.warning||'画幅匹配。')+'定格对照中：点显示/隐藏 R6 周边，Esc 退出。');await delay(350);
   let fpsMonitor=0,dt=[],previousTs=0;const poseStart=poseOf(stream.pose),frameStart=stream.frames;
   const alive=()=>!document.hidden&&!controls.cancel&&e.playing&&canvas.width===size[0]&&canvas.height===size[1]&&rt.records.get(id).part===part;
   const t0=performance.now();
   if(frames){
    if(nativeCamera||typeof frameSink!=='function'||!int(frames))throw Error('逐帧模式仅适用于脚本摄影且需本机逐帧接收器');
    take=await capturePNGs(canvas,shot,{frames,fps:24,apply:instant,sink:frameSink,alive});
   }else{
    if(record){rec=beginCapture(canvas,30);rec.result.catch(()=>{});}
    await new Promise((ok,no)=>{
     let ended=false;const abort=setTimeout(()=>{ended=true;no(Error('实机渲染长时间无进展'));},shot.duration*1000+6500);
     function loop(ts){
      if(ended)return;
      if(!alive()){clearTimeout(abort);no(Error('镜头失焦、中止、尺寸变化或资源已卸载'));return;}
      if(previousTs&&ts>previousTs)dt.push(ts-previousTs);previousTs=ts;fpsMonitor++;
      seconds=Math.max(0,(ts-t0)/1000);
      if(seconds>=shot.duration){clearTimeout(abort);ok();}else requestAnimationFrame(loop);
     }
     requestAnimationFrame(loop);
    });
    if(rec){take=await rec.end();rec=null;}
   }
   const q=dt.sort((a,b)=>a-b),elapsed=performance.now()-t0;
   const receipt={schema:'hainan.icons.take.v1',parent:PIN,landmark:id,shot:shot.id,time:new Date().toISOString(),quality:'native high; 125% resolution; high shadows/reflections/clouds',width:size[0],height:size[1],orientation:portrait?'portrait':'landscape',
    reviewStation,frameContextAspect:aspectProof,view:'full-city-8815',nativeMode:stream.mode,firstPerson:e.firstPersonView===true,rigUpdates,exposureIntentEV:shot.exposureEV??null,exposureApplied:false,modelSha:row.geometry.sha256,collisionSha:row.collision.sha256,onlyCameraMotion:!nativeCamera,poseStart,poseEnd:poseOf(stream.pose),engineFrames:stream.frames-frameStart,realMs:Math.round(elapsed),
    rAF:elapsed?+(1000*fpsMonitor/elapsed).toFixed(2):null,p95FrameMs:q.length?q[Math.min(q.length-1,Math.floor(q.length*.95))]:null,geo:geoShot(portrait?shot.portrait:shot,row.anchor),fpsTarget:record?30:null,videoDecodedOrAccepted:false,bytes:take?.size||null};
   if(receipt.engineFrames<1)throw Error('游戏没有更新帧，未保存');
   if(nativeCamera&&(record||frames)&&Math.hypot(receipt.poseEnd.x-poseStart.x,receipt.poseEnd.z-poseStart.z)<1)throw Error('行走/驾驶镜头没有实际移动，未作为游戏素材写出');
   controls.last=receipt;
   if(take instanceof Blob){
    const name='8815-'+id+'-'+shot.id+'-'+receipt.orientation;
    const downloadTake=()=>{download(take,name+(take.type.includes('webm')?'.webm':'.mp4'));download(new Blob([JSON.stringify(receipt,null,2)],{type:'application/json'}),name+'.json');};
    if(upload&&window.__iconsCaptureToken){try{
     const resp=await fetch('/__icons/take',{method:'POST',credentials:'same-origin',mode:'same-origin',redirect:'error',headers:{'Content-Type':take.type,'X-Icons-Token':window.__iconsCaptureToken,'X-Icons-Label':name,'X-Icons-Receipt':receiptHeader(receipt)},body:take});
     if(!resp.ok)throw Error('私有本机录制写入失败 HTTP '+resp.status);receipt.saved=await resp.text();
    }catch(err){receipt.saveError=String(err.message);receipt.downloadFallbackRequested=true;downloadTake();}}else {receipt.downloadFallbackRequested=true;downloadTake();}
   }
   return {receipt,frameSeq:frames?take:undefined};
  }finally{
   if(rec)await rec.end(true).catch(()=>{});restoreHUD(hud);
   if(rig&&env?.updateWeatherEffects===rig)env.updateWeatherEffects=previous;
   if(oldTransform&&camera){camera.position.copy(oldTransform.p);camera.quaternion.copy(oldTransform.q);camera.up.copy(oldTransform.up);camera.fov=oldFov;camera.updateProjectionMatrix();}
   if(env&&oldHour!==undefined)env.setDisplayHourOverride?.(oldHour);if(env&&oldWeather!==undefined)env.setWeather?.(oldWeather,true);
   rt.pinned=origPinned;controls.busy=false;
  }
 }
 const opts=()=>({portrait:aspect.value==='portrait',resolution:dims.value==='native'?0:Number(dims.value)});
 button('定位',async()=>{await jump(a.value,b.value);status('地标已由完整城市加载。');});
 button('预演',async()=>{const q=await play(a.value,b.value,opts());status(q.receipt.frameContextAspect.warning||'原生镜头预演结束，画幅匹配；仍待实景验收。');});
 if(!m.manualVisualApprovalRequiredBeforeFilming) button('录制',async()=>{const {receipt}=await play(a.value,b.value,{...opts(),record:true});status((receipt.saved?'已存入私有目录，待质检：':'已请求浏览器下载，请确认文件：')+receipt.width+'×'+receipt.height);});
 const station=select();option(station,'0','同机位 · 起点');option(station,'0.5','同机位 · 中点');option(station,'1','同机位 · 终点');station.value='0.5';button('定格 A/B',async()=>{const q=await play(a.value,b.value,{...opts(),reviewStation:Number(station.value)});status(q.receipt.frameContextAspect.warning||'同机位定格结束。');});
 const compare=button('隐藏 R6 周边（同机位）',()=>{const yes=rt.setFrameContextVisible(!rt.contextVisible);compare.textContent=yes?'隐藏 R6 周边（同机位）':'显示 R6 周边（同机位）';status(yes?'显示新增周边，不改变机位或碰撞。':'仅隐藏新增周边，原始 R5 地标与道路保留。');});
 button('状态',()=>{status(rt.read().map(x=>x.id+':'+x.state+(x.error?' '+x.error:'')).join(' / '));});
 button('解除定位',()=>{if(controls.busy)throw Error('摄影中');rt.pinned=null;status('恢复随玩家位置加载。');});
 const cancel=e=>{if(e.code==='Escape'&&controls.busy)controls.cancel=true;};addEventListener('keydown',cancel,true);
 function dispose(){controls.cancel=true;clearInterval(tickId);rt.reset();removeEventListener('keydown',cancel,true);panel.remove();}
 globalThis.projectIcons={version:'1.2',catalog:m,read:()=>rt.read(),setContextVisible:on=>rt.setFrameContextVisible(on),jump,play,controls,dispose,unpin:()=>rt.pinned=null};
 addEventListener('pagehide',dispose,{once:true});status('8815 已校对。进入完整城市后可定位或自行走近地标。');
}
start().catch(e=>status('地标摄影未启用：'+e.message));
