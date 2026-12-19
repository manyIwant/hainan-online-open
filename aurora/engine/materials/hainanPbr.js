/**
 * Hainan Online · Project Aurora — Procedural Weathered Hainan PBR Material Synthesizer
 *
 * Generates realistic multi-channel PBR maps (Albedo, Roughness, Normal, Emissive) on
 * offscreen canvases with zero external proprietary textures. Enforces photorealistic
 * anti-plastic rules: humid tropical rain streaking, subtle base algae/dampness,
 * non-plastic sRGB albedo bounds (<= 0.80), and dynamic rain wetness + puddle ripples.
 */
import * as THREE from 'three';

function hash2(x, y) {
  const n = Math.sin(x * 127.1 + y * 311.7) * 43758.5453123;
  return n - Math.floor(n);
}

function makeCanvas(w, h) {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  return c;
}

function heightToNormalTexture(heightCanvas, strength = 2.2) {
  const w = heightCanvas.width;
  const h = heightCanvas.height;
  const src = heightCanvas.getContext('2d').getImageData(0, 0, w, h).data;
  const out = makeCanvas(w, h);
  const ctx = out.getContext('2d');
  const img = ctx.createImageData(w, h);
  const dst = img.data;

  const sample = (x, y) => {
    const wx = ((x % w) + w) % w;
    const wy = ((y % h) + h) % h;
    return src[(wy * w + wx) * 4] / 255.0;
  };

  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const dx = (sample(x + 1, y) - sample(x - 1, y)) * strength;
      const dy = (sample(x, y + 1) - sample(x, y - 1)) * strength;
      const inv = 1.0 / Math.sqrt(dx * dx + dy * dy + 1.0);
      const i = (y * w + x) * 4;
      dst[i]     = Math.round((-dx * inv * 0.5 + 0.5) * 255);
      dst[i + 1] = Math.round((dy * inv * 0.5 + 0.5) * 255);
      dst[i + 2] = Math.round((inv * 0.5 + 0.5) * 255);
      dst[i + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  const tex = new THREE.CanvasTexture(out);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.anisotropy = 8;
  return tex;
}

function wrapTex(canvas, isColor = true) {
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = isColor ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  tex.anisotropy = 8;
  return tex;
}

/**
 * Injects world-space rain puddles, porous darkening, low-roughness wet reflections,
 * and animated concentric raindrop ripples into any MeshStandardMaterial / MeshPhysicalMaterial.
 */
export function attachWetSurfaceShader(material, sharedUniforms, { puddleStrength = 0.85, porosity = 0.55 } = {}) {
  material.userData.auroraWet = { puddleStrength, porosity };
  material.onBeforeCompile = (shader) => {
    shader.uniforms.uWetness = sharedUniforms.uWetness;
    shader.uniforms.uRainTime = sharedUniforms.uRainTime;
    shader.uniforms.uPuddleStrength = { value: puddleStrength };
    shader.uniforms.uPorosity = { value: porosity };

    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>\nvarying vec3 vAuroraWorldPos;`)
      .replace(
        '#include <worldpos_vertex>',
        `#include <worldpos_vertex>\nvAuroraWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;`
      );

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
        uniform float uWetness;
        uniform float uRainTime;
        uniform float uPuddleStrength;
        uniform float uPorosity;
        varying vec3 vAuroraWorldPos;

        float auroraHash(vec2 p) {
          return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
        }
        float auroraNoise(vec2 p) {
          vec2 i = floor(p);
          vec2 f = fract(p);
          f = f * f * (3.0 - 2.0 * f);
          return mix(
            mix(auroraHash(i), auroraHash(i + vec2(1.0, 0.0)), f.x),
            mix(auroraHash(i + vec2(0.0, 1.0)), auroraHash(i + vec2(1.0, 1.0)), f.x),
            f.y
          );
        }
        float auroraPuddleMask(vec2 xz) {
          float n1 = auroraNoise(xz * 0.085);
          float n2 = auroraNoise(xz * 0.24 + 13.7);
          float raw = n1 * 0.72 + n2 * 0.28;
          return smoothstep(0.46, 0.66, raw) * uPuddleStrength;
        }
        vec2 auroraRainRipple(vec2 xz, float t) {
          vec2 cell = floor(xz * 1.15);
          vec2 local = fract(xz * 1.15) - 0.5;
          float rnd = auroraHash(cell);
          float phase = fract(t * 1.1 + rnd * 6.283);
          float d = length(local);
          float ring = sin((d - phase * 0.48) * 42.0) * exp(-d * 6.5) * (1.0 - phase);
          vec2 dir = normalize(local + vec2(1e-4));
          return dir * ring * 0.14;
        }`
      )
      .replace(
        '#include <color_fragment>',
        `#include <color_fragment>
        float _aPuddle = auroraPuddleMask(vAuroraWorldPos.xz) * uWetness;
        float _aDamp = clamp(uWetness * uPorosity + _aPuddle * 0.22, 0.0, 0.68);
        diffuseColor.rgb *= (1.0 - _aDamp * 0.56);`
      )
      .replace(
        '#include <roughnessmap_fragment>',
        `#include <roughnessmap_fragment>
        float _aPudR = auroraPuddleMask(vAuroraWorldPos.xz) * uWetness;
        roughnessFactor = mix(roughnessFactor, 0.22, uWetness * 0.55);
        roughnessFactor = mix(roughnessFactor, 0.045, _aPudR);`
      )
      .replace(
        '#include <normal_fragment_maps>',
        `#include <normal_fragment_maps>
        float _aPudN = auroraPuddleMask(vAuroraWorldPos.xz) * uWetness;
        if (_aPudN > 0.05) {
          vec2 rip = auroraRainRipple(vAuroraWorldPos.xz, uRainTime) * _aPudN;
          normal = normalize(mix(normal, normalize(vec3(rip.x, 1.0, rip.y)), _aPudN * 0.85));
        }`
      );
  };
  material.customProgramCacheKey = () => `aurora_wet_${puddleStrength}_${porosity}`;
  return material;
}

/**
 * Creates a weathered Hainan asphalt road material with subtle lane dashes & dynamic rain puddles.
 */
export function createAsphaltMaterial(sharedUniforms, { hasCenterLine = true } = {}) {
  const S = 512;
  const colC = makeCanvas(S, S);
  const roughC = makeCanvas(S, S);
  const hgtC = makeCanvas(S, S);
  const cCtx = colC.getContext('2d');
  const rCtx = roughC.getContext('2d');
  const hCtx = hgtC.getContext('2d');

  // Aged dark warm-slate asphalt base
  cCtx.fillStyle = '#31353B';
  cCtx.fillRect(0, 0, S, S);
  rCtx.fillStyle = '#D4D4D4';
  rCtx.fillRect(0, 0, S, S);
  hCtx.fillStyle = '#808080';
  hCtx.fillRect(0, 0, S, S);

  // Fine mineral aggregate speckle + tire track sheen
  for (let i = 0; i < 16000; i++) {
    const x = Math.floor(hash2(i, 1.3) * S);
    const y = Math.floor(hash2(i, 7.1) * S);
    const v = Math.floor(38 + hash2(i, 3.7) * 34);
    const sz = hash2(i, 9.2) > 0.82 ? 2 : 1;
    cCtx.fillStyle = `rgb(${v},${v + 2},${v + 5})`;
    cCtx.fillRect(x, y, sz, sz);
    const hv = Math.floor(105 + hash2(i, 5.5) * 48);
    hCtx.fillStyle = `rgb(${hv},${hv},${hv})`;
    hCtx.fillRect(x, y, sz, sz);
  }
  // Subtle longitudinal tire wear bands
  for (const bx of [S * 0.25, S * 0.75]) {
    const g = cCtx.createLinearGradient(bx - 42, 0, bx + 42, 0);
    g.addColorStop(0, 'rgba(20,22,26,0)');
    g.addColorStop(0.5, 'rgba(18,20,24,0.28)');
    g.addColorStop(1, 'rgba(20,22,26,0)');
    cCtx.fillStyle = g;
    cCtx.fillRect(bx - 42, 0, 84, S);

    const rg = rCtx.createLinearGradient(bx - 42, 0, bx + 42, 0);
    rg.addColorStop(0, 'rgba(170,170,170,0)');
    rg.addColorStop(0.5, 'rgba(155,155,155,0.45)');
    rg.addColorStop(1, 'rgba(170,170,170,0)');
    rCtx.fillStyle = rg;
    rCtx.fillRect(bx - 42, 0, 84, S);
  }
  // Faded center dashed line & subtle edge lines
  if (hasCenterLine) {
    cCtx.fillStyle = 'rgba(206, 186, 128, 0.72)';
    for (let y = 24; y < S; y += 128) {
      cCtx.fillRect(S * 0.5 - 5, y, 10, 68);
    }
    cCtx.fillStyle = 'rgba(196, 198, 200, 0.55)';
    cCtx.fillRect(14, 0, 7, S);
    cCtx.fillRect(S - 21, 0, 7, S);
  }

  const mat = new THREE.MeshPhysicalMaterial({
    map: wrapTex(colC, true),
    roughnessMap: wrapTex(roughC, false),
    normalMap: heightToNormalTexture(hgtC, 1.8),
    normalScale: new THREE.Vector2(0.7, 0.7),
    roughness: 0.88,
    metalness: 0.0,
    clearcoat: 0.0,
    clearcoatRoughness: 0.08,
  });
  return attachWetSurfaceShader(mat, sharedUniforms, { puddleStrength: 0.92, porosity: 0.65 });
}

/**
 * Creates weathered granite sidewalk or Zhongshan Rd heritage brick paver PBR material.
 */
export function createPaverMaterial(sharedUniforms, kind = 'granite') {
  const S = 512;
  const colC = makeCanvas(S, S);
  const roughC = makeCanvas(S, S);
  const hgtC = makeCanvas(S, S);
  const cCtx = colC.getContext('2d');
  const rCtx = roughC.getContext('2d');
  const hCtx = hgtC.getContext('2d');

  const isBrick = kind === 'brick';
  cCtx.fillStyle = isBrick ? '#4A433D' : '#585A5C'; // mortar joints
  cCtx.fillRect(0, 0, S, S);
  rCtx.fillStyle = '#EAEAEA';
  rCtx.fillRect(0, 0, S, S);
  hCtx.fillStyle = '#383838';
  hCtx.fillRect(0, 0, S, S);

  const cols = isBrick ? 8 : 6;
  const rows = isBrick ? 16 : 6;
  const tw = S / cols;
  const th = S / rows;

  for (let r = 0; r < rows; r++) {
    const offX = isBrick && (r % 2 === 1) ? tw * 0.5 : 0;
    for (let c = -1; c <= cols; c++) {
      const rnd = hash2(c * 13 + 3, r * 17 + 7);
      const x = c * tw + offX + 2;
      const y = r * th + 2;
      if (isBrick) {
        const cr = Math.round(138 + rnd * 32);
        const cg = Math.round(120 + rnd * 26);
        const cb = Math.round(102 + rnd * 22);
        cCtx.fillStyle = `rgb(${cr},${cg},${cb})`;
      } else {
        const g = Math.round(136 + rnd * 26);
        cCtx.fillStyle = `rgb(${g + 4},${g + 2},${g - 2})`;
      }
      cCtx.fillRect(x, y, tw - 4, th - 4);
      const rv = Math.round(168 + rnd * 46);
      rCtx.fillStyle = `rgb(${rv},${rv},${rv})`;
      rCtx.fillRect(x, y, tw - 4, th - 4);
      const hv = Math.round(170 + rnd * 38);
      hCtx.fillStyle = `rgb(${hv},${hv},${hv})`;
      hCtx.fillRect(x, y, tw - 4, th - 4);
    }
  }
  // Subtle damp moss/wear variation
  for (let i = 0; i < 3500; i++) {
    const x = Math.floor(hash2(i, 2.9) * S);
    const y = Math.floor(hash2(i, 8.3) * S);
    cCtx.fillStyle = hash2(i, 4.4) > 0.5 ? 'rgba(30,36,28,0.14)' : 'rgba(210,205,195,0.10)';
    cCtx.fillRect(x, y, 2, 2);
  }

  const mat = new THREE.MeshPhysicalMaterial({
    map: wrapTex(colC, true),
    roughnessMap: wrapTex(roughC, false),
    normalMap: heightToNormalTexture(hgtC, 1.9),
    normalScale: new THREE.Vector2(0.55, 0.55),
    roughness: 0.84,
    metalness: 0.0,
    clearcoat: 0.0,
    clearcoatRoughness: 0.12,
  });
  return attachWetSurfaceShader(mat, sharedUniforms, { puddleStrength: 0.72, porosity: 0.52 });
}

/**
 * Synthesizes authentic weathered Hainan Qilou / coastal building facade PBR material
 * with ground-floor Nanyang arcade arches, louvered windows, rain streaks, base dampness,
 * and warm interior night-time emissive map.
 */
export function createBuildingFacadeMaterial({ baseColor = '#C4B399', trimColor = '#8E7B62', arcade = true, seed = 1 }) {
  const S = 512;
  const colC = makeCanvas(S, S);
  const roughC = makeCanvas(S, S);
  const hgtC = makeCanvas(S, S);
  const emC = makeCanvas(S, S);

  const cCtx = colC.getContext('2d');
  const rCtx = roughC.getContext('2d');
  const hCtx = hgtC.getContext('2d');
  const eCtx = emC.getContext('2d');

  // Base weathered plaster
  cCtx.fillStyle = baseColor;
  cCtx.fillRect(0, 0, S, S);
  rCtx.fillStyle = '#D8D8D8'; // matte plaster ~0.85
  rCtx.fillRect(0, 0, S, S);
  hCtx.fillStyle = '#9C9C9C';
  hCtx.fillRect(0, 0, S, S);
  eCtx.fillStyle = '#000000';
  eCtx.fillRect(0, 0, S, S);

  // Subtle humid stucco grain & vertical tropical rain streaks
  for (let i = 0; i < 6500; i++) {
    const x = Math.floor(hash2(i + seed * 31, 1.1) * S);
    const y = Math.floor(hash2(i + seed * 17, 6.7) * S);
    cCtx.fillStyle = hash2(i, 3.3) > 0.5 ? 'rgba(55,48,40,0.08)' : 'rgba(225,218,205,0.07)';
    cCtx.fillRect(x, y, 3, 2);
  }
  for (let i = 0; i < 42; i++) {
    const x = Math.floor(hash2(i + seed * 11, 2.3) * S);
    const y0 = Math.floor(hash2(i + seed * 19, 8.9) * S * 0.7);
    const len = 35 + Math.floor(hash2(i, 4.1) * 95);
    const g = cCtx.createLinearGradient(0, y0, 0, y0 + len);
    g.addColorStop(0, 'rgba(38,40,34,0.22)');
    g.addColorStop(1, 'rgba(38,40,34,0.0)');
    cCtx.fillStyle = g;
    cCtx.fillRect(x, y0, 4 + (i % 5), len);
  }

  // Horizontal cornice bands & pilasters
  const floors = 4;
  const fh = S / floors;
  const bays = 4;
  const bw = S / bays;

  for (let f = 0; f < floors; f++) {
    const yTop = f * fh;
    const isGround = f === floors - 1;

    // Cornice ledge between stories
    cCtx.fillStyle = trimColor;
    cCtx.fillRect(0, yTop, S, 10);
    hCtx.fillStyle = '#EBEBEB';
    hCtx.fillRect(0, yTop, S, 10);
    // Rain shadow under cornice
    const cg = cCtx.createLinearGradient(0, yTop + 10, 0, yTop + 26);
    cg.addColorStop(0, 'rgba(26,24,20,0.34)');
    cg.addColorStop(1, 'rgba(26,24,20,0.0)');
    cCtx.fillStyle = cg;
    cCtx.fillRect(0, yTop + 10, S, 16);

    for (let b = 0; b < bays; b++) {
      const bx = b * bw;
      // Vertical pilaster
      cCtx.fillStyle = trimColor;
      cCtx.fillRect(bx, yTop, 12, fh);
      hCtx.fillStyle = '#D4D4D4';
      hCtx.fillRect(bx, yTop, 12, fh);

      if (isGround && arcade) {
        // Nanyang Qilou colonnade arch + warm lit shopfront recess
        const ax = bx + 20;
        const aw = bw - 28;
        const ay = yTop + 18;
        const ah = fh - 22;
        cCtx.fillStyle = '#25211D';
        cCtx.fillRect(ax, ay + aw * 0.35, aw, ah - aw * 0.35);
        cCtx.beginPath();
        cCtx.arc(ax + aw * 0.5, ay + aw * 0.36, aw * 0.5, Math.PI, 0);
        cCtx.fill();
        hCtx.fillStyle = '#222222';
        hCtx.fillRect(ax, ay + 12, aw, ah - 12);
        // Shopfront warm interior glow at night
        const lit = hash2(b + seed * 7, f + 3) > 0.25;
        if (lit) {
          cCtx.fillStyle = '#4B3C2B';
          cCtx.fillRect(ax + 8, ay + 34, aw - 16, ah - 40);
          rCtx.fillStyle = '#2A2A2A';
          rCtx.fillRect(ax + 8, ay + 34, aw - 16, ah - 40);
          eCtx.fillStyle = hash2(b, seed) > 0.5 ? '#FFB96A' : '#FFD394';
          eCtx.fillRect(ax + 10, ay + 36, aw - 20, ah - 46);
        }
      } else {
        // Upper floor louvered / recessed window with sill
        const wx = bx + 26;
        const wy = yTop + 26;
        const ww = bw - 40;
        const wh = fh - 48;
        // Trim frame
        cCtx.fillStyle = trimColor;
        cCtx.fillRect(wx - 5, wy - 5, ww + 10, wh + 12);
        hCtx.fillStyle = '#D0D0D0';
        hCtx.fillRect(wx - 5, wy - 5, ww + 10, wh + 12);
        // Dark reflective glass interior
        cCtx.fillStyle = '#1E272E';
        cCtx.fillRect(wx, wy, ww, wh);
        rCtx.fillStyle = '#1C1C1C'; // specular glass
        rCtx.fillRect(wx, wy, ww, wh);
        hCtx.fillStyle = '#2E2E2E';
        hCtx.fillRect(wx, wy, ww, wh);
        // Mullions
        cCtx.fillStyle = trimColor;
        cCtx.fillRect(wx + ww * 0.5 - 2, wy, 4, wh);
        cCtx.fillRect(wx, wy + wh * 0.45, ww, 3);
        // Selective warm lit rooms at night (~38% occupied)
        if (hash2(b * 5 + seed * 13, f * 9 + 1) > 0.60) {
          eCtx.fillStyle = hash2(b + f, seed * 3) > 0.4 ? '#FFBE70' : '#FFE0A8';
          eCtx.fillRect(wx + 3, wy + 3, ww - 6, wh - 6);
        }
      }
    }
  }

  // Ground-level dampness & humidity darkening (tropical weathering)
  const dampG = cCtx.createLinearGradient(0, S - 46, 0, S);
  dampG.addColorStop(0, 'rgba(32,36,28,0.0)');
  dampG.addColorStop(1, 'rgba(26,30,24,0.44)');
  cCtx.fillStyle = dampG;
  cCtx.fillRect(0, S - 46, S, 46);

  const map = wrapTex(colC, true);
  const rMap = wrapTex(roughC, false);
  const nMap = heightToNormalTexture(hgtC, 2.4);
  const eMap = wrapTex(emC, true);

  return new THREE.MeshStandardMaterial({
    map,
    roughnessMap: rMap,
    normalMap: nMap,
    normalScale: new THREE.Vector2(0.85, 0.85),
    emissive: new THREE.Color('#FFBE72'),
    emissiveMap: eMap,
    emissiveIntensity: 0.0, // modulated dynamically by time-of-day (night/sunset/rain)
    roughness: 0.88,
    metalness: 0.05,
  });
}

/**
 * Creates coastal ground & seawall material for terrain mesh.
 */
export function createTerrainMaterial(sharedUniforms) {
  const S = 512;
  const colC = makeCanvas(S, S);
  const hgtC = makeCanvas(S, S);
  const cCtx = colC.getContext('2d');
  const hCtx = hgtC.getContext('2d');

  cCtx.fillStyle = '#5B6254';
  cCtx.fillRect(0, 0, S, S);
  hCtx.fillStyle = '#808080';
  hCtx.fillRect(0, 0, S, S);
  for (let i = 0; i < 12000; i++) {
    const x = Math.floor(hash2(i, 2.1) * S);
    const y = Math.floor(hash2(i, 9.7) * S);
    const v = hash2(i, 5.1);
    cCtx.fillStyle = v > 0.55 ? 'rgba(72,88,58,0.32)' : 'rgba(98,92,80,0.28)';
    cCtx.fillRect(x, y, 3, 3);
    const hv = Math.floor(110 + v * 36);
    hCtx.fillStyle = `rgb(${hv},${hv},${hv})`;
    hCtx.fillRect(x, y, 2, 2);
  }
  const map = wrapTex(colC, true);
  map.repeat.set(36, 28);
  const nMap = heightToNormalTexture(hgtC, 1.5);
  nMap.repeat.set(36, 28);

  const mat = new THREE.MeshStandardMaterial({
    map,
    normalMap: nMap,
    roughness: 0.92,
    metalness: 0.0,
  });
  return attachWetSurfaceShader(mat, sharedUniforms, { puddleStrength: 0.35, porosity: 0.45 });
}

/**
 * Generates weathered Haikou red-brick albedo + normal maps for the 28m Clock Tower GLB.
 */
export function createWeatheredBrickMaps() {
  const S = 512;
  const colC = makeCanvas(S, S);
  const hgtC = makeCanvas(S, S);
  const cCtx = colC.getContext('2d');
  const hCtx = hgtC.getContext('2d');

  // Aged lime mortar background
  cCtx.fillStyle = '#9C907E';
  cCtx.fillRect(0, 0, S, S);
  hCtx.fillStyle = '#404040';
  hCtx.fillRect(0, 0, S, S);

  const rows = 20, cols = 8;
  const bh = S / rows, bw = S / cols;
  for (let r = 0; r < rows; r++) {
    const off = (r % 2) * bw * 0.5;
    for (let c = -1; c <= cols; c++) {
      const rnd = hash2(c * 19 + 5, r * 23 + 11);
      const cr = Math.round(118 + rnd * 46);
      const cg = Math.round(52 + rnd * 22);
      const cb = Math.round(38 + rnd * 16);
      cCtx.fillStyle = `rgb(${cr},${cg},${cb})`;
      cCtx.fillRect(c * bw + off + 2, r * bh + 2, bw - 4, bh - 4);
      const hv = Math.round(170 + rnd * 55);
      hCtx.fillStyle = `rgb(${hv},${hv},${hv})`;
      hCtx.fillRect(c * bw + off + 2, r * bh + 2, bw - 4, bh - 4);
    }
  }
  // Tropical vertical rain weathering streaks
  for (let i = 0; i < 40; i++) {
    const x = Math.floor(hash2(i, 3.9) * S);
    const g = cCtx.createLinearGradient(0, 0, 0, S);
    g.addColorStop(0, 'rgba(35,28,24,0.22)');
    g.addColorStop(0.5, 'rgba(35,28,24,0.06)');
    g.addColorStop(1, 'rgba(28,32,24,0.28)');
    cCtx.fillStyle = g;
    cCtx.fillRect(x, 0, 6 + (i % 8), S);
  }
  const map = wrapTex(colC, true);
  map.repeat.set(0.5, 0.5);
  const normalMap = heightToNormalTexture(hgtC, 2.6);
  normalMap.repeat.set(0.5, 0.5);
  return { map, normalMap };
}

/**
 * Generates organic tropical leaf-cluster micro-detail albedo + normal maps for banyan & palm canopies.
 */
export function createFoliageMaps() {
  const S = 256;
  const colC = makeCanvas(S, S);
  const hgtC = makeCanvas(S, S);
  const cCtx = colC.getContext('2d');
  const hCtx = hgtC.getContext('2d');

  cCtx.fillStyle = '#B8C4A8';
  cCtx.fillRect(0, 0, S, S);
  hCtx.fillStyle = '#707070';
  hCtx.fillRect(0, 0, S, S);

  for (let i = 0; i < 900; i++) {
    const x = hash2(i, 1.7) * S;
    const y = hash2(i, 4.9) * S;
    const r = 4 + hash2(i, 8.1) * 9;
    const v = hash2(i, 2.3);
    const shade = Math.round(135 + v * 95);
    cCtx.fillStyle = `rgba(${Math.round(shade * 0.85)},${shade},${Math.round(shade * 0.72)},0.75)`;
    cCtx.beginPath();
    cCtx.ellipse(x, y, r, r * 0.55, hash2(i, 6.2) * Math.PI, 0, Math.PI * 2);
    cCtx.fill();

    const hv = Math.round(90 + v * 145);
    hCtx.fillStyle = `rgb(${hv},${hv},${hv})`;
    hCtx.beginPath();
    hCtx.ellipse(x, y, r, r * 0.55, hash2(i, 6.2) * Math.PI, 0, Math.PI * 2);
    hCtx.fill();
  }
  return { map: wrapTex(colC, true), normalMap: heightToNormalTexture(hgtC, 2.2) };
}

/**
 * Generates deeply furrowed tropical palm/banyan bark albedo + normal maps.
 */
export function createBarkMaps() {
  const S = 256;
  const colC = makeCanvas(S, S);
  const hgtC = makeCanvas(S, S);
  const cCtx = colC.getContext('2d');
  const hCtx = hgtC.getContext('2d');

  cCtx.fillStyle = '#9C9385';
  cCtx.fillRect(0, 0, S, S);
  hCtx.fillStyle = '#808080';
  hCtx.fillRect(0, 0, S, S);

  // Horizontal annular ring ridges + vertical fibrous bark fissures
  for (let y = 0; y < S; y += 16) {
    cCtx.fillStyle = 'rgba(42,36,29,0.45)';
    cCtx.fillRect(0, y, S, 4);
    hCtx.fillStyle = '#383838';
    hCtx.fillRect(0, y, S, 4);
    hCtx.fillStyle = '#C8C8C8';
    hCtx.fillRect(0, y + 4, S, 5);
  }
  for (let i = 0; i < 420; i++) {
    const x = hash2(i, 3.1) * S;
    const y = hash2(i, 7.3) * S;
    const h = 10 + hash2(i, 1.9) * 28;
    const v = hash2(i, 5.7);
    cCtx.fillStyle = v > 0.5 ? 'rgba(65,58,48,0.34)' : 'rgba(135,128,112,0.28)';
    cCtx.fillRect(x, y, 2, h);
    const hv = Math.round(70 + v * 110);
    hCtx.fillStyle = `rgb(${hv},${hv},${hv})`;
    hCtx.fillRect(x, y, 2, h);
  }
  return { map: wrapTex(colC, true), normalMap: heightToNormalTexture(hgtC, 2.8) };
}

/**
 * Injects physically-motivated tropical foliage sun-backlit subsurface translucency
 * into MeshStandardMaterial so palm fronds and banyan crowns glow organically when
 * backlit by Hainan dawn/noon/sunset sunlight instead of going flat dark.
 */
export function attachFoliageSubsurfaceShader(material, atmosphere, strength = 0.44) {
  if (!material || !atmosphere?.uniforms || material.userData._auroraSSS) return material;
  material.userData._auroraSSS = true;
  const prevCompile = material.onBeforeCompile;
  material.onBeforeCompile = (shader, renderer) => {
    if (prevCompile) prevCompile(shader, renderer);
    shader.uniforms.uSunDirSSS = atmosphere.uniforms.uSunDir;
    shader.uniforms.uSunColSSS = atmosphere.uniforms.uSunColor;
    shader.uniforms.uSssStrength = { value: strength };

    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        `#include <common>
        varying vec3 vSssWorldPos;`,
      )
      .replace(
        '#include <worldpos_vertex>',
        `#include <worldpos_vertex>
        vSssWorldPos = (modelMatrix * vec4(transformed, 1.0)).xyz;`,
      );

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
        uniform vec3 uSunDirSSS;
        uniform vec3 uSunColSSS;
        uniform float uSssStrength;
        varying vec3 vSssWorldPos;`,
      )
      .replace(
        '#include <dithering_fragment>',
        `{
          vec3 sssV = normalize(cameraPosition - vSssWorldPos);
          vec3 sssL = normalize(uSunDirSSS);
          float sunUp = smoothstep(-0.04, 0.25, sssL.y);
          float backScatter = pow(clamp(dot(sssV, -sssL), 0.0, 1.0), 2.8);
          float wrap = clamp(dot(normal, sssL) * 0.5 + 0.5, 0.0, 1.0);
          vec3 leafGlow = vec3(0.42, 0.62, 0.16) * uSunColSSS * (backScatter * 0.85 + wrap * 0.22) * uSssStrength * sunUp;
          gl_FragColor.rgb += leafGlow * diffuseColor.rgb;
        }
        #include <dithering_fragment>`,
      );
  };
  material.customProgramCacheKey = () => `aurora-sss-${strength.toFixed(2)}`;
  material.needsUpdate = true;
  return material;
}

