/**
 * Hainan Online · Project Aurora II (SUBSTANCE) — Real Polygon, Walkable Qilou Colonnade,
 * Continuous Swept Motion (CCD), Steps & Slope Physics Collision World
 *
 * Replaces Aurora I's coarse building AABBs with:
 *   1. Exact 2D/3D Polygon Building Footprint Colliders indexed in a 32m spatial hash grid
 *   2. Walkable Qilou Colonnades (可行走骑楼柱廊): outer arcade pier columns (r = 0.34m)
 *      + recessed inner shopfront wall polygon (inset ~2.8m) + overhead shelter check
 *   3. Continuous Swept Capsule Motion (sub-stepped CCD <= 0.20m) — zero wall tunneling
 *   4. Walkable Steps & Max Slope Validation (maxStepHeight = 0.36m, maxSlopeDeg = 38°)
 *   5. Per-tile collider lifecycle (`removeTile(tileId)`) for 1 km² streaming world
 *   6. Clean drop-in adapter boundary for Rapier3D WASM rigid-body physics (see `rapierAdapter.js`)
 */
import { ICollisionWorld } from '../interfaces/contracts.js';

const CELL_SIZE = 32.0;

/** Analytical continuous 1km² Haikou DEM fallback (identical to extract_world_tiles.py) */
export function sampleAnalyticalDem(x, z, waterLevelY = 0.85) {
  const sz = -124.5 + 3.4 * Math.sin(x * 0.014) + 12.0 * Math.sin((x + 80.0) * 0.0028);
  const nz = sz - 215.0 + 9.0 * Math.cos(x * 0.006);
  if (nz < z && z < sz) {
    const edgeD = Math.min(sz - z, z - nz);
    if (edgeD < 5.5) {
      const t = edgeD / 5.5;
      return 2.45 * (1.0 - t) + (waterLevelY - 1.45) * t;
    }
    return waterLevelY - 1.65 - 0.55 * Math.sin(x * 0.012);
  }
  if (z <= nz) {
    const d = nz - z;
    return 2.45 + Math.min(1.8, d * 0.011) + 0.14 * Math.sin(x * 0.013) * Math.cos(z * 0.012);
  }
  const d = z - sz;
  const gentleRise = Math.min(4.8, d * 0.0085);
  const parkHill = Math.max(0.0, (z - 220.0) * 0.012) * (0.5 + 0.5 * Math.cos((x - 160.0) * 0.008));
  const micro = 0.14 * Math.sin(x * 0.015) * Math.cos(z * 0.014);
  return 2.50 + gentleRise + parkHill + micro;
}

/** Computes a clean inward-inset polygon for a Qilou recessed shopfront wall. */
export function insetPolygon(ring, insetM) {
  if (!ring || ring.length < 3) return ring;
  let cx = 0, cz = 0;
  for (const [x, z] of ring) { cx += x; cz += z; }
  cx /= ring.length; cz /= ring.length;
  const out = [];
  for (const [x, z] of ring) {
    const dx = cx - x, dz = cz - z;
    const d = Math.hypot(dx, dz);
    if (d <= insetM + 1.2) return null; // Too narrow for walkable colonnade
    const step = Math.min(insetM, d * 0.36);
    out.push([x + (dx / d) * step, z + (dz / d) * step]);
  }
  return out;
}

function pointInPolygon(x, z, ring) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const xi = ring[i][0], zi = ring[i][1];
    const xj = ring[j][0], zj = ring[j][1];
    if (((zi > z) !== (zj > z)) && (x < ((xj - xi) * (z - zi)) / ((zj - zi) || 1e-12) + xi)) {
      inside = !inside;
    }
  }
  return inside;
}

function closestPointOnSegment(px, pz, ax, az, bx, bz) {
  const vx = bx - ax, vz = bz - az;
  const lenSq = vx * vx + vz * vz;
  const t = lenSq > 1e-9 ? Math.max(0, Math.min(1, ((px - ax) * vx + (pz - az) * vz) / lenSq)) : 0;
  return [ax + vx * t, az + vz * t];
}

export class AuroraCollisionWorld extends ICollisionWorld {
  constructor() {
    super();
    this.waterLevelY = 0.85;
    this.worldBounds = { minX: -508, maxX: 508, minZ: -508, maxZ: 508 };
    this.maxStepHeight = 0.36;
    this.maxSlopeTan = Math.tan((38 * Math.PI) / 180);

    this.terrains = new Map(); // tileId -> terrain
    this.polygons = new Map(); // tileId -> [{ ring, bbox, baseY, height, isArcadeOuter, arcadeHeight }]
    this.columns = new Map();  // tileId -> [{ x, z, radius, baseY, height }]
    this.steps = new Map();    // tileId -> [{ minX, maxX, minZ, maxZ, topY }]
    this.grid = new Map();     // "gx,gz" -> { polys: [], cols: [], steps: [] }
  }

