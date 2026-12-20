// Offline replay of the native near-LOD assembler. No worker code distributed.
import {writeFileSync,readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {gunzipSync} from 'node:zlib'
import assert from 'node:assert/strict'
import {spawnSync} from 'node:child_process'
import {homedir} from 'node:os'
const [A,B,file]=process.argv.slice(2),sha=b=>createHash('sha256').update(b).digest('hex')
const pilots={fucheng:'-4_3',haidian:'-6_-4',century:'-8_-3'}
const mod=s=>'data:text/javascript;base64,'+Buffer.from(s).toString('base64')
globalThis.self={postMessage(){}}
async function side(origin,branch){
 const begin=performance.now(),mem0=process.memoryUsage()
 const trace=globalThis.__nativeTrace={rows:new Map()}

 assert.match(origin,/^http:\/\/(127\.0\.0\.1|localhost):\d+$/)
 const read=async k=>{
  const r=await fetch(origin+'/'+k,{redirect:'error'})
  if(!r.ok)throw Error(r.status+' '+k)
  return Buffer.from(await r.arrayBuffer())
 }
 const source=(await read('assets/tile.worker-CLVxuCzz.js')).toString()
 const bind=/import\{collisionDelivery as jc,publicAssets as Ir\}from"\.\/(delivery-index-[0-9a-f]+\.js)";/
 const [,name]=source.match(bind)||[]
 assert(name,'native worker binding changed')
 const delivery=(await read('assets/'+name)).toString()
 globalThis.hoDelivery=await import(mod(delivery))
 const has=key=>!!hoDelivery.publicAssets['city/'+key]
 const get=async key=>{
  const [id,bytes]=hoDelivery.publicAssets['city/'+key]
  const b=await read('assets/public/'+id+'/city/'+key)
  assert.equal(b.length,bytes,key);assert.equal(sha(b),id,key)
  const raw=b[0]===31&&b[1]===139?gunzipSync(b):b
  return key==='terrain.bin.gz'?raw:JSON.parse(raw)
 }
 const once=(s,k,extra)=>{assert.equal(s.split(k).length,2,'worker ABI changed '+k);return s.replace(k,()=>extra)}
 const hook1='const ye=f.surfaces?.length??re;if(U.park)'
 const hook2='return pre(v,P,Re),Re'
 let patched=once(source,hook1,'globalThis.__nativeTrace.rows.set(U.row,[hoRailFirst,y.idx.length]);'+hook1)
 patched=once(patched,hook2,'globalThis.__nativeTrace.base=P.firstGroundOverlay;globalThis.__nativeTrace.total=Re.ground.index.length;'+hook2)
 patched=once(patched,'gS(y,e.firstGroundOverlay,e.lastNaturalGround,o,d);','(globalThis.__nativeTrace.oldSize=y.idx.length,gS(y,e.firstGroundOverlay,e.lastNaturalGround,o,d),globalThis.__nativeTrace.shift=y.idx.length-globalThis.__nativeTrace.oldSize);')
 patched=once(patched,'for(let b=0;b<o;b+=3){const I=p,B=c[b]', 'for(let b=0;b<o;b+=3){if(b===e)globalThis.__nativeTrace.finalBase=p;const I=p,B=c[b]')
 const api=await import(mod(patched.replace(bind,'const {collisionDelivery:jc,publicAssets:Ir}=globalThis.hoDelivery;')+'\nexport {D4,aAe,sv,XC};'))
 const terrain=new api.D4(await get('terrain-meta.bin.gz'),api.aAe(await get('terrain.bin.gz')).data)
 const known=new Set((await get('index.bin.gz')).tiles.map(([x,z])=>x+'_'+z)),cache=new Map()
 async function input(key){
  if(cache.has(key))return cache.get(key)
  const [tile,street]=await Promise.all([get('tiles/'+key+'.bin.gz'),has('streets/'+key+'.json')?get('streets/'+key+'.json'):null])
  const rows=tile.r.map((r,row)=>{
   assert.equal(r.length,9,'nonlinear native row')
   const [code,w,flags,x,z,h,X,Z,H]=r,way=street?.ri[row],tags=atlas.get(way),yes=k=>!['no','false','0',''].includes(String(tags?.[k]??'no').toLowerCase())
   const kind=!tags?'unknown':yes('bridge')?'bridge':yes('tunnel')?'tunnel':'ground'
   const layer=Number(tags?.layer??(kind==='bridge'?1:kind==='tunnel'?-1:0))
   const point=(u,v)=>[tile.ix*1000+u/10,tile.iz*1000+v/10]
   return {row,key,code,w:w/10,flags,way,kind,layer,ends:[point(x,z),point(X,Z)]}
  })
  cache.set(key,{tile,street,rows})
  return cache.get(key)
 }
 const snapped=new Set(),results={},times=[],mem=[],endpoints=new Map(),probes=new Map(),joins=[]
 for(const [name,key] of Object.entries(pilots)){
  const {rows,tile}=await input(key)
  const adjacent=[]
  for(let dx=-1;dx<=1;dx++)for(let dz=-1;dz<=1;dz++){
   const k=(tile.ix+dx)+'_'+(tile.iz+dz)
   if(known.has(k))adjacent.push(...(await input(k)).rows)
  }
  for(const a of rows)for(const b of adjacent){
   if(a.kind==='unknown'||a.kind!==b.kind||a.layer!==b.layer||a.key===b.key&&a.row>=b.row)continue
   for(const [i,[x,z]] of a.ends.entries())for(const [j,[u,v]] of b.ends.entries()){
    const d=Math.hypot(x-u,z-v)
    if(d>.25)continue
    const id=(a,i)=>a.key+':'+a.row+':'+i
    joins.push({name,kind:a.kind,crossWay:a.way!==b.way,crossTile:a.key!==b.key,a:id(a,i),b:id(b,j),d})
    for(const [r,k] of [[a,i],[b,j]]){
     if(!probes.has(r.key))probes.set(r.key,new Map())
     probes.get(r.key).set(id(r,k),[r.row,...r.ends[k]])
    }
   }
  }
 }
 async function run(key,name){
  const {tile,street,rows}=await input(key)
  const opt=k=>has(k)?get(k):null
  const [style,life]=await Promise.all([opt('styles/'+key+'.bin.gz'),opt('life/'+key+'.bin.gz')])
  trace.rows.clear();trace.shift=0;trace.finalBase=null
  const rails=[],t=performance.now(),result=api.sv(tile,'near',terrain,true,1000,undefined,[],false,style,[],undefined,null,street,false,[],[],[],[],[],[],[],life?.plans||[],[],[],[],rails)
  const elapsed=performance.now()-t
  mem.push(process.memoryUsage());times.push({key,ms:elapsed})
  const {position:p,index:idx,layer:lay}=result.ground
  assert.equal(trace.total,idx.length,'post clipping reordered material ranges')
  for(const rr of trace.rows.values()){rr[0]+=trace.shift;rr[1]+=trace.shift}
  trace.base=trace.finalBase??(trace.base+trace.shift)
  const sample=(start,end,x,z,test=()=>true,idx=result.ground.index)=>{
   let hit=-Infinity
   for(let n=start;n<end;n+=3){
    const i=3*idx[n],j=3*idx[n+1],k=3*idx[n+2]
    const ax=p[i],az=p[i+2],u=p[j]-ax,v=p[j+2]-az,q=p[k]-ax,w=p[k+2]-az,d=u*w-v*q
    if(Math.abs(d)<1e-10)continue
    const a=((x-ax)*w-(z-az)*q)/d,b=((z-az)*u-(x-ax)*v)/d
    if(a>=-1e-5&&b>=-1e-5&&a+b<=1.00001&&test(lay[idx[n]]))hit=Math.max(hit,p[i+1]+a*(p[j+1]-p[i+1])+b*(p[k+1]-p[i+1]))
   }
   return Number.isFinite(hit)?hit:null
  }
  // Horizontal coordinates are Float32 at up to 9 km. A strict barycentric
  // test loses valid vertices on both sides of a seam. Expose this subset.
  function nearEdge(rr,x,z){
   let best=.001,y=null
   for(let n=rr[0];n<rr[1];n+=3){
    for(let j=0;j<3;j++){
     const a=3*idx[n+j],b=3*idx[n+(j+1)%3],u=p[b]-p[a],v=p[b+2]-p[a+2]
     const t=Math.max(0,Math.min(1,((x-p[a])*u+(z-p[a+2])*v)/(u*u+v*v||1)))
     const d=Math.hypot(p[a]+u*t-x,p[a+2]+v*t-z)
     if(d<=best){best=d;y=p[a+1]+t*(p[b+1]-p[a+1])}
    }
   }
   return y
  }
  for(const [id,[row,x,z]] of probes.get(key)||[]){
   const rr=trace.rows.get(row)
   if(rr){
    let y=sample(...rr,x,z)
    if(y===null){y=nearEdge(rr,x,z);if(y!==null)snapped.add(id)}
    endpoints.set(id,y)
   }
  }
  if(!name)return
  const c=result.colliders
  const engine=new api.XC({spawn:[0,0],tileSize:1000,extent:{minX:-Infinity,minZ:-Infinity,maxX:Infinity,maxZ:Infinity}},terrain)
  engine.addTile(key,c)
  const grassAt=n=>Math.floor(lay[idx[n]])===1||Math.floor(lay[idx[n+1]])===1||Math.floor(lay[idx[n+2]])===1
  let mixedGrassTriangles=0
  const bins=new Map(),bin=(x,z)=>Math.floor(x/12)*1e6+Math.floor(z/12),material={}
  for(let n=0;n<idx.length;n+=3){
   const layer=Math.floor(lay[idx[n]]),base=n<trace.base
   material[layer]=(material[layer]||0)+1
   if(!base&&!grassAt(n))continue
   if(grassAt(n)&&!(layer===1&&Math.floor(lay[idx[n+1]])===1&&Math.floor(lay[idx[n+2]])===1))mixedGrassTriangles++
   const i=3*idx[n],j=3*idx[n+1],k=3*idx[n+2]
   const x=[p[i],p[j],p[k]],z=[p[i+2],p[j+2],p[k+2]]
   for(let a=Math.floor(Math.min(...x)/12);a<=Math.floor(Math.max(...x)/12);a++)
   for(let b=Math.floor(Math.min(...z)/12);b<=Math.floor(Math.max(...z)/12);b++){
    const h=a*1e6+b
    if(!bins.has(h))bins.set(h,[])
    bins.get(h).push(n)
   }
  }
  const stationRow={fucheng:25,haidian:202,century:277}[name]
  const selected=rows[stationRow], span=trace.rows.get(stationRow)
  const [[x0,z0],[x1,z1]]=selected.ends,dx=x1-x0,dz=z1-z0,L=Math.hypot(dx,dz)
  function ordinate(t,lateral){
    const x=x0+dx*t-lateral*dz/L,z=z0+dz*t+lateral*dx/L
    const road=sample(...span,x,z)
    let soil=null
    for(const n of bins.get(bin(x,z))||[]){
      if(n>=trace.base)continue
      const h=sample(n,n+3,x,z)
      if(h!==null)soil=soil===null?h:Math.max(soil,h)
    }
    return [soil,road,engine.heightAt(x,z,road??undefined),terrain.heightAt(x,z)]
  }
  const section={row:stationRow,way:selected.way,ends:selected.ends,width:selected.w,
    fields:['distance','soil mesh','carriageway mesh','collision','height field'],
    longitudinal:Array.from({length:121},(_,i)=>[L*i/120,...ordinate(i/120,0)]),
    transverse:Array.from({length:121},(_,i)=>[(i-60)*.15,...ordinate(.5,(i-60)*.15)])}
  const byKind={},issues=[],contactIssues=[]
  for(const r of rows){
   const rr=trace.rows.get(r.row)
   const s=byKind[r.kind]??={rows:0,noRoadMeshRows:0,samples:0,roadHits:0,asphaltHits:0,terrainHits:0,noTerrain:0,grassUnder:0,grassAbove:0,terrainAbove:0,clearanceOver50cm:0,contactSamples:0,collisionOver5cm:0,footOver5cm:0,minClearance:null,maxClearance:null,maxCollisionError:null,maxFootError:null}
   s.rows++
   if(!rr||rr[0]===rr[1]){s.noRoadMeshRows++;continue}
   const [[x,z],[X,Z]]=r.ends,dx=X-x,dz=Z-z,L=Math.hypot(dx,dz),N=Math.max(1,Math.ceil(L/2))
   if(!L)continue
   for(let step=0;step<N;step++)for(let lane of [-.4,0,.4]){
    const t=(step+.5)/N,a=x+dx*t-lane*r.w*dz/L,b=z+dz*t+lane*r.w*dx/L
    s.samples++
    const y=sample(...rr,a,b)
    if(y===null)continue
    s.roadHits++
    if(sample(...rr,a,b,l=>Math.floor(l)===2)!==null)s.asphaltHits++
    let base=-Infinity,grass=-Infinity
    for(const n of bins.get(bin(a,b))||[]){
     const q=sample(n,n+3,a,b)
     if(q===null)continue
     if(n<trace.base)base=Math.max(base,q)
     if(grassAt(n))grass=Math.max(grass,q)
    }
    if(Number.isFinite(base)){
     s.terrainHits++
     s.minClearance=Math.min(s.minClearance??Infinity,y-base);s.maxClearance=Math.max(s.maxClearance??-Infinity,y-base)
     if(base>y+.005)s.terrainAbove++
     if(y>base+.50)s.clearanceOver50cm++
    }else s.noTerrain++
    if(Number.isFinite(grass))s.grassUnder++
    if(grass>y+.005)s.grassAbove++
    const collision=engine.heightAt(a,b,y),foot=engine.footHeightAt(a,b,y)
    if(Number.isFinite(collision)&&Number.isFinite(foot)){
     s.contactSamples++
     const ce=Math.abs(collision-y),fe=Math.abs(foot-y)
     s.maxCollisionError=Math.max(s.maxCollisionError??0,ce);s.maxFootError=Math.max(s.maxFootError??0,fe)
     if(ce>.05)s.collisionOver5cm++
     if(ce>.05||fe>.05)contactIssues.push({row:r.row,way:r.way,kind:r.kind,a,b,y,base,grass,collision,foot,absError:Math.max(ce,fe)})
     if(fe>.05)s.footOver5cm++
    }
    if(issues.length<12&&(grass>y+.005||base>y+.005||y-base>.5&&Number.isFinite(base)))issues.push({row:r.row,way:r.way,kind:r.kind,a,b,y,base,grass,collision,foot})
   }
  }
  results[name]={key,section,mixedGrassTriangles,contactIssues:contactIssues.sort((i,j)=>j.absError-i.absError).slice(0,8),ms:elapsed,groundSHA256:sha(p),indexSHA256:sha(idx),collisionSHA256:sha(JSON.stringify([c.roads,c.surfaces,c.decks])),triangles:idx.length/3,baseTriangles:trace.base/3,material,roadColliders:c.roads.length,surfaceColliders:c.surfaces?.length||0,trunks:c.trunks?.length||0,rails:rails.length,byKind,issues}
  console.error(branch,name,Math.round(elapsed),'ms',JSON.stringify(byKind.ground))
 }
 for(const [name,key] of Object.entries(pilots))await run(key,name)
 for(const key of probes.keys())if(!Object.values(pilots).includes(key))await run(key)
 for(const [name,s] of Object.entries(results)){
  const stats=list=>{
   const pairs=list.map(q=>({...q,x:endpoints.get(q.a),y:endpoints.get(q.b)})).filter(q=>Number.isFinite(q.x)&&Number.isFinite(q.y)).map(q=>({...q,deltaM:Math.abs(q.x-q.y)})).sort((a,b)=>b.deltaM-a.deltaM)
   return {usingNearestWithin1mm:pairs.filter(q=>snapped.has(q.a)||snapped.has(q.b)).length,candidates:list.length,hits:pairs.length,missing:list.length-pairs.length,max:pairs[0]?.deltaM??null,over5cm:pairs.filter(q=>q.deltaM>.05).length,worst:pairs.slice(0,4)}
  }
  const f=joins.filter(q=>q.name===name)
  s.crossTile=stats(f.filter(q=>q.crossTile));s.crossWay=stats(f.filter(q=>q.crossWay))
 }
 return {origin,workerSHA256:sha(source),deliverySHA256:sha(delivery),regions:results,times,mem0,maxObservedRss:Math.max(...mem.map(m=>m.rss)),maxObservedHeap:Math.max(...mem.map(m=>m.heapUsed)),elapsedMs:performance.now()-begin,hoRoadStats:globalThis.hoRoadStats?.()??null}
}
const atlas=new Map()
async function main(){
 const root=process.argv[5]||process.env.HAIKOU_ATLAS||homedir()+'/Downloads/Haikou-ANG-45c7bf0-local/atlas/data/haikou'
 const child=process.env.ROAD_AB_CHILD
 if(child){assert.ok(['A','B'].includes(child))
 const audit=JSON.parse(readFileSync(root+'/reality3/roads/audit.json'))
 for(const part of ['meilan','longhua','qiongshan','xiuying']){
  const k='roads/osm/'+part+'.geojson.gz',b=readFileSync(root+'/'+k)
  assert.equal(sha(b),audit.inputs[k],k)
  for(const f of JSON.parse(gunzipSync(b)).features)atlas.set('osm:'+f.id,f.properties.tags)
 }
 const outcome=await side(child==='A'?A:B,child)
 process.stdout.write(JSON.stringify(outcome));return
 }
 const report={scope:'Node replay of near sv with direct tile, street, style and life sidecars, default optional arrays. Read-only seam neighbors. Excludes client post-processing, road fixes loaded outside sv, world overrides, traffic, GPU and direct tyre contact.',method:'Road row-specific carriageway triangle ranges in Vae, natural terrain emitted first in dre, grass floor(layer)=1, asphalt floor(layer)=2. Barycentric evaluation of final ground arrays at <=2m spacing, center and +/-40% width, unweighted per-row counts. Terrain/grass intrusion >5mm. Clearance >50cm is a candidate only, no bridge/tunnel failure inference. XC.heightAt/footHeightAt evaluated at mesh height per owner. Endpoints same structure/layer, XY <=25cm, each evaluated on own road mesh. Endpoint samples missed by barycentric tests use nearest point on own triangle edges within 1mm, counted separately. Grass includes any triangle with at least one grass vertex, a conservative possible overlap rather than actual shader colours. Each arm runs in a fresh Node process. RSS and heap are sampled after sv assembly of each tile, including halo. Not GPU memory.'}
 for(const key of ['A','B']){
  const run=spawnSync(process.execPath,process.argv.slice(1),{env:{...process.env,ROAD_AB_CHILD:key},encoding:'utf8',maxBuffer:8388608,stdio:['ignore','pipe','inherit']})
  assert.equal(run.status,0,'worker replay '+key+' failed')
  report[key]=JSON.parse(run.stdout)

 }
 if(A===B)for(const name in pilots)for(const k of ['groundSHA256','indexSHA256','collisionSHA256','byKind','crossTile','crossWay'])assert.deepEqual(report.A.regions[name][k],report.B.regions[name][k])
 assert.equal(report.A.deliverySHA256,report.B.deliverySHA256,'A/B delivery mismatch')
 for(const phase of [report.A,report.B])for(const r of Object.values(phase.regions))assert.ok(r.byKind.ground.roadHits>r.byKind.ground.samples*.95,'insufficient mesh coverage')
 writeFileSync(file,JSON.stringify(report,null,2))
}
main().catch(err=>{console.error(err.name,String(err.message).slice(0,300),String(err.stack).split('\n').filter(a=>a.includes('file://')).map(a=>a.slice(0,250)).slice(0,3));process.exitCode=1})
