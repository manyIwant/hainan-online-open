'use strict'
// Compare the in-game pixels against road samples drawn by the native collision layer.
// No free camera, route snapping, mock tile or replacement rendering.
const {open}=require('./native.cjs')
const {state,board,exit,stage,hold}=require('./patrol.cjs')
const assert=require('node:assert/strict')
async function sample(page) {
  return page.evaluate(()=>{
    const bridge=__hoBridge.state, p=bridge.pose, e=bridge.explorer
    const m=__hoUI.minimap,canvas=document.querySelector('.ho-mini-canvas')
    const ctx=canvas.getContext('2d'),w=canvas.width,h=canvas.height
    const d=ctx.getImageData(0,0,w,h).data
    const a=m.prefs.headingUp?p.viewYaw:0
    const scale=1+Math.min(1.5,Math.abs(bridge.speed)/60)
    const radius=[180,360,720][m.prefs.range]*(scale<1.3?1:scale<1.7?1.5:scale<2.1?2:2.5)
    const px=w/(radius*2)
    const key=Math.floor(p.x/1000)+'_'+Math.floor(p.z/1000)
    const feed=e.streetBikeFeed(), collision=feed.collision.target||feed.collision
    const tile=collision.tiles?.get(key)
    const roads=[]
    const all=new Set()
    for(const cell of tile?.roadCells?.values?.()||[])for(const seg of cell){
      if(all.has(seg))continue
      all.add(seg)
      if([seg.ax,seg.az,seg.bx,seg.bz].every(Number.isFinite))
        roads.push({points:[[seg.ax,seg.az],[seg.bx,seg.bz]]})
    }
    const compact=canvas.clientWidth
    const north=document.querySelector('.ho-mini-north')
    const dx=north.getBoundingClientRect().x+8-(canvas.getBoundingClientRect().x+compact/2)
    const dz=north.getBoundingClientRect().y+8-(canvas.getBoundingClientRect().y+compact/2)
    const samples=[]
    for(const road of roads){
      for(let j=1;j<road.points.length;j++){
        const [x,z]=road.points[j-1], [u,v]=road.points[j]
        const ex=(x+u)*.5-p.x,ez=(z+v)*.5-p.z
        const ix=w/2+px*(Math.cos(a)*ex-Math.sin(a)*ez)
        const iz=h/2+px*(Math.sin(a)*ex+Math.cos(a)*ez)
        if(ix<5||iz<5||ix>=w-5||iz>=h-5||Math.hypot(ix-w/2,iz-h/2)<w*.18)continue
        let residual=Infinity
        for(let q=Math.floor(iz)-4;q<=Math.floor(iz)+4;q++)for(let r=Math.floor(ix)-4;r<=Math.floor(ix)+4;r++){
          const pos=(q*w+r)*4
          if(d[pos]>=75 && Math.abs(d[pos]-d[pos+1])<30 && Math.abs(d[pos]-d[pos+2])<60)
            residual=Math.min(residual,Math.hypot(r+.5-ix,q+.5-iz)*compact/w)
        }
        samples.push(residual)
      }
    }
    samples.sort((a,b)=>a-b)
    const on=samples.filter(x=>x<=2).length
    return {key,mode:bridge.mode,speed:bridge.speed,viewYaw:p.viewYaw,bodyYaw:p.bodyYaw,
       roadKeys:roads.length,sampleCount:samples.length,on,
       share:samples.length?on/samples.length:null,p95:samples[Math.floor(samples.length*.95)],
       source:canvas.dataset.source,segments:canvas.dataset.segments,dpr:devicePixelRatio,w,compact,
       northRadius:Math.hypot(dx,dz),northError:Math.hypot(dx-Math.sin(a)*(compact/2-12),dz+Math.cos(a)*(compact/2-12)),
       headingUp:m.prefs.headingUp,range:m.prefs.range,radius}
  })
}
async function run(target,out) {
 const client=await open(target,out,{deviceScaleFactor:Number(process.env.MAP_DPR||1)})
 const {page:p,report:r,wait,shot}=client
 r.samples=[]
 async function check(key){
   const row=await sample(p)
   r.samples.push({name:key,...row});console.log(key,JSON.stringify(row));await shot(key)
 }
 try {
   await p.waitForSelector('.ho-mini-canvas[data-source="8815"]',{timeout:25000})
   await check('spawn')
   const orient=p.getByTitle('切换北向上 / 朝向向上')
   const orientation=async()=>{
     const probe=()=>orient.evaluate(el=>{
       const rect=el.getBoundingClientRect(),target=document.elementFromPoint(rect.left+rect.width/2,rect.top+rect.height/2)
       return {canClick:el.contains(target),locked:!!document.pointerLockElement,target:target?.tagName}
     })
     const before=await probe()
     if(before.locked || !before.canClick){
       await p.keyboard.down('Alt')
       await wait(550)
     }
     const after=await probe()
     console.log('orient',before,after)
     try{
       if(after.canClick&&!after.locked)await orient.click({timeout:3500})
       else await orient.press('Enter')
     } finally {
       if(before.locked||!before.canClick)await p.keyboard.up('Alt')
     }
   }
   await orientation()
   await wait(400);await check('north')
   await orientation()
   await wait(400)
   await p.setViewportSize({width:720,height:640})
   await wait(440)
   await check('compact')
   await p.setViewportSize({width:1040,height:650})
   await wait(500)
   await stage(client,{x:3409.5,z:9522.5})
   await check('road')
   await board(client,1.690642)
   await hold(p,'w',2300);await check('driving-map')
   await exit(client)
   assert.deepEqual(r.samples.map(s=>s.headingUp),[true,false,true,true,true])
   assert.equal(r.samples[2].compact,140)
   assert.equal(r.samples.at(-1).mode,'motor')
   assert(r.samples.at(-1).speed>2)
   for(const row of r.samples){
     assert.equal(row.segments,'92194')
     assert(row.northError<.25,'north marker displaced')
     assert(row.sampleCount>8 && row.share>.95,'road agreement below target')
   }
   assert.equal(r.errors.length+r.http.length,0)
 }catch(e){r.error=e.message;await shot('map-failure').catch(()=>{});throw e}
 finally{await client.close()}
}
if(require.main===module)run(process.argv[2],process.argv[3]).catch(e=>{console.error(e);process.exitCode=1})
