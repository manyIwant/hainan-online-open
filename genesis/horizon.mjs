// Opt-in 8815 demand ranking. Runtime hook is installed only on an approved native world.
export const REVISION = '648759104e4518b8'
export const PILOT = Object.freeze(['-4_3', '-6_-4', '-8_-3'])
const tileOf = (x, z) => Math.floor(x/1000) + '_' + Math.floor(z/1000)
const clamp = (x, lo, hi) => Math.max(lo, Math.min(x, hi))

// A road may have a reverse lane. Never join crossing lines or disjoint levels.
// Edges use X east, Z south, metres. Native road endpoints are quantized to 0.1 m.
export function roadGraph(roads) {
  const edges = [], exits = new Map()
  if (!Array.isArray(roads)) return {edges, exits}
  function edge(p, q, a, b, id, w) {
    const dx = q[0] - p[0], dz = q[1] - p[1], length = Math.hypot(dx, dz)
    if (!Number.isFinite(length) || length < 0.25) return
    const e = {x:p[0], z:p[1], dx:dx/length, dz:dz/length, length, a, b, id, w}
    edges.push(e)
    if (!exits.has(a)) exits.set(a, [])
    exits.get(a).push(e)
  }
  for (const r of roads) {
    if (!r?.motor?.allowed || !Array.isArray(r.points)) continue
    const dir = r.motor.direction
    const level = (r.bridge ? 'deck' : r.tunnel ? 'tunnel' : 'ground') + '/' + r.heightReference
    const node = (p,i) => [Math.round(p[0]*10), Math.round(p[1]*10),
                           level, Math.round((r.heights?.[i] ?? 0)*10)].join('/')
    for (let i = 1; i < r.points.length; ++i) {
      const p = r.points[i-1], q = r.points[i]
      if (!Array.isArray(p) || !Array.isArray(q)) continue
      const a = node(p,i-1), b = node(q,i)
      const width = Number.isFinite(r.width) ? clamp(r.width,2,40) : 6
      if (dir === 'forward' || dir === 'both') edge(p,q,a,b,r.osmId,width)
      if (dir === 'backward' || dir === 'both') edge(q,p,b,a,r.osmId,width)
    }
  }
  return {edges, exits}
}

// One main route and (at most) one plausible junction alternative. The speed
// and velocity are 8815's motion estimate in m/s, never the camera's heading.
export function predict(graph, actor, motion) {
  const {x,z} = actor
  const {speed,vx,vz} = motion
  const mag = Math.hypot(vx,vz)
  if (![x,z,speed,mag].every(Number.isFinite) || speed < 1.5 || speed > 85 || mag < .5) return null
  const dx = vx/mag, dz = vz/mag
  const lead = Number.isFinite(motion.leadSeconds) ? clamp(motion.leadSeconds,0,8) : 0
  const distance = clamp(65+speed*(7+lead),80,420)
  let seed = null, best = Infinity
  for (const e of graph.edges) {
    const dot = dx*e.dx + dz*e.dz
    if (dot < .55) continue
    const u = clamp((x-e.x)*e.dx + (z-e.z)*e.dz,0,e.length)
    const off = Math.hypot(x-e.x-e.dx*u,z-e.z-e.dz*u)
    const score = off + (1-dot)*10
    if (off < e.w*.5+4 && score < best) {
      best = score
      seed = {e,u}
    }
  }
  if (!seed) return {basis:'motion',distance,targets:[{x:x+dx*distance,z:z+dz*distance}]}
  const targets = []
  let branched = false
  function follow(edge, u, left) {
    for (let n=0; n<32; n++) {
      const rem = edge.length-u
      if (rem >= left) break
      const candidates = []
      for (const next of graph.exits.get(edge.b) ?? []) {
        const dot = edge.dx*next.dx + edge.dz*next.dz
        if (next.b === edge.a || dot < -.25) continue
        const score = dot + (edge.id && next.id === edge.id ? .35 : 0) + .01*next.w
        candidates.push({edge:next,score})
      }
      if (!candidates.length) break
      candidates.sort((a,b)=>b.score-a.score)
      left -= rem
      if (!branched && candidates.length > 1 && left > 15) {
        branched = true
        follow(candidates[1].edge,0,left)
      }
      edge = candidates[0].edge
      u = 0
    }
    // Continue the final tangent if the remaining road is outside the active
    // traffic feed. This does not assert any new road or intersection.
    targets.unshift({x:edge.x+edge.dx*(left+u),z:edge.z+edge.dz*(left+u)})
  }
  follow(seed.e,seed.u,distance)
  return {basis:'road',distance,targets}
}

