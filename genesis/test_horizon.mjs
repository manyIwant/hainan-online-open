import {test} from 'node:test'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'
import {spawnSync} from 'node:child_process'
import {fileURLToPath} from 'node:url'

import {roadGraph, predict, rankDemand, installHorizon, REVISION} from './horizon.mjs'

const origin = {lon:110.39199951510668,lat:20.029393510835042}
const actor = {x:-3500,z:3500}
const motion = {source:'actor',speed:20,vx:20,vz:0,leadSeconds:6,latency:0.9}
function road(x,z,x2,z2,osmId,direction='both',allowed=true) {
  return {osmId,points:[[x,z],[x2,z2]],motor:{allowed,direction},width:12}
}
const roads = [
  road(-3570,3500,-3480,3500,4), road(-3480,3500,-3440,3500,4),
  road(-3440,3500,-3050,3500,4), road(-3480,3500,-3480,3100,8,'forward')
]
const graph=roadGraph(roads)
const plan=predict(graph,actor,motion)

test('forward, alternate turn, legal directions, no inferred crossing or deck',()=>{
  assert.equal(plan.basis,'road')
  assert.deepEqual(plan.targets,[{x:-3175,z:3500},{x:-3480,z:3195}])
  const blocked=roadGraph([
    roads[0], {...roads[3],bridge:true}, {...roads[3],tunnel:true},
    road(-3480,3500,-3480,3100,1,'backward'),road(-3480,3500,-3480,3100,1,'both',false),
    road(-3480,3400,-3480,3600,1),{...roads[3],heights:[8,8]},
  ])
  assert.deepEqual(predict(blocked,actor,motion).targets,[plan.targets[0]])
  assert.equal(predict(graph,actor,{...motion,speed:0}),null)
  assert.equal(predict(graph,actor,{...motion,vx:NaN}),null)
  assert.equal(predict(graph,actor,{...motion,speed:90}),null)
  assert.equal(predict(graph,actor,{...motion,speed:50}).distance,420)
  assert.equal(predict(roadGraph([]),actor,motion).basis,'motion')
  assert.equal(predict(roadGraph([roads[3]]),{x:-3480,z:3300},{...motion,vx:0,vz:20}).basis,'motion')
  assert.equal(predict(graph,actor,{...motion,vx:-20}).targets[0].x,-3825)
})

function row(ix,iz,cls,lod,distance) {
  return Object.freeze({ix,iz,key:ix+'_'+iz,cls,lod,distance})
}
const demand=Object.freeze([
  row(-4,3,'collision','near',-1000),row(-3,3,'predicted','near',700),
  row(-5,3,'view-near','near',800),row(-6,3,'view-far','far',1750),
  row(-2,3,'view-far','far',1900),row(-8,3,'view-mid','mid',3100)
])
const tiles=()=>new Map(demand.map(r=>[r.key,{lod:null,pending:null}]))
test('same priority classes, rank slots, demand, LODs and untouched native cache',()=>{
  const before=JSON.stringify(demand)
  const output=rankDemand(demand,tiles(),actor,plan)
  assert.deepEqual(output.advanced,[{key:'-2_3',lod:'far',by:1}])
  assert.equal(output.demand[3].key,'-2_3')
  for (const k of [0,1,2,5]) assert.equal(output.demand[k],demand[k])
  assert.deepEqual(output.demand.map(r=>r.distance), demand.map(r=>r.distance))
  assert.deepEqual(output.demand.map(r=>[r.key,r.lod,r.cls]).sort(), demand.map(r=>[r.key,r.lod,r.cls]).sort())
  assert.equal(JSON.stringify(demand),before)
  const loaded=tiles()
  loaded.get('-2_3').lod='far'
  assert.equal(rankDemand(demand,loaded,actor,plan).demand,demand)
  assert.equal(rankDemand(demand,tiles(),actor,null).demand,demand)
})

function fixture() {
  const streamer={
    index:{revision:REVISION,origin,tileSize:1000},tiles:tiles(),
    stats:{residentBytes:20123,inflightBytes:500},motion:{...motion},
    shows:()=>true,drawsGround:()=>true,nearScale:1,actorFocus:actor,
    trafficSources:{tiles:new Map([['-4_3',roads]])},
    updateDemand:()=>demand
  }
  streamer.tiles.get('-4_3').lod='near'
  let listener
  const state={pose:actor,mode:'motor',explorer:{playing:true,streetBikeFeed:()=>streamer,
      driving:true,transit:{active:false},get inVehicleTransition(){return this.driving || this.transit.active}}}
  const bridge={state,on(event,callback){listener=callback;return ()=>{listener=null}}}
  const host={performance,document:{hidden:false},__hoBridge:bridge}
  return {streamer,state,host,send:()=>listener?.(state.pose,state)}
}
test('pilot-only, paused/frozen/pressure/pedestrian bypass, disable and teardown',()=>{
  const {streamer:s,state,host,send}=fixture()
  const original=s.updateDemand
  const api=installHorizon(host,false,true)
  assert.equal(s.updateDemand,original)
  api.setEnabled(true)
  assert.notEqual(s.updateDemand,original)
  send()
  assert.equal(api.snapshot().counts.driveFrames,1)
  assert.equal(api.snapshot().current.latencyMs,900)
  const reranked=s.updateDemand()
  assert.equal(reranked[3].key,'-2_3')
  assert.equal(s.updateDemand(),reranked)
  assert.equal(api.snapshot().counts.reranks,1)
  assert.equal(api.snapshot().counts.turnPlans,1)
  for (const [object,key,value] of [
    [s,'frozen',true],[s,'destination',{}],[s,'actorFocus',{x:-4100,z:3100}],
    [s.stats,'memoryPressure',true],[state,'mode','pedestrian'],[s.motion,'source','camera'],
    [host.document,'hidden',true],[state.explorer,'simulationPaused',true],[state.explorer.transit,'active',true]
  ]) {
    const backup=object[key]
    object[key]=value
    assert.equal(s.updateDemand(),demand)
    object[key]=backup
  }
  api.setEnabled(false)
  assert.equal(s.updateDemand,original)
  api.setEnabled(true)
  s.disposed=true
  send()
  assert.equal(s.updateDemand,original)
})
test('wrong frame, stale revision or unrecognized runtime fails closed',()=>{
  for (const index of [{origin:{lon:110,lat:20}},{revision:'other'},{tileSize:1024}]) {
    const {streamer:s,host}=fixture()
    Object.assign(s.index,index)
    const original=s.updateDemand
    const api=installHorizon(host,true)
    assert.equal(api.snapshot().attached,false)
    assert.equal(s.updateDemand,original)
  }
  const {streamer:s,host}=fixture()
  const original=s.updateDemand
  const api=installHorizon(host,true)
  Object.defineProperty(s,'trafficSources',{get(){throw Error('changed traffic interface')}})
  assert.equal(s.updateDemand(),demand)
  assert.equal(s.updateDemand,original)
  assert.equal(api.snapshot().enabled,false)
  assert.match(api.snapshot().error,/changed traffic/)
})

