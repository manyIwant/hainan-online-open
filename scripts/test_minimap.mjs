import test from 'node:test'
import assert from 'node:assert/strict'
import {indexRoads,nearby} from '../pages/mini-roads.mjs'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {join} from 'node:path'

const pack=(...rows)=>{
  const data=Buffer.alloc(8+rows.length*16)
  data.write('HNR1');data.writeUInt32LE(rows.length,4)
  for(const [i,[x,z,dx,dz,w,l,id]] of rows.entries()){
    const k=8+16*i
    data.writeInt32LE(x,k);data.writeInt32LE(z,k+4)
    data.writeInt16LE(dx,k+8);data.writeInt16LE(dz,k+10)
    data[k+12]=w;data[k+13]=l;data.writeUInt16LE(id,k+14)
  }
  return Uint8Array.from(data).buffer
}

test('signed decimetres, cross-cell continuity and distinct carriageways',()=>{
  const index=indexRoads(pack([-10001,10,6100,-300,102,5,1],[-10001,190,6100,-300,102,5,2],
    [100000,440000,500,500,30,1,0]))
  const roads=nearby(index,{cx:-600,cz:-30,metres:600})
  assert.equal(roads.length,2)
  assert.deepEqual(roads.find(r=>r.id===1),{a:[-1000.1,1],b:[-390.1,-29],w:10.2,level:5,id:1})
  assert.equal(nearby(index,{cx:0,cz:40000,metres:600}).length,0)
})
test('invalid geometry is rejected',()=>{
  const good=pack([0,1,2,3,10,3,2])
  assert.throws(()=>indexRoads(good.slice(0,-1)))
  assert.throws(()=>indexRoads(pack([0,0,1,2,0,4,2])))
  assert.throws(()=>indexRoads(pack([0,0,1,2,10,8,2])))
})
if(process.env.PAGES_SITE)test('native yaw, map radii, heading-up and cached base all agree',async()=>{
  const path=process.env.PAGES_SITE
  const code=readFileSync(join(path,'haikou-ui/map-geometry.js'),'utf8')
  const {makeView,toWorld,toScreen,headingOnScreen}=await import('data:text/javascript;base64,'+Buffer.from(code).toString('base64'))
  const mini=readFileSync(join(path,'haikou-ui/components/minimap.js'),'utf8')
  const name=mini.match(/loadRoads\('(roads-[0-9a-f]+\.bin\.gz)'/)[1]
  const bytes=gunzipSync(readFileSync(join(path,'haikou-ui',name)))
  const index=indexRoads(Uint8Array.from(bytes).buffer)
  assert.equal(index.count,92194)
  for(const m of [180,360,540,720,900,1080,1440,1800])for(const yaw of [0,.55,1.5708,2.1,Math.PI,-2.23]){
    const v=makeView(-3735.2,313.7,m,196,yaw),base=makeView(-3720,300,m*2,392,0)
    const [ox,oz]=toScreen(base,v.cx,v.cz)
    assert(Math.abs(headingOnScreen(v,yaw))<1e-8)
    for(const edge of nearby(index,base).slice(0,50)){
      for(const [x,z] of [edge.a,edge.b]){
        const [a,b]=toScreen(v,x,z),[u,w]=toScreen(base,x,z)
        const [rx,rz]=toWorld(v,a,b)
        assert(Math.hypot(x-rx,z-rz)<1e-9)
        assert(Math.abs(a-98-(u-ox)*Math.cos(yaw)+(w-oz)*Math.sin(yaw))<1e-8)
        assert(Math.abs(b-98-(u-ox)*Math.sin(yaw)-(w-oz)*Math.cos(yaw))<1e-8)
      }
    }
  }
})
