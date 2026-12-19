/**
 * Hainan Online · Project Aurora — First-Person Free-Roam & Fixed Cinematic Camera Controller
 *
 * Implements IPlayerController with:
 *   - 'fixed': Crisp cinematic fixed camera presets (for dawn/noon/sunset/night/rain comparisons)
 *   - 'fps':   Real ground-level WASD + Shift sprint + mouse-drag look with DEM & building collision
 */
import * as THREE from 'three';
import { IPlayerController } from '../interfaces/contracts.js';

export class AuroraPlayerController extends IPlayerController {
  constructor() {
    super();
    this.camera = null;
    this.collision = null;
    this.dom = null;
    this.mode = 'fixed';
    this.pos = new THREE.Vector3(-48, 4.3, -96);
    this.yaw = -0.75;
    this.pitch = 0.04;
    this.eyeHeight = 1.68;
    this.keys = new Set();
    this._dragging = false;
    this._lastMouse = { x: 0, y: 0 };
    this._bound = {};
  }

  attach(camera, collisionWorld, domElement) {
    this.camera = camera;
    this.collision = collisionWorld;
    this.dom = domElement;

    this._bound.kd = (e) => {
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)) return;
      this.keys.add(e.code);
    };
    this._bound.ku = (e) => this.keys.delete(e.code);
    this._bound.md = (e) => {
      if (e.button !== 0) return;
      this._dragging = true;
      this._lastMouse.x = e.clientX;
      this._lastMouse.y = e.clientY;
    };
    this._bound.mu = () => { this._dragging = false; };
    this._bound.mm = (e) => {
      if (!this._dragging) return;
      const dx = e.clientX - this._lastMouse.x;
      const dy = e.clientY - this._lastMouse.y;
      this._lastMouse.x = e.clientX;
      this._lastMouse.y = e.clientY;
      if (this.mode !== 'fps') this.mode = 'fps';
      this.yaw -= dx * 0.0042;
      this.pitch = Math.max(-1.15, Math.min(1.15, this.pitch - dy * 0.0036));
      this._applyCamera();
    };

    window.addEventListener('keydown', this._bound.kd);
    window.addEventListener('keyup', this._bound.ku);
    domElement.addEventListener('mousedown', this._bound.md);
    window.addEventListener('mouseup', this._bound.mu);
    window.addEventListener('mousemove', this._bound.mm);
  }

  setMode(mode) {
    this.mode = mode;
    if (mode === 'fps' && this.collision) {
      const r = this.collision.resolveCapsule(this.pos, 0.45, this.eyeHeight);
      this.pos.set(r.x, r.y + this.eyeHeight, r.z);
      this._applyCamera();
    }
  }

  setPose(x, y, z, yaw, pitch = 0) {
    this.pos.set(x, y, z);
    this.yaw = yaw;
    this.pitch = pitch;
    this._applyCamera();
  }

  applyPreset(preset) {
    this.mode = 'fixed';
    let py = preset.pos[1];
    let ty = preset.target[1];
    if (this.collision && py < 20.0) {
      const gy = this.collision.sampleGroundY(preset.pos[0], preset.pos[2]);
      const minY = gy + (preset.eyeAboveGround ?? 1.85);
      if (py < minY) {
        const lift = minY - py;
        py = minY;
        ty += lift * 0.65;
      }
    }
    this.pos.set(preset.pos[0], py, preset.pos[2]);
    if (preset.fov && this.camera) {
      this.camera.fov = preset.fov;
      this.camera.updateProjectionMatrix();
    }
    const dx = preset.target[0] - preset.pos[0];
    const dy = ty - py;
    const dz = preset.target[2] - preset.pos[2];
    const horiz = Math.hypot(dx, dz) || 1;
    this.yaw = Math.atan2(-dx, -dz);
    this.pitch = Math.atan2(dy, horiz);
    this.camera.position.copy(this.pos);
    this.camera.lookAt(preset.target[0], ty, preset.target[2]);
  }

  _applyCamera() {
    if (!this.camera) return;
    this.camera.position.copy(this.pos);
    const euler = new THREE.Euler(this.pitch, this.yaw, 0, 'YXZ');
    this.camera.quaternion.setFromEuler(euler);
  }

  update(dt) {
    const moveFwd = (this.keys.has('KeyW') || this.keys.has('ArrowUp') ? 1 : 0)
                  - (this.keys.has('KeyS') || this.keys.has('ArrowDown') ? 1 : 0);
    const moveStr = (this.keys.has('KeyD') || this.keys.has('ArrowRight') ? 1 : 0)
                  - (this.keys.has('KeyA') || this.keys.has('ArrowLeft') ? 1 : 0);

    if (moveFwd === 0 && moveStr === 0) return;
    if (this.mode !== 'fps') {
      this.mode = 'fps';
      if (this.collision) {
        const g = this.collision.resolveCapsule(this.pos, 0.45, this.eyeHeight);
        this.pos.set(g.x, g.y + this.eyeHeight, g.z);
      }
    }

    const speed = (this.keys.has('ShiftLeft') || this.keys.has('ShiftRight')) ? 11.5 : 5.2;
    const fwdX = -Math.sin(this.yaw);
    const fwdZ = -Math.cos(this.yaw);
    const rightX = Math.cos(this.yaw);
    const rightZ = -Math.sin(this.yaw);

    const nx = this.pos.x + (fwdX * moveFwd + rightX * moveStr) * speed * dt;
    const nz = this.pos.z + (fwdZ * moveFwd + rightZ * moveStr) * speed * dt;

    if (this.collision) {
      const r = this.collision.moveCapsule
        ? this.collision.moveCapsule(this.pos, { x: nx, y: this.pos.y, z: nz }, 0.42, this.eyeHeight)
        : this.collision.resolveCapsule({ x: nx, y: this.pos.y, z: nz }, 0.42, this.eyeHeight);
      this.pos.set(r.x, r.y + this.eyeHeight, r.z);
      this.underColonnade = Boolean(r.underColonnade);
      this.lastCollided = Boolean(r.collided);
    } else {
      this.pos.x = nx;
      this.pos.z = nz;
    }
    this._applyCamera();
  }

  getPose() {
    return {
      x: Math.round(this.pos.x * 100) / 100,
      y: Math.round(this.pos.y * 100) / 100,
      z: Math.round(this.pos.z * 100) / 100,
      yaw: Math.round(this.yaw * 1000) / 1000,
      pitch: Math.round(this.pitch * 1000) / 1000,
      mode: this.mode,
      underColonnade: Boolean(this.underColonnade),
      collided: Boolean(this.lastCollided),
    };
  }

  dispose() {
    window.removeEventListener('keydown', this._bound.kd);
    window.removeEventListener('keyup', this._bound.ku);
    this.dom?.removeEventListener('mousedown', this._bound.md);
    window.removeEventListener('mouseup', this._bound.mu);
    window.removeEventListener('mousemove', this._bound.mm);
  }
}
