/**
 * Hainan Online · Project Aurora — Core Open-World Engine Interfaces (v1)
 *
 * 100% original architecture designed for clean modular replacement of
 * rendering backends, scene streaming, collision/physics (Rapier/Jolt),
 * character controllers, vehicle dynamics, and NPC traffic/pedestrian AI.
 */

export const AURORA_INTERFACE_VERSION = 'aurora-city-v1';

/**
 * Abstract base contract for city scene loaders (`aurora-city-v1` -> Three.js / WebGPU scene).
 */
export class ISceneLoader {
  /** @param {string} _sceneUrl @returns {Promise<object>} */
  async loadScene(_sceneUrl) { throw new Error('ISceneLoader.loadScene not implemented'); }
  /** @param {string} _tileKey */
  unloadTile(_tileKey) {}
  /** @returns {{ buildings: number, roads: number, trees: number, vehicles: number, lights: number, glbAssets: number, loadTimeMs: number }} */
  getStats() { return { buildings: 0, roads: 0, trees: 0, vehicles: 0, lights: 0, glbAssets: 0, loadTimeMs: 0 }; }
}

/**
 * Abstract base contract for world collision & terrain heightfield queries.
 * Designed to allow drop-in replacement by Rapier3D / Jolt WASM physics later.
 */
export class ICollisionWorld {
  /** @param {number} _x @param {number} _z @returns {number} */
  sampleGroundY(_x, _z) { return 0; }
  /**
   * Resolves a vertical player capsule against terrain & solid colliders.
   * @param {{x:number, y:number, z:number}} pos
   * @param {number} _radius
   * @param {number} _height
   * @returns {{x:number, y:number, z:number, grounded:boolean, collided:boolean}}
   */
  resolveCapsule(pos, _radius, _height) { return { ...pos, grounded: true, collided: false }; }
  /**
   * Raycast against static city geometry.
   * @param {{x:number,y:number,z:number}} _origin
   * @param {{x:number,y:number,z:number}} _dir
   * @param {number} _maxDist
   */
  raycast(_origin, _dir, _maxDist) { return null; }
}

/**
 * Abstract base contract for character / camera controllers (FPS roam, Orbit inspect, Fixed cinematic).
 */
export class IPlayerController {
  attach(_camera, _collisionWorld, _domElement) { throw new Error('IPlayerController.attach not implemented'); }
  update(_dt) {}
  setMode(_mode) {}
  setPose(_x, _y, _z, _yaw, _pitch) {}
  getPose() { return { x: 0, y: 0, z: 0, yaw: 0, pitch: 0, mode: 'fixed' }; }
  dispose() {}
}

/**
 * Pluggable vehicle dynamics & driving contract (reserved for Phase 2 vehicle physics integration).
 * Current Aurora v1 implements parked & ambient lane vehicles via this registry interface.
 */
export class IVehicleController {
  constructor() {
    this.vehicles = new Map();
    this.activeVehicleId = null;
  }
  registerVehicle(id, spec) { this.vehicles.set(id, spec); }
  enterVehicle(id) { if (this.vehicles.has(id)) this.activeVehicleId = id; return this.activeVehicleId === id; }
  exitVehicle() { this.activeVehicleId = null; }
  update(_dt, _input) {}
}

/**
 * Pluggable NPC traffic & pedestrian AI contract (reserved for Phase 2 autonomous crowd/traffic system).
 */
export class INPCSystem {
  constructor() {
    this.roadGraph = [];
    this.agents = [];
  }
  registerRoadGraph(roads) { this.roadGraph = roads || []; }
  update(_dt, _timeOfDay, _rainIntensity) {}
}

/**
 * Continuous time-of-day & tropical weather contract driving sky, sun, fog, ocean, rain, and wet PBR materials.
 */
export class IWeatherController {
  setTimeOfDay(_hours) {}
  setRain(_intensity) {}
  applyMoodPreset(_presetId) {}
  getState() { return { hours: 12.5, rain: 0, wetness: 0, preset: 'noon' }; }
}
