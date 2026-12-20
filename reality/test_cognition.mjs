// Optional integration check against the team's external WorldModel. No Aurora renderer is loaded.
import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createHash} from 'node:crypto'
import {createEventView} from './cognition-events.mjs'

const input=process.env.REALITY_SNAPSHOT
const model=process.env.COGNITION_MODEL
const fixture={
  schema:'haikou-world-v1', coordinateReference:'EPSG:32649', namespace:'haikou',
  bindingId:'a'.repeat(64), nativeBinding:{revision:'648759104e4518b8'},
  entities:['building','road'].map((type,i)=>({
    id:'fixture-'+type, type, properties:{nativeRows:[{owner:'-4_3',table:i?'r':'b',row:i}]}
  }))
}
const snapshot=input?JSON.parse(fs.readFileSync(input)):fixture
const road=snapshot.entities.find(e=>e.type==='road')
const building=snapshot.entities.find(e=>e.type==='building')
const event={
  schema:'hainan.cognition.event.v1',bindingId:snapshot.bindingId,entityId:road.id,
  kind:'roadState',revision:1,tick:100,until:125,value:{status:'delayed'}
}
const clone=x=>JSON.parse(JSON.stringify(x))
test('Simulation decisions preserve immutable facts, lease times and owner filters',()=>{
  const before=JSON.stringify(snapshot), view=createEventView(snapshot)
  const e=clone(event)
  assert.equal(view.receive(e),true)
  assert.equal(view.receive(e),false)
  e.value.status='closed'
  assert.equal(view.active(99).length,0)
  const owner=road.properties.nativeRows[0].owner
  const [msg]=view.active(100,owner)
  assert.equal(msg.value.status,'delayed')
  assert.equal(msg.nativeRows[0].row,road.properties.nativeRows[0].row)
  assert.equal(msg.nativeRows.every(r=>r.owner===owner),true)
  assert.equal(view.active(114,'other').length,0)
  msg.nativeRows[0].row=-1
  assert.ok(view.active(100)[0].nativeRows[0].row>=0)
  assert.equal(view.active(125).length,0)
  assert.throws(()=>view.receive(e),/Stale/)
  assert.throws(()=>view.receive({...e,revision:3}),/Stale/)
  assert.throws(()=>view.receive({...e,revision:2,tick:99}),/Stale/)
  assert.ok(view.receive({...e,revision:2,tick:102}))
  assert.equal(view.active(103)[0].value.status,'closed')
  assert.equal(JSON.stringify(snapshot),before)
})
test('Wrong city, raw edits, unbound identities and individual records rejected',()=>{
  assert.throws(()=>createEventView({...snapshot,coordinateReference:'GCJ-02'}))
  const view=createEventView(snapshot)
  for(const patch of [
    {bindingId:'b'.repeat(64)},{entityId:'unknown'},{geometry:{}},{kind:'moveBuilding'},
    {entityId:building.id},{value:{status:'closed',position:[1,2]}},
    {kind:'demand',value:{persons:1,name:'test'}},{kind:'demand',value:{persons:-1}},
    {kind:'functionalLink',value:{target:'unknown',relation:'visits'}},{until:100},{tick:NaN}
  ])assert.throws(()=>view.receive({...event,...patch}))
  assert.deepEqual(view.active(105),[])
})
test('Semantics, functional relations, activity and aggregate demand are separate channels',()=>{
  const view=createEventView(snapshot)
  for(const [kind,value] of [
    ['buildingUse',{use:'mixed'}],['functionalLink',{target:road.id,relation:'served_by'}],
    ['activity',{category:'trade'}],['demand',{persons:42}]
  ])assert.ok(view.receive({...event,entityId:building.id,kind,value}))
  assert.equal(view.active(100).length,4)
})
test('External WorldModel ingests full snapshot, indexes geometry and preserves typed relationships',
  {skip:!input || !model ? 'Set REALITY_SNAPSHOT and COGNITION_MODEL for integration' : false},async()=>{
  const {WorldModel,stableId}=await import(pathToFileURL(resolve(model)).href)
  const world=new WorldModel({namespace:snapshot.namespace,coordinateReference:snapshot.coordinateReference})
  assert.equal(world.applySnapshot(snapshot),snapshot.entities.length+snapshot.relations.length)
  assert.equal(world.index.size,snapshot.entities.length)
  assert.equal(world.sources.size,snapshot.sources.length)
  assert.equal(world.getChangeLog().length,world.revision)
  for(const e of snapshot.entities){
    assert.equal(e.id,stableId(snapshot.namespace,e.type,e.properties.sourceKey))
    const imported=world.getEntity(e.id)
    assert.deepEqual(imported.geometry,e.geometry)
    assert.deepEqual(imported.properties,e.properties)
    assert.ok(e.evidence.every(s=>world.sources.has(s.sourceId)))
  }
  for(const r of snapshot.relations){
    assert.equal(r.id,stableId(snapshot.namespace,r.predicate,r.properties.sourceKey))
    const nodes=world.entities.get(r.properties.roadId).properties.nodeIds
    assert.equal(r.from,nodes[r.properties.index])
    assert.equal(r.to,nodes[r.properties.index+1])
    assert.equal(world.relations.get(r.id).predicate,'next_on_way')
  }
  const node=world.getEntity(road.properties.nodeIds[0])
  assert.ok(world.withinRadius(...node.geometry.coordinates,.1).some(e=>e.id===node.id))
  assert.ok(world.related(node.id,{predicate:'next_on_way'}).length>0)
  const view=createEventView(snapshot)
  assert.ok(view.receive(event))
  assert.ok(view.active(104).length>0)
  assert.deepEqual(world.getEntity(road.id).properties,road.properties)
  console.log(JSON.stringify({modelSHA256:createHash('sha256').update(fs.readFileSync(model)).digest('hex'),
    bindingId:snapshot.bindingId,entities:world.entities.size,relations:world.relations.size,revision:world.revision}))
})
