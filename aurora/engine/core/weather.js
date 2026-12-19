/**
 * Hainan Online · Project Aurora — Tropical Rain Curtain & Wet Surface Synchronizer
 *
 * Drives 3D falling rain streak particles wrapping smoothly around the active camera
 * and updates shared wetness/ripple shader uniforms + clearcoat reflections across
 * all porous asphalt, stone, and concrete materials.
 */
import * as THREE from 'three';

export class AuroraWeather {
  constructor(scene, atmosphere) {
    this.scene = scene;
    this.atmosphere = atmosphere;
    this.sharedUniforms = {
      uWetness: { value: 0.0 },
      uRainTime: { value: 0.0 },
    };
    this.wetMaterials = [];
    this.nightEmissiveMaterials = [];
    this.streetPointLights = [];

    // 3D rain streaks wrapped around camera in an 80×36×80m box
    this.dropCount = 2200;
    this.boxSize = { x: 84, y: 36, z: 84 };
    const positions = new Float32Array(this.dropCount * 2 * 3);
    this.offsets = new Float32Array(this.dropCount * 3);
    this.speeds = new Float32Array(this.dropCount);

    for (let i = 0; i < this.dropCount; i++) {
      this.offsets[i * 3]     = (Math.random() - 0.5) * this.boxSize.x;
      this.offsets[i * 3 + 1] = Math.random() * this.boxSize.y;
      this.offsets[i * 3 + 2] = (Math.random() - 0.5) * this.boxSize.z;
      this.speeds[i] = 17.0 + Math.random() * 7.0;
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    this.rainMat = new THREE.LineBasicMaterial({
      color: '#C6D4DE',
      transparent: true,
      opacity: 0.0,
      depthWrite: false,
    });
    this.rainLines = new THREE.LineSegments(geo, this.rainMat);
    this.rainLines.frustumCulled = false;
    this.scene.add(this.rainLines);

    atmosphere.onChange(() => this.syncFromAtmosphere());
    this.syncFromAtmosphere();
  }

  registerWetMaterial(mat) {
    if (mat && !this.wetMaterials.includes(mat)) this.wetMaterials.push(mat);
  }

  registerNightEmissive(mat, maxIntensity = 1.65) {
    if (mat) this.nightEmissiveMaterials.push({ mat, maxIntensity });
  }

  registerStreetLight(light, baseIntensity = 16.0) {
    if (light) this.streetPointLights.push({ light, baseIntensity });
  }

  syncFromAtmosphere() {
    const st = this.atmosphere.state;
    const wetness = st.wetness ?? 0.0;
    const rain = st.rain ?? 0.0;
    const nightF = st.nightFactor ?? 0.0;

    this.sharedUniforms.uWetness.value = wetness;
    this.rainMat.opacity = rain * 0.42;
    this.rainLines.visible = rain > 0.04;

    // Update physical clearcoat sheen on wet road/paver materials
    for (const mat of this.wetMaterials) {
      if ('clearcoat' in mat) {
        mat.clearcoat = wetness * 0.92;
        mat.clearcoatRoughness = 0.06 + (1.0 - wetness) * 0.25;
      }
    }

    // Smoothly turn on warm streetlights, shopfronts, clock dials & headlights at sunset/night/rain
    const glow = Math.max(nightF, rain * 0.55);
    for (const { mat, maxIntensity } of this.nightEmissiveMaterials) {
      mat.emissiveIntensity = glow * maxIntensity;
    }
    for (const { light, baseIntensity } of this.streetPointLights) {
      light.intensity = glow * baseIntensity;
      light.visible = glow > 0.08;
    }
  }

  update(dt, camera) {
    this.sharedUniforms.uRainTime.value += dt;
    const rain = this.atmosphere.state.rain ?? 0.0;
    if (rain <= 0.04 || !camera) return;

    const pos = this.rainLines.geometry.attributes.position.array;
    const cx = camera.position.x;
    const cy = camera.position.y;
    const cz = camera.position.z;
    const bx = this.boxSize.x;
    const by = this.boxSize.y;
    const bz = this.boxSize.z;
    const streakLen = 0.65 + rain * 0.55;
    const windX = 1.8 * rain;

    for (let i = 0; i < this.dropCount; i++) {
      let y = this.offsets[i * 3 + 1] - this.speeds[i] * dt;
      if (y < -4.0) y += by;
      this.offsets[i * 3 + 1] = y;

      const x = cx + this.offsets[i * 3];
      const wy = Math.max(0.2, cy - 8.0 + y);
      const z = cz + this.offsets[i * 3 + 2];

      const k = i * 6;
      pos[k]     = x;
      pos[k + 1] = wy;
      pos[k + 2] = z;
      pos[k + 3] = x - windX * 0.05;
      pos[k + 4] = wy - streakLen;
      pos[k + 5] = z;
    }
    this.rainLines.geometry.attributes.position.needsUpdate = true;
  }
}