  setWorldBounds(bounds, waterLevelY = 0.85) {
    if (bounds) {
      this.worldBounds = {
        minX: bounds.minX + 4,
        maxX: bounds.maxX - 4,
        minZ: bounds.minZ + 4,
        maxZ: bounds.maxZ - 4,
      };
    }
    this.waterLevelY = waterLevelY;
  }

  setTerrain(terrain, waterLevelY = 0.85, tileId = 'default') {
    if (terrain) this.terrains.set(tileId, terrain);
    this.waterLevelY = waterLevelY;
  }

  _gridBucket(gx, gz) {
    const key = `${gx},${gz}`;
    let b = this.grid.get(key);
    if (!b) {
      b = { polys: [], cols: [], steps: [] };
      this.grid.set(key, b);
    }
    return b;
  }

  _indexBBox(bbox, kind, item) {
    const x0 = Math.floor(bbox.minX / CELL_SIZE);
    const x1 = Math.floor(bbox.maxX / CELL_SIZE);
    const z0 = Math.floor(bbox.minZ / CELL_SIZE);
    const z1 = Math.floor(bbox.maxZ / CELL_SIZE);
    for (let gx = x0; gx <= x1; gx++) {
      for (let gz = z0; gz <= z1; gz++) {
        this._gridBucket(gx, gz)[kind].push(item);
      }
    }
  }

  _ringBBox(ring) {
    let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
    for (const [x, z] of ring) {
      if (x < minX) minX = x;
      if (x > maxX) maxX = x;
      if (z < minZ) minZ = z;
      if (z > maxZ) maxZ = z;
    }
    return { minX, maxX, minZ, maxZ };
  }

  /**
   * Registers an exact polygonal building collider.
   * For Qilou arcades (`arcade=true`), registers:
   *   - Outer colonnade zone (walkable beneath `arcadeHeight`!)
   *   - Recessed inner shopfront polygon collider (inset by `arcadeDepth`)
   *   - Perimeter arcade columns (spaced every 4.2m, radius 0.34m)
   */
  addBuildingFootprint(ring, baseY, height, { tileId = 'default', arcade = false, arcadeDepth = 2.8, arcadeHeight = 3.85 } = {}) {
    if (!ring || ring.length < 3) return;
    if (!this.polygons.has(tileId)) this.polygons.set(tileId, []);
    if (!this.columns.has(tileId)) this.columns.set(tileId, []);

    const outerBox = this._ringBBox(ring);
    if (arcade) {
      const innerRing = insetPolygon(ring, arcadeDepth);
      if (innerRing) {
        // Outer polygon marks the covered walkable colonnade roof zone (does NOT block ground walking!)
        const cover = { tileId, ring, bbox: outerBox, baseY, height, isArcadeCover: true, arcadeHeight };
        this.polygons.get(tileId).push(cover);
        this._indexBBox(outerBox, 'polys', cover);

        // Recessed inner shopfront wall polygon blocks entering the closed shop interior
        const innerBox = this._ringBBox(innerRing);
        const shopPoly = { tileId, ring: innerRing, bbox: innerBox, baseY, height, isArcadeCover: false };
        this.polygons.get(tileId).push(shopPoly);
        this._indexBBox(innerBox, 'polys', shopPoly);

        // Discrete cylindrical arcade pier columns along outer edge every 4.2m
        for (let i = 0; i < ring.length; i++) {
          const [ax, az] = ring[i];
          const [bx, bz] = ring[(i + 1) % ring.length];
          const len = Math.hypot(bx - ax, bz - az);
          const count = Math.max(1, Math.round(len / 4.2));
          for (let k = 0; k < count; k++) {
            const t = k / count;
            const cx = ax + (bx - ax) * t;
            const cz = az + (bz - az) * t;
            const col = { tileId, x: cx, z: cz, radius: 0.34, baseY, height: arcadeHeight };
            this.columns.get(tileId).push(col);
            this._indexBBox({ minX: cx - 0.5, maxX: cx + 0.5, minZ: cz - 0.5, maxZ: cz + 0.5 }, 'cols', col);
          }
        }
        return;
      }
    }

    // Standard non-arcade solid polygon collider
    const solid = { tileId, ring, bbox: outerBox, baseY, height, isArcadeCover: false };
    this.polygons.get(tileId).push(solid);
    this._indexBBox(outerBox, 'polys', solid);
  }

  addStepPlatform(minX, maxX, minZ, maxZ, topY, tileId = 'default') {
    if (!this.steps.has(tileId)) this.steps.set(tileId, []);
    const s = { tileId, minX, maxX, minZ, maxZ, topY };
    this.steps.get(tileId).push(s);
    this._indexBBox(s, 'steps', s);
  }

