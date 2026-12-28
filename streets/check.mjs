import {readFileSync} from 'node:fs'
import {runInNewContext} from 'node:vm'
import test from 'node:test'
import assert from 'node:assert/strict'
const detail = runInNewContext(readFileSync(new URL('frontage.js',import.meta.url),'utf8')+'\nhnStreetDetail')
function parts(family,shop,arcade=0,span=11,base=6) {
  const out = []
  detail((batch,...args)=>batch.push(args),out,[0,0],[span,0],base,base+12,family,shop,.635,arcade)
  for(const [x,z,u,v,w,d,lo,hi,slot,tint] of out){
    assert.ok([x,z,u,v,w,d,lo,hi,...tint].every(Number.isFinite))
    assert.ok(x-w>=-.04 && x+w<=span+.04)
    assert.ok(lo>=base+.4 && hi<=base+12 && lo<hi)
    assert.ok(Math.abs(z)+d<=.75)
    assert.equal(slot,13)
  }
  return out
}
test('near detail is bounded and deterministic',()=>{
  for(const span of [4.8,6,8,19.5,26,51.9]){
    const p=parts(7,true,0,span)
    assert.ok(p.length>0 && p.length<=20)
    assert.deepEqual(p,parts(7,true,0,span))
    assert.ok(parts(33,false,3.7,span).length<=33)
  }
})
test('no fixtures on unsupported walls or degenerate spans',()=>{
  for(const n of [NaN,0,4.7,53]) assert.equal(parts(2,true,0,n).length,0)
  for(const n of [8,9,10,12,13,15,19,35]) assert.equal(parts(n,false).length,0)
})
test('canopy clears the entrance, joints follow grade',()=>{
  assert.ok(parts(3,true).every(a=>a[6]>=8.65))
  const a=parts(1,false,0,9,0),b=parts(1,false,0,9,18)
  assert.ok(a.length>0)
  for(let i=0;i<a.length;i++)assert.ok(Math.abs(b[i][6]-a[i][6]-18)<1e-6)
})