// Promote work within a native class only. Distances are scheduler rank slots.
// Keep loaded tiles, collision, predicted, mid, total demand and every LOD intact.
// Never mutate Wh1's cached raw list. Monotone rank slots retain the WASM ABI.
export function rankDemand(raw, tiles, actor, plan) {
  if (!plan) return {demand:raw,advanced:[]}
  let demand = raw
  const advanced = []
  for (const cls of ['view-near','view-far']) {
    const slots = []
    for (let i=0; i<raw.length; ++i) {
      const item = raw[i]
      if (item.cls !== cls || (item.lod !== (cls==='view-near'?'near':'far'))) continue
      const tile = tiles.get(item.key)
      if (!tile || tile.lod === item.lod || !Number.isFinite(item.distance)) continue
      const x=(item.ix+.5)*1000, z=(item.iz+.5)*1000
      const dist=Math.hypot(x-actor.x,z-actor.z)
      let gain=0
      for (let k=0; k<plan.targets.length; ++k) {
        const to=plan.targets[k]
        gain=Math.max(gain,(dist-Math.hypot(x-to.x,z-to.z))*(k ? .65 : 1))
      }
      slots.push({i,item,gain,score:item.distance-gain})
    }
    if (slots.length < 2 || slots.some((s,i)=>i && s.item.distance < slots[i-1].item.distance)) continue
    // Bounded promotions. A native near job always outranks a far job.
    const choices = slots.filter((s,i)=>i && s.gain > 1 && s.score+1 < slots[i-1].score)
      .sort((a,b)=>a.score-b.score).slice(0,plan.targets.length)
    const order = slots.slice()
    for (const c of choices) {
      const from = order.indexOf(c)
      let to = from
      while (to>0 && c.score + 1 < order[to-1].score) --to
      if (to===from) continue
      order.splice(from,1)
      order.splice(to,0,c)
      advanced.push({key:c.item.key,lod:c.item.lod,by:from-to})
    }
    if (choices.length) {
      for (let i=0;i<order.length;++i) {
        if (slots[i]===order[i]) continue
        if (demand===raw) demand=raw.slice()
        demand[slots[i].i]={...order[i].item,distance:slots[i].item.distance}
      }
    }
  }
  return {demand,advanced}
}

function matchesWorld(s) {
  const i=s?.index
  return !s?.disposed && i?.revision===REVISION && i.tileSize===1000 &&
    i.origin?.lon===110.39199951510668 && i.origin?.lat===20.029393510835042 &&
    typeof s.updateDemand==='function' && typeof s.tiles?.get==='function'
}

