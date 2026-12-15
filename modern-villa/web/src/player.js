// 第一人称行走：键鼠/触屏/手柄输入、墙体碰撞、贴地（含上下楼梯）。
import * as THREE from 'three';

const EYE = 1.6;          // 眼睛离脚底的高度
const RADIUS = 0.28;      // 身体半径
const STEP = 0.3;         // 能直接迈上去的最大高度（楼梯踏步 0.165，茶室地台 0.25）
const PAD_DEAD = 0.16;    // 手柄摇杆死区
const PAD_LOOK = 2.6;     // 右摇杆推到底的转头速度（弧度/秒）
const PROBES = [0.38, 0.9, 1.5];   // 最低一根要高过前两级踏步，否则上楼梯会被踏步挡住

export class Player {
  constructor(camera, dom, colliders) {
    this.camera = camera;
    this.dom = dom;
    this.colliders = colliders;        // THREE.Mesh 数组
    this.pos = new THREE.Vector3();    // 脚底位置（three 坐标）
    this.yaw = 0; this.pitch = 0;
    this.vy = 0;
    this.eyeY = EYE;
    this.keys = new Set();
    this.enabled = false;
    this.lookOnly = false;             // 看房模式：只能拖动转头，不能走
    this.locked = false;
    this.touchMove = new THREE.Vector2();
    this.padMove = new THREE.Vector2();   // 手柄左摇杆
    this.padRun = false;
    this.padHeld = new Set();
    this.padActive = false;
    this.bounds = null;                // [xmin, xmax, zmin, zmax]，走不出这个范围
    this.ray = new THREE.Raycaster();
    this.ray.firstHitOnly = true;
    this._bind();
  }

  _bind() {
    const dom = this.dom;
    addEventListener('keydown', (e) => {
      if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return;
      this.keys.add(e.code);
      if (this.enabled && /^(Arrow|Space)/.test(e.code)) e.preventDefault();
    });
    addEventListener('keyup', (e) => this.keys.delete(e.code));
    addEventListener('blur', () => this.keys.clear());

    document.addEventListener('pointerlockchange', () => {
      this.locked = document.pointerLockElement === dom;
      this.onLockChange && this.onLockChange(this.locked);
    });
    document.addEventListener('mousemove', (e) => {
      if (this.enabled && this.locked) this._look(e.movementX, e.movementY, 0.0022);
    });

    // 拿不到指针锁定时（或触屏）：按住拖动转视角；触屏左半屏拖动是移动
    const drags = new Map();
    dom.addEventListener('pointerdown', (e) => {
      if (!(this.enabled || this.lookOnly) || this.locked) return;
      const left = this.enabled && e.pointerType === 'touch' && e.clientX < dom.clientWidth * 0.4;
      drags.set(e.pointerId, { x: e.clientX, y: e.clientY, sx: e.clientX, sy: e.clientY, move: left, moved: 0 });
      try { dom.setPointerCapture(e.pointerId); } catch (_) { /* 合成事件没有可捕获的指针 */ }
    });
    dom.addEventListener('pointermove', (e) => {
      const d = drags.get(e.pointerId);
      if (!d || !(this.enabled || this.lookOnly)) return;
      const dx = e.clientX - d.x, dy = e.clientY - d.y;
      d.x = e.clientX; d.y = e.clientY; d.moved += Math.abs(dx) + Math.abs(dy);
      if (d.move) {
        this.touchMove.set((e.clientX - d.sx) / 60, (e.clientY - d.sy) / 60).clampLength(0, 1);
      } else {
        this._look(-dx, -dy, 0.004);
      }
    });
    const end = (e) => {
      const d = drags.get(e.pointerId);
      if (!d) return;
      if (d.move) this.touchMove.set(0, 0);
      drags.delete(e.pointerId);
      if (d.moved < 4 && e.pointerType === 'mouse' && e.type === 'pointerup') this.requestLock();
    };
    dom.addEventListener('pointerup', end);
    dom.addEventListener('pointercancel', end);
  }

  // 每帧读一次手柄（标准布局，Xbox 手柄就是这个布局）。
  // 左摇杆走动，右摇杆转视角，按住 LT / RT 或按下左摇杆加速。
  // 返回这一帧刚按下的按钮编号数组，由页面决定按钮做什么。
  pollPad(dt) {
    const pads = navigator.getGamepads ? navigator.getGamepads() : [];
    let pad = null;
    for (const g of pads) if (g && g.connected && (!pad || g.mapping === 'standard')) { pad = g; if (g.mapping === 'standard') break; }
    this.padMove.set(0, 0); this.padRun = false;
    if (!pad) { this.padHeld.clear(); return []; }
    const ax = (i) => {
      const v = pad.axes[i] || 0, a = Math.abs(v);
      return a < PAD_DEAD ? 0 : Math.sign(v) * (a - PAD_DEAD) / (1 - PAD_DEAD);
    };
    const down = (i) => !!(pad.buttons[i] && (pad.buttons[i].pressed || pad.buttons[i].value > 0.5));
    const lx = ax(0), ly = ax(1), rx = ax(2), ry = ax(3);
    if (this.enabled) {
      this.padMove.set(lx, ly).clampLength(0, 1);
      this.padRun = down(6) || down(7) || down(10);
    }
    if ((this.enabled || this.lookOnly) && (rx || ry)) {
      // 小幅推杆更细腻：按平方放大
      this.yaw -= rx * Math.abs(rx) * PAD_LOOK * dt;
      this.pitch = Math.max(-1.45, Math.min(1.45, this.pitch - ry * Math.abs(ry) * PAD_LOOK * 0.7 * dt));
    }
    const pressed = [];
    for (let i = 0; i < pad.buttons.length; i++) {
      if (down(i)) { if (!this.padHeld.has(i)) pressed.push(i); this.padHeld.add(i); } else this.padHeld.delete(i);
    }
    if (!this.padActive && (lx || ly || rx || ry || pressed.length)) { this.padActive = true; this.onPad && this.onPad(); }
    return pressed;
  }

