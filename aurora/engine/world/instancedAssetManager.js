/**
 * Hainan Online · Project Aurora II (SUBSTANCE) — GPU Instanced Asset Manager + 3-Tier LOD + Frustum Culling
 *
 * Key engineering features:
 *   - Decodes Codex's Meshopt-compressed Blender `.meshopt.glb` vehicles & street kit natively via `MeshoptDecoder`
 *   - Collapses multi-submesh GLBs (e.g. 37-submesh 89k-tri taxi -> 2-3 material buckets: clearcoat body,
 *     glass, night-emissive lights) while faithfully preserving Blender vertex colors & PBR reflectance!
 *   - Renders all tiles' vehicles, coconut palms, banyans, streetlights, and street kit via true
 *     `THREE.InstancedMesh` pools with dynamic per-frame distance LOD (LOD0/LOD1/LOD2) & frustum culling!
 *   - Batches all ground-contact AO shadow discs into a single global `InstancedMesh` (1 draw call!).
 *   - Clean per-tile registration & `removeTile(tileId)` lifecycle management.
 */
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import * as BufferGeometryUtils from 'three/addons/utils/BufferGeometryUtils.js';
import {
  attachFoliageSubsurfaceShader,
  createBarkMaps,
  createContactShadowMaterial,
  createFoliageMaps,
  createWeatheredBrickMaps,
} from '../materials/hainanPbr.js';

const _mat4 = new THREE.Matrix4();
const _pos = new THREE.Vector3();
const _quat = new THREE.Quaternion();
const _scale = new THREE.Vector3();
const _euler = new THREE.Euler(0, 0, 0, 'YXZ');
const _frustum = new THREE.Frustum();
const _projScreen = new THREE.Matrix4();
const _sphere = new THREE.Sphere();

/**
 * Normalizes a submesh BufferGeometry to non-indexed (position, normal, uv, color) in root local space,
 * baking material baseColorFactor multiplied by any existing Blender vertex colors.
 */
function bakeSubmeshGeometry(mesh, rootInvMatrix) {
  const src = mesh.geometry;
  if (!src || !src.attributes.position) return null;

  let geo = src.index ? src.toNonIndexed() : src.clone();
  mesh.updateWorldMatrix(true, false);
  const relMat = new THREE.Matrix4().multiplyMatrices(rootInvMatrix, mesh.matrixWorld);
  geo.applyMatrix4(relMat);

  const count = geo.attributes.position.count;
  if (!geo.attributes.normal) geo.computeVertexNormals();
  if (!geo.attributes.uv) {
    geo.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(count * 2), 2));
  }

  // Bake material linear color * existing vertex color so merged buckets preserve exact Blender hues
  const mat = Array.isArray(mesh.material) ? mesh.material[0] : mesh.material;
  const mc = mat?.color ? mat.color : new THREE.Color(1, 1, 1);
  const srcCol = geo.attributes.color;
  const colors = new Float32Array(count * 3);
  if (srcCol) {
    const itemSize = srcCol.itemSize;
    const isNormUint = srcCol.normalized && (srcCol.array instanceof Uint8Array || srcCol.array instanceof Uint16Array);
    const scaleMax = srcCol.array instanceof Uint16Array ? 65535 : (srcCol.array instanceof Uint8Array ? 255 : 1);
    for (let i = 0; i < count; i++) {
      let r = srcCol.array[i * itemSize];
      let g = srcCol.array[i * itemSize + 1];
      let b = srcCol.array[i * itemSize + 2];
      if (isNormUint) { r /= scaleMax; g /= scaleMax; b /= scaleMax; }
      colors[i * 3] = Math.min(1, r * mc.r);
      colors[i * 3 + 1] = Math.min(1, g * mc.g);
      colors[i * 3 + 2] = Math.min(1, b * mc.b);
    }
  } else {
    for (let i = 0; i < count; i++) {
      colors[i * 3] = mc.r;
      colors[i * 3 + 1] = mc.g;
      colors[i * 3 + 2] = mc.b;
    }
  }

  // Strip mismatched extra attributes so BufferGeometryUtils.mergeGeometries succeeds 100% cleanly
  const clean = new THREE.BufferGeometry();
  clean.setAttribute('position', new THREE.BufferAttribute(new Float32Array(geo.attributes.position.array), 3));
  clean.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(geo.attributes.normal.array), 3));
  clean.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(geo.attributes.uv.array), 2));
  clean.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  geo.dispose();
  return clean;
}