  addCylinderCollider(x, z, radius, baseY, height, tileId = 'default') {
    if (!this.columns.has(tileId)) this.columns.set(tileId, []);
    const c = { tileId, x, z, radius, baseY, height };
    this.columns.get(tileId).push(c);
    this._indexBBox({ minX: x - radius, maxX: x + radius, minZ: z - radius, maxZ: z + radius }, 'cols', c);
  }

  removeTile(tileId) {
    this.terrains.delete(tileId);
    this.polygons.delete(tileId);
    this.columns.delete(tileId);
    this.steps.delete(tileId);
    for (const bucket of this.grid.values()) {
      bucket.polys = bucket.polys.filter((p) => p.tileId !== tileId);
      bucket.cols = bucket.cols.filter((c) => c.tileId !== tileId);
      bucket.steps = bucket.steps.filter((s) => s.tileId !== tileId);
    }
  }

  sampleGroundY(x, z) {
    let baseH = null;
    for (const t of this.terrains.values()) {
      const maxX = t.minX + (t.nx - 1) * t.cellSize;
      const maxZ = t.minZ + (t.nz - 1) * t.cellSize;
      if (x >= t.minX && x <= maxX && z >= t.minZ && z <= maxZ) {
        const fx = (x - t.minX) / t.cellSize;
        const fz = (z - t.minZ) / t.cellSize;
        const ix = Math.max(0, Math.min(t.nx - 2, Math.floor(fx)));
        const iz = Math.max(0, Math.min(t.nz - 2, Math.floor(fz)));
        const tx = Math.max(0, Math.min(1, fx - ix));
        const tz = Math.max(0, Math.min(1, fz - iz));
        const h = t.heights;
        const h00 = h[iz * t.nx + ix];
        const h10 = h[iz * t.nx + ix + 1];
        const h01 = h[(iz + 1) * t.nx + ix];
        const h11 = h[(iz + 1) * t.nx + ix + 1];
        baseH = (h00 + (h10 - h00) * tx) * (1 - tz) + (h01 + (h11 - h01) * tx) * tz;
        break;
      }
    }
    if (baseH === null) baseH = sampleAnalyticalDem(x, z, this.waterLevelY);

    // Check walkable steps/platforms (e.g. Clock Tower stairs & plaza plinths)
    const gx = Math.floor(x / CELL_SIZE), gz = Math.floor(z / CELL_SIZE);
    const bucket = this.grid.get(`${gx},${gz}`);
    if (bucket && bucket.steps.length > 0) {
      for (const s of bucket.steps) {
        if (x >= s.minX && x <= s.maxX && z >= s.minZ && z <= s.maxZ && s.topY > baseH) {
          baseH = s.topY;
        }
      }
    }
    return baseH;
  }

  isUnderColonnade(x, z) {
    const gx = Math.floor(x / CELL_SIZE), gz = Math.floor(z / CELL_SIZE);
    const bucket = this.grid.get(`${gx},${gz}`);
    if (!bucket) return false;
    for (const p of bucket.polys) {
      if (!p.isArcadeCover) continue;
      if (x >= p.bbox.minX && x <= p.bbox.maxX && z >= p.bbox.minZ && z <= p.bbox.maxZ) {
        if (pointInPolygon(x, z, p.ring)) return true;
      }
    }
    return false;
  }

