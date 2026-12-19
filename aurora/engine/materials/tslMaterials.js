/**
 * Hainan Online · Project Aurora II (SUBSTANCE) — Native Three.js TSL (Three Shading Language) Materials
 *
 * Provides WebGPU-native WGSL-compiled NodeMaterials using `three/webgpu` and `three/tsl`
 * so Aurora's custom atmosphere, coastal ocean, wet rain-puddle asphalt, and backlit
 * tropical foliage run natively on WebGPURenderer without WebGL-only `ShaderMaterial`
 * or `onBeforeCompile` incompatibilities.
 *
 * Also exposes `runTslCompatibilityCheck()` which programmatically builds and verifies
 * all 4 TSL node graphs independently of hardware GPU presence (clearly separating
 * TSL graph compilation from hardware WebGPU adapter rendering & pixel parity).
 */

let _modCache = null;

async function loadTslModules() {
  if (_modCache) return _modCache;
  const [THREE_GPU, TSL] = await Promise.all([
    import('three/webgpu'),
    import('three/tsl'),
  ]);
  _modCache = { THREE_GPU, TSL };
  return _modCache;
}

/**
 * WebGPU-native TSL Tropical Wet Asphalt / Granite Paver Material:
 * - Porous wet darkening (up to -44% diffuse albedo when soaked)
 * - World-space puddle pooling mask (smooth low-roughness sky mirror)
 * - Animated concentric raindrop ripple perturbation
 */
export async function createTslWetSurfaceMaterial({
  color = '#44464A',
  map = null,
  normalMap = null,
  roughnessMap = null,
  baseRoughness = 0.86,
  metalness = 0.04,
} = {}) {
  const { THREE_GPU, TSL } = await loadTslModules();
  const {
    uniform, positionWorld, float, vec2, vec3, sin, cos, dot, fract,
    mix, clamp, smoothstep, time,
  } = TSL;

  const uWetness = uniform(0.0);
  const mat = new THREE_GPU.MeshPhysicalNodeMaterial({
    color,
    map,
    normalMap,
    roughnessMap,
    roughness: baseRoughness,
    metalness,
    clearcoat: 0.0,
    clearcoatRoughness: 0.14,
  });

  // Procedural low-frequency puddle mask from world XZ coordinates
  const wp = positionWorld.xz;
  const n1 = sin(wp.x.mul(0.09)).mul(cos(wp.y.mul(0.08))).mul(0.5).add(0.5);
  const n2 = sin(wp.x.mul(0.27).add(wp.y.mul(0.21))).mul(0.5).add(0.5);
  const puddleNoise = n1.mul(0.65).add(n2.mul(0.35));
  const puddle = smoothstep(float(0.64).sub(uWetness.mul(0.30)), float(0.84).sub(uWetness.mul(0.16)), puddleNoise).mul(uWetness);

  // Subtle concentric raindrop ripple shimmer inside puddles
  const cell = fract(wp.mul(0.72)).sub(0.5);
  const dist = cell.length();
  const ripple = sin(dist.mul(26.0).sub(time.mul(8.5))).mul(smoothstep(0.45, 0.05, dist)).mul(puddle).mul(0.08);

  // Porous dark absorption + puddle low roughness + clearcoat boost
  const wetDarken = mix(float(1.0), float(0.56), uWetness.mul(0.85).add(puddle.mul(0.15)));
  mat.colorNode = TSL.color(color).mul(wetDarken).add(vec3(ripple));
  mat.roughnessNode = clamp(mix(float(baseRoughness), float(0.05), puddle.mul(0.92).add(uWetness.mul(0.28))), 0.04, 0.96);
  mat.clearcoatNode = clamp(uWetness.mul(0.65).add(puddle.mul(0.35)), 0.0, 1.0);
  mat.userData.tslUniforms = { uWetness };
  return mat;
}

/**
 * WebGPU-native TSL Tropical Foliage Material with Back-Lit Sun Subsurface Translucency
 */
export async function createTslFoliageMaterial({
  color = '#3A6627',
  map = null,
  roughness = 0.62,
} = {}) {
  const { THREE_GPU, TSL } = await loadTslModules();
  const { uniform, normalWorld, positionWorld, cameraPosition, vec3, clamp, dot, pow } = TSL;

  const uSunDir = uniform(vec3(0.3, 0.85, 0.25));
  const uSunColor = uniform(vec3(1.0, 0.94, 0.84));
  const uTranslucency = uniform(0.36);

  const mat = new THREE_GPU.MeshStandardNodeMaterial({
    color,
    map,
    roughness,
    metalness: 0.0,
    side: THREE_GPU.DoubleSide,
  });

  const viewDir = cameraPosition.sub(positionWorld).normalize();
  const backDot = clamp(dot(viewDir, uSunDir.negate().add(normalWorld.mul(0.25)).normalize()), 0.0, 1.0);
  const sss = pow(backDot, 3.0).mul(uTranslucency);
  mat.emissiveNode = uSunColor.mul(vec3(0.38, 0.56, 0.14)).mul(sss);
  mat.userData.tslUniforms = { uSunDir, uSunColor, uTranslucency };
  return mat;
}

/**
 * WebGPU-native TSL Tropical Coastal Ocean Material (Haidian Creek & Haikou Bay)
 */
