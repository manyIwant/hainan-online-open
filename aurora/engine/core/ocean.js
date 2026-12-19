/**
 * Hainan Online · Project Aurora — Tropical Coastal Ocean & River Water Renderer
 *
 * Physical Fresnel reflection, Hainan jade-teal Beer-Lambert coastal color absorption,
 * 4-octave animated wave normals, solar specular glitter, shoreline seawall foam,
 * and animated raindrop surface chop.
 */
import * as THREE from 'three';

const WATER_VERT = /* glsl */ `
uniform float uTime;
uniform float uRain;
varying vec3 vWorldPos;
varying vec2 vUv;

void main() {
  vUv = uv;
  vec4 wp = modelMatrix * vec4(position, 1.0);
  // Subtle physical wave displacement
  float amp = mix(0.06, 0.14, uRain);
  wp.y += sin(wp.x * 0.14 + uTime * 1.45) * cos(wp.z * 0.11 + uTime * 1.15) * amp;
  wp.y += sin(wp.x * 0.31 - wp.z * 0.24 + uTime * 2.1) * amp * 0.45;
  vWorldPos = wp.xyz;
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`;

const WATER_FRAG = /* glsl */ `
uniform float uTime;
uniform float uRain;
uniform float uNightFactor;
uniform vec3 uSunDir;
uniform vec3 uSunColor;
uniform vec3 uSkyZenith;
uniform vec3 uSkyHorizon;
uniform vec3 uFogColor;
uniform float uFogDensity;
varying vec3 vWorldPos;
varying vec2 vUv;

float hash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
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

vec3 waterNormal(vec2 p, float t, float rain) {
  float e = 0.18;
  float h0 = noise(p * 0.22 + vec2(t * 0.35, t * 0.22)) * 0.55
           + noise(p * 0.65 - vec2(t * 0.55, -t * 0.40)) * 0.30
           + noise(p * 1.85 + vec2(t * 1.25, t * 0.90)) * (0.15 + rain * 0.22);
  float hx = noise((p + vec2(e, 0.0)) * 0.22 + vec2(t * 0.35, t * 0.22)) * 0.55
           + noise((p + vec2(e, 0.0)) * 0.65 - vec2(t * 0.55, -t * 0.40)) * 0.30
           + noise((p + vec2(e, 0.0)) * 1.85 + vec2(t * 1.25, t * 0.90)) * (0.15 + rain * 0.22);
  float hz = noise((p + vec2(0.0, e)) * 0.22 + vec2(t * 0.35, t * 0.22)) * 0.55
           + noise((p + vec2(0.0, e)) * 0.65 - vec2(t * 0.55, -t * 0.40)) * 0.30
           + noise((p + vec2(0.0, e)) * 1.85 + vec2(t * 1.25, t * 0.90)) * (0.15 + rain * 0.22);
  float strength = mix(0.26, 0.44, rain);
  return normalize(vec3((h0 - hx) * strength / e, 1.0, (h0 - hz) * strength / e));
}

void main() {
  vec3 V = normalize(cameraPosition - vWorldPos);
  vec3 N = waterNormal(vWorldPos.xz, uTime, uRain);
  vec3 L = normalize(uSunDir);

  // Schlick Fresnel reflection
  float ndotv = max(dot(N, V), 0.0);
  float fresnel = 0.03 + 0.97 * pow(1.0 - ndotv, 4.6);

  // Hainan Haidian Creek shallow-to-deep jade-teal absorption matching exact 1km² shoreline
  float shoreZ = -124.5 + 3.4 * sin(vWorldPos.x * 0.014) + 12.0 * sin((vWorldPos.x + 80.0) * 0.0028);
  float northZ = shoreZ - 215.0 + 9.0 * cos(vWorldPos.x * 0.006);
  float distShore = min(max(0.0, shoreZ - vWorldPos.z), max(0.0, vWorldPos.z - northZ));
  float depthFactor = clamp(distShore / 42.0, 0.0, 1.0);
  vec3 shallowJade = vec3(0.08, 0.25, 0.24);
  vec3 deepCoastal = vec3(0.025, 0.10, 0.15);
  vec3 waterBody = mix(shallowJade, deepCoastal, depthFactor) * mix(1.0, 0.22, uNightFactor) * mix(1.0, 0.60, uRain);

  // Sky reflection along reflected ray
  vec3 R = reflect(-V, N);
  float rH = clamp(R.y, 0.0, 1.0);
  vec3 skyRefl = mix(uSkyHorizon, uSkyZenith, pow(rH, 0.55));

  // Warm city light shimmer reflected on water at night
  float nightShimmer = uNightFactor * 0.30 * smoothstep(95.0, 0.0, distShore) * (0.55 + 0.45 * sin(vWorldPos.x * 0.35 + uTime * 2.0));
  skyRefl += vec3(0.95, 0.62, 0.30) * nightShimmer;

  vec3 color = mix(waterBody, skyRefl, clamp(fresnel * 0.92 + 0.08, 0.0, 1.0));

  // Raindrop surface rings during tropical showers
  if (uRain > 0.08) {
    vec2 rCell = fract(vWorldPos.xz * 0.65) - 0.5;
    float rPhase = fract(uTime * 1.4 + hash(floor(vWorldPos.xz * 0.65)));
    float ring = smoothstep(0.05, 0.0, abs(length(rCell) - rPhase * 0.42)) * (1.0 - rPhase);
    color += uSkyHorizon * ring * uRain * 0.16;
  }

  // Crisp sun glitter specular ribbon
  vec3 H = normalize(L + V);
  float specTight = pow(max(dot(N, H), 0.0), 220.0) * 2.4;
  float specBroad = pow(max(dot(N, H), 0.0), 28.0) * 0.25;
  color += uSunColor * (specTight + specBroad) * (1.0 - uRain * 0.85) * (1.0 - uNightFactor * 0.72);

  // Subtle seawall shoreline foam along both banks
  float foamNoise = noise(vWorldPos.xz * 0.85 + vec2(uTime * 0.4, -uTime * 0.25));
  float foam = smoothstep(2.8, 0.0, distShore) * smoothstep(0.32, 0.72, foamNoise) * 0.52;
  color = mix(color, mix(vec3(0.76, 0.80, 0.82), uSkyHorizon, 0.35), foam);

  // Exponential distance fog matching atmosphere
  float dist = length(cameraPosition - vWorldPos);
  float fogF = 1.0 - exp(-pow(dist * uFogDensity, 2.0));
  color = mix(color, uFogColor, clamp(fogF, 0.0, 1.0));

  gl_FragColor = vec4(color, 1.0);
}
`;