test('observed native job completion stays distinct from a ranking hint',()=>{
  const {streamer:s,host,send}=fixture()
  let time=100
  host.performance={now:()=>time}
  const api=installHorizon(host,true)
  const first=s.updateDemand()[3]
  send()
  assert.equal(api.snapshot().counts.tracked,1)
  assert.equal(api.snapshot().counts.admitted,0)
  assert.equal(api.snapshot().counts.ready,0)
  const tile=s.tiles.get(first.key)
  time+=20
  s.demandLod=new Map([[first.key,first.lod]])
  tile.pending=first.lod
  send()
  assert.equal(api.snapshot().counts.pending,1)
  time+=175
  tile.pending=null
  tile.lod=first.lod
  send()
  assert.equal(api.snapshot().counts.ready,1)
  assert.equal(api.snapshot().completions[0].readyMs,195)
  tile.lod=null
  time+=200
  s.updateDemand()
  time+=10001
  send()
  assert.equal(api.snapshot().counts.expired,1)
  assert.equal(api.snapshot().counts.ready,1)
})

const preview=process.env.HAIKOU_8815_HOME
test('optional pinned 8815 WASM demand and budget interoperability',{skip:!preview},()=>{
  const source=readFileSync(join(preview,'8814-verified-for-preview/game/assets/main-DiIRlPxv.js'))
  assert.equal(createHash('sha256').update(source).digest('hex'),'fc9aa4680a9996cac8fbbf64c260a69e618bfeaa0c629cec6dc9ee94f9f0ece8')
  // Run the locally supplied kernel, without copying it to this repository.
  const binary=Buffer.from(source.toString().match(/,Eh="([A-Za-z0-9+/=]+)";function gs/)[1],'base64')
  const classes=['collision','predicted','view-near','view-far','view-mid']
  const lods=[null,'near','far','mid'], noop=()=>0
  let raw=[],admitted=[]
  const h={e0:noop,g0:noop,t0:noop,t1:noop,r0:noop,w0:noop,w1:noop,
    w2:(ix,iz,l,c,d)=>raw.push(row(ix,iz,classes[c],lods[l],d)),
    w3:i=>({near:16,far:4,mid:2})[raw[i].lod]*1048576,
    w4:i=>classes.indexOf(raw[i].cls==='predicted'&&raw[i].lod!=='near'?'view-near':raw[i].cls),
    w5:i=>admitted.push(raw[i])}
  const wasm=new WebAssembly.Instance(new WebAssembly.Module(binary),{h}).exports
  assert.equal(wasm.c71(0,1000),1)
  let total=0,promotions=0
  for (const [x,z] of [[-3661.15,3219],[-5432,-3601.7],[-7369.4,-2135.6]]) {
    for (const speed of [2,8,20,36]) for (const [fx,fz] of [[0,1],[1,0],[0,-1],[-1,0]]) {
      const lead=wasm.c70(1,0)
      raw=[]
      wasm.c68(1000,-29,34,-7,57,x,z,1,x,z,x+fx*speed*lead,z+fz*speed*lead,speed,1187.5,5400,6480,1,1)
      const tiles=new Map(raw.map(v=>[v.key,{lod:null}]))
      const predicted=predict(roadGraph([]),{x,z},{vx:speed*fx,vz:speed*fz,speed,leadSeconds:lead})
      const ranked=rankDemand(raw,tiles,{x,z},predicted)
      const budget=512*1048576
      const admit=rows=>{
        admitted=[]
        raw=rows
        wasm.c69(rows.length,budget)
        return admitted
      }
      const old=admit(raw), current=admit(ranked.demand)
      assert.deepEqual(current.map(v=>[v.cls,v.lod]),old.map(v=>[v.cls,v.lod]))
      assert.deepEqual(current.filter(i=>i.cls==='collision'||i.cls==='predicted'),old.filter(i=>i.cls==='collision'||i.cls==='predicted'))
      total++
      promotions+=ranked.advanced.length
    }
  }
  assert.ok(promotions>0)
  console.log({kernelCases:total,promotions})
})

test('optional pinned Genesis HLD2 upgrade and isolation',{skip:!preview||!process.env.GENESIS_OUTPUT},()=>{
  const child=spawnSync('python3',['-B','-m','genesis.horizon'],{
    cwd:fileURLToPath(new URL('..',import.meta.url)),encoding:'utf8'
  })
  assert.equal(child.status,0,child.stderr)
  console.log(child.stdout.trim())
})
