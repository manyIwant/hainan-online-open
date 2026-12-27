import {album,phrase} from './score.mjs'

function bus(ctx, dest) {
  const node = ctx.createGain()
  node.gain.value = 0
  node.connect(dest)
  return node
}

export function createAudio(ctx) {
  const noise = ctx.createBuffer(1,ctx.sampleRate*3,ctx.sampleRate)
  const samples = noise.getChannelData(0)
  for (let i=0;i<samples.length;i++) samples[i]=Math.random()*2-1
  const master = bus(ctx,ctx.destination), music = bus(ctx,master), field = bus(ctx,master)
  const echo = ctx.createDelay(), wet = bus(ctx,music)
  echo.delayTime.value = .39
  wet.gain.value = .13
  echo.connect(wet)
  const ramp = (param,level,tau=.35) => param.setTargetAtTime(level,ctx.currentTime,tau)
  const bed = (freq,rate,width,offset) => {
    const src=ctx.createBufferSource(), filter=ctx.createBiquadFilter(), gain=bus(ctx,field)
    src.buffer=noise
    src.loop=true
    filter.type='bandpass'
    filter.frequency.value=freq
    filter.Q.value=.8
    src.connect(filter).connect(gain)
    src.start(0,offset)
    const lfo=ctx.createOscillator(), depth=ctx.createGain()
    lfo.frequency.value=rate
    depth.gain.value=width
    lfo.connect(depth).connect(filter.frequency)
    lfo.start()
    return gain.gain
  }
  const surf=bed(570,.12,390,.1), breeze=bed(220,.18,110,.8), rain=bed(3300,.24,420,1.3)
  const traffic=bed(155,.095,96,1.7), street=bed(970,.23,380,2.1)
  function motor(type) {
    const osc=ctx.createOscillator(), gain=bus(ctx,field)
    osc.type=type
    osc.connect(gain)
    osc.start()
    return (level,hz) => {ramp(gain.gain,level,.12);ramp(osc.frequency,hz,.1)}
  }
  const ev=motor('sine'), engine=motor('triangle')
  let nextBird=0
  function ambience(s) {
    const open=!s.inside && s.playing
    ramp(surf, s.coast && open ? .32 : 0)
    ramp(breeze, open ? s.coast ? .25 : .07 : 0)
    ramp(rain, s.rain ? s.inside ? .025 : .095 : 0)
    ramp(traffic, open ? s.night ? .05 : .15 : 0)
    ramp(street, open ? s.busy ? .042 : .014 : 0)
    ev(open && s.electric ? .018*s.speed : 0, 120+510*s.speed)
    engine(open && s.engine ? .025+.027*s.speed : 0, 47+68*s.speed)
    if (open && !s.rain && !s.night && !s.riding && ctx.currentTime > nextBird) {
      nextBird=ctx.currentTime+9+17*Math.random()
      for(let i=0;i<3;i++) {
        const chirp=ctx.createOscillator(), gain=bus(ctx,field), at=ctx.currentTime+i*.18
        chirp.frequency.setValueAtTime(1460+220*i,at)
        chirp.frequency.exponentialRampToValueAtTime(2310-i*180,at+.1)
        gain.gain.setValueAtTime(0,at)
        gain.gain.linearRampToValueAtTime(.013,at+.03)
        gain.gain.exponentialRampToValueAtTime(.00005,at+.145)
        chirp.connect(gain)
        chirp.start(at)
        chirp.stop(at+.15)
      }
    }
  }
  let track, id, index=0, next=0
  function update(scene,current,vol,paused) {
    const t=ctx.currentTime
    ramp(master.gain,vol.master,.035)
    ramp(music.gain,paused?0:vol.music*(globalThis.__ivMusicDuck??1),.06)
    ramp(field.gain,vol.ambient,.06)
    ambience(scene)
    if (id!==current) {
      if (track) {
        const old=track
        ramp(old.gain,0,.28)
        setTimeout(()=>old.disconnect(),2200)
      }
      track=bus(ctx,music)
      track.connect(echo)
      ramp(track.gain,1,.24)
      id=current
      next=t+.035
      index=0
    }
    if (paused || !vol.music || !vol.master) return
    const step=30/album[id][2]
    if (next<t) next=t+.02
    while(next<t+.85) {
      phrase(ctx,track,noise,id,index++,next)
      next+=step
    }
  }
  return {update,master,get steps(){return index}}
}
