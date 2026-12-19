/**
 * Hainan Online · Project Aurora II (SUBSTANCE) — WebGPU-Auto + WebGL2 Renderer,
 * GTAO Ambient Occlusion, 3-Cascade CSM, Selective Bloom & Pass-Level Profiler
 *
 * Key upgrades in Aurora II:
 *   1. Fixed `preferredBackend = 'auto'` WebGPU selection with explicit 5-stage capability report:
 *      `apiAvailable` -> `adapterReady` -> `rendererInitialized` -> `frameRendered` -> `visualParityStatus`.
 *      Never claims full WebGPU parity without verified dual-backend frame rendering.
 *   2. Real screen-space Ground-Truth Ambient Occlusion (`GTAOPass`, toggleable via `?ao=1/0`)
 *      plus ACES Filmic tone mapping and luminance-gated selective UnrealBloomPass.
 *   3. Exact per-pass performance telemetry: `shadowPass`, `mainPass`, `postPass`
 *      (calls, triangles, CPU ms) + GPU memory/VRAM estimate.
 */
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { CSM } from 'three/addons/csm/CSM.js';
import { runTslCompatibilityCheck } from '../materials/tslMaterials.js';

export class AuroraRenderer {
  constructor(container) {
    this.container = container;
    this.backend = 'webgl2';
    this.webgpuSupported = false;
    this.renderer = null;
    this.composer = null;
    this.renderPass = null;
    this.gtaoPass = null;
    this.bloomPass = null;
    this.outputPass = null;
    this.csm = null;
    this.aoEnabled = true;

    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(
      46,
      Math.max(1, container.clientWidth) / Math.max(1, container.clientHeight),
      0.22,
      1900,
    );

    // Honest 5-stage WebGPU & dual-backend capability diagnostics
    this.capabilities = {
      preferredBackend: 'auto',
      activeBackend: 'webgl2',
      webgpu: {
        apiAvailable: false,
        adapterReady: false,
        adapterInfo: null,
        rendererInitialized: false,
        frameRendered: false,
        tslCheck: null,
        fallbackReason: null,
        visualParityStatus: 'NOT_RUN',
      },
    };

    // Frame timing & exact pass-level profiling
    this._frameTimes = [];
    this._lastFrameTs = performance.now();
    this._shadowSnapshot = { calls: 0, triangles: 0, cpuMs: 0 };
    this._firstFrameChecked = false;

    this.metrics = {
      backend: 'webgl2',
      webgpuHardwareAvailable: false,
      aoEnabled: true,
      fps: 0,
      frameTimeMs: 0,
      drawCalls: 0,
      triangles: 0,
      geometries: 0,
      textures: 0,
      estimatedVramMb: 0,
      passes: {
        shadow: { calls: 0, triangles: 0, cpuMs: 0 },
        main: { calls: 0, triangles: 0, cpuMs: 0 },
        post: { calls: 0, triangles: 0, cpuMs: 0 },
      },
    };
  }