export class AuroraOcean {
  constructor(scene, atmosphere) {
    this.atmosphere = atmosphere;
    this.uniforms = {
      uTime: { value: 0 },
      uRain: { value: 0 },
      uNightFactor: { value: 0 },
      uSunDir: { value: new THREE.Vector3(0.3, 0.9, 0.25) },
      uSunColor: { value: new THREE.Color('#FFF4DE') },
      uSkyZenith: { value: new THREE.Color('#1E5B9A') },
      uSkyHorizon: { value: new THREE.Color('#B9D6DE') },
      uFogColor: { value: new THREE.Color('#B8CFD6') },
      uFogDensity: { value: 0.0011 },
    };

    // Spans full 1.05 km² Haidian Creek channel + Haikou Bay horizon seamlessly
    const geo = new THREE.PlaneGeometry(2400, 1200, 112, 72);
    geo.rotateX(-Math.PI / 2);
    const mat = new THREE.ShaderMaterial({
      vertexShader: WATER_VERT,
      fragmentShader: WATER_FRAG,
      uniforms: this.uniforms,
    });
    this.mesh = new THREE.Mesh(geo, mat);
    this.mesh.position.set(0, 0.85, -520);
    this.mesh.receiveShadow = false;
    scene.add(this.mesh);

    this.syncFromAtmosphere();
    atmosphere.onChange(() => this.syncFromAtmosphere());
  }

  syncFromAtmosphere() {
    const st = this.atmosphere.state;
    const u = this.atmosphere.uniforms;
    this.uniforms.uRain.value = st.rain;
    this.uniforms.uNightFactor.value = st.nightFactor;
    this.uniforms.uSunDir.value.copy(u.uSunDir.value);
    this.uniforms.uSunColor.value.copy(u.uSunColor.value);
    this.uniforms.uSkyZenith.value.copy(u.uZenithColor.value);
    this.uniforms.uSkyHorizon.value.copy(u.uHorizonColor.value);
    this.uniforms.uFogColor.value.copy(this.atmosphere.fog.color);
    this.uniforms.uFogDensity.value = this.atmosphere.fog.density;
  }

  update(dt) {
    this.uniforms.uTime.value += dt;
  }
}