export class InstancedAssetManager {
  constructor(auroraRenderer, atmosphere, weather) {
    this.auroraRenderer = auroraRenderer;
    this.scene = auroraRenderer.scene;
    this.atmosphere = atmosphere;
    this.weather = weather;

    this.gltfLoader = new GLTFLoader();
    this.gltfLoader.setMeshoptDecoder(MeshoptDecoder);

    this.brickMaps = createWeatheredBrickMaps();
    this.foliageMaps = createFoliageMaps();
    this.barkMaps = createBarkMaps();

    this.catalog = {};
    this.templates = new Map(); // assetId -> { lods: [{ dist, buckets: [{ geo, mat, castShadow, instMesh, capacity }] }] }
    this.instances = new Map(); // instanceId -> { id, tileId, assetId, x, y, z, yaw, scale, radius, moving, spec, originX, originZ, phase, contactRadius }
    this.loadedUrls = new Set();

    // Global single-draw-call contact shadow AO InstancedMesh for all vehicles, trees, and props
    const csGeo = new THREE.PlaneGeometry(1, 1);
    csGeo.rotateX(-Math.PI / 2);
    this.contactMat = createContactShadowMaterial();
    this.contactCapacity = 600;
    this.contactMesh = new THREE.InstancedMesh(csGeo, this.contactMat, this.contactCapacity);
    this.contactMesh.count = 0;
    this.contactMesh.frustumCulled = false;
    this.contactMesh.renderOrder = 2;
    this.scene.add(this.contactMesh);

    this._lastCullCamera = new THREE.Vector3(1e9, 1e9, 1e9);
    this._lastCullQuat = new THREE.Quaternion();
    this._dirty = true;
  }

  async preloadCatalog(assetCatalog) {
    this.catalog = assetCatalog || {};
    const entries = Object.entries(this.catalog);
    await Promise.all(entries.map(([id, meta]) => this._loadAssetTemplate(id, meta)));
  }

  _classifySubmesh(assetId, mat) {
    const name = (mat?.name || '').toLowerCase();
    const isNightEmissive = Boolean(
      mat?.userData?.auroraMaterial?.nightEmissive ||
      (mat?.emissive && mat.emissive.getHex() !== 0) ||
      name.includes('light') || name.includes('lamp') || name.includes('dial') || name.includes('glow') || name.includes('sign')
    );
    if (isNightEmissive) return 'emissive';
    if (assetId === 'haikou_clock_tower' && name.includes('red_brick')) return 'brick';
    if (name.includes('leaf') || name.includes('frond') || mat?.userData?.auroraMaterial?.foliageSubsurface) return 'foliage';
    if (name.includes('bark') || name.includes('trunk') || name.includes('aerial')) return 'bark';
    if (mat?.transparent || (mat?.opacity !== undefined && mat.opacity < 0.92) || name.includes('glass') || name.includes('window')) return 'glass';
    return 'solid';
  }

  _createBucketMaterial(assetId, bucketKey, sampleMat, category) {
    let mat;
    if (bucketKey === 'brick') {
      mat = new THREE.MeshStandardMaterial({
        color: '#E6D6CC',
        map: this.brickMaps.map,
        normalMap: this.brickMaps.normalMap,
        normalScale: new THREE.Vector2(1.15, 1.15),
        vertexColors: true,
        roughness: 0.86,
        metalness: 0.03,
      });
    } else if (bucketKey === 'foliage') {
      mat = new THREE.MeshStandardMaterial({
        color: '#FFFFFF',
        map: this.foliageMaps.map,
        normalMap: this.foliageMaps.normalMap,
        normalScale: new THREE.Vector2(0.85, 0.85),
        vertexColors: true,
        roughness: 0.62,
        metalness: 0.0,
        side: THREE.DoubleSide,
      });
      attachFoliageSubsurfaceShader(mat, this.atmosphere, 0.46);
    } else if (bucketKey === 'bark') {
      mat = new THREE.MeshStandardMaterial({
        color: '#FFFFFF',
        map: this.barkMaps.map,
        normalMap: this.barkMaps.normalMap,
        normalScale: new THREE.Vector2(1.0, 1.0),
        vertexColors: true,
        roughness: 0.92,
        metalness: 0.0,
      });
    } else if (bucketKey === 'glass') {
      mat = new THREE.MeshPhysicalMaterial({
        color: '#FFFFFF',
        vertexColors: true,
        roughness: 0.12,
        metalness: 0.15,
        clearcoat: 0.85,
        clearcoatRoughness: 0.08,
        transparent: true,
        opacity: Math.max(0.42, Math.min(0.84, sampleMat?.opacity ?? 0.62)),
      });
    } else if (bucketKey === 'emissive') {
      const emHex = (sampleMat?.emissive && sampleMat.emissive.getHex() !== 0)
        ? sampleMat.emissive.clone()
        : new THREE.Color('#FFD088');
      mat = new THREE.MeshStandardMaterial({
        color: '#FFFFFF',
        vertexColors: true,
        emissive: emHex,
        emissiveIntensity: 0.0,
        roughness: 0.28,
        metalness: 0.08,
      });
      this.weather.registerNightEmissive(mat, assetId.includes('lamp') ? 3.2 : 2.1);
    } else {
      // Vehicles get physical clearcoat sheen for realistic Hainan sun reflections; props/landmarks stay matte-calibrated
      if (category === 'vehicle') {
        mat = new THREE.MeshPhysicalMaterial({
          color: '#FFFFFF',
          vertexColors: true,
          roughness: 0.36,
          metalness: 0.24,
          clearcoat: 0.62,
          clearcoatRoughness: 0.14,
        });
      } else {
        mat = new THREE.MeshStandardMaterial({
          color: '#FFFFFF',
          vertexColors: true,
          roughness: sampleMat?.roughness ?? 0.72,
          metalness: sampleMat?.metalness ?? 0.12,
        });
      }
    }
    this.auroraRenderer.setupMaterialForCSM(mat);
    return mat;
  }