/**
 * Creates aged Nanyang coral-lime stucco material for 3D Qilou arcade columns,
 * arches, projecting cornices, and ornamental stepped gable parapets.
 */
export function createWeatheredPlasterMaterial(baseHex = '#BEB199', roughness = 0.86) {
  const S = 512;
  const colC = makeCanvas(S, S);
  const hgtC = makeCanvas(S, S);
  const cCtx = colC.getContext('2d');
  const hCtx = hgtC.getContext('2d');

  cCtx.fillStyle = baseHex;
  cCtx.fillRect(0, 0, S, S);
  hCtx.fillStyle = '#808080';
  hCtx.fillRect(0, 0, S, S);

  // Fine stucco aggregate grain & weathered salt-air mottling
  for (let i = 0; i < 10000; i++) {
    const x = hash2(i, 1.3) * S;
    const y = hash2(i, 6.7) * S;
    const v = hash2(i, 4.2);
    cCtx.fillStyle = v > 0.52 ? 'rgba(255,250,240,0.08)' : 'rgba(42,38,32,0.10)';
    cCtx.fillRect(x, y, 3, 3);
    const hv = Math.round(108 + v * 40);
    hCtx.fillStyle = `rgb(${hv},${hv},${hv})`;
    hCtx.fillRect(x, y, 2, 2);
  }
  // Tropical rainwater vertical runoff & capillary damp base
  for (let i = 0; i < 28; i++) {
    const x = hash2(i, 8.9) * S;
    const g = cCtx.createLinearGradient(0, 0, 0, S);
    g.addColorStop(0, 'rgba(34,36,30,0.16)');
    g.addColorStop(0.55, 'rgba(34,36,30,0.03)');
    g.addColorStop(1, 'rgba(26,30,24,0.22)');
    cCtx.fillStyle = g;
    cCtx.fillRect(x, 0, 7 + (i % 9), S);
  }

  return new THREE.MeshStandardMaterial({
    map: wrapTex(colC, true),
    normalMap: heightToNormalTexture(hgtC, 1.8),
    normalScale: new THREE.Vector2(0.75, 0.75),
    roughness,
    metalness: 0.02,
  });
}