  async init({ preferredBackend = 'auto', enableAO = true } = {}) {
    const w = Math.max(320, this.container.clientWidth || window.innerWidth);
    const h = Math.max(240, this.container.clientHeight || window.innerHeight);
    this.aoEnabled = enableAO;
    this.capabilities.preferredBackend = preferredBackend;

    // Stage 1: Interface presence check (`navigator.gpu`)
    const apiAvail = typeof navigator !== 'undefined' && Boolean(navigator.gpu);
    this.capabilities.webgpu.apiAvailable = apiAvail;

    // Stage 2: Hardware adapter & device probe
    let adapter = null;
    if (apiAvail) {
      try {
        adapter = await navigator.gpu.requestAdapter({ powerPreference: 'high-performance' });
        if (adapter) {
          const info = adapter.info || (adapter.requestAdapterInfo ? await adapter.requestAdapterInfo().catch(() => null) : null);
          this.capabilities.webgpu.adapterReady = true;
          this.capabilities.webgpu.adapterInfo = info
            ? { vendor: info.vendor || '', architecture: info.architecture || '', device: info.device || '', description: info.description || '' }
            : { vendor: 'unknown' };
        } else {
          this.capabilities.webgpu.fallbackReason = 'navigator.gpu.requestAdapter() returned null (no hardware WebGPU adapter)';
        }
      } catch (err) {
        this.capabilities.webgpu.fallbackReason = `requestAdapter() failed: ${err.message}`;
      }
    } else {
      this.capabilities.webgpu.fallbackReason = 'navigator.gpu API unavailable in this browser context';
    }

    this.webgpuSupported = this.capabilities.webgpu.adapterReady;
    this.metrics.webgpuHardwareAvailable = this.webgpuSupported;

    // Always verify TSL NodeMaterial graph compilation cleanly
    this.capabilities.webgpu.tslCheck = await runTslCompatibilityCheck();

    // Fixed auto selection: attempt WebGPU when preferredBackend is 'auto' OR 'webgpu' AND hardware adapter is ready
    const wantWebGPU = (preferredBackend === 'auto' || preferredBackend === 'webgpu') && this.webgpuSupported;
    if (preferredBackend === 'webgl2') {
      this.capabilities.webgpu.fallbackReason = 'explicitly overridden to webgl2 via ?backend=webgl2';
    }

    if (wantWebGPU) {
      try {
        const THREE_GPU = await import('three/webgpu');
        const gpuRenderer = new THREE_GPU.WebGPURenderer({ antialias: true, powerPreference: 'high-performance' });
        await gpuRenderer.init();
        gpuRenderer.setSize(w, h);
        gpuRenderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
        gpuRenderer.toneMapping = THREE.ACESFilmicToneMapping;
        gpuRenderer.toneMappingExposure = 1.0;
        gpuRenderer.shadowMap.enabled = true;
        this.renderer = gpuRenderer;
        this.backend = 'webgpu';
        this.capabilities.webgpu.rendererInitialized = true;
        this.capabilities.webgpu.fallbackReason = null;
      } catch (err) {
        this.capabilities.webgpu.fallbackReason = `WebGPURenderer.init() failed: ${err.message}`;
        console.warn('[Aurora] WebGPU init failed, falling back to WebGL2:', err);
      }
    }

    // WebGL2 production path (with CSM + GTAO + Selective Bloom + ACES Filmic + Pass Profiler)
    if (!this.renderer) {
      const glRenderer = new THREE.WebGLRenderer({
        antialias: true,
        powerPreference: 'high-performance',
        stencil: false,
      });
      glRenderer.setSize(w, h);
      glRenderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      glRenderer.toneMapping = THREE.ACESFilmicToneMapping;
      glRenderer.toneMappingExposure = 1.0;
      glRenderer.outputColorSpace = THREE.SRGBColorSpace;
      glRenderer.shadowMap.enabled = true;
      glRenderer.shadowMap.type = THREE.PCFSoftShadowMap;
      glRenderer.info.autoReset = false;

      // Wrap shadowMap.render to capture exact shadow pass calls, triangles & CPU time!
      const origShadowRender = glRenderer.shadowMap.render.bind(glRenderer.shadowMap);
      glRenderer.shadowMap.render = (lights, scene, camera) => {
        const c0 = glRenderer.info.render.calls;
        const t0 = glRenderer.info.render.triangles;
        const ts0 = performance.now();
        origShadowRender(lights, scene, camera);
        this._shadowSnapshot.calls += (glRenderer.info.render.calls - c0);
        this._shadowSnapshot.triangles += (glRenderer.info.render.triangles - t0);
        this._shadowSnapshot.cpuMs += (performance.now() - ts0);
      };

      this.renderer = glRenderer;
      this.backend = 'webgl2';

      // Build post-processing composer: Main Render -> GTAO -> Selective Bloom -> ACES Filmic Output
      this.composer = new EffectComposer(glRenderer);
      this.composer.setSize(w, h);
      this.renderPass = new RenderPass(this.scene, this.camera);
      this.composer.addPass(this.renderPass);

      this.gtaoPass = new GTAOPass(this.scene, this.camera, Math.floor(w * 0.5), Math.floor(h * 0.5));
      this.gtaoPass.output = GTAOPass.OUTPUT.Default;
      this.gtaoPass.blendIntensity = 0.62;
      this.gtaoPass.updateGtaoMaterial({
        radius: 1.15,
        distanceExponent: 1.8,
        thickness: 1.2,
        scale: 1.05,
        samples: 12,
        distanceFallOff: 0.9,
      });
      this.gtaoPass.updatePdMaterial({
        lumaPhi: 10,
        depthPhi: 2,
        normalPhi: 3,
        radius: 4,
        radiusExponent: 1,
        rings: 2,
        samples: 8,
      });
      this.gtaoPass.enabled = this.aoEnabled;
      this.composer.addPass(this.gtaoPass);

      this.bloomPass = new UnrealBloomPass(new THREE.Vector2(w, h), 0.18, 0.42, 1.18);
      this.composer.addPass(this.bloomPass);

      this.outputPass = new OutputPass();
      this.composer.addPass(this.outputPass);
    }

    this.capabilities.activeBackend = this.backend;
    this.capabilities.webgpu.visualParityStatus =
      this.backend === 'webgpu' ? 'WEBGPU_RENDERING_READY_FOR_PARITY' : 'UNVERIFIED_NO_HARDWARE_WEBGPU_IN_ENV';

    this.metrics.backend = this.backend;
    this.metrics.aoEnabled = this.aoEnabled && this.backend === 'webgl2';
    this.container.appendChild(this.renderer.domElement);

    // 3-cascade Cascaded Shadow Maps (CSM) tuned for 1 km² open city (maxFar = 220m, crisp foreground!)
    if (this.backend === 'webgl2') {
      this.csm = new CSM({
        maxFar: 220,
        cascades: 3,
        mode: 'practical',
        parent: this.scene,
        shadowMapSize: 2048,
        lightDirection: new THREE.Vector3(-0.4, -0.85, -0.3).normalize(),
        lightIntensity: 3.4,
        lightColor: new THREE.Color('#FFF4DE'),
        camera: this.camera,
      });
      this.csm.fade = true;
      for (const l of this.csm.lights) {
        l.shadow.bias = -0.00035;
        l.shadow.normalBias = 0.038;
      }
    }

    window.addEventListener('resize', () => this.resize());
    return this;
  }

