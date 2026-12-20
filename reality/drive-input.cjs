// Synthetic keyboard input on native frames. This controller never writes to a vehicle or pose.
'use strict'
async function startInput(page,route,speed,distance) {
  await page.evaluate(({rows,speed,distance})=>{
    const held=new Set()
    const wrap=x=>Math.atan2(Math.sin(x),Math.cos(x))
    function press(code,on) {
      if(held.has(code)===on)return
      if(on)held.add(code)
      else held.delete(code)
      const key=code==='Space'?' ':code.slice(-1).toLowerCase()
      document.body.dispatchEvent(new KeyboardEvent(on?'keydown':'keyup',
        {code,key,bubbles:true,cancelable:true,composed:true}))
    }
    function release(){
      for(const code of [...held])press(code,false)
    }
    const state=__hoBridge.state,e=state.explorer,c=e.miniEV,m=window.__realRun
    let hint=-1,origin,throttle=false,blocked=0,prev=performance.now()
    function line(){
      let best={distance:Infinity}
      for(let j=hint<0?0:Math.max(0,hint-4);j<(hint<0?rows.length:Math.min(rows.length,hint+6));j++){
        const [x,z,dx,dz,length,at]=rows[j],a=c.position.x-x,b=c.position.z-z
        const d=Math.min(length,Math.max(0,a*dx+b*dz))
        const distance=Math.hypot(a-d*dx,b-d*dz)
        if(distance<best.distance)best={index:j,distance,station:at+d}
      }
      hint=best.index
      return best
    }
    function goal(at){
      let j=hint
      while(j+1<rows.length&&rows[j+1][5]<=at)j++
      const [x,z,dx,dz,,base]=rows[j]
      return [x+(at-base)*dx,z+(at-base)*dz]
    }
    const control=window.__hoDriveInput={error:null,finished:false,frames:0,peakDistance:0}
    origin=line().station
    const off=__hoBridge.on('frame',()=>{
      if(control.finished||control.error)return
      const stop=reason=>{control.error=reason;release()}
      try{
        const b=__hoBridge.state
        if(!m.running||!c.occupied||!e.driving||b.mode!=='motor'||e.transit.active||
          e.overlay||e.simulationPaused||document.hidden)return stop('interrupted')
        const now=performance.now(),dt=now-prev
        prev=now
        const near=line()
        control.frames++
        control.peakDistance=Math.max(control.peakDistance,near.distance)
        if(near.distance>5.6)return stop('lane departure')
        if(near.station-origin>=distance&&m.metres>=distance){
          release();press('Space',true);control.finished=true;return
        }
        const kmh=b.speed
        blocked=kmh<.5?blocked+dt:0
        if(blocked>5500)return stop('standstill')
        const [x,z]=goal(near.station+Math.max(6,Math.min(30,kmh*.38)))
        const angle=wrap(Math.atan2(c.position.x-x,c.position.z-z)-c.yaw)
        if(Math.abs(angle)>1.1)return stop('heading departure')
        const steer=angle-.23*c.r-.048*c.controls.steer
        const limit=kmh<6?.04:.011
        if(kmh>speed+.25)throttle=false
        if(kmh<speed-.8)throttle=true
        press('KeyW',throttle)
        press('KeyA',steer>limit)
        press('KeyD',steer< -limit)
      }catch(err){stop(err.message)}
    })
    control.dispose=()=>{off();release()}
    addEventListener('pagehide',control.dispose,{once:true})
  },{rows:route.segments.map(({a,b,station})=>{
    const dx=b[0]-a[0],dz=b[1]-a[1],length=Math.hypot(dx,dz)
    return [a[0],a[1],dx/length,dz/length,length,station]
  }),speed,distance})
}
async function stopInput(page) {
  return page.evaluate(()=>{
    const c=window.__hoDriveInput
    if(!c)return null
    c.dispose()
    return {frames:c.frames,finished:c.finished,error:c.error,peakDistance:c.peakDistance}
  })
}
module.exports={startInput,stopInput}