  async _loadLodBuckets(assetId, url, category, castShadow) {
    const gltf = await this.gltfLoader.loadAsync(url);
    this.loadedUrls.add(url);
    gltf.scene.updateWorldMatrix(true, true);
    const rootInv = new THREE.Matrix4().copy(gltf.scene.matrixWorld).invert();

    const groups = new Map(); // bucketKey -> { geos: [], sampleMat }
    gltf.scene.traverse((obj) => {
      if (!obj.isMesh) return;
      const mat = Array.isArray(obj.material) ? obj.material[0] : obj.material;
      const key = this._classifySubmesh(assetId, mat);
      const baked = bakeSubmeshGeometry(obj, rootInv);
      if (!baked) return;
      if (!groups.has(key)) groups.set(key, { geos: [], sampleMat: mat });
      groups.get(key).geos.push(baked);
    });

    const buckets = [];
    for (const [key, { geos, sampleMat }] of groups.entries()) {
      const merged = geos.length === 1 ? geos[0] : BufferGeometryUtils.mergeGeometries(geos, false);
      if (geos.length > 1) geos.forEach((g) => g.dispose());
      if (!merged) continue;
      merged.computeBoundingSphere();

      const mat = this._createBucketMaterial(assetId, key, sampleMat, category);
      const maxCap = category === 'landmark' ? 2 : (category === 'vegetation' ? 280 : 180);
      const instMesh = new THREE.InstancedMesh(merged, mat, maxCap);
      instMesh.count = 0;
      instMesh.frustumCulled = false;
      // Glass & tiny emissive globes skip shadow casting to cut CSM shadow pass overhead dramatically!
      instMesh.castShadow = Boolean(castShadow && key !== 'glass' && key !== 'emissive');
      instMesh.receiveShadow = true;
      instMesh.name = `inst_${assetId}_${key}`;
      this.scene.add(instMesh);

      buckets.push({ key, geo: merged, mat, instMesh, capacity: maxCap });
    }
    return buckets;
  }

  async _loadAssetTemplate(assetId, meta) {
    const lodSpecs = meta.lods && meta.lods.length > 0
      ? meta.lods
      : [{ url: meta.url, distance: 0 }];
    const maxDist = (meta.lodDistances && meta.lodDistances[meta.lodDistances.length - 1]) || 320;
    const lods = [];
    for (let i = 0; i < lodSpecs.length; i++) {
      const spec = lodSpecs[i];
      // Only LOD0 casts shadows; mid/far LOD1-2 skip shadow casting to keep CSM fast & crisp
      const castShadow = Boolean(meta.castShadow) && i === 0;
      const buckets = await this._loadLodBuckets(assetId, spec.url, meta.category, castShadow);
      lods.push({ distance: spec.distance, buckets });
    }
    this.templates.set(assetId, {
      category: meta.category,
      maxDist,
      lods,
    });
  }

  addInstance(rec) {
    this.instances.set(rec.id, rec);
    this._dirty = true;
  }

  removeTile(tileId) {
    let removed = 0;
    for (const [id, rec] of this.instances.entries()) {
      if (rec.tileId === tileId) {
        this.instances.delete(id);
        removed++;
      }
    }
    if (removed > 0) this._dirty = true;
    return removed;
  }