  setAOEnabled(enabled) {
    this.aoEnabled = Boolean(enabled);
    if (this.gtaoPass) this.gtaoPass.enabled = this.aoEnabled;
    this.metrics.aoEnabled = this.aoEnabled && this.backend === 'webgl2';
  }

  syncAtmosphere(atmosphere) {
    const st = atmosphere.state;
    const sunDir = atmosphere.uniforms.uSunDir.value;
    if (this.csm) {
      this.csm.lightDirection.copy(sunDir).negate().normalize();
      for (const l of this.csm.lights) {
        l.color.set(st.sunColor);
        l.intensity = st.sunIntensity;
      }
      atmosphere.sunLight.visible = false;
    } else {
      atmosphere.sunLight.visible = true;
    }
    if (this.bloomPass) {
      const nightGlow = Math.max(st.nightFactor || 0, (st.rain || 0) * 0.40);
      this.bloomPass.strength = 0.12 + nightGlow * 0.22;
      this.bloomPass.threshold = nightGlow > 0.35 ? 0.96 : 1.22;
    }
    if (this.gtaoPass) {
      // Slightly deeper AO under overcast/noon, gentler at night
      this.gtaoPass.blendIntensity = 0.68 - (st.nightFactor || 0) * 0.22;
    }
  }

  setupMaterialForCSM(mat) {
    if (this.csm && mat && (mat.isMeshStandardMaterial || mat.isMeshPhysicalMaterial)) {
      this.csm.setupMaterial(mat);
    }
  }

  resize() {
    const w = Math.max(320, this.container.clientWidth || window.innerWidth);
    const h = Math.max(240, this.container.clientHeight || window.innerHeight);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.renderer.setSize(w, h);
    if (this.composer) this.composer.setSize(w, h);
    if (this.gtaoPass) this.gtaoPass.setSize(Math.floor(w * 0.5), Math.floor(h * 0.5));
    if (this.csm) this.csm.updateFrustums();
  }

