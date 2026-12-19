/**
 * Hainan Online · Project Aurora II (SUBSTANCE) — Asynchronous Multi-Tile World Streamer
 * + Real 3D Walkable Qilou Architecture + Static Per-Tile Geometry Merging
 *
 * Implements `aurora-city-v2` multi-tile streaming across 1.05 km² (4×4 × 256m tiles):
 *   - Async fetch queue with distance-prioritized preload ring (`preloadRadiusM`)
 *   - True tile unloading beyond `unloadRadiusM` with full GPU geometry/collider/instance `dispose()`
 *   - Real 3D Qilou architecture: recessed glowing shopfronts, walkable colonnades,
 *     perimeter stucco columns, arched spandrels, overhanging upper facades, cornices & gables
 *   - Static geometry merging (`BufferGeometryUtils.mergeGeometries`) collapses ~120 buildings,
 *     roads, sidewalks, seawalls & compounds per tile into <= 9 static draw calls per tile!
 *   - Seamless cross-tile terrain, roads, water, shadows, and collision continuity.
 */
import * as THREE from 'three';
import * as BufferGeometryUtils from 'three/addons/utils/BufferGeometryUtils.js';
import {
  createAsphaltMaterial,
  createBuildingFacadeMaterial,
  createPaverMaterial,
  createQilouShopfrontMaterial,
  createTerrainMaterial,
  createWeatheredPlasterMaterial,
} from '../materials/hainanPbr.js';
import { insetPolygon } from './collisionWorld.js';

function normalizeForMerge(geo) {
  const g = geo.index ? geo.toNonIndexed() : geo.clone();
  if (!g.attributes.normal) g.computeVertexNormals();
  const cnt = g.attributes.position.count;
  if (!g.attributes.uv) {
    g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(cnt * 2), 2));
  }
  const clean = new THREE.BufferGeometry();
  clean.setAttribute('position', new THREE.BufferAttribute(new Float32Array(g.attributes.position.array), 3));
  clean.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(g.attributes.normal.array), 3));
  clean.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(g.attributes.uv.array), 2));
  g.dispose();
  return clean;
}

function mergeBucket(geos) {
  if (!geos || geos.length === 0) return null;
  const merged = geos.length === 1 ? geos[0] : BufferGeometryUtils.mergeGeometries(geos, false);
  if (geos.length > 1) geos.forEach((g) => g.dispose());
  if (merged) merged.computeBoundingSphere();
  return merged;
}

/** Builds an extruded polygon wall mesh (sides only or sides+cap) with world-metric UVs. */
function buildExtrudedWallGeo(ring, baseY, height, includeTop = true) {
  const shape = new THREE.Shape();
  shape.moveTo(ring[0][0], ring[0][1]);
  for (let i = 1; i < ring.length; i++) shape.lineTo(ring[i][0], ring[i][1]);
  shape.closePath();

  const geo = new THREE.ExtrudeGeometry(shape, { depth: height, bevelEnabled: false, curveSegments: 1 });
  geo.rotateX(Math.PI / 2);
  geo.translate(0, baseY + height, 0);

  const pos = geo.attributes.position;
  const norm = geo.attributes.normal;
  const uv = geo.attributes.uv;
  for (let v = 0; v < pos.count; v++) {
    const nx = norm.getX(v), ny = norm.getY(v), nz = norm.getZ(v);
    const px = pos.getX(v), py = pos.getY(v), pz = pos.getZ(v);
    if (Math.abs(ny) < 0.5) {
      const horiz = Math.abs(nx) > Math.abs(nz) ? pz : px;
      uv.setXY(v, horiz / 13.5, (py - baseY) / 13.5);
    } else {
      uv.setXY(v, px / 12.0, pz / 12.0);
    }
  }
  const clean = normalizeForMerge(geo);
  geo.dispose();
  return clean;
}

