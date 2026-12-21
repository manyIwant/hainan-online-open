// Project Icons original adapter. Local X east, Y up, Z south. No runtime code bundled.
export const PIN='df3303200f4c205958c9883e26f1c33273dfeba843c2171db4fe868f6e52f7c8';
export const origin=Object.freeze([110.39199951510668,20.029393510835042]);
const D=6378137*Math.PI/180, E=D*Math.cos(origin[1]*Math.PI/180);
const num=n=>typeof n==='number'&&Number.isFinite(n);
export function wgs([lon,lat]){
 if(!num(lon)||!num(lat)||lon<109||lon>111.5||lat<19||lat>21)throw Error('Invalid regional WGS84 anchor');
 return [(lon-origin[0])*E,(origin[1]-lat)*D];
}
export const lonlat=([x,z])=>[origin[0]+x/E,origin[1]-z/D];
export function worldBounds(r){const [x,z]=wgs(r.anchor);return [x,z,r.loadRadiusM,r.unloadRadiusM];}
export function dist(r,x,z){const [cx,cz]=wgs(r.anchor);return Math.hypot(x-cx,z-cz);}
export function nativeCollision(side,x,y,z){
 const bounded=(n,lim=4000)=>num(n)&&Math.abs(n)<=lim;
 if(![x,y,z].every(num)||side.schema!=='hainan.icons.local-collision.v1'||!Array.isArray(side.surfaces)||!Array.isArray(side.solids)||side.surfaces.length>100000||side.solids.length>3000)throw Error('Invalid collision document');
 const surfaces=side.surfaces.map((tri,i)=>{
  if(!Array.isArray(tri)||tri.length!==3||tri.some(p=>!Array.isArray(p)||p.length!==3||!p.every(a=>bounded(a))))throw Error('Invalid local triangle '+i);
  const a=tri[0],b=tri[1],c=tri[2];
  if(Math.abs((b[0]-a[0])*(c[2]-a[2])-(b[2]-a[2])*(c[0]-a[0]))<1e-9)throw Error('Degenerate support triangle '+i);
  // Host ABI uses [x,z,height], NOT Three.js [x,y,z].
  return tri.map(p=>[x+p[0],z+p[2],y+p[1]]);
 });
 const buildings=side.solids.map((s,i)=>{
  if(!Array.isArray(s.ring)||s.ring.length<3||s.ring.length>1000||!bounded(s.base)||!bounded(s.height)||s.height<=s.base||s.ring.some(p=>!Array.isArray(p)||p.length!==2||!p.every(v=>bounded(v))))throw Error('Invalid solid '+i);
  return {ring:s.ring.map(p=>[x+p[0],z+p[1]]),base:y+s.base,height:y+s.height};
 });
 return {surfaces,buildings,water:[],decks:[],spawnLines:[]};
}
export function validCatalog(m){
 if(m.schema!=='hainan.project-icons.v1'||!Array.isArray(m.icons)||m.icons.length!==3||new Set(m.icons.map(i=>i.id)).size!==3)throw Error('Expected three independently addressable landmarks');
 for(const r of m.icons){
  if(!['bridge','clock','sky'].includes(r.id)||!r.name)throw Error('Unknown landmark');
  wgs(r.anchor);
  if(!(num(r.groundOffset)&&num(r.loadRadiusM)&&num(r.unloadRadiusM)&&r.loadRadiusM>10&&r.loadRadiusM<5000&&r.unloadRadiusM>r.loadRadiusM))throw Error('Bad lifecycle limits');
  for(const descriptor of [r.geometry,r.collision,...(r.farGeometry?[r.farGeometry]:[])]){
   if(!descriptor?.url?.startsWith('/__icons/'+r.id+'/')||descriptor.url.includes('..')||!/^\/[a-zA-Z0-9_./-]+$/.test(descriptor.url)||!/^[a-f0-9]{64}$/.test(descriptor.sha256))throw Error('Invalid content-pinned route for '+r.id);
  }
  if(!Array.isArray(r.shots)||r.shots.length<8||new Set(r.shots.map(s=>s.id)).size!==r.shots.length)throw Error('Missing camera presets');
  for(const s of r.shots){
   for(const a of [s.eye,s.target,s.endEye,s.endTarget])if(!Array.isArray(a)||a.length!==3||a.some(n=>!num(n)||Math.abs(n)>5000))throw Error('Invalid camera coordinates');
   if(!(s.fov>=20&&s.fov<=95&&s.duration>=2&&s.duration<=40&&num(s.hour)))throw Error('Invalid lens/time');
  }
 }
 return m;
}
export const ease=u=>u*u*(3-2*u);
export function interpolateShot(s,t,portrait){
 const u=ease(Math.max(0, Math.min(1,t/s.duration)));
 const blend=(a,b)=>a.map((v,i)=>v+(b[i]-v)*u);
 const a=(portrait&&s.portrait)||s;
 return {eye:blend(a.eye,a.endEye),target:blend(a.target,a.endTarget),fov:a.fov};
}
export function geoShot(shot,anchor){
 const [x,z]=wgs(anchor),eye=shot.eye,target=shot.target,dx=target[0]-eye[0],dz=target[2]-eye[2],dy=target[1]-eye[1];
 return {eyeLonLat:lonlat([x+eye[0],z+eye[2]]),targetLonLat:lonlat([x+target[0],z+target[2]]),eyeHeightAboveAnchorM:eye[1],northBearingDeg:(Math.atan2(dx,-dz)*180/Math.PI+360)%360,pitchDeg:Math.atan2(dy,Math.hypot(dx,dz))*180/Math.PI,verticalFovDeg:shot.fov,
 fullFrameEquivalentFocalMm:12/Math.tan(shot.fov*Math.PI/360)};
}
export async function checkedData(d, signal){
 const r=await fetch(d.url,{mode:'same-origin',credentials:'same-origin',redirect:'error',signal});
 if(!r.ok)throw Error('Missing '+d.url+' ('+r.status+')');
 const b=await r.arrayBuffer(),sum=new Uint8Array(await crypto.subtle.digest('SHA-256',b)),hex=Array.from(sum,x=>x.toString(16).padStart(2,'0')).join('');
 if(hex!==d.sha256)throw Error('SHA mismatch: '+d.url);
 return b;
}
export function selfContainedGLB(b) {
 const v=new DataView(b);
 if(v.byteLength<20||v.getUint32(0,true)!==0x46546c67||v.getUint32(4,true)!==2||v.getUint32(8,true)!==b.byteLength||v.getUint32(16,true)!==0x4e4f534a)throw Error('Invalid GLB container');
 const len=v.getUint32(12,true);if(len+20>b.byteLength)throw Error('Invalid GLB JSON chunk');
 const j=JSON.parse(new TextDecoder().decode(new Uint8Array(b,20,len)));
 if([...(j.buffers||[]),...(j.images||[])].some(r=>r.uri))throw Error('External GLB dependency not permitted');
 return j;
}
