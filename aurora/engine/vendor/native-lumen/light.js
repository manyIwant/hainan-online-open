import {atmosphere} from './lumen.js';
import {skyBodies} from './solar.js';
import {lightState, exposureFromLux} from './physicalSky.js';
const date = new Date(Date.now() + 8 * 3600000)
const calendar = {year:date.getUTCFullYear(), month:date.getUTCMonth()+1, day:date.getUTCDate()}
let key, sky, bodies
const api={native:true,generation:2,wet:0};
const clamp = (v,min=0,max=1) => Math.min(max,Math.max(min,v))
function tint(color,rgb,weight) {
  color.r += (rgb[0]-color.r)*weight
  color.g += (rgb[1]-color.g)*weight
  color.b += (rgb[2]-color.b)*weight
}
// Called after the host regenerates its look, before sky, cascades and post.
export function light(s,hours,weather,wet=0) {
  api.wet=wet;
  if (!api.native || !Number.isFinite(hours)) return
  const rain = clamp(weather.rain || 0)
  const cloud = clamp(.16 + .84*(weather.gray || 0))
  const haze = 2.1 + 1.8*rain
  const k = [Math.round(hours*120),Math.round(cloud*40),Math.round(rain*40)].join('/')
  if (key !== k) {
    bodies = skyBodies(calendar,hours)
    const {sun,moon} = bodies
    sky = lightState({sunDir:sun.dir,moonDir:moon.dir,moonIllum:moon.illumination,cloudCover:cloud,rain,haze})
    key = k
    api.sample = {hours,calendar,sun,cloud,rain,lux:sky.sunLux}
  }
  const {sun,moon} = bodies
  s.skyAz = sun.azimuth
  s.skyEl = sun.elevation
  s.moonAz = moon.azimuth
  s.moonEl = moon.elevation
  const day = clamp((sun.elevation+3)/10)
  if (sun.elevation > 0) {
    s.lightAz = sun.azimuth
    s.lightEl = sun.elevation
    tint(s.lightColor,sky.sunColor.map(v=>clamp(v,0,1.25)),.42*day)
    s.lightIntensity += (clamp(sky.sunLux/23000,0,4.6)-s.lightIntensity)*.45*day
  }
  const lux = sky.skyLux + sky.sunLux*Math.max(0,sun.dir[1])
  const {exposure} = exposureFromLux(lux)
  s.exposure *= 1 + day*(clamp(exposure**.14,.92,1.09)-1)
  s.envIntensity *= 1 + day*(clamp(sky.skyLux/18000,.8,1.15)-1)*.5
  tint(s.ambientColor,sky.skyColor,.12*day)
  tint(s.fogColor,sky.skyColor.map(v=>v*.68),(.15+.12*rain)*day)
  s.fog *= 1.07 + rain*.18
  if(api.generation===2) atmosphere(s,sun,rain,haze,api.wet||0)
  s.bloom *= .68
  s.saturation *= .85
}

export const getLightSample=()=>api.sample;
