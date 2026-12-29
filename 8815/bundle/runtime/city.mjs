import {mountFrameContext} from './frame-context.mjs';
import {checkedData,dist,nativeCollision,selfContainedGLB,wgs} from './core.mjs';
function rootScene(e){
 for(const obj of [e.scene,e.player?.avatar?.group,e.scooter?.group,e.miniEV?.group,e.scooter?.model?.body,e.miniEV?.model?.body,e.camera]){
  for(let p=obj;p;p=p.parent)if(p.isScene)return p;
 }
 return null;
}
function dispose(object){
 if(!object)return;const resources=new Set();
 object.traverse(n=>{if(n.geometry)resources.add(n.geometry);for(const m of [n.material].flat().filter(Boolean)){
  for(const v of Object.values(m))if(v?.isTexture)resources.add(v);resources.add(m);
 }});
 for(const r of resources)r.dispose?.();object.removeFromParent();
}
// Clock geometry is authored at 10:10 with an independent pivot on each rendered dial.
export function handAngle(kind,hours){return -2*Math.PI*(kind==='hour'?((hours%12)-(10+10/60))/12:((hours%1)*60-10)/60);}
function syncHands(part,info){if(!part?.hands?.length)return;
 const display=globalThis.hainan?.environment?.displayHours?.(),hours=Number.isFinite(display)?display:info.hours;
 if(!Number.isFinite(hours))return;for(const h of part.hands){h.n.quaternion.copy(h.q);h.n.rotateOnWorldAxis(h.axis,handAngle(h.kind,hours));}
}
const H='hainan-project-icons-8815:';
// 8815 exposes a gameplay collision facade that delegates queries to its active world.
// Ownership belongs to the actual target, never to the stable facade that can retarget.
export function nativeOwner(facade) {
 const seen=new Set();let c=facade;
 for(let depth=0;c&&depth<8;depth++){
  if((typeof c!=='object'&&typeof c!=='function')||seen.has(c))return null;
  seen.add(c);
  if(typeof c.addTile==='function'&&typeof c.removeTile==='function'&&typeof c.tiles?.has==='function'&&typeof c.terrain?.heightAt==='function')return c;
  c=c.target;
 }
 return null;
}

