/**
 * Hainan Online · Project Aurora — Tropical Atmosphere, Sky Dome, Dynamic Sun & PMREM IBL
 *
 * Models Hainan's lat=20.04°N solar arc, humid Rayleigh + Mie coastal scattering,
 * procedural drifting tropical cumulus clouds, night stars, exponential coastal fog,
 * and real-time PMREM environment map baking for physically accurate reflections.
 */
import * as THREE from 'three';
import { IWeatherController } from '../interfaces/contracts.js';
import {AuthorizedWeather,solarAngles,lunarAngles} from './authorizedWeather.js';
import {applyNativeLumen} from './nativeLumenBridge.js';

export const MOOD_PRESETS = {
  dawn: {
    id: 'dawn',
    label: '清晨 · 晨雾微光',
    hours: 6.25,
    rain: 0.0,
    wetness: 0.22,
    cloudCover: 0.42,
    exposure: 1.04,
    fogDensity: 0.0024,
    zenith: '#2E4C73',
    horizon: '#E2A988',
    sunColor: '#FFB678',
    sunIntensity: 2.35,
    hemiSky: '#98B2CE',
    hemiGround: '#4A433B',
    hemiIntensity: 0.72,
    fogColor: '#CFA992',
    nightFactor: 0.22,
  },
  noon: {
    id: 'noon',
    label: '正午 · 热带烈日',
    hours: 12.5,
    rain: 0.0,
    wetness: 0.0,
    cloudCover: 0.34,
    exposure: 0.98,
    fogDensity: 0.0011,
    zenith: '#1E5B9A',
    horizon: '#B9D6DE',
    sunColor: '#FFF4DE',
    sunIntensity: 3.65,
    hemiSky: '#9DC9E8',
    hemiGround: '#595349',
    hemiIntensity: 0.88,
    fogColor: '#B8CFD6',
    nightFactor: 0.0,
  },
  sunset: {
    id: 'sunset',
    label: '黄昏 · 椰城晚霞',
    hours: 17.85,
    rain: 0.0,
    wetness: 0.08,
    cloudCover: 0.48,
    exposure: 1.08,
    fogDensity: 0.0019,
    zenith: '#243C66',
    horizon: '#E68A54',
    sunColor: '#FF8D42',
    sunIntensity: 2.75,
    hemiSky: '#B98878',
    hemiGround: '#3E332C',
    hemiIntensity: 0.66,
    fogColor: '#C98967',
    nightFactor: 0.38,
  },
  night: {
    id: 'night',
    label: '夜晚 · 骑楼灯火',
    hours: 21.25,
    rain: 0.0,
    wetness: 0.14,
    cloudCover: 0.26,
    exposure: 1.15,
    fogDensity: 0.0026,
    zenith: '#070F1F',
    horizon: '#172740',
    sunColor: '#6E8BB8',   // cool coastal moonlight
    sunIntensity: 0.42,
    hemiSky: '#233859',
    hemiGround: '#1E1A16',
    hemiIntensity: 0.46,
    fogColor: '#121E30',
    nightFactor: 1.0,
  },
  rain: {
    id: 'rain',
    label: '雨天 · 骤雨湿街',
    hours: 16.65,
    rain: 0.92,
    wetness: 0.96,
    cloudCover: 0.88,
    exposure: 0.96,
    fogDensity: 0.0036,
    zenith: '#394652',
    horizon: '#7C8B94',
    sunColor: '#B6C4CE',
    sunIntensity: 0.95,
    hemiSky: '#7A8C99',
    hemiGround: '#303438',
    hemiIntensity: 0.92,
    fogColor: '#74828B',
    nightFactor: 0.58,
  },
};

const SKY_VERT = /* glsl */ `
varying vec3 vWorldDir;
void main() {
  vec4 wp = modelMatrix * vec4(position, 1.0);
  vWorldDir = normalize(position);
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`;