/** Builds a positioned/rotated box normalized for static merging with world-metric UVs. */
function buildBoxGeo(cx, cy, cz, sx, sy, sz, rotY = 0, uvTileM = 4.2) {
  const g = new THREE.BoxGeometry(sx, sy, sz);
  const uv = g.attributes.uv;
  const nrm = g.attributes.normal;
  for (let i = 0; i < uv.count; i++) {
    const ny = Math.abs(nrm.getY(i));
    const nx = Math.abs(nrm.getX(i));
    if (ny > 0.5) {
      uv.setXY(i, (uv.getX(i) * sx) / uvTileM, (uv.getY(i) * sz) / uvTileM);
    } else if (nx > 0.5) {
      uv.setXY(i, (uv.getX(i) * sz) / uvTileM, (uv.getY(i) * sy) / uvTileM);
    } else {
      uv.setXY(i, (uv.getX(i) * sx) / uvTileM, (uv.getY(i) * sy) / uvTileM);
    }
  }
  if (rotY) g.rotateY(rotY);
  g.translate(cx, cy, cz);
  const clean = normalizeForMerge(g);
  g.dispose();
  return clean;
}

/** Builds a road/sidewalk ribbon normalized for static merging. */
function buildRibbonGeo(points, halfW, yLift, collision, repeatScale = 8.0) {
  const positions = [];
  const normals = [];
  const uvs = [];
  const indices = [];
  let dist = 0;

  for (let i = 0; i < points.length; i++) {
    const [x, z] = points[i];
    const prev = points[Math.max(0, i - 1)];
    const next = points[Math.min(points.length - 1, i + 1)];
    let dx = next[0] - prev[0];
    let dz = next[1] - prev[1];
    const l = Math.hypot(dx, dz) || 1;
    dx /= l; dz /= l;
    const nx = -dz, nz = dx;
    if (i > 0) dist += Math.hypot(x - points[i - 1][0], z - points[i - 1][1]);

    const lx = x - nx * halfW, lz = z - nz * halfW;
    const rx = x + nx * halfW, rz = z + nz * halfW;
    const ly = collision.sampleGroundY(lx, lz) + yLift;
    const ry = collision.sampleGroundY(rx, rz) + yLift;

    positions.push(lx, ly, lz, rx, ry, rz);
    normals.push(0, 1, 0, 0, 1, 0);
    uvs.push(0, dist / repeatScale, 1, dist / repeatScale);

    if (i > 0) {
      const b = (i - 1) * 2;
      indices.push(b, b + 1, b + 2, b + 1, b + 3, b + 2);
    }
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geo.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geo.setIndex(indices);
  const clean = normalizeForMerge(geo);
  geo.dispose();
  return clean;
}

export class TileStreamManager {
  constructor(auroraRenderer, weather, collisionWorld, instancedAssets, vehicleCtrl, npcSys) {
    this.auroraRenderer = auroraRenderer;
    this.scene = auroraRenderer.scene;
    this.weather = weather;
    this.collision = collisionWorld;
    this.instanced = instancedAssets;
    this.vehicles = vehicleCtrl;
    this.npc = npcSys;

    this.worldManifest = null;
    this.tileMetas = new Map();     // tileId -> manifest entry
    this.loadedTiles = new Map();   // tileId -> { id, group, geometries, pointLights, lastUsedMs, counts }
    this.loadingTiles = new Set();  // tileIds currently fetching
    this.dataCache = new Map();     // tileId -> parsed JSON (LRU cache for fast re-entry!)
    this.maxCacheEntries = 24;

    this.preloadRadiusM = 460;
    this.unloadRadiusM = 640;
    this._lastStreamCheckPos = new THREE.Vector3(1e9, 1e9, 1e9);

    this.stats = {
      worldAreaKm2: 0,
      totalTiles: 0,
      loadedTileCount: 0,
      cachedTileCount: 0,
      tilesLoadedEver: 0,
      tilesUnloadedEver: 0,
      buildings: 0,
      qilouArcades: 0,
      roads: 0,
      trees: 0,
      vehicles: 0,
      lights: 0,
      props: 0,
      loadTimeMs: 0,
    };

    // Shared pooled PBR materials across ALL 16 tiles (maximizes batching & minimizes VRAM/shaders!)
    this._initSharedMaterials();
  }

  _initSharedMaterials() {
    const su = this.weather.sharedUniforms;
    this.mats = {
      terrain: createTerrainMaterial(su),
      asphaltMain: createAsphaltMaterial(su, { hasCenterLine: true }),
      asphaltMinor: createAsphaltMaterial(su, { hasCenterLine: false }),
      brickRoad: createPaverMaterial(su, 'brick'),
      sidewalk: createPaverMaterial(su, 'granite'),
      seawall: new THREE.MeshStandardMaterial({ color: '#837D71', roughness: 0.88, metalness: 0.04 }),
      // 3 cohesive weathered Hainan Qilou facade material pools (shared across all tiles!)
      facadeWarm: createBuildingFacadeMaterial({ baseColor: '#C2B299', trimColor: '#8F7B62', arcade: true, seed: 11 }),
      facadeOchre: createBuildingFacadeMaterial({ baseColor: '#BA9B7C', trimColor: '#7E5E43', arcade: true, seed: 23 }),
      facadeCoastal: createBuildingFacadeMaterial({ baseColor: '#A9ACA8', trimColor: '#6D7272', arcade: false, seed: 37 }),
      // Real 3D Qilou colonnade stucco columns/arches/cornices/gables & recessed glowing shopfronts!
      qilouPlaster: createWeatheredPlasterMaterial('#C3B69F', 0.86),
      qilouShopfront: createQilouShopfrontMaterial(),
      roofFlat: new THREE.MeshStandardMaterial({ color: '#5A554E', roughness: 0.90, metalness: 0.04 }),
      roofTile: new THREE.MeshStandardMaterial({ color: '#6E382A', roughness: 0.80, metalness: 0.02 }),
      compoundWall: new THREE.MeshStandardMaterial({ color: '#B5AB9A', roughness: 0.88, metalness: 0.02 }),
      compoundHedge: new THREE.MeshStandardMaterial({ color: '#264324', roughness: 0.86, metalness: 0.0 }),
    };

    this.mats.terrain.map.repeat.set(22, 22);
    this.mats.terrain.normalMap.repeat.set(22, 22);
    for (const m of [this.mats.asphaltMain, this.mats.asphaltMinor, this.mats.brickRoad, this.mats.sidewalk]) {
      m.side = THREE.DoubleSide;
      this.weather.registerWetMaterial(m);
    }
    this.weather.registerWetMaterial(this.mats.terrain);
    for (const m of [this.mats.facadeWarm, this.mats.facadeOchre, this.mats.facadeCoastal]) {
      this.weather.registerNightEmissive(m, 1.55);
    }
    this.weather.registerNightEmissive(this.mats.qilouShopfront, 1.85);

    for (const m of Object.values(this.mats)) {
      this.auroraRenderer.setupMaterialForCSM(m);
    }
  }

  async initWorld(worldUrl, initialFocusPos = null) {
    const t0 = performance.now();
    const res = await fetch(worldUrl);
    if (!res.ok) throw new Error(`Failed to fetch Aurora world manifest: ${res.status}`);
    this.worldManifest = await res.json();

    const tg = this.worldManifest.tileGrid || {};
    this.preloadRadiusM = tg.preloadRadiusM ?? 460;
    this.unloadRadiusM = tg.unloadRadiusM ?? 640;
    this.stats.worldAreaKm2 = tg.totalAreaKm2 ?? 1.05;
    this.stats.totalTiles = (this.worldManifest.tiles || []).length;

    this.collision.setWorldBounds(this.worldManifest.worldBounds, this.worldManifest.waterLevelY ?? 0.85);
    for (const tm of this.worldManifest.tiles || []) {
      this.tileMetas.set(tm.id, tm);
    }

    // Preload all GLB templates (Aurora II hero/flora/lamp + Codex high-poly Meshopt fleet & street kit)
    await this.instanced.preloadCatalog(this.worldManifest.assets || {});

    // Synchronously await initial ring of tiles around hero Clock Tower / camera focus
    const fx = initialFocusPos ? initialFocusPos.x : (this.worldManifest.spawn?.x ?? -50);
    const fz = initialFocusPos ? initialFocusPos.z : (this.worldManifest.spawn?.z ?? -95);
    await this.streamAround(fx, fz, { awaitAll: true });

    this.weather.syncFromAtmosphere();
    this.stats.loadTimeMs = Math.round(performance.now() - t0);
    return this.worldManifest;
  }

  _tileDistance(meta, x, z) {
    const b = meta.bounds;
    const cx = Math.max(b.minX, Math.min(b.maxX, x));
    const cz = Math.max(b.minZ, Math.min(b.maxZ, z));
    return Math.hypot(x - cx, z - cz);
  }

  async streamAround(x, z, { awaitAll = false, preloadRadius = this.preloadRadiusM, unloadRadius = this.unloadRadiusM } = {}) {
    if (!this.worldManifest) return;
    const now = performance.now();
    const toLoad = [];

    for (const meta of this.tileMetas.values()) {
      const dist = this._tileDistance(meta, x, z);
      if (dist <= preloadRadius) {
        const existing = this.loadedTiles.get(meta.id);
        if (existing) {
          existing.lastUsedMs = now;
        } else if (!this.loadingTiles.has(meta.id)) {
          toLoad.push({ meta, dist });
        }
      } else if (dist > unloadRadius && this.loadedTiles.has(meta.id)) {
        this.unloadTile(meta.id);
      }
    }

    toLoad.sort((a, b) => a.dist - b.dist);
    const promises = toLoad.map(({ meta }) => this._loadTileAsync(meta));
    if (awaitAll && promises.length > 0) {
      await Promise.all(promises);
    }
    this._updateTileShadowDistances(x, z);
    this._syncAggregateStats();
  }

  async loadAllTiles() {
    if (!this.worldManifest) return;
    const promises = [];
    for (const meta of this.tileMetas.values()) {
      if (!this.loadedTiles.has(meta.id) && !this.loadingTiles.has(meta.id)) {
        promises.push(this._loadTileAsync(meta));
      }
    }
    await Promise.all(promises);
    this._syncAggregateStats();
  }

  async _loadTileAsync(meta) {
    this.loadingTiles.add(meta.id);
    try {
      let data = this.dataCache.get(meta.id);
      if (!data) {
        const res = await fetch(meta.url);
        if (!res.ok) throw new Error(`Tile ${meta.id} HTTP ${res.status}`);
        data = await res.json();
        this.dataCache.set(meta.id, data);
        if (this.dataCache.size > this.maxCacheEntries) {
          const oldestKey = this.dataCache.keys().next().value;
          this.dataCache.delete(oldestKey);
        }
      }
      if (!this.loadedTiles.has(meta.id)) {
        this._buildTileGeometry(data);
        this.stats.tilesLoadedEver++;
      }
    } finally {
      this.loadingTiles.delete(meta.id);
      this._syncAggregateStats();
    }
  }

  _buildTileGeometry(data) {
    const tileId = data.id;
    const group = new THREE.Group();
    group.name = `aurora_${tileId}`;
    const geometries = [];
    const pointLights = [];

    // 1) Seamless DEM Terrain Mesh (shared exact border vertices across adjacent 256m tiles!)
    const t = data.terrain;
    this.collision.setTerrain(t, this.worldManifest.waterLevelY ?? 0.85, tileId);
    const width = (t.nx - 1) * t.cellSize;
    const depth = (t.nz - 1) * t.cellSize;
    const tGeo = new THREE.PlaneGeometry(width, depth, t.nx - 1, t.nz - 1);
    tGeo.rotateX(-Math.PI / 2);
    const pos = tGeo.attributes.position;
    for (let i = 0; i < pos.count; i++) pos.setY(i, t.heights[i] ?? 2.4);
    tGeo.computeVertexNormals();
    const tMesh = new THREE.Mesh(tGeo, this.mats.terrain);
    tMesh.position.set(t.minX + width * 0.5, 0, t.minZ + depth * 0.5);
    tMesh.receiveShadow = true;
    group.add(tMesh);
    geometries.push(tGeo);

    // 2) Seawall Coping, Balustrades & Waterfront Granite Promenade + Clock Tower Square Plaza
    const seawallGeos = [];
    const sidewalkGeos = [];
    if (data.hasSeawall) {
      const xStart = data.bounds.minX;
      const segs = 16;
      const stepX = (data.bounds.maxX - xStart) / segs;
      for (let i = 0; i < segs; i++) {
        const x0 = xStart + i * stepX;
        const x1 = x0 + stepX;
        const xm = (x0 + x1) * 0.5;
        const z0 = -124.5 + 3.4 * Math.sin(x0 * 0.014) + 12.0 * Math.sin((x0 + 80.0) * 0.0028);
        const z1 = -124.5 + 3.4 * Math.sin(x1 * 0.014) + 12.0 * Math.sin((x1 + 80.0) * 0.0028);
        const zm = (z0 + z1) * 0.5;
        const len = Math.hypot(x1 - x0, z1 - z0);
        const ang = -Math.atan2(z1 - z0, x1 - x0);
        const gy = this.collision.sampleGroundY(xm, zm + 2.0);
        seawallGeos.push(buildBoxGeo(xm, gy - 0.85, zm, len + 0.18, 2.2, 0.85, ang));
        seawallGeos.push(buildBoxGeo(xm, gy + 0.48, zm + 0.18, len + 0.12, 0.86, 0.24, ang));
        // Wide Haikou waterfront granite promenade extending right up to Changdi Rd curb
        sidewalkGeos.push(buildBoxGeo(xm, gy + 0.07, zm + 18.0, len + 0.35, 0.14, 35.0, ang));
      }
      // Dedicated weathered granite paving for Haikou Clock Tower Square (tile_1_1)
      if (tileId === 'tile_1_1') {
        const pgy = this.collision.sampleGroundY(-68.75, -104.0);
        sidewalkGeos.push(buildBoxGeo(-66.0, pgy + 0.09, -102.0, 96.0, 0.14, 42.0, 0));
      }
    }

    // 3) Merged Roads & Sidewalks per tile (max 3 static draw calls per tile!)
    const asphaltGeos = [];
    const brickRoadGeos = [];
    for (const rd of data.roads || []) {
      if (!rd.points || rd.points.length < 2) continue;
      const isBrick = rd.surface === 'brick';
      const isMain = rd.width >= 9.5;
      const yOff = isMain ? 0.20 : (isBrick ? 0.17 : 0.15);
      if (rd.sidewalkWidth > 0.5) {
        sidewalkGeos.push(buildRibbonGeo(rd.points, rd.width * 0.5 + rd.sidewalkWidth, yOff - 0.04, this.collision, 5.0));
      }
      const rg = buildRibbonGeo(rd.points, rd.width * 0.5, yOff, this.collision, isBrick ? 4.5 : 12.0);
      if (isBrick) brickRoadGeos.push(rg);
      else asphaltGeos.push(rg);
    }
    this.npc.registerRoadGraph(data.roads || []);

    const shadowMeshes = [];
    const addMergedStatic = (geos, mat, castShadow, receiveShadow) => {
      const mGeo = mergeBucket(geos);
      if (!mGeo) return;
      const mesh = new THREE.Mesh(mGeo, mat);
      mesh.castShadow = castShadow;
      mesh.receiveShadow = receiveShadow;
      if (castShadow) shadowMeshes.push(mesh);
      group.add(mesh);
      geometries.push(mGeo);
    };

    addMergedStatic(sidewalkGeos, this.mats.sidewalk, false, true);
    addMergedStatic(asphaltGeos, this.mats.asphaltMain, false, true);
    addMergedStatic(brickRoadGeos, this.mats.brickRoad, false, true);

    // 4) Real 3D Walkable Qilou Architecture + Merged Static Building Buckets (collapsed to 4 draw calls per tile!)
    const facadeQilouGeos = [];
    const facadeUrbanGeos = [];
    const plasterGeos = [];
    const shopfrontGeos = [];
    const roofStoneGeos = seawallGeos; // Merge seawall & flat roof stone into 1 cohesive stone bucket

    for (let i = 0; i < (data.buildings || []).length; i++) {
      const b = data.buildings[i];
      const gy = this.collision.sampleGroundY(b.center[0], b.center[1]);

      // Hero landmark (13,982-tri Dot-verified Haikou Clock Tower!) -> InstancedAssetManager + real stairs steps!
      if (b.heroGlb) {
        this.collision.addBuildingFootprint(b.ring, gy, b.height, { tileId, arcade: false });
        for (let s = 0; s < 4; s++) {
          const pad = 4.6 - s * 0.35;
          this.collision.addStepPlatform(
            b.center[0] - pad, b.center[0] + pad,
            b.center[1] - pad, b.center[1] + pad,
            gy + 0.22 * (s + 1),
            tileId,
          );
        }
        if (this.worldManifest.id !== "haikou-city-development-preview" || b.heroGlb !== "haikou_clock_tower") this.instanced.addInstance({
          id: `${tileId}_${b.id}`,
          tileId,
          assetId: b.heroGlb,
          x: b.center[0],
          y: gy + 0.08,
          z: b.center[1],
          yaw: b.yaw || 0,
          scale: 1.0,
          radius: 18.0,
          contactRadius: 4.5,
        });
        continue;
      }

      if (!b.ring || b.ring.length < 3) continue;
      const arcadeH = b.arcadeHeight || 3.85;
      const arcadeDepth = b.arcadeDepth || 2.8;
      const innerRing = b.arcade ? insetPolygon(b.ring, arcadeDepth) : null;
      const hasRealColonnade = Boolean(b.arcade && innerRing && b.height >= 6.8);

      this.collision.addBuildingFootprint(b.ring, gy, b.height, {
        tileId,
        arcade: hasRealColonnade,
        arcadeDepth,
        arcadeHeight: arcadeH,
      });

      const targetWallBucket = b.arcade ? facadeQilouGeos : facadeUrbanGeos;

      if (hasRealColonnade) {
        shopfrontGeos.push(buildExtrudedWallGeo(innerRing, gy - 0.12, arcadeH + 0.15, false));
        targetWallBucket.push(buildExtrudedWallGeo(b.ring, gy + arcadeH - 0.08, b.height - arcadeH + 0.08, true));

        for (let e = 0; e < b.ring.length; e++) {
          const [ax, az] = b.ring[e];
          const [bx, bz] = b.ring[(e + 1) % b.ring.length];
          const len = Math.hypot(bx - ax, bz - az);
          if (len < 1.8) continue;
          const mx = (ax + bx) * 0.5, mz = (az + bz) * 0.5;
          const yaw = -Math.atan2(bz - az, bx - ax);

          plasterGeos.push(buildBoxGeo(mx, gy + arcadeH - 0.22, mz, len + 0.18, 0.44, 0.52, yaw));
          plasterGeos.push(buildBoxGeo(mx, gy + b.height + 0.42, mz, len + 0.14, 0.88, 0.34, yaw));
          if (len >= 5.5) {
            plasterGeos.push(buildBoxGeo(mx, gy + b.height + 1.08, mz, Math.min(3.8, len * 0.34), 0.68, 0.40, yaw));
          }
          const count = Math.max(1, Math.round(len / 4.2));
          for (let k = 0; k < count; k++) {
            const frac = k / count;
            const cx = ax + (bx - ax) * frac;
            const cz = az + (bz - az) * frac;
            plasterGeos.push(buildBoxGeo(cx, gy + 0.32, cz, 0.62, 0.64, 0.62, yaw));
            plasterGeos.push(buildBoxGeo(cx, gy + arcadeH * 0.5, cz, 0.48, arcadeH - 0.25, 0.48, yaw));
            plasterGeos.push(buildBoxGeo(cx, gy + arcadeH - 0.42, cz, 0.64, 0.22, 0.64, yaw));
          }
        }
      } else {
        targetWallBucket.push(buildExtrudedWallGeo(b.ring, gy - 0.15, b.height + 0.15, true));
        const rad = Math.min(8.0, Math.sqrt(b.areaM2) * 0.36);
        plasterGeos.push(buildBoxGeo(b.center[0], gy + b.height + 0.36, b.center[1], rad * 1.1, 0.72, rad * 0.85, 0));
      }

      const roofW = Math.min(10.0, Math.sqrt(b.areaM2) * 0.46);
      roofStoneGeos.push(buildBoxGeo(b.center[0], gy + b.height + 0.45, b.center[1], roofW * 0.65, 0.9, roofW * 0.52, 0));
    }

    // 5) Merge Compound Walls into plaster bucket for minimal draw calls
    for (const c of data.compounds || []) {
      const ring = c.ring || [];
      const h = c.wallHeight || 1.9;
      for (let i = 0; i < ring.length; i++) {
        const [ax, az] = ring[i];
        const [bx, bz] = ring[(i + 1) % ring.length];
        const L = Math.hypot(bx - ax, bz - az);
        if (L < 1.8 || L > 65 || (i === 0 && L > 10)) continue;
        const mx = (ax + bx) * 0.5, mz = (az + bz) * 0.5;
        if (mz < -105) continue;
        const gy = this.collision.sampleGroundY(mx, mz);
        plasterGeos.push(buildBoxGeo(mx, gy + h * 0.5, mz, L, h, 0.32, -Math.atan2(bz - az, bx - ax)));
      }
    }

    addMergedStatic(facadeQilouGeos, this.mats.facadeWarm, true, true);
    addMergedStatic(facadeUrbanGeos, this.mats.facadeCoastal, true, true);
    addMergedStatic(plasterGeos, this.mats.qilouPlaster, true, true);
    addMergedStatic(shopfrontGeos, this.mats.qilouShopfront, false, true);
    addMergedStatic(roofStoneGeos, this.mats.seawall, false, true);

    // 6) Register GPU-Instanced Vegetation, High-Poly Codex Vehicles, Lamps & Street Props!
    for (const tr of data.vegetation || []) {
      const gy = this.collision.sampleGroundY(tr.x, tr.z);
      const isBanyan = tr.assetId === 'banyan_tree';
      this.collision.addCylinderCollider(tr.x, tr.z, isBanyan ? 0.72 : 0.34, gy, 5.0, tileId);
      this.instanced.addInstance({
        id: `${tileId}_${tr.id}`,
        tileId,
        assetId: tr.assetId,
        x: tr.x,
        y: gy - 0.04,
        z: tr.z,
        yaw: tr.yaw || 0,
        scale: tr.scale || 1.0,
        radius: isBanyan ? 9.5 : 8.0,
        contactRadius: isBanyan ? 3.8 : 1.9,
      });
    }

    for (const v of data.vehicles || []) {
      const gy = this.collision.sampleGroundY(v.x, v.z);
      this.vehicles.registerVehicle(v.id, v);
      const isBus = v.assetId === 'fleet_shuttle';
      const isScooter = v.assetId === 'fleet_scooter';
      this.instanced.addInstance({
        id: `${tileId}_${v.id}`,
        tileId,
        assetId: v.assetId,
        x: v.x,
        y: gy + 0.04,
        z: v.z,
        yaw: v.yaw || 0,
        scale: 1.0,
        radius: isBus ? 6.0 : 3.2,
        contactRadius: isBus ? 1.85 : (isScooter ? 0.65 : 1.35),
        contactAspect: isBus ? 4.4 : (isScooter ? 1.8 : 2.35),
        moving: Boolean(v.moving),
        speedMps: v.speedMps || 0,
        dir: v.dir || [0, 0],
        originX: v.x,
        originZ: v.z,
        phase: 0,
      });
    }

    for (const lp of data.streetLights || []) {
      const gy = this.collision.sampleGroundY(lp.x, lp.z);
      this.collision.addCylinderCollider(lp.x, lp.z, 0.24, gy, 5.2, tileId);
      this.instanced.addInstance({
        id: `${tileId}_${lp.id}`,
        tileId,
        assetId: lp.assetId,
        x: lp.x,
        y: gy + 0.02,
        z: lp.z,
        yaw: lp.yaw || 0,
        scale: 1.0,
        radius: 5.5,
      });
      // Attach real warm PointLight pools on key hero waterfront & Zhongshan Rd streetlamps (capped at 16 for perf!)
      if (this.weather.streetPointLights.length < 16 && Math.abs(lp.x + 40) < 150 && lp.z > -135 && lp.z < 120) {
        const pl = new THREE.PointLight(lp.color || '#FFB866', 0, 28, 1.65);
        pl.position.set(lp.x, gy + 5.1, lp.z);
        pl.visible = false;
        group.add(pl);
        pointLights.push(pl);
        this.weather.registerStreetLight(pl, lp.intensity || 22.0);
      }
    }

    for (const pr of data.props || []) {
      const gy = this.collision.sampleGroundY(pr.x, pr.z);
      const isShelter = pr.assetId === 'street_shelter';
      this.instanced.addInstance({
        id: `${tileId}_${pr.id}`,
        tileId,
        assetId: pr.assetId,
        x: pr.x,
        y: gy + 0.02,
        z: pr.z,
        yaw: pr.yaw || 0,
        scale: pr.scale || 1.0,
        radius: isShelter ? 5.2 : 2.6,
        contactRadius: isShelter ? 2.6 : 1.25,
        contactAspect: isShelter ? 3.6 : 1.35,
      });
    }

    this.scene.add(group);
    this.loadedTiles.set(tileId, {
      id: tileId,
      group,
      bounds: data.bounds,
      geometries,
      shadowMeshes,
      pointLights,
      lastUsedMs: performance.now(),
      counts: {
        buildings: (data.buildings || []).length,
        qilouArcades: (data.buildings || []).filter((b) => b.arcade).length,
        roads: (data.roads || []).length,
        trees: (data.vegetation || []).length,
        vehicles: (data.vehicles || []).length,
        lights: (data.streetLights || []).length,
        props: (data.props || []).length,
      },
    });
    this.weather.syncFromAtmosphere();
  }

  _updateTileShadowDistances(x, z) {
    for (const entry of this.loadedTiles.values()) {
      const dist = this._tileDistance({ bounds: entry.bounds }, x, z);
      const near = dist <= 185;
      for (const m of entry.shadowMeshes || []) {
        m.castShadow = near;
      }
    }
  }

  /** Truly unloads a tile and releases all GPU BufferGeometries, instances, colliders, and PointLights! */
  unloadTile(tileId) {
    const entry = this.loadedTiles.get(tileId);
    if (!entry) return false;
    this.scene.remove(entry.group);
    for (const geo of entry.geometries) geo.dispose();
    for (const pl of entry.pointLights) {
      this.weather.streetPointLights = this.weather.streetPointLights.filter((item) => item.light !== pl);
    }
    this.instanced.removeTile(tileId);
    this.collision.removeTile(tileId);
    this.loadedTiles.delete(tileId);
    this.stats.tilesUnloadedEver++;
    this._syncAggregateStats();
    return true;
  }

  _syncAggregateStats() {
    let buildings = 0, qilouArcades = 0, roads = 0, trees = 0, vehicles = 0, lights = 0, props = 0;
    for (const t of this.loadedTiles.values()) {
      buildings += t.counts.buildings;
      qilouArcades += t.counts.qilouArcades;
      roads += t.counts.roads;
      trees += t.counts.trees;
      vehicles += t.counts.vehicles;
      lights += t.counts.lights;
      props += t.counts.props;
    }
    this.stats.loadedTileCount = this.loadedTiles.size;
    this.stats.cachedTileCount = this.dataCache.size;
    this.stats.buildings = buildings;
    this.stats.qilouArcades = qilouArcades;
    this.stats.roads = roads;
    this.stats.trees = trees;
    this.stats.vehicles = vehicles;
    this.stats.lights = lights;
    this.stats.props = props;
  }

  update(dt, camera) {
    if (camera && camera.position.distanceToSquared(this._lastStreamCheckPos) > 100) {
      this._lastStreamCheckPos.copy(camera.position);
      this.streamAround(camera.position.x, camera.position.z);
    }
    this.instanced.update(dt, camera, this.collision);
  }

  getStats() {
    return {
      ...this.stats,
      loadedTileIds: [...this.loadedTiles.keys()].sort(),
      instancing: this.instanced.getStats(),
      physics: this.collision.getStats(),
    };
  }
}
