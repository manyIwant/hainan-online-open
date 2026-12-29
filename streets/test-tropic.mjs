// Offline native Three.js and GLB test. Only DOM, bitmap decoding, frame
// callbacks, and the device completion fence are simulated.
import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
import {resolve} from 'node:path'
import {pathToFileURL,fileURLToPath} from 'node:url'

const site=process.argv[2]
const root=fileURLToPath(new URL('..',import.meta.url))
const local=url=>resolve(site,url.replace(/^\/hainan-online-open\//,''))
test('native fallback, real GLB tiers, pool growth, disposal and toggle',{skip:!site},async()=>{
  const file=local('__genesis/flora/flora.mjs')
  const src=execFileSync('python3',['-B','-c',`
from scripts.living_tropic import transform
from pathlib import Path
import sys
src=Path(sys.argv[1]).read_text()
print(transform(src) if 'function retire(mesh)' not in src else src)
`,file],{cwd:root,encoding:'utf8'})
  const timers=[], raf=[], flush=()=>raf.splice(0).forEach(f=>f())
  let unlock
  const gate=new Promise(ok=>unlock=ok)
  const imports=new URL('flora-core.mjs',pathToFileURL(file)).href
  const env={
    setTimeout:(cb,delay)=>timers.push([cb,delay]),
    location:{search:''},document:{body:{append(){}},createElement:()=>({})},
    requestAnimationFrame:f=>raf.push(f),addEventListener(){},
    createImageBitmap:async()=>({width:512,height:512}),
    fetch:async url=>{
      const file=local(url)
      if(file.endsWith('.glb.gz')) await gate
      const data=readFileSync(file)
      if(file.endsWith('boot.json')) return Response.json({three:pathToFileURL(local(JSON.parse(data).three)).href})
      return new Response(data)
    }
  }
  Object.assign(globalThis,env)
  const code=src.replace('./flora-core.mjs',imports)+'\nexport {group,pools,loading,cells,models}'
  const {pools,loading,group,cells}=await import('data:text/javascript;base64,'+Buffer.from(code).toString('base64'))
  const flora=globalThis.__hnFlora
  const scene={isScene:true, add(o){o.parent=this}, remove(o){o.parent=null}}
  const fence=Promise.withResolvers()
  const renderer={domElement:{height:900},backend:{device:{queue:{onSubmittedWorkDone:()=>fence.promise}}}}
  function tick(x=0,mirror=false){
    const camera={matrixWorld:{elements:{12:x,13:1,14:0}},projectionMatrix:{elements:{5:1}},userData:{planarCull:mirror}}
    flora._force()
    flora._sentinel.onBeforeRender(renderer,scene,camera)
    return flora.report()
  }
  function cell(n){
    const m=new Float32Array(n*16)
    for(let i=0;i<n;i++)m.set([1,0,0,0,0,1,0,0,0,0,1,0,10,0,0,1],16*i)
    return {parent:scene,instanceMatrix:{array:m.slice()},userData:{treeSource:{matrices:m,kind:'palm'}}}
  }
  const tree=cell(1)
  flora.adopt(tree)
  await new Promise(setImmediate)
  flush()
  assert.equal(group.parent,scene)
  assert.equal(tick().native_fallback,1)
  assert.equal(tree.instanceMatrix.array[0],1)
  unlock()
  await Promise.all(loading.values())
  assert.equal(tick().native_fallback,1)
  flush()
  assert.equal(tick().drawn_trees,1)
  assert.equal(tree.instanceMatrix.array[0],0)
  assert.equal(tick().uploaded_matrices,0)
  const first=[...pools.values()][0]
  let disposed=false
  first.mesh.addEventListener('dispose',()=>{disposed=true})
  const forest=cell(500)
  flora.adopt(forest)
  await new Promise(setImmediate)
  assert.equal(tick().native_fallback,501)
  flush()
  assert.equal(disposed,false)
  fence.resolve()
  await fence.promise
  assert.ok(disposed)
  assert.deepEqual(tick().trees_by_tier,[450,51,0])
  assert.equal(tick().uploaded_matrices,0)
  assert.equal(tick(1000,true).drawn_trees,501)
  tick(115);flush()
  assert.deepEqual(tick(115).trees_by_tier,[0,501,0])
  assert.equal(tick(115).shadow_trees,0)
  assert.equal(tick(80).shadow_trees,501)
  tick(510);flush()
  assert.deepEqual(tick(510).trees_by_tier,[0,0,501])
  assert.equal(tick(531).drawn_trees,0)
  flora.setEnabled(false)
  assert.equal(tree.instanceMatrix.array[0],1)
  flora.setEnabled(true)
  assert.equal(tick().drawn_trees,501)
  flora.drop(tree);flora.drop(forest)
  assert.equal(cells.size,0)
  assert.equal(group.parent,null)
  assert.equal(flora.report().drawn_trees,0)
  assert.equal(forest.instanceMatrix.array[0],1)
  assert.ok(pools.size>0)
  assert.equal(timers[0][1],90000)
  timers[0][0]()
  assert.equal(pools.size,0)
  flush()
})
