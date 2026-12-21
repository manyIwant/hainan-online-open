// Native portal test. Diagnostic jumps and camera positioning never count as driving.
const {open}=require('./native.cjs')
const {state}=require('./patrol.cjs')
const assert=require('node:assert/strict')
async function run(target,out,spatial) {
  const client=await open(target,out,{spatial,viewport:{width:1160,height:660}})
  const {page,report,shot,wait}=client
  try {
    report.creditedDistanceM=0
    report.views=[]
    const panel=page.locator('#hainan-icons-control')
    for(const [name,key] of [['府城','-4_3'],['海甸岛','-6_-4'],['世纪大桥片区','-8_-3']]){
      if(await page.evaluate(()=>!!document.pointerLockElement)){
        await page.keyboard.press('Alt')
        await page.waitForFunction(()=>!document.pointerLockElement,null,{timeout:5000})
      }
      const summary=panel.locator('summary')
      assert.match(await summary.innerText(),spatial?/三片实验/:/原版对照/)
      if(!await panel.locator('details').evaluate(d=>d.open))await summary.click()
      await panel.getByRole('button',{name,exact:true}).click()
      await wait(400)
      const status=await panel.locator('p').textContent()
      console.log(name,status)
      if(status.startsWith('未完成'))throw Error(status)
      await page.waitForFunction(key=>{
        const b=__hoBridge.state,p=b.pose,e=b.explorer,s=e.streetBikeFeed()
        return Math.floor(p.x/1000)+'_'+Math.floor(p.z/1000)===key&&!e.transit.active&&
          s.shows(key)&&s.drawsGround(key)&&s.collision.hasTile(key)&&s.tiles.get(key)?.lod==='near'
      },key,{timeout:60000})
      await wait(2300)
      const sample=await state(page)
      report.views.push({name,key,sample})
      await shot('owner-'+key)
      console.log(key,sample.lod,sample.errorCount,report.pilot.filter(row=>row.owner===key).slice(-1))
      assert.equal(sample.errorCount,0)
      if(spatial)assert.ok(report.pilot.some(row=>row.owner===key&&row.count>0&&row.unresolved===0))
    }
    assert.equal(report.nativePaths.some(p=>p.includes('/tile.spatial-')),spatial)
    assert.equal(report.pilot.some(row=>!['-4_3','-6_-4','-8_-3'].includes(row.owner)),false)
    if(!spatial)assert.deepEqual(report.pilot,[])
    assert.deepEqual(report.http,[])
    assert.deepEqual(report.errors,[])
    assert.deepEqual(report.outside,[])
  }catch(error){
    report.error=error.message
    report.last=await state(page).catch(()=>null)
    await shot('pilot-failure').catch(()=>{})
    throw error
  }finally{await client.close()}
}
if(require.main===module)run(process.argv[2],process.argv[3],process.argv[4]==='1')
  .catch(e=>{console.error(e);process.exitCode=1})
