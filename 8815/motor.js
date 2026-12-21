addEventListener('keydown',event=>{
 if(event.code!=='KeyU'||event.repeat||event.target.closest?.('input,textarea,[contenteditable]'))return
 const b=window.__hoBridge?.state,e=b?.explorer
 if(!e?.playing||e.overlay||e.simulationPaused)return
 event.stopImmediatePropagation()
 if(b.mode!=='pedestrian'||e.inVehicleTransition||window.hainan?.actors?.car!=='ready')return
 const g=e.garage, present=g.present
 // Use the native free-space search and physics reset without a reveal animation.
 g.present=async car=>{
   if(car!==e.miniEV)throw Error('Unexpected MOTOR vehicle')
   car.group.visible=true
   return false
 }
 try{e.summon('car')}finally{g.present=present}
},true)
