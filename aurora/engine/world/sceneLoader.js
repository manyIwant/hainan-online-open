/**
 * Hainan Online · Project Aurora — Standard `aurora-city-v1` Scene Loader & World Builder
 *
 * Implements ISceneLoader:
 *   - Loads `scene.aurora.json` + all original binary `.glb` PBR assets via GLTFLoader
 *   - Builds DEM coastal terrain, seawall embankment, Changdi Rd waterfront promenade,
 *     weathered OSM asphalt/brick roads + sidewalks, real OSM+GloBFP Qilou & coastal buildings
 *     with cornices, rooftops, and night interior lighting, compound walls, LOD-managed GLB
 *     vegetation/vehicles/lamps/bus shelters/老爸茶 props, and ambient driving traffic.
 */
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { ISceneLoader } from '../interfaces/contracts.js';
import {
  createAsphaltMaterial,
  createBuildingFacadeMaterial,
  createFoliageMaps,
  createPaverMaterial,
  createTerrainMaterial,
  createWeatheredBrickMaps,
} from '../materials/hainanPbr.js';

export class AuroraSceneLoader extends ISceneLoader {
  constructor(auroraRenderer, weather, collisionWorld, vehicleController, npcSystem) {
    super();
    this.auroraRenderer = auroraRenderer;
    this.scene = auroraRenderer.scene;
    this.weather = weather;
    this.collision = collisionWorld;
    this.vehicles = vehicleController;
    this.npc = npcSystem;
    this.gltfLoader = new GLTFLoader();
    this.glbCache = new Map();
    this.dynamicVehicles = [];
    this.brickMaps = createWeatheredBrickMaps();
    this.foliageMaps = createFoliageMaps();
    this.stats = {
      buildings: 0, roads: 0, trees: 0, vehicles: 0, lights: 0, props: 0, glbAssets: 0, loadTimeMs: 0,
    };
  }

  async _loadGlb(assetId, url) {
    if (this.glbCache.has(assetId)) return this.glbCache.get(assetId);
    const gltf = await this.gltfLoader.loadAsync(url);
    gltf.scene.traverse((obj) => {
      if (!obj.isMesh) return;
      obj.castShadow = true;
      obj.receiveShadow = true;
      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      for (const m of mats) {
        // Bind high-res procedural PBR maps onto Clock Tower red brick & tropical foliage GLB materials
        if (m.name === 'haikou_red_brick') {
          m.map = this.brickMaps.map;
          m.normalMap = this.brickMaps.normalMap;
          m.normalScale = new THREE.Vector2(1.1, 1.1);
          m.color.set('#E2CFC4');
          m.needsUpdate = true;
        } else if (m.name?.includes('banyan_leaf') || m.name?.includes('palm_frond')) {
          m.map = this.foliageMaps.map;
          m.normalMap = this.foliageMaps.normalMap;
          m.normalScale = new THREE.Vector2(0.9, 0.9);
          m.needsUpdate = true;
        }
        this.auroraRenderer.setupMaterialForCSM(m);
        if (m.userData?.auroraMaterial?.nightEmissive || (m.emissive && m.emissive.getHex() !== 0)) {
          this.weather.registerNightEmissive(m, m.name?.includes('lamp') ? 3.2 : 1.9);
          m.emissiveIntensity = 0;
        }
      }
    });
    this.glbCache.set(assetId, gltf.scene);
    this.stats.glbAssets = this.glbCache.size;
    return gltf.scene;
  }

  _buildTerrain(terrain) {
    const { nx, nz, cellSize, minX, minZ, heights } = terrain;
    const width = (nx - 1) * cellSize;
    const depth = (nz - 1) * cellSize;
    const geo = new THREE.PlaneGeometry(width, depth, nx - 1, nz - 1);
    geo.rotateX(-Math.PI / 2);
    const pos = geo.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      pos.setY(i, heights[i] ?? 2.4);
    }
    geo.computeVertexNormals();
    const mat = createTerrainMaterial(this.weather.sharedUniforms);
    this.auroraRenderer.setupMaterialForCSM(mat);
    this.weather.registerWetMaterial(mat);
    const mesh = new THREE.Mesh(geo, mat);
    mesh.position.set(minX + width * 0.5, 0, minZ + depth * 0.5);
    mesh.receiveShadow = true;
    this.scene.add(mesh);