const SKY_FRAG = /* glsl */ `
uniform vec3 uSunDir;
uniform vec3 uZenithColor;
uniform vec3 uHorizonColor;
uniform vec3 uSunColor;
uniform float uCloudCover;
uniform float uNightFactor;
uniform float uRain;
uniform float uTime;
varying vec3 vWorldDir;

float hash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}
float noise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),
    mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x),
    f.y
  );
}
float fbm(vec2 p) {
  float v = 0.0;
  float a = 0.5;
  for (int i = 0; i < 4; i++) {
    v += a * noise(p);
    p = p * 2.06 + vec2(17.1, 31.7);
    a *= 0.5;
  }
  return v;
}

void main() {
  vec3 dir = normalize(vWorldDir);
  float h = clamp(dir.y, 0.0, 1.0);

  // Rayleigh + coastal humidity gradient
  float grad = pow(h, 0.52);
  vec3 sky = mix(uHorizonColor, uZenithColor, grad);

  // Humid Mie forward scattering around solar disk
  float sunCos = max(dot(dir, normalize(uSunDir)), 0.0);
  float mie = pow(sunCos, 6.0) * 0.34 + pow(sunCos, 48.0) * 0.45;
  float sunDisk = smoothstep(0.9985, 0.9996, sunCos) * (1.0 - uRain * 0.92) * (1.0 - uNightFactor * 0.85);
  sky += uSunColor * mie * (1.0 - uRain * 0.78) * (1.0 - uNightFactor * 0.75);
  sky += uSunColor * sunDisk * 3.8;

  // Tropical cumulus cloud layer projected onto sky plane
  if (dir.y > 0.025) {
    vec2 cloudUV = dir.xz / (dir.y + 0.18) * 1.45 + vec2(uTime * 0.008, uTime * 0.004);
    float c = fbm(cloudUV);
    float thresh = mix(0.60, 0.32, uCloudCover);
    float cloudMask = smoothstep(thresh, thresh + 0.24, c) * smoothstep(0.025, 0.16, dir.y);
    // Cloud self-lighting: warm sunlit edge vs humid cool base
    vec3 cloudLit = mix(vec3(0.94, 0.95, 0.96), uSunColor * 1.15, 0.45);
    vec3 cloudDark = mix(uHorizonColor * 0.72, vec3(0.24, 0.29, 0.35), uRain * 0.7 + uNightFactor * 0.7);
    float sunEdge = clamp(sunCos * 0.6 + 0.35, 0.0, 1.0);
    vec3 cloudCol = mix(cloudDark, cloudLit, sunEdge * (1.0 - uRain * 0.65) * (1.0 - uNightFactor * 0.82));
    sky = mix(sky, cloudCol, cloudMask * mix(0.82, 0.95, uRain));
  }

  // Subtle stars at night
  if (uNightFactor > 0.55 && dir.y > 0.12 && uRain < 0.25) {
    vec2 starUV = floor(dir.xz / (dir.y + 0.1) * 180.0);
    float st = step(0.9965, hash(starUV)) * (uNightFactor - 0.55) * 1.8 * smoothstep(0.12, 0.4, dir.y);
    sky += vec3(0.85, 0.90, 1.0) * st;
  }

  gl_FragColor = vec4(sky, 1.0);
}
`;

/**
 * Computes Haikou (lat ~20.04°N) sun direction vector from decimal hours [0..24].
 * +X = East, +Y = Up, +Z = South.
 */
export function sunDirectionAtHour(hours) {
  // Sunrise ~6:00 (+X East), Noon ~12:15 (high south +Y/+Z), Sunset ~18:30 (-X West)
  const dayAngle = ((hours - 6.0) / 12.5) * Math.PI;
  const elev = Math.sin(dayAngle) * 1.26; // max ~72 deg tropical noon
  const azim = Math.cos(dayAngle);
  if (elev <= -0.05) {
    // Moonlight from high southeast-west arc
    return new THREE.Vector3(-0.45, 0.62, 0.64).normalize();
  }
  const y = Math.max(0.06, Math.sin(elev));
  const horiz = Math.cos(Math.max(0.06, elev));
  const x = azim * horiz;
  const z = 0.28 * horiz; // slight southern solar inclination (lat 20°N)
  return new THREE.Vector3(x, y, z).normalize();
}

