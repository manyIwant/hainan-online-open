import test from 'node:test'
import assert from 'node:assert/strict'
import {clearance,dry,fitNear,instances,wallsFor} from './forest.mjs'

const box=(x,z,d)=>[[x,z],[x+d,z],[x+d,z+d],[x,z+d]]
const building={base:0,height:14,ring:box(-4003,3010,6)}
const spec={palm:{height:8,radius:.26}},heights={palm:9.9}
const mat=(x,y,z)=>[1,0,0,0,0,1,0,0,0,0,1,0,x,y,z,1]
const ctx={near:true,tileKey:'-4_3',colliders:{buildings:[]},H:(x,z)=>(z-3013)*.02,
  terrain:{slopeAt:()=>.02},lampSources:[]}

test('signed distance respects ring orientation, edges and islands',()=>{
  const ring=box(0,0,10)
  assert.equal(clearance(5,5,ring),-5)
  assert.equal(clearance(-3,-4,ring.reverse()),5)
  assert.equal(Math.abs(clearance(0,9,ring)),0)
  assert(dry(4,4,[[ring,box(2,2,6)]],.7))
  assert(!dry(2.1,4,[[ring,box(2,2,6)]],.7))
  assert(!dry(10.3,4,[[ring]],.7))
})
test('native root, crown and disjoint heights are separate',()=>{
  const [t]=instances({palm:mat(-3999,0,3013)},spec,heights)
  const classify=wallsFor([building])
  assert.equal(classify(t),'trunk')
  assert.equal(classify(t,-3996,0,3013),'crown')
  assert.equal(classify(t,-3994,0,3013),null)
  assert.equal(classify(t,-3999,16,3013),null)
  assert.equal(wallsFor([{...building,height:3}])(t,-3996,0,3013),null)
})
test('deterministic relocation respects road, ownership and terrain without losing trees',()=>{
  const run=()=>{
    const arrays={palm:[...mat(-3999,0,3013),...mat(-3950,0,3013)]}
    const halo={walls:[building],water:[],roads:[[[-3996,3000],[-3996,3020],1.5]]}
    const proof=fitNear(ctx,arrays,spec,heights,halo,()=>false)
    assert.equal(proof.count,2)
    assert.equal(proof.moved,1)
    assert.equal(proof.unresolved,0)
    assert.equal(arrays.palm.length,32)
    assert.deepEqual(arrays.palm.slice(16),mat(-3950,0,3013))
    const [tree]=instances(arrays,spec,heights)
    assert.equal(Math.floor(tree.x/1000),-4)
    assert(Math.abs(tree.x+3996)>2)
    assert(Math.abs(tree.y-ctx.H(tree.x,tree.z))<1e-5)
    assert.equal(wallsFor(halo.walls)(tree),null)
    return arrays
  }
  assert.deepEqual(run(),run())
})
test('explicit no-op outside pilots or near LOD and preserve blocked instance',()=>{
  const arrays={palm:mat(-3999,0,3013)},halo={walls:[building],roads:[],water:[]}
  for(const other of [{...ctx,near:false},{...ctx,tileKey:'-4_0'}])
    assert.equal(fitNear(other,arrays,spec,heights,halo,()=>false),null)
  const result=fitNear(ctx,arrays,spec,heights,halo,()=>true)
  assert.equal(result.unresolved,1)
  assert.deepEqual(arrays.palm,mat(-3999,0,3013))
})
test('curved ASCENSION palm checks real bend and orientation above the base',()=>{
  const test=wallsFor([{ring:box(.74,-.44,.2),base:6,height:7.5}])
  const forward=mat(0,0,0),opposite=mat(0,0,0)
  opposite[0]=opposite[10]=-1
  assert.equal(test(instances({palm:forward},spec,heights)[0]),'trunk')
  assert.notEqual(test(instances({palm:opposite},spec,heights)[0]),'trunk')
})