    // Coastal seawall coping & stone balustrade along Haidian Creek shoreline (z ≈ -124)
    const wallMat = new THREE.MeshStandardMaterial({ color: '#8A8478', roughness: 0.88, metalness: 0.04 });
    this.auroraRenderer.setupMaterialForCSM(wallMat);
    const railMat = new THREE.MeshStandardMaterial({ color: '#6E6960', roughness: 0.82, metalness: 0.1 });
    this.auroraRenderer.setupMaterialForCSM(railMat);
    const segs = 40;
    for (let i = 0; i < segs; i++) {
      const x0 = -200 + i * (400 / segs);
      const x1 = -200 + (i + 1) * (400 / segs);
      const xm = (x0 + x1) * 0.5;
      const z0 = -124.2 + 3.2 * Math.sin(x0 * 0.015);
      const z1 = -124.2 + 3.2 * Math.sin(x1 * 0.015);
      const zm = (z0 + z1) * 0.5;
      const len = Math.hypot(x1 - x0, z1 - z0);
      const ang = Math.atan2(z1 - z0, x1 - x0);
      const gy = this.collision.sampleGroundY(xm, zm + 1.5);
      const wall = new THREE.Mesh(new THREE.BoxGeometry(len + 0.15, 2.2, 0.85), wallMat);
      wall.position.set(xm, gy - 0.85, zm);
      wall.rotation.y = -ang;
      wall.castShadow = true;
      wall.receiveShadow = true;
      this.scene.add(wall);
      const rail = new THREE.Mesh(new THREE.BoxGeometry(len + 0.1, 0.85, 0.24), railMat);
      rail.position.set(xm, gy + 0.45, zm + 0.15);
      rail.rotation.y = -ang;
      rail.castShadow = true;
      rail.receiveShadow = true;
      this.scene.add(rail);
    }

    // Waterfront granite promenade & Clock Tower granite plaza
    const plazaMat = createPaverMaterial(this.weather.sharedUniforms, 'granite');
    plazaMat.map.repeat.set(42, 6);
    plazaMat.normalMap.repeat.set(42, 6);
    plazaMat.roughnessMap.repeat.set(42, 6);
    this.auroraRenderer.setupMaterialForCSM(plazaMat);
    this.weather.registerWetMaterial(plazaMat);

