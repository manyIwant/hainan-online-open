import vm from 'node:vm'
import { readFileSync } from 'node:fs'
import { gzipSync } from 'node:zlib'
import { createHash } from 'node:crypto'
import assert from 'node:assert/strict'
import test from 'node:test'

const base='https://manyiwant.github.io/hainan-online-open/'
const js=Buffer.from('export const sample=8815')
const css=Buffer.from('body {margin:0}')
const pack=gzipSync(Buffer.concat([js,css]))
const digest=createHash('sha256').update(pack).digest('hex')
const index={'assets/test.js':[digest,0,js.length],'assets/test.css':[digest,js.length,css.length]}
function worker(fetch) {
  const events={}
  const self={registration:{scope:base},addEventListener:(k,fn)=>events[k]=fn,DecompressionStream}
  const source=readFileSync(new URL('../pages/sw.js',import.meta.url),'utf8')
  vm.runInNewContext(source.replace('/* BUNDLE_TABLE */{}',JSON.stringify(index)), {
    URL, fetch, self, Request, Response, Blob, DecompressionStream, crypto, console,
    setTimeout:(fn,ms)=>{if(ms<10000)fn()}
  })
  return (path,init) => {
    let result
    events.fetch({request:new Request(new URL(path,base),init),respondWith:p=>result=p})
    return result
  }
}
test('concurrent modules share a verified download, original bytes and MIME',async()=>{
  let hits=0
  const get=worker(async req=>{
    assert.equal(req.url,base+'bundles/'+digest+'.pack')
    hits++
    return new Response(pack)
  })
  const [s,c]=await Promise.all([get('assets/test.js'),get('assets/test.css')])
  assert.equal(hits,1)
  assert.equal(s.headers.get('content-type'),'text/javascript')
  assert.equal(c.headers.get('content-type'),'text/css')
  assert.equal(await s.text(),js.toString())
  assert.equal(await c.text(),css.toString())
})
test('invalid download falls back to the exact same-origin resource',async()=>{
  const hits=[]
  const get=worker(async req=>{
    hits.push(req.url)
    return new Response(req.url.endsWith('.pack')?'corrupt':js)
  })
  assert.equal(await (await get('assets/test.js')).text(),js.toString())
  assert.equal(hits.length,2)
  assert.equal(hits[1],base+'assets/test.js')
})
test('bounded retries for transient status and no interception outside game assets',async()=>{
  let hits=0
  const get=worker(async()=>new Response('ok',{status:++hits<3?503:200}))
  assert.equal((await get('assets/example.js')).status,200)
  assert.equal(hits,3)
  for(const key of ['../other/assets/test.js','https://example.org/assets/test.js','index.html','v1/account','sw.js'])
    assert.equal(get(key),undefined)
  assert.equal(get('assets/test.js',{method:'POST'}),undefined)
  assert.equal(get('assets/test.js',{headers:{Range:'bytes=0-1'}}),undefined)
  assert.equal(hits,3)
  let missing=0
  const plain=worker(async()=>{missing++;return new Response('',{status:404})})
  assert.equal((await plain('city/wrong')).status,404)
  assert.equal(missing,1)
})
