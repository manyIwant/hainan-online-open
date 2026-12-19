/**
 * Hainan Online · Project Aurora II (SUBSTANCE) — Standalone Preview Lab Entrypoint
 *
 * Connects:
 *   - WebGPU-auto + WebGL2 AuroraRenderer (GTAO, 3-cascade CSM, Selective Bloom, Pass Profiler)
 *   - InstancedAssetManager (Meshopt Codex Blender high-poly fleet + Aurora II Clock Tower/Flora)
 *   - TileStreamManager (1.05 km² 4×4×256m async tile streaming + 3D walkable Qilou static batching)
 *   - AuroraCollisionWorld (exact building polygons, walkable colonnades, CCD swept motion, steps/slopes)
 */
import * as THREE from 'three';
import { AuroraRenderer } from '../engine/core/renderer.js';
import { AuroraAtmosphere, MOOD_PRESETS } from '../engine/core/atmosphere.js';
import { AuroraOcean } from '../engine/core/ocean.js';
import { AuroraWeather } from '../engine/core/weather.js';
import { AuroraCollisionWorld } from '../engine/world/collisionWorld.js';
import { AuroraPlayerController } from '../engine/world/playerController.js';
import { InstancedAssetManager } from '../engine/world/instancedAssetManager.js';
import { TileStreamManager } from '../engine/world/tileStreamManager.js';
import { PHYSICS_ENGINE_EVALUATION } from '../engine/world/rapierAdapter.js';
import { IVehicleController, INPCSystem } from '../engine/interfaces/contracts.js';

const params = new URLSearchParams(window.location.search);
const preferredBackend = params.get('backend') || 'auto';
const initialMood = params.get('mood') || 'noon';
const initialPreset = params.get('cam') || 'hero_waterfront';
const initialAO = params.get('ao') !== '0';

const viewport = document.getElementById('viewport');
const loadingEl = document.getElementById('loading');
const loadingStatus = document.getElementById('loading-status');
const badgeBackend = document.getElementById('badge-backend');
const statTiles = document.getElementById('stat-tiles');
const statFps = document.getElementById('stat-fps');
const statCalls = document.getElementById('stat-calls');
const statTris = document.getElementById('stat-tris');
const statMem = document.getElementById('stat-mem');
const sliderTime = document.getElementById('slider-time');
const sliderRain = document.getElementById('slider-rain');
const lblTime = document.getElementById('lbl-time');
const lblRain = document.getElementById('lbl-rain');
const btnCycle = document.getElementById('btn-cycle');
const btnAo = document.getElementById('btn-ao');
const moodBar = document.getElementById('mood-bar');
const cameraBar = document.getElementById('camera-bar');
const hintBar = document.getElementById('hint-bar');

function formatHours(h) {
  const hh = ((h % 24) + 24) % 24;
  return `${String(Math.floor(hh)).padStart(2, '0')}:${String(Math.floor((hh % 1) * 60)).padStart(2, '0')}`;
}