    const prom = new THREE.Mesh(new THREE.BoxGeometry(398, 0.16, 22), plazaMat);
    prom.position.set(0, 2.48, -112.5);
    prom.receiveShadow = true;
    this.scene.add(prom);
  }

  _buildRibbon(points, halfW, yLift, mat, repeatScale = 8.0) {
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
      const ly = this.collision.sampleGroundY(lx, lz) + yLift;
      const ry = this.collision.sampleGroundY(rx, rz) + yLift;

      positions.push(lx, ly, lz, rx, ry, rz);
      normals.push(0, 1, 0, 0, 1, 0);
      uvs.push(0, dist / repeatScale, 1, dist / repeatScale);

      if (i > 0) {
        const b = (i - 1) * 2;
        // Upward (+Y) counter-clockwise winding
        indices.push(b, b + 1, b + 2, b + 1, b + 3, b + 2);
      }
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    geo.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
    geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
    geo.setIndex(indices);
    const mesh = new THREE.Mesh(geo, mat);
    mesh.receiveShadow = true;
    return mesh;
  }

  _buildRoads(roads) {
    const asphaltMain = createAsphaltMaterial(this.weather.sharedUniforms, { hasCenterLine: true });
    const asphaltMinor = createAsphaltMaterial(this.weather.sharedUniforms, { hasCenterLine: false });
    const brickRoad = createPaverMaterial(this.weather.sharedUniforms, 'brick');
    const sidewalkMat = createPaverMaterial(this.weather.sharedUniforms, 'granite');

    for (const m of [asphaltMain, asphaltMinor, brickRoad, sidewalkMat]) {
      m.side = THREE.DoubleSide;
      this.auroraRenderer.setupMaterialForCSM(m);
      this.weather.registerWetMaterial(m);
    }

    for (const rd of roads) {
      if (!rd.points || rd.points.length < 2) continue;
      const isBrick = rd.surface === 'brick';
      const isMain = rd.width >= 9.5;
      const mat = isBrick ? brickRoad : (isMain ? asphaltMain : asphaltMinor);
      const yOff = isMain ? 0.24 : (isBrick ? 0.20 : 0.16);

      if (rd.sidewalkWidth > 0.5) {
        const sw = this._buildRibbon(rd.points, rd.width * 0.5 + rd.sidewalkWidth, yOff - 0.04, sidewalkMat, 5.0);
        this.scene.add(sw);
      }
      const roadMesh = this._buildRibbon(rd.points, rd.width * 0.5, yOff, mat, isBrick ? 4.5 : 12.0);
      this.scene.add(roadMesh);
      this.stats.roads++;
    }
  }

  async _buildBuildings(buildings) {
    // Pool 6 weathered Hainan facade materials to keep draw calls & VRAM ultra-efficient
    const matPool = new Map();
    const roofMat = new THREE.MeshStandardMaterial({ color: '#5E5952', roughness: 0.90, metalness: 0.04 });
    const tileRoofMat = new THREE.MeshStandardMaterial({ color: '#6E3629', roughness: 0.80, metalness: 0.02 });
    const parapetMat = new THREE.MeshStandardMaterial({ color: '#9E9382', roughness: 0.86, metalness: 0.02 });
    const hvacMat = new THREE.MeshStandardMaterial({ color: '#6C7378', roughness: 0.55, metalness: 0.45 });
    for (const m of [roofMat, tileRoofMat, parapetMat, hvacMat]) this.auroraRenderer.setupMaterialForCSM(m);

    for (let i = 0; i < buildings.length; i++) {
      const b = buildings[i];
      const gy = this.collision.sampleGroundY(b.center[0], b.center[1]);
      this.collision.addBuildingFootprint(b.ring, gy, b.height);

      // Hero landmark bound to original .glb model (e.g. Haikou Clock Tower!)
      if (b.heroGlb && this.glbCache.has(b.heroGlb)) {
        const inst = this.glbCache.get(b.heroGlb).clone(true);
        inst.position.set(b.center[0], gy + 0.08, b.center[1]);
        inst.rotation.y = b.yaw || 0;
        this.scene.add(inst);
        this.stats.buildings++;
        continue;
      }

      if (!b.ring || b.ring.length < 3) continue;
      const shape = new THREE.Shape();
      // Shape is in XY; rotateX(+PI/2) maps (x, y) -> (x, 0, y) cleanly
      shape.moveTo(b.ring[0][0], b.ring[0][1]);
      for (let k = 1; k < b.ring.length; k++) shape.lineTo(b.ring[k][0], b.ring[k][1]);
      shape.closePath();

      const key = `${b.baseColor}|${b.trimColor}|${b.arcade ? 1 : 0}|${i % 4}`;
      let wallMat = matPool.get(key);
      if (!wallMat) {
        wallMat = createBuildingFacadeMaterial({
          baseColor: b.baseColor,
          trimColor: b.trimColor,
          arcade: b.arcade,
          seed: i + 1,
        });
        this.auroraRenderer.setupMaterialForCSM(wallMat);
        this.weather.registerNightEmissive(wallMat, 1.55);
        matPool.set(key, wallMat);
      }

      const geo = new THREE.ExtrudeGeometry(shape, { depth: b.height, bevelEnabled: false, curveSegments: 1 });
      // Rotate so extrusion goes +Y upward from ground y=gy
      geo.rotateX(Math.PI / 2);
      // Flip so extrusion grows upward (rotateX(+PI/2) puts depth along -Y, so translate up by height)
      geo.translate(0, b.height, 0);

      // Normalize world-metric UVs on walls so facade bays & stories align to real metres (~12m per 4 bays, ~13.5m per 4 stories)
      const pos = geo.attributes.position;
      const norm = geo.attributes.normal;
      const uv = geo.attributes.uv;
      for (let v = 0; v < pos.count; v++) {
        const nx = norm.getX(v), ny = norm.getY(v), nz = norm.getZ(v);
        const px = pos.getX(v), py = pos.getY(v), pz = pos.getZ(v);
        if (Math.abs(ny) < 0.5) {
          const horiz = Math.abs(nx) > Math.abs(nz) ? pz : px;
          uv.setXY(v, horiz / 13.5, py / 13.6);
        } else {
          uv.setXY(v, px / 12.0, pz / 12.0);
        }
      }

      const topMat = b.roofType === 'terracotta_hip' ? tileRoofMat : roofMat;
      const mesh = new THREE.Mesh(geo, [topMat, wallMat]);
      mesh.position.y = gy - 0.15;
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      this.scene.add(mesh);

      // Rooftop architectural parapet rim + occasional Hainan rooftop water tank/AC box for silhouette richness
      const parH = 0.65;
      const par = new THREE.Mesh(new THREE.BoxGeometry(Math.sqrt(b.areaM2) * 0.45, parH, Math.sqrt(b.areaM2) * 0.35), parapetMat);
      par.position.set(b.center[0], gy + b.height + parH * 0.35, b.center[1]);
      par.castShadow = true;
      par.receiveShadow = true;
      this.scene.add(par);

      if (i % 3 === 0) {
        const ac = new THREE.Mesh(new THREE.BoxGeometry(1.4, 1.1, 1.2), hvacMat);
        ac.position.set(b.center[0] + 1.5, gy + b.height + 0.55, b.center[1] - 1.2);
        ac.castShadow = true;
        this.scene.add(ac);
      }
      this.stats.buildings++;
    }
  }

  _buildCompounds(compounds) {
    const wallMat = new THREE.MeshStandardMaterial({ color: '#BDB3A2', roughness: 0.88, metalness: 0.02 });
    const hedgeMat = new THREE.MeshStandardMaterial({ color: '#274525', roughness: 0.86, metalness: 0.0 });
    this.auroraRenderer.setupMaterialForCSM(wallMat);
    this.auroraRenderer.setupMaterialForCSM(hedgeMat);

    for (const c of compounds) {
      const ring = c.ring || [];
      const h = c.wallHeight || 2.0;
      const mat = c.wallType === 'hedge' ? hedgeMat : wallMat;
      for (let i = 0; i < ring.length; i++) {
        const [ax, az] = ring[i];
        const [bx, bz] = ring[(i + 1) % ring.length];
        const L = Math.hypot(bx - ax, bz - az);
        if (L < 1.5 || L > 60) continue;
        // Leave an opening on the first segment as an entrance gate, and keep open waterfront street clear
        if (i === 0 && L > 10) continue;
        const mx = (ax + bx) * 0.5, mz = (az + bz) * 0.5;
        if (mz < -5) continue;
        const gy = this.collision.sampleGroundY(mx, mz);
        const seg = new THREE.Mesh(new THREE.BoxGeometry(L, h, 0.32), mat);
        seg.position.set(mx, gy + h * 0.5, mz);
        seg.rotation.y = -Math.atan2(bz - az, bx - ax);
        seg.castShadow = true;
        seg.receiveShadow = true;
        this.scene.add(seg);
      }
    }
  }

  _placeGlbInstances(items, category, sceneAssets) {
    for (const it of items) {
      const proto = this.glbCache.get(it.assetId);
      if (!proto) continue;
      const gy = this.collision.sampleGroundY(it.x, it.z);
      const clone = proto.clone(true);

      // Apply per-vehicle metallic paint color tint cleanly
      if (category === 'vehicles' && it.paint) {
        clone.traverse((o) => {
          if (o.isMesh && o.material?.name === 'car_paint_silver') {
            o.material = o.material.clone();
            o.material.color.set(it.paint);
            this.auroraRenderer.setupMaterialForCSM(o.material);
          }
        });
      }

      // Wrap in THREE.LOD for distance culling per aurora-city-v1 asset spec
      const lodDist = sceneAssets[it.assetId]?.lodDistances || [90, 260];
      const lod = new THREE.LOD();
      lod.addLevel(clone, 0);
      lod.addLevel(new THREE.Object3D(), lodDist[1]);
      lod.position.set(it.x, gy + 0.08, it.z);
      lod.rotation.y = it.yaw || 0;
      const sc = it.scale || 1.0;
      lod.scale.set(sc, sc, sc);
      this.scene.add(lod);

      if (category === 'vegetation') this.stats.trees++;
      else if (category === 'vehicles') {
        this.stats.vehicles++;
        this.vehicles.registerVehicle(it.id, it);
        if (it.moving && it.speedMps > 0) {
          this.dynamicVehicles.push({ obj: lod, spec: it, originX: it.x, originZ: it.z, phase: 0 });
        }
      } else if (category === 'streetLights') {
        this.stats.lights++;
        // Attach real warm PointLight pools to key waterfront & hero Qilou streetlights (bounded for high FPS!)
        if (this.weather.streetPointLights.length < 14 && it.z < -20 && Math.abs(it.x + 50) < 120) {
          const pl = new THREE.PointLight(it.color || '#FFB866', 0, 26, 1.7);
          pl.position.set(it.x + Math.sin(it.yaw || 0) * 1.3, gy + 5.0, it.z + Math.cos(it.yaw || 0) * 1.3);
          pl.visible = false;
          this.scene.add(pl);
          this.weather.registerStreetLight(pl, it.intensity || 22.0);
        }
      } else if (category === 'props') {
        this.stats.props++;
      }
    }
  }

  async loadScene(sceneUrl) {
    const t0 = performance.now();
    const res = await fetch(sceneUrl);
    if (!res.ok) throw new Error(`Failed to load Aurora scene: ${res.status}`);
    const data = await res.json();

    // 1. Preload all original GLB assets in parallel
    await Promise.all(
      Object.entries(data.assets || {}).map(([id, meta]) => this._loadGlb(id, meta.url))
    );

    // 2. Terrain & Collision heightfield
    const waterY = data.waterBodies?.[0]?.waterLevelY ?? 0.85;
    this.collision.setTerrain(data.terrain, waterY);
    this._buildTerrain(data.terrain);

    // 3. Roads, Buildings, Compounds
    this._buildRoads(data.roads || []);
    await this._buildBuildings(data.buildings || []);
    this._buildCompounds(data.compounds || []);
    this.npc.registerRoadGraph(data.roads || []);

    // 4. Vegetation, Vehicles, Streetlights, Props
    this._placeGlbInstances(data.vegetation || [], 'vegetation', data.assets);
    this._placeGlbInstances(data.vehicles || [], 'vehicles', data.assets);
    this._placeGlbInstances(data.streetLights || [], 'streetLights', data.assets);
    this._placeGlbInstances(data.props || [], 'props', data.assets);

    // Sync initial night/wetness state across newly registered materials & lights
    this.weather.syncFromAtmosphere();
    this.stats.loadTimeMs = Math.round(performance.now() - t0);
    return data;
  }

  update(dt) {
    // Gentle ambient driving loop for moving Changdi Rd vehicles
    for (const v of this.dynamicVehicles) {
      v.phase = (v.phase + dt * v.spec.speedMps) % 120;
      const offset = v.phase - 60;
      const nx = v.originX + v.spec.dir[0] * offset;
      const nz = v.originZ + v.spec.dir[1] * offset;
      if (nx > -190 && nx < 190 && nz > -118 && nz < 140) {
        const gy = this.collision.sampleGroundY(nx, nz);
        v.obj.position.set(nx, gy + 0.14, nz);
      }
    }
  }

  getStats() {
    return { ...this.stats };
  }
}