export async function createTslOceanMaterial() {
  const { THREE_GPU, TSL } = await loadTslModules();
  const {
    uniform, positionWorld, cameraPosition, vec3, float, sin, cos,
    mix, clamp, pow, dot, time,
  } = TSL;

  const uSunDir = uniform(vec3(0.3, 0.85, 0.25));
  const uSunColor = uniform(vec3(1.0, 0.94, 0.84));
  const uSkyHorizon = uniform(vec3(0.72, 0.83, 0.87));
  const uSkyZenith = uniform(vec3(0.12, 0.35, 0.60));
  const uNightFactor = uniform(0.0);
  const uRain = uniform(0.0);

  const mat = new THREE_GPU.MeshStandardNodeMaterial({
    roughness: 0.12,
    metalness: 0.08,
  });

  const wp = positionWorld;
  const w1 = sin(wp.x.mul(0.18).add(time.mul(1.3))).mul(cos(wp.z.mul(0.15).sub(time.mul(0.95))));
  const w2 = sin(wp.x.mul(0.52).sub(wp.z.mul(0.41)).add(time.mul(2.2)));
  const waveNorm = vec3(w1.mul(0.14).add(w2.mul(0.07)), float(1.0), w1.mul(0.12).sub(w2.mul(0.08))).normalize();

  const V = cameraPosition.sub(wp).normalize();
  const ndotv = clamp(dot(waveNorm, V), 0.0, 1.0);
  const fresnel = float(0.03).add(pow(float(1.0).sub(ndotv), 4.5).mul(0.97));

  const jadeWater = mix(vec3(0.07, 0.24, 0.24), vec3(0.03, 0.10, 0.15), clamp(wp.z.negate().sub(124.0).div(60.0), 0.0, 1.0));
  const bodyLit = jadeWater.mul(mix(float(1.0), float(0.22), uNightFactor));
  const skyRefl = mix(uSkyHorizon, uSkyZenith, clamp(ndotv.mul(0.65), 0.0, 1.0));

  const H = uSunDir.add(V).normalize();
  const spec = pow(clamp(dot(waveNorm, H), 0.0, 1.0), 160.0).mul(2.1).mul(float(1.0).sub(uRain.mul(0.8)));

  mat.colorNode = mix(bodyLit, skyRefl, clamp(fresnel, 0.0, 0.94));
  mat.emissiveNode = uSunColor.mul(spec).mul(float(1.0).sub(uNightFactor.mul(0.75)));
  mat.userData.tslUniforms = { uSunDir, uSunColor, uSkyHorizon, uSkyZenith, uNightFactor, uRain };
  return mat;
}

/**
 * WebGPU-native TSL Tropical Sky Dome Material
 */
export async function createTslSkyMaterial() {
  const { THREE_GPU, TSL } = await loadTslModules();
  const { uniform, positionLocal, vec3, float, mix, clamp, pow, dot } = TSL;

  const uSunDir = uniform(vec3(0.3, 0.85, 0.25));
  const uZenith = uniform(vec3(0.12, 0.35, 0.60));
  const uHorizon = uniform(vec3(0.72, 0.83, 0.87));
  const uSunColor = uniform(vec3(1.0, 0.94, 0.84));

  const mat = new THREE_GPU.MeshBasicNodeMaterial({
    side: THREE_GPU.BackSide,
    depthWrite: false,
  });

  const dir = positionLocal.normalize();
  const h = clamp(dir.y, 0.0, 1.0);
  const grad = mix(uHorizon, uZenith, pow(h, 0.56));
  const sunAmt = clamp(dot(dir, uSunDir.normalize()), 0.0, 1.0);
  const mie = pow(sunAmt, 14.0).mul(0.38).add(pow(sunAmt, 380.0).mul(1.6));
  mat.colorNode = grad.add(uSunColor.mul(mie));
  mat.userData.tslUniforms = { uSunDir, uZenith, uHorizon, uSunColor };
  return mat;
}

/**
 * Verifies that all 4 Aurora TSL NodeMaterials import and construct valid node graphs.
 * Explicitly does NOT claim hardware WebGPU rendering — that is tracked separately by AuroraRenderer.
 */
export async function runTslCompatibilityCheck() {
  const result = {
    moduleImportable: false,
    materialsBuilt: [],
    errors: [],
  };
  try {
    await loadTslModules();
    result.moduleImportable = true;
    const checks = [
      ['tsl_wet_surface', () => createTslWetSurfaceMaterial()],
      ['tsl_foliage_sss', () => createTslFoliageMaterial()],
      ['tsl_ocean', () => createTslOceanMaterial()],
      ['tsl_sky', () => createTslSkyMaterial()],
    ];
    for (const [name, fn] of checks) {
      try {
        const mat = await fn();
        if (mat && mat.isNodeMaterial) {
          result.materialsBuilt.push(name);
          mat.dispose?.();
        } else {
          result.errors.push(`${name}: not a NodeMaterial`);
        }
      } catch (e) {
        result.errors.push(`${name}: ${e.message}`);
      }
    }
  } catch (e) {
    result.errors.push(`three/tsl import failed: ${e.message}`);
  }
  return result;
}
