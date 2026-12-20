/* Isolated local 8815 review. Nothing is uploaded or saved in the player profile. */
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const {chromium}=require('playwright-core')
const [port,out,...only]=process.argv.slice(2)
assert(['8822','8818'].includes(port))
const origin='http://127.0.0.1:'+port
const sites={fucheng:[-3751.2,3241.2,-3571.1,3196.6],haidian:[-5663.6,-3127.4,-5472.8,-3177.7],century:[-7754.3,-2837.6,-7917.3,-2912.1]}
fs.mkdirSync(out,{recursive:true})
const write=(k,v)=>fs.writeFileSync(path.join(out,k+'.json'),JSON.stringify(v,null,2))
;(async()=>{
const browser=await chromium.launch({headless:false,executablePath:process.env.CHROME||process.env.HOME+'/Library/Caches/ms-playwright/chromium-1234/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing',args:['--mute-audio','--disable-background-networking']})
try{
const p=await browser.newPage({viewport:{width:960,height:600},serviceWorkers:'block'})
const issues=[],urls=new Set()
p.on('pageerror',e=>issues.push(String(e).slice(0,280))).on('response',r=>{let k=new URL(r.url()).pathname;if(r.status()>=400)issues.push([k,r.status()]);if(/tile.worker|Terrain-l|city\/tiles\//.test(k))urls.add(k)})
await p.route('**/*',r=>r.request().url().startsWith(origin+'/')?r.continue():r.abort())
const wait=t=>p.waitForTimeout(t), until=(fn,t=25000)=>p.waitForFunction(fn,null,{timeout:t})
const snap=k=>p.screenshot({path:path.join(out,k+'.png'),timeout:30000})
const pose=()=>p.evaluate(()=>{let b=__hoBridge.state,e=b.explorer;return [b.mode,b.pose,e.nearestMountable(),e.transit.active]})
const cdp=await p.context().newCDPSession(p)
await cdp.send('Performance.enable')
await p.goto(origin+'/index.html?localPlay=nanning&review=1&gov=0&adaptive=off')
await wait(7800)
for(let j=0;j<16;j++){if(await p.evaluate(()=>window.__hoBridge?.state?.explorer?.playing))break;await p.mouse.click(160,355);await wait(2000)}
await until(()=>window.__hoBridge?.state?.explorer?.playing&&window.hainan?.actors?.car==='ready',55000)
await p.evaluate(()=>{document.querySelector('#hainan-icons-control details').open=false;hainan.environment.setWeather('clear',true);hainan.environment.setDisplayHourOverride(14)})
async function record(name,kind,duration){
 const k=name+'-'+kind
 await p.evaluate(()=>{
  const canvas=document.getElementById('world'),chunks=[],rows=[]
  const media=new MediaRecorder(canvas.captureStream(24),{mimeType:'video/webm;codecs=vp8',videoBitsPerSecond:4100000})
  const done=new Promise(resolve=>{media.ondataavailable=e=>chunks.push(e.data);media.onstop=async()=>{let f=new FileReader;f.onload=()=>resolve(f.result.split(',')[1]);f.readAsDataURL(new Blob(chunks))}})
  const base=performance.now()
  function tick(t){let b=__hoBridge.state,e=b.explorer,a=b.pose,c=e.collision.target
   if(media.state!=='recording')return
   rows.push([t-base,b.frames,b.mode,a.x,a.y,a.z,b.speed,c.heightAt(a.x,a.z,a.y),c.terrain.heightAt(a.x,a.z),...(b.mode==='motor'?e.miniEV.suspensionPhysics.ground:[])])
   requestAnimationFrame(tick)
  }
  media.start(500);requestAnimationFrame(tick)
  window.stopTake=async()=>{media.stop();return {rows,video:await done,visible:!document.hidden,playing:__hoBridge.state.explorer.playing,authority:globalThis.hoRoadStats?.()||null}}
 })
 await p.keyboard.down('w');await wait(duration);await p.keyboard.up('w');await wait(350)
 let {rows,video,...meta}=await p.evaluate(()=>stopTake())
 const m=await cdp.send('Performance.getMetrics'),heap=m.metrics.find(x=>x.name==='JSHeapUsedSize').value
 const first=rows[0],last=rows.at(-1),dist=Math.hypot(last[3]-first[3],last[5]-first[5])
 const d=rows.slice(1).map((r,i)=>r[0]-rows[i][0]).sort((a,b)=>a-b)
 const pass=meta.playing&&meta.visible&&dist>1&&last[1]>first[1]&&rows.every(r=>r[2]===(kind==='walk'?'pedestrian':'motor'))&&video.length>24000
 fs.writeFileSync(path.join(out,k+'.webm'),Buffer.from(video,'base64'))
 write(k,{...meta,pass,dist,heap,frames:rows.length,p50:d[Math.floor(d.length*.5)],p95:d[Math.floor(d.length*.95)],columns:'ms frame mode x y z speed collisionY terrainY [4 wheel supports]',rows})
 console.log(k,pass,dist,rows.length,video.length)
 await snap(k);assert(pass,k)
}
for(const [name,[x,z,u,v]] of Object.entries(sites)){
 if(only.length&&!only.includes(name))continue
 const yaw=Math.atan2(x-u,z-v),start=[x+.22*(u-x),z+.22*(v-z)]
 await p.evaluate(start=>{let e=__hoBridge.state.explorer;e.travel(start,'portal');e.skipArrival?.()},start)
 await wait(1800);await until(()=>__hoBridge.state.mode==='pedestrian'&&!__hoBridge.state.explorer.transit.active)
 await wait(5000)
 await p.evaluate(({start,yaw})=>{
 const e=__hoBridge.state.explorer;e.player.reset(start,true,false);e.thirdPerson.yaw=yaw;e.thirdPerson.pitch=.19;e.thirdPerson.initialized=false;e.player.angle=yaw+Math.PI
 },{start,yaw})
 await wait(1500)
 console.log('arrived',name,await pose())
 let file=path.join(out,'..','rig-'+name+'.json')
 const fixed=await p.evaluate(({start,yaw,base})=>{
 let h=hainan.environment,c=hainan.camera,ex=__hoBridge.state.explorer,y=base??ex.collision.target.heightAt(...start)
 const [x,z]=start,dx=-Math.sin(yaw),dz=-Math.cos(yaw),orig=h.updateWeatherEffects
 h.updateWeatherEffects=function(...args){let ret=orig.apply(this,args);c.position.set(x-6*dx,y+2.6,z-6*dz);c.up.set(0,1,0);c.lookAt(x+16*dx,y+.42,z+16*dz);c.fov=65;c.updateProjectionMatrix();return ret}
 window.restoreRoadCamera=()=>{h.updateWeatherEffects=orig}
 return y
 },{start,yaw,base:fs.existsSync(file)?JSON.parse(fs.readFileSync(file)).y:null})
 if(!fs.existsSync(file))fs.writeFileSync(file,JSON.stringify({y:fixed}))
 await wait(750);await snap(name+'-fixed')
 write(name+'-rig',await p.evaluate(()=>{let c=hainan.camera;let rig={xyz:c.position.toArray(),q:c.quaternion.toArray(),fov:c.fov};restoreRoadCamera();return rig}))
 await record(name,'walk',4100)
 await p.keyboard.press('u');await wait(1800);await until(()=>__hoBridge.state.explorer.miniEV.group.visible)
 await p.evaluate(yaw=>{let e=__hoBridge.state.explorer,a=e.player.position;e.miniEV.reset([a.x-1.68*Math.sin(yaw),a.z-1.68*Math.cos(yaw)],yaw,a.y)},yaw)
 await wait(600)
 console.log('boarding',await pose())
 await until(()=>__hoBridge.state.explorer.nearestMountable()==='car',4500)
 await p.keyboard.press('f');await until(()=>__hoBridge.state.mode==='motor'&&!__hoBridge.state.explorer.transit.active)
 await wait(1300);await record(name,'drive',6100)
 write('events',{issues,urls:[...urls]})
}
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