  requestLock() {
    if (!this.enabled || this.locked || !this.dom.requestPointerLock) return;
    try {
      const p = this.dom.requestPointerLock();
      if (p && p.catch) p.catch(() => {});
    } catch (_) { /* 宿主页面不允许指针锁定时，退回拖动转视角 */ }
  }

  unlock() {
    if (document.pointerLockElement === this.dom) document.exitPointerLock();
  }

  _look(dx, dy, k) {
    this.yaw -= dx * k;
    this.pitch = Math.max(-1.45, Math.min(1.45, this.pitch - dy * k));
  }

  // 放到某个点（three 坐标的脚底位置），可选朝向
  place(x, y, z, lookAt) {
    this.pos.set(x, y, z);
    this.vy = 0;
    this.eyeY = EYE;
    if (lookAt) {
      const d = new THREE.Vector3().subVectors(lookAt, new THREE.Vector3(x, y + EYE, z));
      this.yaw = Math.atan2(-d.x, -d.z);
      this.pitch = Math.atan2(d.y, Math.hypot(d.x, d.z));
    }
    this.snapToGround(3);
    this.apply();
  }

  groundBelow(from, maxDrop) {
    this.ray.set(new THREE.Vector3(this.pos.x, from, this.pos.z), new THREE.Vector3(0, -1, 0));
    this.ray.far = maxDrop;
    const hit = this.ray.intersectObjects(this.colliders, false)[0];
    return hit ? hit.point.y : null;
  }

  snapToGround(maxDrop = 60) {
    const g = this.groundBelow(this.pos.y + 0.8, maxDrop + 0.8);
    if (g !== null) this.pos.y = g;
  }

  // 沿固定路线走的时候用：只管贴地（上下楼梯、台阶）
  followGround() {
    const g = this.groundBelow(this.pos.y + 0.6, 2.0);
    if (g !== null) this.pos.y = g;
  }

  update(dt) {
    if (!this.enabled) return;
    const k = this.keys;
    let f = (k.has('KeyW') || k.has('ArrowUp') ? 1 : 0) - (k.has('KeyS') || k.has('ArrowDown') ? 1 : 0);
    let s = (k.has('KeyD') || k.has('ArrowRight') ? 1 : 0) - (k.has('KeyA') || k.has('ArrowLeft') ? 1 : 0);
    f -= this.touchMove.y + this.padMove.y; s += this.touchMove.x + this.padMove.x;
    const speed = (k.has('ShiftLeft') || k.has('ShiftRight') || this.padRun) ? 5.5 : 2.8;
    const sin = Math.sin(this.yaw), cos = Math.cos(this.yaw);
    const move = new THREE.Vector3(-sin * f + cos * s, 0, -cos * f - sin * s);
    if (move.lengthSq() > 1) move.normalize();
    move.multiplyScalar(speed * dt);

    // 水平方向：几根探针往前打，撞到就沿墙面滑
    const origin = new THREE.Vector3(), dir = new THREE.Vector3(), n = new THREE.Vector3();
    for (let iter = 0; iter < 3; iter++) {
      const len = move.length();
      if (len < 1e-5) break;
      dir.copy(move).divideScalar(len);
      let best = null;
      for (const h of PROBES) {
        origin.set(this.pos.x, this.pos.y + h, this.pos.z);
        this.ray.set(origin, dir);
        this.ray.far = len + RADIUS;
        const hit = this.ray.intersectObjects(this.colliders, false)[0];
        if (hit && (!best || hit.distance < best.distance)) best = hit;
      }
      if (!best) { this.pos.add(move); break; }
      const allowed = Math.max(0, best.distance - RADIUS);
      this.pos.addScaledVector(dir, Math.min(len, allowed));
      move.addScaledVector(dir, -Math.min(len, allowed));
      n.copy(best.face.normal).transformDirection(best.object.matrixWorld);
      n.y = 0;
      if (n.lengthSq() < 1e-6) break;
      n.normalize();
      if (n.dot(dir) > 0) n.negate();
      move.addScaledVector(n, -move.dot(n));
    }

    if (this.bounds) {
      const b = this.bounds;
      this.pos.x = Math.max(b[0], Math.min(b[1], this.pos.x));
      this.pos.z = Math.max(b[2], Math.min(b[3], this.pos.z));
    }

    // 竖直方向：贴地、上下台阶、下落
    const g = this.groundBelow(this.pos.y + STEP + 0.1, 80);
    if (g !== null) {
      const dy = g - this.pos.y;
      if (dy > -0.32 && this.vy <= 0) {
        this.pos.y = g; this.vy = 0;                // 台阶或平地：直接贴上
      } else {
        this.vy -= 12 * dt;
        this.pos.y = Math.max(g, this.pos.y + this.vy * dt);
        if (this.pos.y === g) this.vy = 0;
      }
    }
    this.apply(dt);
  }

  apply(dt = 0) {
    // 眼睛高度做平滑，上下楼梯不抖
    const target = this.pos.y + EYE;
    if (dt > 0 && Math.abs(target - this.eyeY) < 1.2) this.eyeY += (target - this.eyeY) * Math.min(1, dt * 14);
    else this.eyeY = target;
    this.camera.position.set(this.pos.x, this.eyeY, this.pos.z);
    this.camera.rotation.set(this.pitch, this.yaw, 0, 'YXZ');
  }
}