  _resolveSinglePoint(x, z, prevY, radius) {
    x = Math.max(this.worldBounds.minX, Math.min(this.worldBounds.maxX, x));
    z = Math.max(this.worldBounds.minZ, Math.min(this.worldBounds.maxZ, z));
    let collided = false;

    // Keep player out of deep Haidian Creek water channel (seawall edge guardrail)
    const shoreZ = -124.5 + 3.4 * Math.sin(x * 0.014) + 12.0 * Math.sin((x + 80.0) * 0.0028);
    const northZ = shoreZ - 215.0 + 9.0 * Math.cos(x * 0.006);
    if (z > northZ + 1.0 && z < shoreZ + 0.8) {
      if (Math.abs(z - shoreZ) < Math.abs(z - northZ)) z = shoreZ + 0.85;
      else z = northZ - 0.85;
      collided = true;
    }

    const gx0 = Math.floor((x - radius) / CELL_SIZE);
    const gx1 = Math.floor((x + radius) / CELL_SIZE);
    const gz0 = Math.floor((z - radius) / CELL_SIZE);
    const gz1 = Math.floor((z + radius) / CELL_SIZE);
    const visitedP = new Set();
    const visitedC = new Set();

    for (let gx = gx0; gx <= gx1; gx++) {
      for (let gz = gz0; gz <= gz1; gz++) {
        const bucket = this.grid.get(`${gx},${gz}`);
        if (!bucket) continue;

        // 1) Exact 2D polygon edge distance & point-in-polygon slide resolution
        for (const p of bucket.polys) {
          if (p.isArcadeCover || visitedP.has(p)) continue;
          visitedP.add(p);
          if (x + radius < p.bbox.minX || x - radius > p.bbox.maxX || z + radius < p.bbox.minZ || z - radius > p.bbox.maxZ) continue;

          const inside = pointInPolygon(x, z, p.ring);
          let bestDistSq = Infinity, bestCx = x, bestCz = z;
          const ring = p.ring;
          for (let i = 0; i < ring.length; i++) {
            const [ax, az] = ring[i];
            const [bx, bz] = ring[(i + 1) % ring.length];
            const [cx, cz] = closestPointOnSegment(x, z, ax, az, bx, bz);
            const dSq = (x - cx) * (x - cx) + (z - cz) * (z - cz);
            if (dSq < bestDistSq) { bestDistSq = dSq; bestCx = cx; bestCz = cz; }
          }
          const dist = Math.sqrt(bestDistSq);
          if (inside) {
            // Push directly out through nearest polygon edge + radius
            const dx = bestCx - x, dz = bestCz - z;
            const d = Math.hypot(dx, dz) || 1;
            x = bestCx + (dx / d) * (radius + 0.02);
            z = bestCz + (dz / d) * (radius + 0.02);
            collided = true;
          } else if (dist < radius) {
            const dx = x - bestCx, dz = z - bestCz;
            const d = Math.hypot(dx, dz) || 1;
            x = bestCx + (dx / d) * (radius + 0.005);
            z = bestCz + (dz / d) * (radius + 0.005);
            collided = true;
          }
        }

        // 2) Circular arcade pier columns & streetlights
        for (const c of bucket.cols) {
          if (visitedC.has(c)) continue;
          visitedC.add(c);
          const dx = x - c.x, dz = z - c.z;
          const minD = radius + c.radius;
          const dSq = dx * dx + dz * dz;
          if (dSq < minD * minD) {
            const d = Math.sqrt(dSq) || 0.001;
            x = c.x + (dx / d) * (minD + 0.005);
            z = c.z + (dz / d) * (minD + 0.005);
            collided = true;
          }
        }
      }
    }

    const groundY = Math.max(this.waterLevelY + 0.35, this.sampleGroundY(x, z));
    return { x, y: groundY, z, collided, underColonnade: this.isUnderColonnade(x, z) };
  }

  /**
   * Continuous Swept Motion (CCD sub-stepping <= 0.20m) + Step-Up & Max Slope Handling!
   */
  moveCapsule(fromPos, toPos, radius = 0.42, height = 1.72) {
    const dx = toPos.x - fromPos.x;
    const dz = toPos.z - fromPos.z;
    const totalDist = Math.hypot(dx, dz);
    const steps = Math.max(1, Math.ceil(totalDist / 0.20));

    let curX = fromPos.x;
    let curZ = fromPos.z;
    let curY = this.sampleGroundY(curX, curZ);
    let anyCollided = false;
    let underColonnade = false;

    for (let s = 1; s <= steps; s++) {
      const stepX = curX + dx / steps;
      const stepZ = curZ + dz / steps;
      const res = this._resolveSinglePoint(stepX, stepZ, curY, radius);

      // Step-up & walkable slope check (max 0.36m step or 38° slope)
      const horizStep = Math.hypot(res.x - curX, res.z - curZ);
      const dy = res.y - curY;
      if (dy > this.maxStepHeight && horizStep > 0.001 && (dy / horizStep) > this.maxSlopeTan) {
        anyCollided = true;
        break; // Blocked by steep wall/embankment
      }

      curX = res.x;
      curZ = res.z;
      curY = res.y;
      if (res.collided) anyCollided = true;
      underColonnade = res.underColonnade;
    }

    return { x: curX, y: curY, z: curZ, grounded: true, collided: anyCollided, underColonnade };
  }

  resolveCapsule(pos, radius = 0.42, height = 1.72) {
    const res = this._resolveSinglePoint(pos.x, pos.z, pos.y || 2.5, radius);
    return { ...res, grounded: true };
  }

  getStats() {
    let polys = 0, arcades = 0, cols = 0, steps = 0;
    for (const arr of this.polygons.values()) {
      for (const p of arr) {
        if (p.isArcadeCover) arcades++;
        else polys++;
      }
    }
    for (const arr of this.columns.values()) cols += arr.length;
    for (const arr of this.steps.values()) steps += arr.length;
    return {
      polygonColliders: polys,
      walkableQilouColonnades: arcades,
      columnColliders: cols,
      stepPlatforms: steps,
      spatialCells: this.grid.size,
    };
  }
}