/**
 * Creates recessed ground-floor Qilou shopfront material (timber shutters, warm glowing windows).
 */
export function createQilouShopfrontMaterial() {
  const S = 512;
  const colC = makeCanvas(S, S);
  const emC = makeCanvas(S, S);
  const hgtC = makeCanvas(S, S);
  const cCtx = colC.getContext('2d');
  const eCtx = emC.getContext('2d');
  const hCtx = hgtC.getContext('2d');

  // Aged dark teak timber & stone shop surround
  cCtx.fillStyle = '#4B3A2C';
  cCtx.fillRect(0, 0, S, S);
  eCtx.fillStyle = '#000000';
  eCtx.fillRect(0, 0, S, S);
  hCtx.fillStyle = '#909090';
  hCtx.fillRect(0, 0, S, S);

  // Two authentic Nanyang shop bays with warm interior glow, wooden door slats & carved transom
  for (let bay = 0; bay < 2; bay++) {
    const bx = bay * 256 + 18;
    // Transom lattice band at top
    cCtx.fillStyle = '#7A6248';
    cCtx.fillRect(bx, 30, 220, 62);
    eCtx.fillStyle = '#B87834';
    eCtx.fillRect(bx + 10, 42, 200, 38);
    // Warm shop window & recessed open doorway
    cCtx.fillStyle = bay === 0 ? '#6E573E' : '#352A21';
    cCtx.fillRect(bx, 110, 220, 360);
    eCtx.fillStyle = bay === 0 ? '#E8A856' : '#94622E';
    eCtx.fillRect(bx + 14, 126, 192, 240);
    hCtx.fillStyle = '#303030';
    hCtx.fillRect(bx + 10, 120, 200, 340);
    // Vertical timber door mullions
    cCtx.fillStyle = '#332419';
    eCtx.fillStyle = '#000000';
    for (let m = 1; m < 4; m++) {
      cCtx.fillRect(bx + m * 55 - 4, 110, 8, 360);
      eCtx.fillRect(bx + m * 55 - 4, 110, 8, 360);
    }
  }
  // Stone base threshold curb
  cCtx.fillStyle = '#736C62';
  cCtx.fillRect(0, S - 42, S, 42);
  eCtx.fillStyle = '#000000';
  eCtx.fillRect(0, S - 42, S, 42);

  return new THREE.MeshStandardMaterial({
    map: wrapTex(colC, true),
    normalMap: heightToNormalTexture(hgtC, 2.2),
    emissive: new THREE.Color('#FFBE6E'),
    emissiveMap: wrapTex(emC, true),
    emissiveIntensity: 0.0,
    roughness: 0.72,
    metalness: 0.06,
  });
}

/**
 * Creates a soft radial ground-contact Ambient Occlusion decal material for vehicles,
 * street furniture, and tree root boles so every object sits physically anchored.
 */
export function createContactShadowMaterial() {
  const S = 128;
  const c = makeCanvas(S, S);
  const ctx = c.getContext('2d');
  const g = ctx.createRadialGradient(S * 0.5, S * 0.5, S * 0.08, S * 0.5, S * 0.5, S * 0.48);
  g.addColorStop(0.0, 'rgba(10,12,14,0.58)');
  g.addColorStop(0.55, 'rgba(10,12,14,0.32)');
  g.addColorStop(1.0, 'rgba(10,12,14,0.0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, S, S);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return new THREE.MeshBasicMaterial({
    map: tex,
    transparent: true,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -2,
  });
}


