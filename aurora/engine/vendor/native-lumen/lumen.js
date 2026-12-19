import {LUMEN_MOOD_OVERRIDES as moods} from './moods.js'
import {skyRadiance,luminance} from './physicalSky.js'
const sat=x=>Math.min(1,Math.max(0,x))
function mix(c,rgb,t){
  for(const [i,k] of ['r','g','b'].entries())c[k]+=(rgb[i]-c[k])*t
}
const linear=hex=>[1,3,5].map(i=>{
  const v=parseInt(hex.slice(i,i+2),16)/255
  return v<=.04045?v/12.92:((v+.055)/1.055)**2.4
})
const palette=Object.fromEntries(Object.entries(moods).map(([k,m])=>[k,
  Object.fromEntries(['zenith','horizon','hemiGround','hemiSky'].map(n=>[n,linear(m[n])]))]))
let previous,samples
export function atmosphere(s,sun,rain,haze,wet){
  // Integrate once per Aurora solar sample. Normalize chromaticity separately from exposure.
  if(previous!==sun){
    previous=sun
    const color=dir=>{
      const v=skyRadiance(dir,sun.dir,haze)
      return v.map(x=>Math.min(2.2,x/Math.max(1e-5,luminance(v))))
    }
    samples=[color([0,1,0]),color([0,.1,Math.sqrt(.99)])]
  }
  const day=sat((sun.elevation+6)/16),high=sat((sun.elevation-6)/30)
  const low=palette[sun.azimuth<180?'dawn':'sunset']
  const grade=name=>low[name].map((v,i)=>{
    const clear=day*(v*(1-high)+palette.noon[name][i]*high)+(1-day)*palette.night[name][i]
    return clear*(1-rain)+palette.rain[name][i]*rain
  })
  for(const [key,band,index] of [['zenith','zenith',0],['horizonAnti','horizon',1],['horizonSun','horizon',1]]){
    const c=s[key],y=.213*c.r+.715*c.g+.072*c.b
    mix(c,samples[index].map(v=>v*y),.22*day*(1-rain))
    mix(c,grade(band),.10)
  }
  // LUMEN probes' rain and night response, no lab coordinates or tower lights.
  const night=1-day
  const bounce=.64*(1-night*.62)*(1-rain*.45)+.26*night
  const ground=grade('hemiGround')
  mix(s.ambientColor,grade('hemiSky').map((v,i)=>.65*v+.35*ground[i]),.12)
  s.ambientIntensity*=1+.11*bounce
  s.envIntensity*=1+.06*wet
  s.contrast+=.014*day
  s.exposure*=2**(.09*night-.045*wet)
  s.mist*=1+.12*wet
}
