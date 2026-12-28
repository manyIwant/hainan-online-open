import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {runInNewContext} from 'node:vm'
const code = readFileSync(new URL('flora.js',import.meta.url),'utf8')
test('pool waits for mounted scene, survives unloading, and follows a replacement root',()=>{
  const queue=[], cells=new Map(), group={parent:null}
  const request=runInNewContext(code+'\nrequestScene',{cells,group,dirty:false,requestAnimationFrame:f=>queue.push(f)})
  const scene={isScene:true,add(o){o.parent=this}}
  const tile={parent:null}, cell={parent:tile}
  cells.set(cell,1)
  for(let i=0;i<100;i++) request()
  assert.equal(queue.length,1)
  queue.shift()()
  assert.equal(group.parent,null)
  tile.parent=scene
  queue.shift()()
  tile.parent=null
  assert.equal(group.parent,scene)
  const second={...scene}
  cells.clear()
  cells.set({parent:second},1)
  request()
  queue.shift()()
  assert.equal(group.parent,second)
  request()
  cells.clear()
  queue.shift()()
  assert.equal(queue.length,0)
})
