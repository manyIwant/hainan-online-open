// Opt-in navigation to the three native test approaches. Never control playback.
const roadStops={
 fucheng:['府城 · 高登东街',-3711.578,3231.388,-1.32803988],
 haidian:['海甸岛 · 海甸四东路',-5621.624,-3138.466,-1.31303409],
 century:['世纪大桥片区 · 碧海大道',-7790.16,-2853.99,1.14209079]
}
const requested=new URLSearchParams(location.search).get('road')
if(Object.hasOwn(roadStops,requested)){
 let busy=false
 async function visit(key){
  const ex=globalThis.__hoBridge?.state?.explorer
  if(!ex?.playing||busy||ex.transit.active||ex.modes.paused)return false
  busy=true
  try{
   const [,x,z,yaw]=roadStops[key]
   ex.travel([x,z],'portal');ex.skipArrival?.()
   for(let j=0;j<300;j++){
    await new Promise(r=>setTimeout(r,100))
    const state=globalThis.__hoBridge.state
    if(state.mode!=='pedestrian'||ex.transit.active||Math.hypot(state.pose.x-x,state.pose.z-z)>10)continue
    ex.thirdPerson.yaw=yaw;ex.thirdPerson.pitch=.19;ex.thirdPerson.initialized=false
    document.querySelector('#hainan-icons-control details')?.removeAttribute('open')
    return true
   }
   return false
  }finally{busy=false}
 }
 let elapsed=0
 const tick=setInterval(()=>{
  if(++elapsed>600){clearInterval(tick);return}
  if(globalThis.__hoBridge?.state?.explorer?.playing&&!busy){
   visit(requested).then(ok=>{if(ok)clearInterval(tick)})
  }
 },500)
 window.addEventListener('keydown',ev=>{
  if(!ev.altKey||ev.repeat)return
  const key=Object.keys(roadStops)[Number(ev.code.replace('Digit',''))-1]
  if(key)visit(key)
 })
}