function authorizedDirection(hours) {
  const sun=solarAngles(hours), a=sun.elevation < -3 ? lunarAngles(hours) : sun;
  const az=a.azimuth*Math.PI/180, el=a.elevation*Math.PI/180;
  return new THREE.Vector3(Math.sin(az)*Math.cos(el),Math.sin(el),-Math.cos(az)*Math.cos(el)).normalize();
}
export class AuroraAtmosphere extends IWeatherController {
  constructor(scene, renderer, {authorizedEnvironment=false}={}) {
    super();
    this.scene = scene;
    this.renderer = renderer;
    this.state = { ...MOOD_PRESETS.noon };
    this.authorizedWeather=authorizedEnvironment?new AuthorizedWeather(this.state.hours):null;
    this.environmentAuto=false; this._environmentTick=0;
    this.pmrem = new THREE.PMREMGenerator(renderer);
    this.pmrem.compileEquirectangularShader();
    this._envRT = null;

    // Dedicated offscreen scene for fast PMREM sky baking
    this._skyBakeScene = new THREE.Scene();
    this.uniforms = {
      uSunDir: { value: new THREE.Vector3(0.3, 0.9, 0.25).normalize() },
      uZenithColor: { value: new THREE.Color('#1E5B9A') },
      uHorizonColor: { value: new THREE.Color('#B9D6DE') },
      uSunColor: { value: new THREE.Color('#FFF4DE') },
      uCloudCover: { value: 0.34 },
      uNightFactor: { value: 0.0 },
      uRain: { value: 0.0 },
      uTime: { value: 0.0 },
    };

    const skyMat = new THREE.ShaderMaterial({
      vertexShader: SKY_VERT,
      fragmentShader: SKY_FRAG,
      uniforms: this.uniforms,
      side: THREE.BackSide,
      depthWrite: false,
    });
    this.skyDome = new THREE.Mesh(new THREE.SphereGeometry(950, 32, 20), skyMat);
    this.skyDome.frustumCulled = false;
    this.scene.add(this.skyDome);

    this._bakeDome = new THREE.Mesh(new THREE.SphereGeometry(40, 24, 16), skyMat);
    this._skyBakeScene.add(this._bakeDome);

    // Physical lighting rig: Directional Sun (or CSM-synced) + Hemisphere Sky/Ground GI
    this.sunLight = new THREE.DirectionalLight('#FFF4DE', 3.5);
    this.sunLight.castShadow = true;
    this.sunLight.shadow.mapSize.set(2048, 2048);
    this.sunLight.shadow.camera.near = 10;
    this.sunLight.shadow.camera.far = 520;
    const d = 175;
    this.sunLight.shadow.camera.left = -d;
    this.sunLight.shadow.camera.right = d;
    this.sunLight.shadow.camera.top = d;
    this.sunLight.shadow.camera.bottom = -d;
    this.sunLight.shadow.bias = -0.0005;
    this.sunLight.shadow.normalBias = 0.035;
    this.scene.add(this.sunLight);
    this.scene.add(this.sunLight.target);

    this.hemiLight = new THREE.HemisphereLight('#9DC9E8', '#595349', 0.88);
    this.scene.add(this.hemiLight);

    this.fog = new THREE.FogExp2('#B8CFD6', 0.0011);
    this.scene.fog = this.fog;

    this._listeners = new Set();
    this.applyMoodPreset('noon');
  }

  onChange(fn) {
    this._listeners.add(fn);
    return () => this._listeners.delete(fn);
  }

  _notify() {
    for (const fn of this._listeners) fn(this.state);
  }

  _bakeIBL() {
    const prev = this._envRT;
    this._envRT = this.pmrem.fromScene(this._skyBakeScene, 0.03);
    this.scene.environment = this._envRT.texture;
    if (prev) prev.dispose();
  }

