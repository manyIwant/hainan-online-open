import {readFileSync} from 'node:fs'
import {runInNewContext} from 'node:vm'
import test from 'node:test'
import assert from 'node:assert/strict'
const detail = runInNewContext(readFileSync(new URL('frontage.js',import.meta.url),'utf8')+'\nhnStreetDetail')

function wall(family,shop,{span=11,base=6,height=12,seed=.635,angle=0,cage=false,
                           bay=3.2,storey=3,origin=shop?4.6:0}={}) {
  const u=Math.cos(angle), v=Math.sin(angle), points=[], tris=[], paint=[1,2,3]
  const batch={paint, v(...args){return points.push(args)-1}, tri(...abc){tris.push(abc)}}
  detail(assert.fail,batch,[0,0],[span*u,span*v],base,base+height,
    family,shop,seed,0,bay,storey,origin,cage)
  assert.equal(batch.paint,paint)
  for (const p of points) {
    assert.ok(p.every(Number.isFinite))
    const [x,y,z,nx,ny,nz,,,layer]=p
    assert.ok(x*u+z*v>=-.001 && x*u+z*v<=span+.001)
    assert.ok(x*v-z*u>=-.001 && x*v-z*u<=.75)
    assert.ok(y>=base+.4 && y<=base+height)
    assert.equal(layer,82)
    assert.ok(Math.abs(Math.hypot(nx,ny,nz)-1)<1e-6)
  }
  for (const tri of tris) {
    const [a,b,c]=tri.map(i=>points[i])
    const [x,y,z]=b.map((n,i)=>n-a[i]),[l,m,n]=c.map((k,i)=>k-a[i])
    const cross=[y*n-z*m,z*l-x*n,x*m-y*l]
    const area=Math.hypot(...cross)
    assert.ok(area>1e-6)
    assert.ok(cross.every((k,i)=>Math.abs(k/area-a[i+3])<1e-6))
  }
  assert.ok(tris.length<=144)
  return points
}

test('winding, footprint, paint and triangle budget survive rotations and differing lots',()=>{
  for(const span of [4.8,6,8,19.5,26,51.9])
    for(const family of [0,2,3,6,7,14,20,29,32])
      for(const shop of [false,true])
        for(const angle of [0,.72,-1.2,Math.PI]) {
          const opts={span,angle,seed:span/60,height:48}
          assert.deepEqual(wall(family,shop,opts),wall(family,shop,opts))
        }
})
test('no fixtures on unsupported walls or degenerate spans',()=>{
  for(const span of [NaN,0,4.7,53]) assert.equal(wall(2,true,{span}).length,0)
  for(const family of [8,9,10,12,13,15,19,35]) assert.equal(wall(family,false).length,0)
})
test('arcade caps seat over native piers and stay above pedestrians',()=>{
  for(const span of [4.8,6,8,19.5,26,52]){
    const boxes=[]
    detail((b,...args)=>b.push(args),boxes,[0,0],[span,0],0,12,33,false,.3,3.7)
    assert.equal(boxes.length,3+2*(Math.round(span/3.8)+1))
    for(const [x,z,,,w,d,lo,hi,slot] of boxes) {
      assert.ok(x>=w && x+w<=span+.001 && Math.abs(z)+d<=.75)
      assert.ok(lo>=2.65 && hi<4 && hi>lo)
      assert.equal(slot,13)
    }
  }
})
test('sloping canvas has an underside and clears the portal and sign',()=>{
  const shop=wall(7,true,{base:0,span:8.4})
  const canopy=shop.filter(([,,z])=>z<-.2).filter(([,y])=>y<4.6)
  assert.ok(canopy.some(p=>p[4]<-.5))
  assert.ok(canopy.some(p=>p[4]>.5 && p[4]<1))
  assert.ok(canopy.every(([,y])=>y>=2.58 && y<=3.11))
  assert.ok(shop.some(([x,y])=>Math.abs(x-4.2)<.07 && y<2))
  assert.ok(!wall(14,true).some(p=>p[4]>.5 && p[4]<1))
})
test('guards fit the actual floor, stay clear of podiums and yield to native cage strips',()=>{
  const a=wall(1,false,{base:0}),b=wall(1,false,{base:18})
  assert.ok(a.length>0)
  for(let i=0;i<a.length;i++)assert.ok(Math.abs(b[i][1]-a[i][1]-18)<1e-6)
  const podium=wall(22,false,{origin:9,storey:3.1,height:27,base:0})
  assert.ok(podium.length>0 && podium.every(([,y])=>y>9))
  assert.ok(wall(7,false,{cage:true}).every(([,,z])=>z>-.2))
  assert.ok(wall(7,false).some(([,,z])=>z<-.3))
})