export class LandmarkRuntime {
 constructor(rows,{host=()=>globalThis.__hoBridge?.state,loader=null,now=()=>performance.now()}={}){
  this.host=host;this.loader=loader;this.now=now;this.pinned=null;this.contextVisible=true;this.records=new Map(rows.map(row=>[row.id,{row,epoch:0,part:null,job:null,err:null,retryAt:0}]));
 }
 read(){return Array.from(this.records,([id,r])=>({id,state:r.part?(r.job?'switching':'active'):r.job?'loading':r.err?'error':'unloaded',lod:r.part?.lod||null,error:r.err,collider:r.part?.key||null,collisionTriangles:r.part?.triangles??0,solids:r.part?.solids??0,worldY:r.part?.y??null,frameContext:r.part?.context?.state??null}));}
 setFrameContextVisible(on){this.contextVisible=on===true;for(const r of this.records.values())r.part?.context?.setVisible(this.contextVisible);return this.contextVisible;}
 async tick(){
  const state=this.host(),e=state?.explorer,col=nativeOwner(e?.collision),sc=e&&rootScene(e),pose=state?.pose;
  if(!e?.playing||!pose||!sc||!col||!Number.isFinite(pose.x)||!Number.isFinite(pose.z)){this.reset();return;}
  for(const r of this.records.values()){
   if(r.row.id==='clock')syncHands(r.part,state);
   const d=dist(r.row,pose.x,pose.z), pin=this.pinned===r.row.id;
   if((r.part&&(r.part.sc!==sc||r.part.col!==col))||(r.job&&(r.job.sc!==sc||r.job.col!==col)))this.drop(r);
   if(!pin&&d>=r.row.unloadRadiusM){this.drop(r);continue;}
   if(!pin&&!r.part&&d>r.row.loadRadiusM)continue;
   const threshold=r.row.lodNearM||500,lod=pin||!r.row.farGeometry||d<(r.part?.lod==='near'?threshold*1.15:threshold)?'near':'far';
   if(r.job||r.part?.lod===lod||this.now()<r.retryAt)continue;
   const epoch=++r.epoch,abort=new AbortController();r.job={abort,epoch,sc,col};
   this.attach(r,sc,col,lod,epoch,abort.signal).catch(err=>{
     if(epoch===r.epoch){r.err=String(err?.message||err);r.retryAt=this.now()+30000;}
   }).finally(()=>{if(epoch===r.epoch)r.job=null;});
  }
 }
 async attach(r,sc,col,lod,epoch,signal){
  const row=r.row,asset=lod==='near'?row.geometry:row.farGeometry;
  const [b,sb]=await Promise.all([checkedData(asset,signal),checkedData(row.collision,signal)]);
  selfContainedGLB(b);
  this.loader??=(await import('/assets/GLTFLoader-6nDolQch.js')).GLTFLoader;
  const parts=await new this.loader().parseAsync(b,'');
  const obj=parts.scene;if(!obj)throw Error('No scene in '+row.id);
  try{
   const live=this.host()?.explorer;
   if(signal.aborted||epoch!==r.epoch||!live?.playing||nativeOwner(live.collision)!==col||rootScene(live)!==sc)return;
   const [x,z]=wgs(row.anchor),[sx,sz]=wgs(row.groundSample||row.anchor);
   const y=row.absoluteWorldY??(col.terrain?.heightAt?.(sx,sz)+row.groundOffset);
   if(!Number.isFinite(y)||Math.abs(y)>1200)throw Error('Signed city terrain height unavailable');
   const src=JSON.parse(new TextDecoder().decode(sb)),tile=nativeCollision(src,x,y,z);
   const key=H+row.id;
   const previous=r.part;
   if(col.tiles?.has(key)&&!previous)throw Error('Another owner already holds icon key');
   if(typeof col.addTile!=='function'||typeof col.removeTile!=='function')throw Error('Missing signed collision API');
   // Add mesh after collision is registered. A failed LOD swap retains previous owner.
   obj.name=H+row.id+':'+lod;obj.position.set(x,y,z);obj.updateMatrixWorld(true);
   obj.traverse(n=>{if(n.isMesh){
    if(/^COLLISION_/.test(n.name)){n.visible=false;return;}
    n.castShadow=true;n.receiveShadow=true;
   }});
   if(!previous)col.addTile(key,tile);
   try{sc.add(obj);}catch(err){if(!previous)col.removeTile(key);throw err;}
   const hands=[];if(row.id==='clock')obj.traverse(n=>{const m=/^HAND_(hour|minute)_[NSEW]$/.exec(n.name),axis=n.userData?.dial_outward_eus;if(m&&Array.isArray(axis)&&axis.length===3&&axis.every(Number.isFinite))hands.push({n,kind:m[1],q:n.quaternion.clone(),axis:n.position.clone().set(...axis).normalize()});});
   const p={hands,obj,sc,col,key,x,y,z,lod,triangles:tile.surfaces.length,solids:tile.buildings.length};r.part=p;r.err=null;
   if(previous){previous.context?.stop();dispose(previous.obj);}
   p.context=mountFrameContext(row,lod,obj,new this.loader(),()=>r.part===p&&rootScene(this.host()?.explorer||{})===sc&&nativeOwner(this.host()?.explorer?.collision)===col,dispose);p.context.setVisible(this.contextVisible);
  }finally{if(r.part?.obj!==obj)dispose(obj);}
 }
 drop(r){if(r.job){++r.epoch;r.job.abort.abort();r.job=null;}if(r.part){r.part.context?.stop();r.part.col.removeTile(r.part.key);dispose(r.part.obj);r.part=null;}
  r.err=null;r.retryAt=0;}
 reset(){for(const r of this.records.values())this.drop(r);}
 async awaitReady(id,ms=30000){
  const r=this.records.get(id);if(!r)throw Error('Unknown landmark');
  const end=this.now()+ms;while(this.now()<end){await this.tick();if(r.err)throw Error(r.err);if(r.part?.lod==='near')return r.part;
   await new Promise(ok=>setTimeout(ok,120));}throw Error('Full city landmark load timed out');
 }
}
