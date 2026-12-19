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
import { mountCityLandmarks } from '../engine/world/cityLandmarks.js';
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
const cityPreview = params.get('world') === 'city';
if (cityPreview) {
  const credit=document.createElement('div');
  credit.style.cssText='position:fixed;bottom:4px;right:8px;z-index:10000;background:rgba(15,23,31,.82);color:white;padding:4px 7px;font:10px/1.3 sans-serif;max-width:75vw;pointer-events:auto';
  credit.innerHTML='<a style="color:inherit" href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap contributors (ODbL)</a> · <a style="color:inherit" href="https://doi.org/10.6084/m9.figshare.28904453.v4" target="_blank" rel="noopener">3D-GloBFP, CC BY 4.0</a> · produced using Copernicus WorldDEM-30 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.';
  document.body.append(credit);
}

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

  const atmosphere = new AuroraAtmosphere(auroraRenderer.scene, auroraRenderer.renderer,{authorizedEnvironment:cityPreview});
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

  loadingStatus.textContent = cityPreview ? '正在加载海口城市开发预览…' : '正在加载 1.05 km² 多瓦片海口城区…';
  const worldData = await streamer.initWorld(cityPreview ? '/assets/scenes/haikou-city/world.aurora.json' : '/assets/scenes/haikou-1km/world.aurora.json');
  document.getElementById('scene-title').textContent = worldData.name;
  const cityLandmarks = cityPreview ? await mountCityLandmarks(auroraRenderer.scene, worldData) : null;
  if (cityPreview) { ocean.mesh.position.set(0, worldData.waterLevelY, 0); ocean.mesh.scale.set(15, 1, 30); }

  if (cityPreview) for (const lm of worldData.landmarks || []) {
    const far = lm.id === 'bridge' ? 420 : 130;
    worldData.cameraPresets.push({...((lm.shots||[])[0]||{pos:[lm.x-far,lm.y+40,lm.z+far],target:[lm.x,lm.y+(lm.id==='bridge'?42:12),lm.z],fov:45}),id:'landmark_'+lm.id,name:lm.name});
  }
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
  if (cityPreview) {
    const shotPicker=document.createElement('select');
    shotPicker.setAttribute('aria-label','原创地标机位');
    shotPicker.style.cssText='max-width:190px;color:#eee;background:#263138;border:1px solid #56616a;border-radius:5px;padding:6px';
    shotPicker.append(new Option('原创地标机位',''));
    for(const lm of worldData.landmarks||[]){
      const group=document.createElement('optgroup');group.label=lm.name;
      for(const shot of lm.shots||[]){presetsById.set(shot.id,shot);group.append(new Option(shot.name,shot.id))}
      shotPicker.append(group);
    }
    shotPicker.onchange=()=>{if(shotPicker.value)setCameraPreset(shotPicker.value)};
    cameraBar.appendChild(shotPicker);
  }
  const roamBtn = document.createElement('button');
  roamBtn.dataset.cam = 'fps_roam';
  roamBtn.textContent = '自由漫游 (WASD)';
  roamBtn.addEventListener('click', () => enterFreeRoam());
  cameraBar.appendChild(roamBtn);
  if (cityPreview) {
    const select = document.createElement('select');
    select.setAttribute('aria-label', '快速前往城市区域');
    select.title = '跳转到外围道路起点';
    select.style.cssText = 'max-width:140px;color:#eee;background:#263138;border:1px solid #56616a;border-radius:5px;padding:6px';
    select.append(new Option('前往城市区域', ''));
    const zones = [['西部',-1,0],['东部',1,0],['南部',0,1],['北部',0,-1]];
    const candidates = worldData.tiles.filter(t=>t.id.startsWith('city_') && t.counts.buildings>25 && t.counts.roads>3);
    for (const [name,dx,dz] of zones) {
      const t = candidates.filter(t=>{const x=(t.bounds.minX+t.bounds.maxX)/2,z=(t.bounds.minZ+t.bounds.maxZ)/2;return x*dx+z*dz>1500;})
        .sort((a,b)=>{const score=t=>Math.hypot((t.bounds.minX+t.bounds.maxX)/2-dx*3000,(t.bounds.minZ+t.bounds.maxZ)/2-dz*3000);return score(a)-score(b);})[0];
      if(t) select.append(new Option(name+'城区',t.id));
    }
    select.addEventListener('change', async ()=>{
      const t=worldData.tiles.find(t=>t.id===select.value); if(!t)return;
      const data=await (await fetch(t.url)).json();
      const road=data.roads.find(r=>r.width>=6 && r.points.length>=2) || data.roads[0];
      if(!road)return;
      const [x,z]=road.points[Math.floor(road.points.length/2)];
      await enterFreeRoam(x,z,0);
      select.value='';
    });
    cameraBar.appendChild(select);
  }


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
    atmosphere.enableAuthorizedCycle(false);
    btnCycle.classList.remove('active');
    atmosphere.applyMoodPreset(moodId);
    auroraRenderer.syncAtmosphere(atmosphere);
    syncUiFromAtmosphere();
  }

  async function setCameraPreset(camId) {
    const p = presetsById.get(camId) || worldData.cameraPresets[0];
    if(Number.isFinite(p.hour)){ autoCycle=false;atmosphere.enableAuthorizedCycle(false);btnCycle.classList.remove('active');atmosphere.setTimeOfDay(p.hour);atmosphere.setRain(p.weather==='rain'?0.7:0);syncUiFromAtmosphere(); }
    controller.applyPreset(p);
    await streamer.streamAround(p.pos[0], p.pos[2], { awaitAll: true });
    cityLandmarks?.update(auroraRenderer.camera);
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
    cityLandmarks?.update(auroraRenderer.camera);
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
    atmosphere.enableAuthorizedCycle(false);
    btnCycle.classList.remove('active');
    atmosphere.setTimeOfDay(parseFloat(sliderTime.value));
    syncUiFromAtmosphere();
  });
  sliderRain.addEventListener('input', () => {
    autoCycle=false;atmosphere.enableAuthorizedCycle(false);btnCycle.classList.remove('active');atmosphere.setRain(parseFloat(sliderRain.value));
    syncUiFromAtmosphere();
  });
  btnAo.addEventListener('click', () => {
    auroraRenderer.setAOEnabled(!auroraRenderer.aoEnabled);
    btnAo.classList.toggle('active', auroraRenderer.aoEnabled);
  });
  btnCycle.addEventListener('click', () => {
    autoCycle = !autoCycle;
    atmosphere.enableAuthorizedCycle(autoCycle);
    btnCycle.classList.toggle('active', autoCycle);
  });
  window.addEventListener('keydown', (e) => {
    if (e.code === 'KeyH') document.body.classList.toggle('hud-hidden');
  });

  if(cityPreview){
    const weatherPicker=document.createElement('select');
    weatherPicker.setAttribute('aria-label','天气环境');
    weatherPicker.style.cssText='max-width:110px;color:#eee;background:#263138;border:1px solid #56616a;border-radius:5px;padding:6px';
    weatherPicker.append(new Option('选择天气',''));
    for(const [id,label] of [['clear','晴朗'],['cloudy','多云'],['scales','鳞状云'],['rain','降雨'],['storm','雷雨'],['fog','雾天'],['flood','积水天气'],['rainstorm','暴雨']])weatherPicker.append(new Option(label,id));
    weatherPicker.onchange=()=>{if(!weatherPicker.value)return;autoCycle=false;atmosphere.enableAuthorizedCycle(false);btnCycle.classList.remove('active');atmosphere.setAuthorizedWeather(weatherPicker.value);syncUiFromAtmosphere()};
    moodBar.append(weatherPicker);
  }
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
    cityLandmarks,
    instanced,
    setMood,
    setAuthorizedWeather:mode=>{atmosphere.setAuthorizedWeather(mode);syncUiFromAtmosphere()},
    setCameraPreset,
    enterFreeRoam,
    setAOEnabled: (v) => { auroraRenderer.setAOEnabled(v); btnAo.classList.toggle('active', auroraRenderer.aoEnabled); },
    setTimeOfDay: (h) => { atmosphere.setTimeOfDay(h); syncUiFromAtmosphere(); },
    setRain: (r) => { atmosphere.setRain(r); syncUiFromAtmosphere(); },
    setHudVisible: (v) => document.body.classList.toggle('hud-hidden', !v),
    streamAround: (x, z, opts) => streamer.streamAround(x, z, opts),
    loadAllTiles: () => streamer.loadAllTiles(),
    renderOnce: () => {
      cityLandmarks?.update(auroraRenderer.camera);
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
    if (autoCycle && !cityPreview) {
      atmosphere.setTimeOfDay(atmosphere.state.hours + dt * 0.45);
      syncUiFromAtmosphere();
    }
    controller.update(dt);
    streamer.update(dt, auroraRenderer.camera);
    cityLandmarks?.update(auroraRenderer.camera);
    atmosphere.update(dt, auroraRenderer.camera);
    if(autoCycle&&cityPreview)syncUiFromAtmosphere();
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