  applyMoodPreset(presetId) {
    const p = MOOD_PRESETS[presetId] || MOOD_PRESETS.noon;
    this.state = { ...p, preset: p.id };
    const sunDir = this.authorizedWeather ? authorizedDirection(p.hours):sunDirectionAtHour(p.hours);
    if(this.authorizedWeather){this.authorizedWeather.clock.set(p.hours);this.authorizedWeather.select(p.rain>0.5?"rain":"clear",{instant:true});}

    this.uniforms.uSunDir.value.copy(sunDir);
    this.uniforms.uZenithColor.value.set(p.zenith);
    this.uniforms.uHorizonColor.value.set(p.horizon);
    this.uniforms.uSunColor.value.set(p.sunColor);
    this.uniforms.uCloudCover.value = p.cloudCover;
    this.uniforms.uNightFactor.value = p.nightFactor;
    this.uniforms.uRain.value = p.rain;

    this.sunLight.color.set(p.sunColor);
    this.sunLight.intensity = p.sunIntensity;
    this.sunLight.position.copy(sunDir).multiplyScalar(220);
    this.sunLight.target.position.set(0, 2, -20);

    this.hemiLight.color.set(p.hemiSky);
    this.hemiLight.groundColor.set(p.hemiGround);
    this.hemiLight.intensity = p.hemiIntensity;

    this.fog.color.set(p.fogColor);
    this.fog.density = p.fogDensity;

    this.renderer.toneMappingExposure = p.exposure;
    if(this.authorizedWeather)applyNativeLumen(this);
    this._bakeIBL();
    this._notify();
  }

  /** Continuous 0..24h interpolation across Dawn -> Noon -> Sunset -> Night. */
  setTimeOfDay(hours) {
    const h = ((hours % 24) + 24) % 24;
    if(this.authorizedWeather)this.authorizedWeather.clock.set(h);
    const stops = [
      { h: 0.0,  p: MOOD_PRESETS.night },
      { h: 5.4,  p: MOOD_PRESETS.night },
      { h: 6.3,  p: MOOD_PRESETS.dawn },
      { h: 10.0, p: MOOD_PRESETS.noon },
      { h: 15.2, p: MOOD_PRESETS.noon },
      { h: 17.9, p: MOOD_PRESETS.sunset },
      { h: 19.3, p: MOOD_PRESETS.night },
      { h: 24.0, p: MOOD_PRESETS.night },
    ];
    let a = stops[0], b = stops[1];
    for (let i = 0; i < stops.length - 1; i++) {
      if (h >= stops[i].h && h <= stops[i + 1].h) {
        a = stops[i]; b = stops[i + 1];
        break;
      }
    }
    const t = Math.max(0, Math.min(1, (h - a.h) / Math.max(1e-4, b.h - a.h)));
    const lerp = (x, y) => x + (y - x) * t;
    const lerpCol = (c1, c2) => new THREE.Color(c1).lerp(new THREE.Color(c2), t);

    const rain = this.state.rain || 0;
    const rP = MOOD_PRESETS.rain;
    const sunDir = this.authorizedWeather ? authorizedDirection(h):sunDirectionAtHour(h);

    const zenith = lerpCol(a.p.zenith, b.p.zenith).lerp(new THREE.Color(rP.zenith), rain * 0.85);
    const horizon = lerpCol(a.p.horizon, b.p.horizon).lerp(new THREE.Color(rP.horizon), rain * 0.85);
    const sunCol = lerpCol(a.p.sunColor, b.p.sunColor).lerp(new THREE.Color(rP.sunColor), rain * 0.8);
    const fogCol = lerpCol(a.p.fogColor, b.p.fogColor).lerp(new THREE.Color(rP.fogColor), rain * 0.85);
    const nightF = Math.max(lerp(a.p.nightFactor, b.p.nightFactor), rain * 0.52);

    this.state = {
      ...this.state,
      preset: 'custom',
      label: `实时昼夜 · ${String(Math.floor(h)).padStart(2, '0')}:${String(Math.floor((h % 1) * 60)).padStart(2, '0')}`,
      hours: h,
      nightFactor: nightF,
      cloudCover: Math.min(0.95, lerp(a.p.cloudCover, b.p.cloudCover) + rain * 0.55),
      exposure: lerp(a.p.exposure, b.p.exposure) * (1.0 - rain * 0.06),
      fogDensity: lerp(a.p.fogDensity, b.p.fogDensity) + rain * 0.0022,
      sunColor: sunCol.getHex(),
      sunIntensity: lerp(a.p.sunIntensity, b.p.sunIntensity) * (1.0 - rain * 0.68),
    };

    this.uniforms.uSunDir.value.copy(sunDir);
    this.uniforms.uZenithColor.value.copy(zenith);
    this.uniforms.uHorizonColor.value.copy(horizon);
    this.uniforms.uSunColor.value.copy(sunCol);
    this.uniforms.uCloudCover.value = this.state.cloudCover;
    this.uniforms.uNightFactor.value = nightF;
    this.uniforms.uRain.value = rain;

    this.sunLight.color.copy(sunCol);
    this.sunLight.intensity = lerp(a.p.sunIntensity, b.p.sunIntensity) * (1.0 - rain * 0.68);
    this.sunLight.position.copy(sunDir).multiplyScalar(220);

    this.hemiLight.color.copy(lerpCol(a.p.hemiSky, b.p.hemiSky).lerp(new THREE.Color(rP.hemiSky), rain * 0.7));
    this.hemiLight.groundColor.copy(lerpCol(a.p.hemiGround, b.p.hemiGround));
    this.hemiLight.intensity = lerp(a.p.hemiIntensity, b.p.hemiIntensity);

    this.fog.color.copy(fogCol);
    this.fog.density = this.state.fogDensity;
    this.renderer.toneMappingExposure = this.state.exposure;
    if(this.authorizedWeather)applyNativeLumen(this);
    this._bakeIBL();
    this._notify();
  }

