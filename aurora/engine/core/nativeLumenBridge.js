/** Maps the existing 8815 team-authored LUMEN correction to the independent scene. */
import * as THREE from 'three';
import {light,getLightSample} from '../vendor/native-lumen/light.js';
import {skyBodies,directionFromAzEl} from '../vendor/native-lumen/solar.js';
export function applyNativeLumen(atmo) {
  const st=atmo.state,u=atmo.uniforms,clamp=(x,l=0,h=1)=>Math.max(l,Math.min(h,x));
  const now=new Date(Date.now()+8*3600000),date={year:now.getUTCFullYear(),month:now.getUTCMonth()+1,day:now.getUTCDate()};
  const bodies=skyBodies(date,st.hours),sun=bodies.sun,moon=bodies.moon,lit=sun.elevation>0?sun:moon;
  const s={
    skyAz:sun.azimuth,skyEl:sun.elevation,moonAz:moon.azimuth,moonEl:moon.elevation,
    lightAz:lit.azimuth,lightEl:lit.elevation,lightColor:atmo.sunLight.color.clone(),
    lightIntensity:atmo.sunLight.intensity,exposure:st.exposure,envIntensity:1,
    ambientColor:atmo.hemiLight.color.clone(),ambientIntensity:atmo.hemiLight.intensity,
    fogColor:atmo.fog.color.clone(),fog:atmo.fog.density,
    zenith:u.uZenithColor.value.clone(),horizonAnti:u.uHorizonColor.value.clone(),
    horizonSun:u.uHorizonColor.value.clone(),bloom:1,saturation:1,contrast:1,mist:1,
  };
  light(s,st.hours,{rain:st.rain||0,gray:clamp((st.cloudCover-.16)/.84)},st.wetness||0);
  const vec=new THREE.Vector3(...directionFromAzEl(s.lightAz,s.lightEl));
  u.uSunDir.value.copy(vec);atmo.sunLight.position.copy(vec).multiplyScalar(220);
  u.uSunColor.value.copy(s.lightColor);u.uZenithColor.value.copy(s.zenith);
  u.uHorizonColor.value.copy(s.horizonAnti).lerp(s.horizonSun,.5);
  atmo.sunLight.color.copy(s.lightColor);atmo.sunLight.intensity=s.lightIntensity;
  atmo.hemiLight.color.copy(s.ambientColor);atmo.hemiLight.intensity=s.ambientIntensity;
  atmo.fog.color.copy(s.fogColor);atmo.fog.density=s.fog;
  atmo.renderer.toneMappingExposure=s.exposure;atmo.scene.environmentIntensity=s.envIntensity;
  Object.assign(st,{sunColor:s.lightColor.getHex(),sunIntensity:s.lightIntensity,exposure:s.exposure,fogDensity:s.fog,lumen:{...getLightSample(),lightAz:s.lightAz,lightEl:s.lightEl}});
}
