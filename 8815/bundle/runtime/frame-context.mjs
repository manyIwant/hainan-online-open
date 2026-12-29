// Private 8815 review adapter. Never mutates city tiles, world lighting, camera or saves.
import {checkedData,selfContainedGLB} from './core.mjs';
export function reviewAspect(w,h,portrait){
 if(!Number.isInteger(w)||!Number.isInteger(h)||w<1||h<1)throw Error('Invalid backing canvas');
 const n=portrait?9:16,d=portrait?16:9,matched=w*d===h*n;
 return {actual:[w,h],requested:n+':'+d,orientationMatches:portrait?h>w:w>h,exactAspect:matched,
   warning:matched?null:'实际画布 '+w+'×'+h+' 不是 '+n+':'+d+'，可预览，不作为同机位验收。'};
}
const BUDGET=8*1024*1024;
export function descriptor(row,lod) {
 const cfg=row.frameContext;if(!cfg)return null;
 if(!['bridge','sky','clock'].includes(row.id)||cfg.frame!=='icon-local-EUS-metres'||cfg.scope!=='visual-only'||
 !Array.isArray(cfg.sourceIds)||!cfg.sourceIds.length||cfg.sourceIds.length>100||
 cfg.sourceIds.some(x=>typeof x!=='string'||!x.trim()||x.length>300)||
 Object.keys(cfg).some(k=>!['frame','scope','geometry','farGeometry','sourceIds'].includes(k)))throw Error('Unreviewed context contract');
 for(const [k,suffix] of [['geometry','near'],['farGeometry','far']]){
  const d=cfg[k];if(k==='farGeometry'&&!d)continue;
  if(!d||d.url!=='/__icons/'+row.id+'/context-'+suffix+'.glb'||!Number.isSafeInteger(d.bytes)||d.bytes<44||d.bytes>BUDGET||!/^[a-f0-9]{64}$/.test(d.sha256)||
     [row.geometry?.sha256,row.farGeometry?.sha256].includes(d.sha256))throw Error('Invalid context asset identity');
 }
 if(!['near','far'].includes(lod))throw Error('Unknown LOD');return (lod==='near'?cfg.geometry:cfg.farGeometry)||null;
}
export function staticContextGLB(bytes) {
 if(bytes.byteLength>BUDGET)throw Error('Context budget exceeded');
 const j=selfContainedGLB(bytes);
 if(j.asset?.version!=='2.0'||j.scenes?.length!==1||!j.nodes?.length||!j.meshes?.length||j.nodes.length>2048||
 ['cameras','animations','skins'].some(k=>j[k]?.length)||
 [...(j.extensionsUsed||[]),...(j.extensionsRequired||[])].some(x=>!['KHR_materials_unlit','KHR_materials_ior','KHR_materials_specular','KHR_materials_clearcoat','KHR_texture_transform'].includes(x))||
 j.nodes.some(n=>n.camera!==undefined||n.skin!==undefined||/^(?:COLLISION[_:-]|COLLIDER[_:-]|HAND_)/i.test(n.name||'')))throw Error('Context must be a bounded static visual model');
 const scenes=j.scenes[0].nodes||[],seen=new Set(),meshes=new Set();let primitives=0,vertices=0,triangles=0;
 const walk=(i)=>{
  if(!Number.isInteger(i)||i<0||i>=j.nodes.length||seen.has(i))throw Error('Invalid context scene graph');
  seen.add(i);const n=j.nodes[i];
  if(n.mesh!==undefined) {
   const prims=j.meshes[n.mesh]?.primitives;if(!prims?.length)throw Error('Bad context mesh');
   meshes.add(n.mesh);
   for(const p of prims){const a=j.accessors?.[p.attributes?.POSITION],c=j.accessors?.[p.indices]?.count??a?.count;
    if(!a||a.type!=='VEC3'||a.componentType!==5126||!Number.isSafeInteger(a.count)||a.count<3||
    ![a.min,a.max].every(q=>Array.isArray(q)&&q.length===3&&q.every(v=>Number.isFinite(v)&&Math.abs(v)<=10000))||!Number.isSafeInteger(c)||c<3||c%3||!(p.mode===undefined||p.mode===4)||p.targets?.length)throw Error('Nonstandard context geometry');
    primitives++;vertices+=a.count;triangles+=c/3;
   }
  }
  for(const k of n.children||[])walk(k);
 };
 for(const n of scenes)walk(n);
 if(!primitives||seen.size!==j.nodes.length||meshes.size!==j.meshes.length||primitives>2048||vertices>420000||triangles>300000)throw Error('Unbounded or unreferenced context geometry');
 return {nodes:seen.size,primitives,vertices,triangles};
}
// One independently abortable layer per live icon part. Invalid/late/failed context cannot
// drop the existing landmark. Parent disposes the combined graph exactly once.
export function mountFrameContext(row,lod,parent,loader,isLive,dispose,read=checkedData) {
 const state={status:'unavailable',sha256:null,error:null,visible:true};const ctl=new AbortController();let liveObject=null;
 const done=(async()=>{
  let obj=null,attached=false,timer;
  try{
   const d=descriptor(row,lod);if(!d)return;state.sha256=d.sha256;state.status='loading';
   timer=setTimeout(()=>ctl.abort(),15000);
   const bytes=await read(d,ctl.signal);
   if(ctl.signal.aborted||!isLive())return;
   if(bytes.byteLength!==d.bytes)throw Error('Unexpected context payload size');
   const stats=staticContextGLB(bytes);obj=(await loader.parseAsync(bytes,'')).scene;
   if(!obj)throw Error('Missing parsed context');
   if(ctl.signal.aborted||!isLive())return;
   obj.name='hainan-icons-whole-frame:'+row.id+':'+lod;
   obj.updateMatrixWorld?.(true);obj.traverse(n=>{if(n.isMesh){
    n.geometry.computeBoundingBox();const box=n.geometry.boundingBox.clone().applyMatrix4(n.matrixWorld);
    if([box.min,box.max].some(p=>[p.x,p.y,p.z].some(v=>!Number.isFinite(v)||Math.abs(v)>10000)))throw Error('Context escaped local frame');
    n.castShadow=true;n.receiveShadow=true;n.raycast=()=>{};}});
   obj.visible=state.visible;parent.add(obj);liveObject=obj;attached=true;state.status='active';Object.assign(state,stats);
  }catch(e){if(!ctl.signal.aborted&&isLive()){state.status='error';state.error=String(e?.message||e);}}
  finally{clearTimeout(timer);if(obj&&!attached)dispose(obj);
   if(state.status==='loading')state.status=isLive()?'timed-out':'cancelled';}
 })();
 return {state,done,setVisible(on){state.visible=on===true;if(liveObject)liveObject.visible=state.visible;},stop(){ctl.abort();liveObject=null;state.status='unloaded';}};
}