async function boot() {
  const bootT0 = performance.now();
  const auroraRenderer = new AuroraRenderer(viewport);
  await auroraRenderer.init({ preferredBackend, enableAO: initialAO });

  badgeBackend.textContent = auroraRenderer.backend.toUpperCase() + (auroraRenderer.webgpuSupported ? ' (HW)' : '');
  if (auroraRenderer.backend === 'webgpu') badgeBackend.classList.add('webgpu');
  btnAo.classList.toggle('active', auroraRenderer.aoEnabled);

  const atmosphere = new AuroraAtmosphere(auroraRenderer.scene, auroraRenderer.renderer);
  atmosphere.onChange(() => auroraRenderer.syncAtmosphere(atmosphere));

  const ocean = new AuroraOcean(auroraRenderer.scene, atmosphere);
  const weather = new AuroraWeather(auroraRenderer.scene, atmosphere);
  const collision = new AuroraCollisionWorld();
  const vehicleCtrl = new IVehicleController();
  const npcSys = new INPCSystem();
  const controller = new AuroraPlayerController();
  controller.attach(auroraRenderer.camera, collision, auroraRenderer.renderer.domElement);

  const instanced = new InstancedAssetManager(auroraRenderer, atmosphere, weather);
  const streamer = new TileStreamManager(auroraRenderer, weather, collision, instanced, vehicleCtrl, npcSys);

  loadingStatus.textContent = '正在加载 1.05 km² 多瓦片海口城区、Codex 高精度车队与 3D 骑楼资产…';
  const worldData = await streamer.initWorld('/assets/scenes/haikou-1km/world.aurora.json');
  document.getElementById('scene-title').textContent = worldData.name;

  // Build camera preset buttons + Free-Roam button
  const presetsById = new Map();
  for (const preset of worldData.cameraPresets) {
    presetsById.set(preset.id, preset);
    const btn = document.createElement('button');
    btn.dataset.cam = preset.id;
    btn.textContent = preset.name.split('·')[0].trim();
    btn.addEventListener('click', () => setCameraPreset(preset.id));
    cameraBar.appendChild(btn);
  }
  const roamBtn = document.createElement('button');
  roamBtn.dataset.cam = 'fps_roam';
  roamBtn.textContent = '自由漫游 (WASD)';
  roamBtn.addEventListener('click', () => enterFreeRoam());
  cameraBar.appendChild(roamBtn);

  let autoCycle = false;

  function syncUiFromAtmosphere() {
    const st = atmosphere.getState();
    sliderTime.value = st.hours.toFixed(2);
    sliderRain.value = (st.rain || 0).toFixed(2);
    lblTime.textContent = formatHours(st.hours);
    lblRain.textContent = `${Math.round((st.rain || 0) * 100)}%`;
    for (const b of moodBar.querySelectorAll('button')) {
      b.classList.toggle('active', b.dataset.mood === st.preset);
    }
  }

  function setMood(moodId) {
    if (!MOOD_PRESETS[moodId]) return;
    autoCycle = false;
    btnCycle.classList.remove('active');
    atmosphere.applyMoodPreset(moodId);
    auroraRenderer.syncAtmosphere(atmosphere);
    syncUiFromAtmosphere();
  }

  async function setCameraPreset(camId) {
    const p = presetsById.get(camId) || worldData.cameraPresets[0];
    controller.applyPreset(p);
    await streamer.streamAround(p.pos[0], p.pos[2], { awaitAll: true });
    instanced.update(0, auroraRenderer.camera, collision);
    for (const b of cameraBar.querySelectorAll('button')) {
      b.classList.toggle('active', b.dataset.cam === p.id);
    }
  }

  async function enterFreeRoam(customX, customZ, customYaw) {
    const sp = worldData.spawn;
    const x = customX ?? sp.x;
    const z = customZ ?? sp.z;
    const yaw = customYaw ?? sp.yaw;
    await streamer.streamAround(x, z, { awaitAll: true });
    const gy = collision.sampleGroundY(x, z);
    controller.setMode('fps');
    controller.setPose(x, gy + 1.68, z, yaw, 0.03);
    instanced.update(0, auroraRenderer.camera, collision);
    for (const b of cameraBar.querySelectorAll('button')) {
      b.classList.toggle('active', b.dataset.cam === 'fps_roam');
    }
  }

  // Bind UI controls
  moodBar.addEventListener('click', (e) => {
    const btn = e.target.closest('button[data-mood]');
    if (btn) setMood(btn.dataset.mood);
  });
  sliderTime.addEventListener('input', () => {
    autoCycle = false;
    btnCycle.classList.remove('active');
    atmosphere.setTimeOfDay(parseFloat(sliderTime.value));
    syncUiFromAtmosphere();
  });
  sliderRain.addEventListener('input', () => {
    atmosphere.setRain(parseFloat(sliderRain.value));
    syncUiFromAtmosphere();
  });
  btnAo.addEventListener('click', () => {
    auroraRenderer.setAOEnabled(!auroraRenderer.aoEnabled);
    btnAo.classList.toggle('active', auroraRenderer.aoEnabled);
  });
  btnCycle.addEventListener('click', () => {
    autoCycle = !autoCycle;
    btnCycle.classList.toggle('active', autoCycle);
  });
  window.addEventListener('keydown', (e) => {
    if (e.code === 'KeyH') document.body.classList.toggle('hud-hidden');
  });

  // Apply initial mood & camera
  setMood(initialMood);
  await setCameraPreset(initialPreset);

  const totalBootMs = Math.round(performance.now() - bootT0);
  loadingEl.classList.add('hidden');
  setTimeout(() => loadingEl.remove(), 400);

  // Public Aurora II verification, streaming, physics & benchmark API
  window.__aurora = {
    version: 'aurora-city-v2-substance',
    ready: true,
    bootMs: totalBootMs,
    capabilities: auroraRenderer.capabilities,
    physicsEvaluation: PHYSICS_ENGINE_EVALUATION,
    renderer: auroraRenderer,
    controller,
    atmosphere,
    weather,
    collision,
    streamer,
    instanced,
    setMood,
    setCameraPreset,
    enterFreeRoam,
    setAOEnabled: (v) => { auroraRenderer.setAOEnabled(v); btnAo.classList.toggle('active', auroraRenderer.aoEnabled); },
    setTimeOfDay: (h) => { atmosphere.setTimeOfDay(h); syncUiFromAtmosphere(); },
    setRain: (r) => { atmosphere.setRain(r); syncUiFromAtmosphere(); },
    setHudVisible: (v) => document.body.classList.toggle('hud-hidden', !v),
    streamAround: (x, z, opts) => streamer.streamAround(x, z, opts),
    loadAllTiles: () => streamer.loadAllTiles(),
    renderOnce: () => {
      instanced.update(0, auroraRenderer.camera, collision);
      atmosphere.update(0.016, auroraRenderer.camera);
      ocean.update(0.016);
      weather.update(0.016, auroraRenderer.camera);
      auroraRenderer.render();
    },
    getTelemetry: () => ({
      ...auroraRenderer.metrics,
      bootMs: totalBootMs,
      capabilities: auroraRenderer.capabilities,
      world: streamer.getStats(),
      weather: atmosphere.getState(),
      pose: controller.getPose(),
    }),
  };

  // Main render loop (interactive by default; `?manual=1` lets automated capture drive frames deterministically)
  const manualCapture = params.get('manual') === '1';
  const clock = new THREE.Clock();
  let hudTick = 0;
  function updateHudNow() {
    const m = auroraRenderer.metrics;
    const w = streamer.stats;
    statTiles.textContent = `${w.loadedTileCount}/${w.totalTiles} tiles`;
    statFps.textContent = `${m.fps.toFixed(1)} FPS (${m.frameTimeMs}ms)`;
    statCalls.textContent = `${m.drawCalls} calls (M:${m.passes.main.calls}/S:${m.passes.shadow.calls}/P:${m.passes.post.calls})`;
    statTris.textContent = `${(m.triangles / 1000).toFixed(1)}k tris`;
    statMem.textContent = `~${m.estimatedVramMb} MB (${m.geometries}g/${m.textures}t)`;
    if (controller.underColonnade) {
      hintBar.textContent = '当前位于【海口骑楼柱廊下】· 可穿行避雨 · WASD 移动 · H 隐藏界面';
    } else {
      hintBar.textContent = 'WASD 漫游（可穿行骑楼柱廊与台阶）· 鼠标拖拽视角 · H 隐藏界面';
    }
  }
  const origRenderOnce = window.__aurora.renderOnce;
  window.__aurora.renderOnce = () => { origRenderOnce(); updateHudNow(); };

  function animate() {
    requestAnimationFrame(animate);
    const dt = Math.min(clock.getDelta(), 0.1);
    if (autoCycle) {
      atmosphere.setTimeOfDay(atmosphere.state.hours + dt * 0.45);
      syncUiFromAtmosphere();
    }
    controller.update(dt);
    streamer.update(dt, auroraRenderer.camera);
    atmosphere.update(dt, auroraRenderer.camera);
    ocean.update(dt);
    weather.update(dt, auroraRenderer.camera);
    auroraRenderer.render();

    hudTick += dt;
    if (hudTick >= 0.35) {
      hudTick = 0;
      updateHudNow();
    }
  }
  if (!manualCapture) {
    animate();
  } else {
    window.__aurora.renderOnce();
  }
}

boot().catch((err) => {
  console.error('[Aurora II] Boot failed:', err);
  loadingStatus.textContent = `初始化失败：${err.message}`;
});
