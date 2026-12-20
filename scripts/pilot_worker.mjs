// Reuse the published native assembler. No city geometry or worker source is checked in.
import {readFileSync,writeFileSync} from 'node:fs'
import {join} from 'node:path'
import {gunzipSync} from 'node:zlib'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {instances,pilots,wallsFor} from '../genesis/forest.mjs'

process.on('uncaughtException', error=>{
  // An engine stack can contain a multi-megabyte data URL. Keep CI diagnostics bounded.
  console.error(error.name, String(error.message).slice(0,400))
  process.exitCode=1
})
const root=process.argv[2]
const read=key=>readFileSync(join(root,key))
const hash=data=>createHash('sha256').update(data).digest('hex')
const url=s=>'data:text/javascript;base64,'+Buffer.from(s).toString('base64')
const WORKER='assets/tile.worker-CLVxuCzz.js'
const WORLD='assets/createCityWorld-BJFeWGPu.js'
const INDEX='assets/delivery-index-a4d5994c55cc8c8a117e94e3.js'
const check=(name,id)=>{
  const b=read(name)
  assert.equal(hash(b),id,'Review required for changed '+name)
  return b.toString()
}
assert.equal(hash(read('native/palm-lod2.glb')),'8d1dc36b59bc2f08dcc7e8b41477ece66df7ae7215a3fb26c498d7995846b5c5','ASCENSION envelope requires review')
const source=check(WORKER,'1360495bad231421a987e74412a8bc5cda9113d7d50190e9b532e6e7a4946e47')
const world=check(WORLD,'9c6e6eb521604f2f7e41b6908894bb9767ca7d8a6c78ae6fc53e3415b298ee69')
const delivery=check(INDEX,'29c1842133a3b0cfc6b80e9579b13d8204953966d9f37ff2e2c8ae32e0474191')
const replace=(s,a,b)=>{
  assert.equal(s.split(a).length,2,'Unknown worker ABI')
  return s.replace(a,()=>b)
}
globalThis.self={postMessage(){}}
globalThis.hoDelivery=await import(url(delivery))
const has=k=>Object.hasOwn(hoDelivery.publicAssets,'city/'+k)
const get=key=>{
  const [id,n]=hoDelivery.publicAssets['city/'+key]
  const buf=read('assets/public/'+id+'/city/'+key)
  assert.equal(buf.length,n)
  assert.equal(hash(buf),id)
  const raw=buf[0]===31&&buf[1]===139?gunzipSync(buf):buf
  return key==='terrain.bin.gz'?raw:JSON.parse(raw)
}
const binding='import{collisionDelivery as jc,publicAssets as Ir}from"./delivery-index-a4d5994c55cc8c8a117e94e3.js";'
async function load(s) {
  return import(url(replace(s,binding,'const {collisionDelivery:jc,publicAssets:Ir}=globalThis.hoDelivery;')+
    '\nexport {D4,aAe,sv,zf,Vd,d$,ase,yZ};'))
}
const api=await load(source)
const terrain=new api.D4(get('terrain-meta.bin.gz'),api.aAe(get('terrain.bin.gz')).data)
const masks=JSON.parse(read('city/massing-patches.json'))
assert.equal(masks.tileRevision,get('index.bin.gz').revision)
function input(key){
  const tile=get('tiles/'+key+'.bin.gz')
  assert.equal(tile.ix+'_'+tile.iz,key)
  const street=has('streets/'+key+'.json')?get('streets/'+key+'.json'):null
  const style=tile.b.length?get('styles/'+key+'.bin.gz'):null
  const life=has('life/'+key+'.bin.gz')?get('life/'+key+'.bin.gz').plans:[]
  return {tile,street,style,life}
}
function solidLayer(key) {
  // Read neighbours only through the unmodified building pass. No rule generation outside the pilots.
  const {tile,street,style,life}=input(key)
  const patch=masks.tiles[key]
  const ctx=api.d$({tile,terrain,facades:true,tileSize:1000,lod:'near',styleJson:style,
    streetSidecar:street,lifePlans:life,activeRoadOwners:[],keepOutRings:[],siteWells:[],
    lampFreeRings:[],seamStreets:[],landingStreets:[],tunnelCuts:[],compoundGates:[],compoundWalls:[],
    roadKeepOut:[],parkFreeRings:[],dressingFree:[],tunnelStreets:[],clearStreets:[],
    massingPatch:patch?{skip:new Set(patch.s),heights:new Map()}:null})
  api.ase(ctx,api.yZ)
  return {tile,street,solids:ctx.colliders.buildings}
}
function haloFor(key) {
  const [ix,iz]=key.split('_').map(Number),ox=ix*1000,oz=iz*1000
  const walls=[],roads=[],water=[],own=[]
  function close(r){
    return ![r.every(p=>p[0]<ox-135),r.every(p=>p[0]>ox+1135),
      r.every(p=>p[1]<oz-135),r.every(p=>p[1]>oz+1135)].some(Boolean)
  }
  for(let i=ix-1;i<=ix+1;i++)for(let j=iz-1;j<=iz+1;j++){
    const owner=i+'_'+j
    if(!has('tiles/'+owner+'.bin.gz'))continue
    const {tile,street,solids}=solidLayer(owner)
    const point=(x,z)=>[i*1000+x/10,j*1000+z/10]
    const ring=a=>Array.from({length:a.length/2},(_,n)=>point(a[n*2],a[n*2+1]))
    if(key===owner)own.push(...solids)
    else for(const o of solids)if(close(o.ring))walls.push(o)
    for(const poly of [...tile.w,...tile.a.filter(a=>a[0]===1).map(a=>[a[2]])]){
      const rings=poly.map(ring)
      if(close(rings[0]))water.push(rings)
    }
    for(const [row,road] of tile.r.entries()){
      const [,width,,x,z,,u,v]=road
      const a=point(x,z),b=point(u,v)
      const bike=street?.rp?.[row*9+4]||0
      if(close([a,b]))roads.push([a,b,width/20+bike/10])
    }
  }
  return {halo:{walls,roads,water},own}
}

