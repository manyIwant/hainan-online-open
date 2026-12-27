// node scripts/test_iv_carto.mjs /path/to/assembled/site
import {readFileSync} from 'node:fs'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const file = path => pathToFileURL(resolve(process.argv[2], path))
await import(file('iv/carto/index.mjs'))
const {createCityAPI} = await import(file('cartography/index.mjs'))
const {createInterfaceSearch,attachInterface} = await import(file('cartography/interface.mjs'))
const api = await createCityAPI({baseURL:new URL('./', file('cartography/index.mjs')), fetch:async u=>new Response(readFileSync(u))})
const at = [-6200,-1338]
assert.equal(api.epoch,'bf0a0b0536ba9ef4')
const opts = {includeHeld:false,limit:50}
const energy = api.getNearbyPlaces(at,30000,['fuel','charge'],opts)
assert.equal(energy.filter(p=>p.category==='charge').length,5)
assert.equal(energy.filter(p=>p.category==='fuel').length,18)
let target
const browser = {setDynamicSearch(fn){this.dynamicProvider=fn}}
const mapSystem = {worldMap:{browser,rememberDynamicPlace(){}},mapNavigation:{start(t){target=t}}}
const ui = {mapSystem,startNavigation(){}}
const bridge = attachInterface(api,{hi:{state:{ui,pose:{x:at[0],z:at[1]}}}})
for (const [query,count] of [['附近商店',20],['附近加油站',16],['附近充电站',3],['麦当劳',9]]) {
  const rows = browser.dynamicProvider(query,...at,false)
  assert.equal(rows.length,count)
  assert(rows.every(p=>p.cartography.verification==='mapped'))
  assert.equal(rows.length,new Set(rows.map(p=>p.id)).size)
  assert.equal(createInterfaceSearch(api)(query,...at,true).length,0)
  const distance = p => Math.hypot(p.x-at[0],p.z-at[1])
  assert(rows.every((p,i)=>!i || distance(p)>=distance(rows[i-1])))
  const first = rows[0]
  const detail = await bridge.getDetails(first.cartography.id)
  await mapSystem.mapNavigation.start(first)
  assert.deepEqual([target.x,target.z],detail.navigation.world)
  assert.deepEqual([first.x,first.z],detail.world)
  console.log(query,rows.length,first.name,detail.navigation.world,detail.world)
}