  update(dt, camera, collisionWorld) {
    // 1) Advance moving Codex traffic smoothly along real roads
    let anyMoved = false;
    for (const rec of this.instances.values()) {
      if (!rec.moving || !rec.speedMps) continue;
      rec.phase = (rec.phase + dt * rec.speedMps) % 140;
      const offset = rec.phase - 70;
      const nx = rec.originX + rec.dir[0] * offset;
      const nz = rec.originZ + rec.dir[1] * offset;
      if (nx > -490 && nx < 490 && nz > -490 && nz < 490) {
        rec.x = nx;
        rec.z = nz;
        rec.y = collisionWorld.sampleGroundY(nx, nz) + 0.04;
        anyMoved = true;
      }
    }

    // 2) Rebuild LOD-bucketed InstancedMesh matrices only when camera moves/rotates or instances change
    const camMoved = camera.position.distanceToSquared(this._lastCullCamera) > 0.35
      || Math.abs(camera.quaternion.dot(this._lastCullQuat)) < 0.9994;
    if (!this._dirty && !anyMoved && !camMoved) return;

    this._dirty = false;
    this._lastCullCamera.copy(camera.position);
    this._lastCullQuat.copy(camera.quaternion);

    camera.updateMatrixWorld();
    _projScreen.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    _frustum.setFromProjectionMatrix(_projScreen);

    // Reset write cursors across all LOD buckets
    for (const tpl of this.templates.values()) {
      for (const lod of tpl.lods) {
        for (const b of lod.buckets) b._cursor = 0;
      }
    }
    let csCursor = 0;
    const cx = camera.position.x, cy = camera.position.y, cz = camera.position.z;

    for (const rec of this.instances.values()) {
      const tpl = this.templates.get(rec.assetId);
      if (!tpl) continue;
      const dx = rec.x - cx, dy = rec.y - cy, dz = rec.z - cz;
      const dist = Math.sqrt(dx * dx + dy * dy + dz * dz);
      if (dist > tpl.maxDist) continue;

      // Frustum cull with generous bounding sphere (keeps nearby shadow casters visible!)
      const rad = rec.radius || 7.5;
      _sphere.center.set(rec.x, rec.y + rad * 0.45, rec.z);
      _sphere.radius = rad;
      if (dist > 45 && !_frustum.intersectsSphere(_sphere)) continue;

      // Pick LOD level by camera distance
      let chosenLod = tpl.lods[0];
      for (let i = tpl.lods.length - 1; i >= 0; i--) {
        if (dist >= tpl.lods[i].distance) {
          chosenLod = tpl.lods[i];
          break;
        }
      }

      _pos.set(rec.x, rec.y, rec.z);
      _euler.set(0, rec.yaw || 0, 0);
      _quat.setFromEuler(_euler);
      const sc = rec.scale || 1.0;
      _scale.set(sc, sc, sc);
      _mat4.compose(_pos, _quat, _scale);

      for (const b of chosenLod.buckets) {
        if (b._cursor < b.capacity) {
          b.instMesh.setMatrixAt(b._cursor++, _mat4);
        }
      }

      // Ground contact shadow AO disc for vehicles, street props & trees within 115m
      if (rec.contactRadius && dist < 115 && csCursor < this.contactCapacity) {
        _pos.set(rec.x, rec.y + 0.045, rec.z);
        _scale.set(rec.contactRadius * 2.1, 1, rec.contactRadius * (rec.contactAspect || 2.1));
        _mat4.compose(_pos, _quat, _scale);
        this.contactMesh.setMatrixAt(csCursor++, _mat4);
      }
    }

    // Finalize active counts and upload instance matrices to GPU
    for (const tpl of this.templates.values()) {
      for (const lod of tpl.lods) {
        for (const b of lod.buckets) {
          b.instMesh.count = b._cursor;
          b.instMesh.visible = b._cursor > 0;
          if (b._cursor > 0) b.instMesh.instanceMatrix.needsUpdate = true;
        }
      }
    }
    this.contactMesh.count = csCursor;
    this.contactMesh.visible = csCursor > 0;
    if (csCursor > 0) this.contactMesh.instanceMatrix.needsUpdate = true;
  }

  getStats() {
    let loadedAssets = this.templates.size;
    let totalInstances = this.instances.size;
    let activeBatches = 0;
    for (const tpl of this.templates.values()) {
      for (const lod of tpl.lods) {
        for (const b of lod.buckets) {
          if (b.instMesh.visible && b.instMesh.count > 0) activeBatches++;
        }
      }
    }
    return {
      loadedAssets,
      loadedGlbFiles: this.loadedUrls.size,
      totalInstances,
      activeInstancedBatches: activeBatches,
      contactShadowsActive: this.contactMesh.count,
    };
  }
}
