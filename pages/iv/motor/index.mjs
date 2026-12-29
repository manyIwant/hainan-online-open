// Native controllers retain position, driver, collision, suspension and lights.
// Bind one cosmetic rig per local model, never a second vehicle or physics body.
import fleet from './fleet.mjs'
const slots = Object.keys(fleet)
const bound = new WeakMap()
const motor = globalThis.__ivMotor = {
  car: null, bike: null, errors: [],
  label(slot) {
    const v = fleet[slot]
    if (v) return {name:v.name, make:v.make, en:v.make, blurb:v.blurb}
  },
  order(a,b) {
    return (fleet[a] ? slots.indexOf(a) : 99) - (fleet[b] ? slots.indexOf(b) : 99)
  },
  picture(slot) {
    if (fleet[slot]) return new URL(fleet[slot].id+'.webp',import.meta.url).href
  },
  frame(ex,api,wetPaint) {
    if (!ex) return
    const bike = ex.scooter
    reconcile('bike', bike, bike?.spec?.kind, api, wetPaint)
    let car = ex.miniEVReleased ? null : ex.miniEV
    let slot = 'mini-ev'
    for (const key of ['milu-e1','guangxi-sanmazi']) {
      const found = ex.garage?.get(key)
      if (found?.group.visible || found && found===ex.car) {car=found; slot=key; break}
    }
    reconcile('car',car,slot,api,wetPaint)
  }
}

function reconcile(key,actor,slot,api,wetPaint) {
  const model = actor?.model
  const spec = fleet[slot]
  const prev = motor[key]
  if (prev && (prev.model!==model || !api.assets || !spec)) {
    prev.show(false)
    motor[key] = null
  }
  if (!model?.body || !spec || !api.assets) return
  let rig = bound.get(model)
  if (!rig) {
    bound.set(model,{pending:true})
    mount(model,spec,key).then(r=>bound.set(model,r)).catch(error=>{
      motor.errors.push({slot,error:String(error)})
      console.warn('MOTOR',slot,error)
      bound.set(model,{retry:performance.now()+30000})
    })
    return
  }
  if (rig.retry && performance.now()>rig.retry) bound.delete(model)
  if (!rig.scene) return
  if (rig!==motor[key]) {
    motor[key]=rig
    rig.show(true)
    if (api.actors) {
      api.actors[key==='car'?'motor':'bike']=rig.id.slice(0,3)
      if (key==='car') api.actors.car='ready'
      else api.model='ready'
    }
  }
  if (actor.group.visible) wetPaint(rig.scene,api.native ? api.wet || 0 : 0)
}

async function mount(model,spec,key) {
  const {GLTFLoader}=await import('../../assets/GLTFLoader-6nDolQch.js')
  const url=new URL('../../native/'+spec.file,import.meta.url)
  const {scene}=await new GLTFLoader().loadAsync(url.href)
  const get=name=>scene.getObjectByName(name)
  const fork=get('Fork'), stand=get('Stand'), helm=get('Helm')
  const bike=key==='bike'
  const count=bike ? 2 : fork ? 3 : 4
  const wheels=Array.from({length:count},(_,i)=>get('Wheel'+i+'_spin'))
  const steering=fork?[fork]:[get('Wheel0'),get('Wheel1')]
  if (![...wheels,...steering,get('A_Seat')].every(Boolean)) throw Error('MOTOR rig '+spec.id)
  const lights=new Map()
  scene.traverse(o=>{
    if (!o.isMesh) return
    o.castShadow=o.receiveShadow=true
    for (const m of [o.material].flat()) if (m.emissive) lights.set(m.name,m)
  })
  const lamp=(name,level)=>{const m=lights.get(name);if(m)m.emissiveIntensity=level}
  const spin=wheels.map(o=>o.quaternion.clone())
  const neutral=steering.map(o=>o.quaternion.clone())
  const straight=helm?.quaternion.clone()
  const up=scene.position.clone().set(0,1,0)
  function present(p) {
    const angle=p.steer || 0
    for(let i=0;i<count;i++) {
      const wheel=wheels[i]
      wheel.quaternion.copy(spin[i])
      wheel.rotateX(bike ? p.wheels : i<steering.length ? p.frontSpin : p.rearSpin)
    }
    for(let i=0;i<steering.length;i++) {
      steering[i].quaternion.copy(neutral[i])
      steering[i].rotateOnWorldAxis(up,angle)
    }
    if (helm) {helm.quaternion.copy(straight);helm.rotateZ(-angle*1.6)}
    if (stand) stand.visible=p.stand<.5
    const on=bike?p.headlights:p.lights.head
    lamp('Head',on?3:.05)
    lamp('Tail',on ? .8 : .06)
    lamp('Brake',(bike?p.braking:p.lights.brake)?3:.08)
    if (!bike) {
      lamp('Reverse',p.lights.reverse?2:.04)
      lamp('TurnL',p.blinkOn&&p.lights.signalLeft?3:.02)
      lamp('TurnR',p.blinkOn&&p.lights.signalRight?3:.02)
    }
  }
  const layers=new Map()
  scene.name='hn.motor.'+spec.id
  scene.visible=false
  const show=active=>{
    if (scene.visible===active) return
    if (active) {
      model.group.traverse(o=>{
        if (!o.isMesh) return
        for(let p=o.parent;p;p=p.parent)if(p===scene)return
        layers.set(o,o.layers.mask)
        o.layers.disableAll()
      })
      model.ivName=spec.name
      model.ivPresent=present
    } else {
      for (const [o,mask] of layers) o.layers.mask=mask
      layers.clear()
      delete model.ivName
      delete model.ivPresent
    }
    scene.visible=active
  }
  model.body.add(scene)
  return {model,scene,id:spec.id,anchors:spec.anchors,show}
}