  setRain(intensity) {
    const r = Math.max(0, Math.min(1, intensity));
    this.state.rain = r;
    this.state.wetness = Math.max(r > 0.05 ? Math.min(1.0, r * 1.08) : 0.0, this.state.wetness * (r > 0.05 ? 1 : 0));
    this.setTimeOfDay(this.state.hours);
  }

  setAuthorizedWeather(mode,{instant=true}={}) {
    if(!this.authorizedWeather)return;
    this.authorizedWeather.clock.set(this.state.hours);
    this.authorizedWeather.select(mode,{instant});
    if(instant)this.applyAuthorizedEnvironment(this.authorizedWeather.state());
  }
  enableAuthorizedCycle(active) {
    if(!this.authorizedWeather)return;
    this.environmentAuto=Boolean(active);
    if(active){this.authorizedWeather.clock.set(this.state.hours);this.authorizedWeather.rain=this.state.rain||0;}
  }
  applyAuthorizedEnvironment(frame) {
    this.state.rain=frame.rain;
    this.state.wetness=Math.max(0,Math.min(1,frame.rain*1.08));
    this.setTimeOfDay(frame.hours);
    // Adapt semantic weather to our own renderer; upstream color shaders are not reused.
    const cloud={clear:.18,cloudy:.70,scales:.45,rain:.84,storm:.93,fog:.72,flood:.8,rainstorm:.97}[frame.target];
    if(cloud!==undefined){this.state.cloudCover=Math.max(this.state.cloudCover,cloud);this.uniforms.uCloudCover.value=this.state.cloudCover;}
    if(frame.target==='fog'){this.fog.density=Math.max(this.fog.density,.007);this.state.fogDensity=this.fog.density;}
  }
  getState() {
    return { ...this.state, sourceWeather:this.authorizedWeather?.state()||null, sourceCycle:this.environmentAuto };
  }

  update(dt, camera) {
    this.uniforms.uTime.value += dt;
    if(this.environmentAuto && this.authorizedWeather){
      this._environmentTick+=dt;
      // PMREM baking is expensive: update the visual environment twice per second.
      if(this._environmentTick>=.5){this.applyAuthorizedEnvironment(this.authorizedWeather.update(this._environmentTick));this._environmentTick=0}
    }
    if (camera) {
      this.skyDome.position.copy(camera.position);
    }
  }
}