const halos={},owners={}
for(const key of pilots){
  const {halo,own}=haloFor(key)
  halos[key]=halo;owners[key]=own
}
const solver=readFileSync(new URL('../genesis/forest.mjs',import.meta.url),'utf8').replaceAll('export ','')
const hook='const Et={broad:new Float32Array(U.broad)'
const add=`if(hoForest.context[e.tileKey]){
  const receipt=hoForest.fit(e,U,zf,Vd,hoForest.context[e.tileKey],
    (x,z,r,top,canopy)=>h(x,z,r)||me(x,z,r)||ie(x,z,r)||f(x,z,r)||
      v(x,z)||d0(x,z)||Is(x,z,y)||De(x,z)||u?.(x,z)||nt(x,z)||R(x,z,r)||d?.(x,z)||
      S(x,z,r)||F(x,z)||fs(x,z)||us(x,z)||W(x,z,r)||D?.(x,z,r)||q.inside(x,z)||
      hs(I,x,z,top,canopy+.4));
  if(globalThis.__hoForestReport) globalThis.__hoForestReport(receipt);
  else console.info('[8815 pilot]',JSON.stringify(receipt));
}`
const extra=`const hoForest=(()=>{\n${solver}\nreturn {fit:fitNear,context:${JSON.stringify(halos)}}})()\n`
const patched=extra+replace(source,hook,add+hook)
const candidate=await load(patched)
const receipts=[]
globalThis.__hoForestReport=r=>receipts.push(r)
function run(mod,key,lod='near') {
  const {tile,street,style,life}=input(key)
  const rails=[]
  const result=mod.sv(tile,lod,terrain,true,1000,undefined,[],false,style,[],undefined,null,street,
    false,[],[],[],[],[],[],[],life,[],[],[],rails)
  return {result,rails}
}
function compare({result,rails}){
  const {trees,colliders,stats,...geometry}=result
  const {trunks,...solids}=colliders||{}
  const invariant=hash(JSON.stringify([geometry,solids,rails],(_,v)=>ArrayBuffer.isView(v)?hash(v):v))
  return {invariant,trees,trunks}
}
function validate(result,key) {
  const trees=instances(result.trees,api.zf,api.Vd)
  const local=wallsFor(owners[key]),neighbours=wallsFor(halos[key].walls)
  const counts={trees:trees.length,trunk:0,crown:0,across:0}
  assert.equal(trees.length,result.colliders.trunks.length)
  for(const [i,t] of trees.entries()){
    const own=local(t),other=neighbours(t)
    if(own==='trunk'||other==='trunk'){counts.trunk++;if(other==='trunk')counts.across++}
    else if(own||other)counts.crown++
    const trunk=result.colliders.trunks[i]
    for(const [a,expected] of [[0,t.x],[1,t.z]]){
      const centre=trunk.ring.reduce((sum,p)=>sum+p[a],0)/trunk.ring.length
      assert.ok(Math.abs(centre-expected)<.002,'native trunk is detached')
    }
    assert.ok(Math.abs(trunk.base+.3-t.y)<.002)
  }
  return counts
}
const samples=[]
for(const key of [...pilots,'-4_0']){
  const before=run(api,key),after=run(candidate,key)
  const a=compare(before),b=compare(after)
  assert.equal(a.invariant,b.invariant,'changed unrelated geometry or colliders')
  if(!pilots.includes(key)){
    assert.deepEqual(a,b,'control tile drift')
    continue
  }
  assert.deepEqual(after.result.colliders.buildings.slice(0,owners[key].length),owners[key])
  const from=validate(before.result,key),to=validate(after.result,key)
  assert.equal(from.trees,to.trees)
  assert.equal(receipts.at(-1).count,from.trees)
  assert.equal(receipts.at(-1).unresolved,0)
  for(const [name,buffer] of Object.entries(a.trees)){
    const next=b.trees[name]
    assert.equal(buffer.length,next.length)
    for(let j=0;j<buffer.length;j++){
      if(!name.endsWith('Color') && j%16>=12 && j%16<=14)continue
      assert.equal(next[j],buffer[j],'rotation, scale or colour drift')
    }
  }
  const second=compare(run(candidate,key))
  assert.deepEqual(second,b,'nondeterministic native output')
  for(const lod of ['mid','far']){
    assert.deepEqual(compare(run(api,key,lod)),compare(run(candidate,key,lod)),'non-near drift')
  }
  samples.push({key,from,to,repair:receipts.at(-1),invariant:a.invariant})
}
assert.equal(receipts.length,6)
const report={schema:'hainan.8815.forest-pilot.v1',mode:'offline native worker A/B',revision:masks.tileRevision,
  scope:pilots,control:'-4_0',source:hash(source),worker:hash(patched),samples}
console.log(JSON.stringify(report,null,2))
if(process.argv[3]==='--stage'){
  assert.ok(samples.every(s=>s.to.trunk===0&&s.to.crown===0&&s.from.trunk>0&&s.from.trees===s.to.trees),'review unresolved pilot defects')
  const file='tile.spatial-'+hash(patched).slice(0,16)+'.js'
  const path='"tile.worker-CLVxuCzz.js"'
  const choice='(new URLSearchParams(location.search).get("spatial")==="1"?'+JSON.stringify(file)+':'+path+')'
  const branch=replace(world,path,choice)
  writeFileSync(join(root,'assets',file),patched,{flag:'wx'})
  writeFileSync(join(root,WORLD),branch)
  writeFileSync(join(root,'__genesis/forest-report.json'),JSON.stringify(report),{flag:'wx'})
}