export function installHorizon(host, requested=false, observe=false) {
  let enabled=false, streamer=null, restore=null, error=null
  let graphCache=new WeakMap()
  let cache=null, nextPlan=0, plan=null, owner=null, info='off', last=null
  const tracking = new Map(), completions=[]
  const counts={driveFrames:0,pilotFrames:0,ownerNotNearFrames:0,groundNotReadyFrames:0,
    coverageNotReadyFrames:0,plans:0,roadPlans:0,turnPlans:0,reranks:0,promotions:0,
    tracked:0,admitted:0,pending:0,ready:0,expired:0,
    peakInflightBytes:0,peakResidentBytes:0,pressureFrames:0,plannerMs:0,maxPlannerMs:0}
  const now=()=>host.performance.now()
  function clear(reason) {
    plan=null
    owner=null
    nextPlan=0
    cache=null
    info=reason
  }
  function detach(reason) {
    restore?.()
    restore=null
    counts.expired+=tracking.size
    tracking.clear()
    graphCache=new WeakMap()
    clear(reason)
  }
  // Report what the native queue did with each hint. This is not a measure
  // of pixels painted or a claim that a hint saved the observed elapsed time.
  function sampleQueue(s) {
    if (!tracking.size) return
    const t=now()
    for (const [id,r] of tracking) {
      const tile=s.tiles.get(r.key)
      if (t-r.at>10000 || !tile) {
        counts.expired++
        tracking.delete(id)
        continue
      }
      if (r.admittedMs==null && s.demandLod?.get(r.key)===r.lod) {
        r.admittedMs=t-r.at
        counts.admitted++
      }
      if (r.pendingMs==null && tile.pending===r.lod) {
        r.pendingMs=t-r.at
        counts.pending++
      }
      if (tile.lod===r.lod && s.shows(r.key)) {
        counts.ready++
        completions.push({...r,readyMs:t-r.at})
        if (completions.length>16) completions.shift()
        tracking.delete(id)
      }
    }
  }
  function rank(s,raw) {
    const state=host.__hoBridge.state, e=state.explorer, actor=s.actorFocus
    // The native inVehicleTransition getter stays true while driving.
    // Only transit.active identifies the transient boarding/exit interval.
    if (!enabled || !e?.playing || state.mode!=='motor' || e.overlay || e.simulationPaused ||
        e.transit?.active || e.photoMode || !actor || host.document?.hidden ||
        s.frozen || s.disposed || s.destination || s.arrivalRadius || s.nearScale!==1 ||
        s.motion?.source!=='actor' || s.motion.speed<1.5 || s.stats.memoryPressure ||
        s.motionDetail?.geometryTier >= 2) {
      clear('native')
      return raw
    }
    const key=tileOf(actor.x,actor.z)
    if (!PILOT.includes(key)) {
      clear('outside-pilot')
      return raw
    }
    const t=now()
    const roads=s.trafficSources?.tiles?.get(key)
    if (owner!==key || t>=nextPlan || roads!==cache?.roads) {
      let graph=graphCache.get(roads)
      if (!graph) {
        graph=roadGraph(roads)
        if (Array.isArray(roads)) graphCache.set(roads,graph)
      }
      plan=predict(graph,actor,s.motion)
      owner=key
      nextPlan=t+180
      cache=null
      counts.plans++
      if (plan?.basis==='road') counts.roadPlans++
      if (plan?.targets.length>1) counts.turnPlans++
    }
    if (cache?.raw===raw) return cache.demand
    const {demand,advanced}=rankDemand(raw,s.tiles,actor,plan)
    cache={raw,demand,roads}
    info=plan?.basis ?? 'native'
    if (advanced.length) {
      counts.reranks++
      counts.promotions+=advanced.length
      last={owner,advanced,at:t}
      for (const hint of advanced) {
        const id=hint.key+'/'+hint.lod
        if (tracking.size>=16 || tracking.has(id)) continue
        tracking.set(id,{...hint,at:t,owner})
        counts.tracked++
      }
    }
    const elapsed=now()-t
    counts.plannerMs+=elapsed
    counts.maxPlannerMs=Math.max(counts.maxPlannerMs,elapsed)
    return demand
  }
  function attach(s) {
    const own=Object.getOwnPropertyDescriptor(s,'updateDemand')
    const original=s.updateDemand
    function wrapped(...args) {
      const raw=original.apply(this,args)
      try {
        return this===s && s===streamer ? rank(s,raw) : raw
      } catch (exc) {
        fail(exc)
        return raw
      }
    }
    s.updateDemand=wrapped
    restore=()=>{
      if (s.updateDemand!==wrapped) return
      if (own) Object.defineProperty(s,'updateDemand',own)
      else delete s.updateDemand
    }
    info='native'
  }
  function fail(exc) {
    observe=false
    enabled=false
    error=String(exc?.message ?? exc).slice(0,120)
    detach('error')
  }
  function frame(sample=true) {
    if (!enabled && !observe) return
    try {
      const state=host.__hoBridge?.state
      const s=state?.explorer?.streetBikeFeed?.()
      if (streamer!==s || s?.disposed) {
        detach('waiting')
        streamer=matchesWorld(s) ? s : null
      }
      if (!streamer) return
      if (enabled && !restore) attach(s)
      if (sample) sampleQueue(s)
      const p=state.pose
      if (!sample || state.mode!=='motor' || !p || state.explorer.simulationPaused ||
          state.explorer.transit?.active || host.document?.hidden || !(s.motion.speed>1.5)) return
      counts.driveFrames++
      const key=tileOf(p.x,p.z)
      if (!PILOT.includes(key)) return
      counts.pilotFrames++
      if (s.tiles.get(key)?.lod!=='near') counts.ownerNotNearFrames++
      if (!s.drawsGround(key)) counts.groundNotReadyFrames++
      if (!s.shows(key)) counts.coverageNotReadyFrames++
      if (s.stats.memoryPressure) counts.pressureFrames++
      counts.peakInflightBytes=Math.max(counts.peakInflightBytes,s.stats.inflightBytes)
      counts.peakResidentBytes=Math.max(counts.peakResidentBytes,s.stats.residentBytes)
    } catch (exc) { fail(exc) }
  }
  let off=null, timer=null
  function listen() {
    if (off || timer!==null) return
    if (!host.__hoBridge?.on) {
      timer=host.setTimeout(()=>{ timer=null; listen() },300)
      return
    }
    off=host.__hoBridge.on('frame',frame)
  }
  function setEnabled(value) {
    error=null
    enabled=value===true
    if (!enabled) detach('off')
    if (enabled || observe) {
      listen()
      frame(false)
    } else {
      if (timer!==null) host.clearTimeout(timer)
      timer=null
      off?.()
      off=null
      streamer=null
    }
    return enabled
  }
  function snapshot() {
    const s=streamer
    const actor=host.__hoBridge?.state?.pose
    const key=actor && tileOf(actor.x,actor.z)
    const tile=s?.tiles.get(key)
    const ring=s?.group?.parent?.getObjectByName?.('Batched HLOD tiles')
    return {enabled,attached:!!restore,info,error,revision:s?.index.revision??null,
      counts:{...counts},last,owner,plan,hlodIndices:ring?.geometry?.drawRange?.count??null,
      completions:completions.slice(),
      current:s && key ? {key,lod:tile?.lod,pending:tile?.pending,shows:s.shows(key),
        ground:s.drawsGround(key),velocity:[s.motion.vx,s.motion.vz],
        leadSeconds:s.motion.leadSeconds,latencyMs:1000*s.motion.latency}:null,
      native:s ? {...s.stats}:null}
  }
  setEnabled(requested)
  return {snapshot,setEnabled}
}

if (typeof window!=='undefined' && window.location.hostname==='127.0.0.1' &&
    ['8818','8822'].includes(window.location.port)) {
  const value=new URLSearchParams(window.location.search).get('horizon')
  window.hainanHorizon=installHorizon(window,value==='1',value==='0')
}