  _renderComposerWithPassProfiling() {
    const gl = this.renderer;
    const comp = this.composer;
    const deltaTime = 0.016;
    let maskActive = false;

    this._shadowSnapshot.calls = 0;
    this._shadowSnapshot.triangles = 0;
    this._shadowSnapshot.cpuMs = 0;
    gl.info.reset();

    let mainCalls = 0, mainTris = 0, mainMs = 0;
    let postCalls = 0, postTris = 0, postMs = 0;

    for (let i = 0; i < comp.passes.length; i++) {
      const pass = comp.passes[i];
      if (pass.enabled === false) continue;

      const cBefore = gl.info.render.calls;
      const tBefore = gl.info.render.triangles;
      const sBeforeC = this._shadowSnapshot.calls;
      const sBeforeT = this._shadowSnapshot.triangles;
      const sBeforeMs = this._shadowSnapshot.cpuMs;
      const ts0 = performance.now();

      pass.renderToScreen = comp.renderToScreen && comp.isLastEnabledPass(i);
      const isGtao = pass === this.gtaoPass;
      const prevShadowEnabled = gl.shadowMap.enabled;
      if (isGtao) gl.shadowMap.enabled = false;
      pass.render(gl, comp.writeBuffer, comp.readBuffer, deltaTime, maskActive);
      if (isGtao) gl.shadowMap.enabled = prevShadowEnabled;

      const elapsed = performance.now() - ts0;
      const dCalls = gl.info.render.calls - cBefore;
      const dTris = gl.info.render.triangles - tBefore;
      const dShadowC = this._shadowSnapshot.calls - sBeforeC;
      const dShadowT = this._shadowSnapshot.triangles - sBeforeT;
      const dShadowMs = this._shadowSnapshot.cpuMs - sBeforeMs;

      if (pass === this.renderPass) {
        mainCalls = Math.max(0, dCalls - dShadowC);
        mainTris = Math.max(0, dTris - dShadowT);
        mainMs = Math.max(0, elapsed - dShadowMs);
      } else {
        postCalls += dCalls;
        postTris += dTris;
        postMs += elapsed;
      }

      if (pass.needsSwap) {
        comp.swapBuffers();
      }
    }

    this.metrics.passes.shadow = {
      calls: this._shadowSnapshot.calls,
      triangles: this._shadowSnapshot.triangles,
      cpuMs: Math.round(this._shadowSnapshot.cpuMs * 10) / 10,
    };
    this.metrics.passes.main = {
      calls: mainCalls,
      triangles: mainTris,
      cpuMs: Math.round(mainMs * 10) / 10,
    };
    this.metrics.passes.post = {
      calls: postCalls,
      triangles: postTris,
      cpuMs: Math.round(postMs * 10) / 10,
    };
  }

  render() {
    const now = performance.now();
    const dtMs = now - this._lastFrameTs;
    this._lastFrameTs = now;
    if (dtMs > 0 && dtMs < 8000) {
      this._frameTimes.push(dtMs);
      if (this._frameTimes.length > 30) this._frameTimes.shift();
      const avg = this._frameTimes.reduce((a, b) => a + b, 0) / this._frameTimes.length;
      this.metrics.frameTimeMs = Math.round(avg * 10) / 10;
      this.metrics.fps = Math.round((1000 / Math.max(1, avg)) * 10) / 10;
    }

    if (this.csm) this.csm.update();

    if (this.composer) {
      this._renderComposerWithPassProfiling();
    } else {
      if (this.renderer.info?.reset) this.renderer.info.reset();
      const ts0 = performance.now();
      this.renderer.render(this.scene, this.camera);
      const elapsed = Math.round((performance.now() - ts0) * 10) / 10;
      this.metrics.passes.main = {
        calls: this.renderer.info?.render?.calls ?? 0,
        triangles: this.renderer.info?.render?.triangles ?? 0,
        cpuMs: elapsed,
      };
      if (this.backend === 'webgpu' && !this._firstFrameChecked) {
        this._firstFrameChecked = true;
        this.capabilities.webgpu.frameRendered = true;
      }
    }

    const info = this.renderer.info;
    if (info) {
      this.metrics.drawCalls = info.render?.calls ?? 0;
      this.metrics.triangles = info.render?.triangles ?? 0;
      this.metrics.geometries = info.memory?.geometries ?? 0;
      this.metrics.textures = info.memory?.textures ?? 0;
      // Approximate GPU VRAM (shadow maps 48MB + post RTs ~28MB + geometries + textures)
      const texMb = (info.memory?.textures ?? 0) * 1.15;
      const geoMb = (info.memory?.geometries ?? 0) * 0.08;
      this.metrics.estimatedVramMb = Math.round((48 + (this.aoEnabled ? 34 : 24) + texMb + geoMb) * 10) / 10;
    }
  }
}
