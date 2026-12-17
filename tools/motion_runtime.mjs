/**
 * Runtime helpers to play captured motion on a generator character without breaking it.
 *
 * Dependency-free (plain arrays), so it runs in a browser next to three.js, in Node or in a
 * test. It works on a small skeleton description (`Rig`) and on poses
 * `{hips: [x, y, z], q: {BoneName: [x, y, z, w]}}` where `q` is the local rotation of each
 * GLB node (three.js `bone.quaternion`) and `hips` the local translation of Hips.
 * Bones missing from `q` stay at rest.
 *
 * What it gives, in the order a frame should use it:
 *   sampleClip      clip value at any time (slerp between frames: real in-betweens in slow motion)
 *   MotionPlayer    clip changes by pose matching + dead blending (no pops, no foot jumps)
 *   solveArm / solveTwoHandGrip
 *                   arms that hold a weapon: two-bone IK whose elbow swivel is chosen so that
 *                   every joint stays inside its limits; wrist twist goes to the forearm
 *   resolveContacts characters that do not walk through each other (capsules per bone)
 *   limitSpeed      last safety net against spikes
 *   checkPose / checkTrack / assertTrack
 *                   the gate before a render: limits, speed, spikes, NaN, hip jumps
 *   faceMix / FaceAnimator / applyFace
 *                   facial values with caps and smoothing, set per mesh by name
 *
 * Joint limits follow docs/joint_limits.md (tools/joint_limits.mjs does the math).
 */

import { clamp as clampDelta, decompose, compose } from './joint_limits.mjs';

const DEG = 180 / Math.PI;
const RAD = Math.PI / 180;
const ID = [0, 0, 0, 1];

// ---------------------------------------------------------------------------------------------
// small vector / quaternion kit ([x, y, z, w], Hamilton product, b applied first in a*b)

export const V = {
  add: (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]],
  sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]],
  mul: (a, s) => [a[0] * s, a[1] * s, a[2] * s],
  dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  len: (a) => Math.hypot(a[0], a[1], a[2]),
  unit: (a) => {
    const n = Math.hypot(a[0], a[1], a[2]);
    return n > 1e-12 ? [a[0] / n, a[1] / n, a[2] / n] : [0, 0, 0];
  },
  lerp: (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t],
};

export const Q = {
  mul(a, b) {
    const [ax, ay, az, aw] = a;
    const [bx, by, bz, bw] = b;
    return [
      aw * bx + ax * bw + ay * bz - az * by,
      aw * by - ax * bz + ay * bw + az * bx,
      aw * bz + ax * by - ay * bx + az * bw,
      aw * bw - ax * bx - ay * by - az * bz,
    ];
  },
  conj: (q) => [-q[0], -q[1], -q[2], q[3]],
  norm(q) {
    const n = Math.hypot(q[0], q[1], q[2], q[3]);
    return n < 1e-12 ? [0, 0, 0, 1] : [q[0] / n, q[1] / n, q[2] / n, q[3] / n];
  },
  dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3],
  rotate(q, v) {
    const [x, y, z, w] = q;
    const tx = 2 * (y * v[2] - z * v[1]);
    const ty = 2 * (z * v[0] - x * v[2]);
    const tz = 2 * (x * v[1] - y * v[0]);
    return [v[0] + w * tx + y * tz - z * ty, v[1] + w * ty + z * tx - x * tz, v[2] + w * tz + x * ty - y * tx];
  },
  axisAngle(axis, angle) {
    const u = V.unit(axis);
    const s = Math.sin(angle / 2);
    return [u[0] * s, u[1] * s, u[2] * s, Math.cos(angle / 2)];
  },
  /** Shortest rotation taking unit vector a to unit vector b. */
  between(a, b) {
    a = V.unit(a);
    b = V.unit(b);
    const d = V.dot(a, b);
    if (d < -0.999999) {
      let o = V.cross([1, 0, 0], a);
      if (V.len(o) < 1e-6) o = V.cross([0, 1, 0], a);
      return Q.axisAngle(o, Math.PI);
    }
    const c = V.cross(a, b);
    return Q.norm([c[0], c[1], c[2], 1 + d]);
  },
  /** Angle in radians between two rotations. */
  angle(a, b) {
    const d = Math.min(1, Math.abs(Q.dot(Q.norm(a), Q.norm(b))));
    return 2 * Math.acos(d);
  },
  slerp(a, b, t) {
    let d = Q.dot(a, b);
    let bb = b;
    if (d < 0) {
      d = -d;
      bb = [-b[0], -b[1], -b[2], -b[3]];
    }
    if (d > 0.9995) return Q.norm([0, 1, 2, 3].map((i) => a[i] + (bb[i] - a[i]) * t));
    const th = Math.acos(d);
    const s = Math.sin(th);
    const wa = Math.sin((1 - t) * th) / s;
    const wb = Math.sin(t * th) / s;
    return [0, 1, 2, 3].map((i) => a[i] * wa + bb[i] * wb);
  },
  toRotvec(q) {
    q = Q.norm(q);
    if (q[3] < 0) q = [-q[0], -q[1], -q[2], -q[3]];
    const n = Math.hypot(q[0], q[1], q[2]);
    if (n < 1e-12) return [2 * q[0], 2 * q[1], 2 * q[2]];
    const k = (2 * Math.atan2(n, q[3])) / n;
    return [q[0] * k, q[1] * k, q[2] * k];
  },
  fromRotvec(v) {
    const a = V.len(v);
    return a < 1e-12 ? [v[0] / 2, v[1] / 2, v[2] / 2, 1] : Q.axisAngle(v, a);
  },
  /** Rotation whose columns send local x/y/z to the given world axes (orthonormal). */
  fromBasis(x, y, z) {
    const m00 = x[0], m10 = x[1], m20 = x[2];
    const m01 = y[0], m11 = y[1], m21 = y[2];
    const m02 = z[0], m12 = z[1], m22 = z[2];
    const tr = m00 + m11 + m22;
    let q;
    if (tr > 0) {
      const s = Math.sqrt(tr + 1) * 2;
      q = [(m21 - m12) / s, (m02 - m20) / s, (m10 - m01) / s, s / 4];
    } else if (m00 > m11 && m00 > m22) {
      const s = Math.sqrt(1 + m00 - m11 - m22) * 2;
      q = [s / 4, (m01 + m10) / s, (m02 + m20) / s, (m21 - m12) / s];
    } else if (m11 > m22) {
      const s = Math.sqrt(1 + m11 - m00 - m22) * 2;
      q = [(m01 + m10) / s, s / 4, (m12 + m21) / s, (m02 - m20) / s];
    } else {
      const s = Math.sqrt(1 + m22 - m00 - m11) * 2;
      q = [(m02 + m20) / s, (m12 + m21) / s, s / 4, (m10 - m01) / s];
    }
    return Q.norm(q);
  },
  /** Same rotation as q, on the hemisphere of ref (keeps tracks continuous). */
  near(q, ref) {
    return Q.dot(q, ref) < 0 ? [-q[0], -q[1], -q[2], -q[3]] : q;
  },
};

/** Rotation that sends the pair (a1, a2) of local vectors to (b1, b2); a1 -> b1 exactly. */
export function alignPair(a1, a2, b1, b2) {
  const frame = (u, v) => {
    const x = V.unit(u);
    const z = V.unit(V.cross(x, v));
    const y = V.cross(z, x);
    return Q.fromBasis(x, y, z);
  };
  return Q.norm(Q.mul(frame(b1, b2), Q.conj(frame(a1, a2))));
}

// ---------------------------------------------------------------------------------------------
// rig and forward kinematics

export class Rig {
  /**
   * @param {object} d {names, parent: {name: parentName|null}, restT: {name: [x,y,z]},
   *   restQ: {name: quat}, limits: {name: entry}} — rest values are the GLB node values.
   */
  constructor({ names, parent, restT, restQ, limits = {} }) {
    this.names = names.slice();
    this.parent = { ...parent };
    this.restT = restT;
    this.restQ = restQ;
    this.limits = limits;
    const order = [];
    const seen = new Set();
    const visit = (n) => {
      if (seen.has(n)) return;
      const p = this.parent[n];
      if (p && this.parent[p] !== undefined) visit(p);
      seen.add(n);
      order.push(n);
    };
    this.names.forEach(visit);
    this.order = order;
    this.children = Object.fromEntries(order.map((n) => [n, order.filter((c) => this.parent[c] === n)]));
    const rest = this.fk({ q: {} });
    this.restP = rest.P;
    this.restW = rest.W;
    this.height = Math.max(...Object.values(rest.P).map((p) => p[1])) - Math.min(...Object.values(rest.P).map((p) => p[1]));
  }

  has(n) {
    return this.parent[n] !== undefined;
  }

  /**
   * World rotation W and joint position P of every bone (in the space of the skeleton root).
   * `pose.hips` replaces the local translation of Hips.
   */
  fk(pose) {
    const W = {};
    const P = {};
    for (const n of this.order) {
      const q = Q.norm((pose.q && pose.q[n]) || this.restQ[n]);
      const t = n === 'Hips' && pose.hips ? pose.hips : this.restT[n];
      const p = this.parent[n];
      if (!p || !W[p]) {
        W[n] = q;
        P[n] = t.slice();
      } else {
        W[n] = Q.norm(Q.mul(W[p], q));
        P[n] = V.add(P[p], Q.rotate(W[p], t));
      }
    }
    return { W, P };
  }

  /** Local rotation of bone n that gives world rotation w, with the parent world rotation pw. */
  localFor(pw, w) {
    return Q.norm(Q.mul(Q.conj(pw), w));
  }

  /** Delta from rest (what the limits table measures). */
  delta(n, local) {
    return Q.norm(Q.mul(Q.conj(this.restQ[n]), local));
  }

  fromDelta(n, delta) {
    return Q.norm(Q.mul(this.restQ[n], delta));
  }

  /** Clamp a local rotation to the bone limits. Returns {q, excess} (excess in degrees). */
  clampLocal(n, local) {
    const e = this.limits[n];
    if (!e) return { q: local, excess: 0 };
    const { delta, info } = clampDelta(e, this.delta(n, local));
    return { q: info.excess > 0 ? Q.near(this.fromDelta(n, delta), local) : local, excess: info.excess, info };
  }

  angles(n, local) {
    const e = this.limits[n];
    return e && !e.free ? decompose(e, this.delta(n, local)) : [0, 0, 0];
  }

  /**
   * From a GLB parsed as JSON (+ nothing else): skin joints, rest TRS and the limits table.
   * @param {object} gltfJson The JSON chunk of the GLB.
   */
  static fromGltfJson(js) {
    const nodes = js.nodes;
    const joints = js.skins[0].joints;
    const inSkin = new Set(joints);
    const parentIdx = {};
    nodes.forEach((n, i) => (n.children || []).forEach((c) => (parentIdx[c] = i)));
    const names = joints.map((j) => nodes[j].name);
    const parent = {};
    const restT = {};
    const restQ = {};
    for (const j of joints) {
      const n = nodes[j];
      const p = parentIdx[j];
      parent[n.name] = p !== undefined && inSkin.has(p) ? nodes[p].name : null;
      restT[n.name] = (n.translation || [0, 0, 0]).slice();
      restQ[n.name] = (n.rotation || [0, 0, 0, 1]).slice();
    }
    const ext = (js.scenes && js.scenes[0] && js.scenes[0].extras) || {};
    const limits = (ext.joint_limits && ext.joint_limits.joints) || {};
    return new Rig({ names, parent, restT, restQ, limits });
  }

  /**
   * From a three.js skeleton (or anything with `bones` having name, parent, position,
   * quaternion, userData.joint_limit). Call it right after loading, while bones are at rest.
   */
  static fromThree(skeleton) {
    const bones = skeleton.bones || skeleton;
    const set = new Set(bones.map((b) => b.name));
    const names = [];
    const parent = {};
    const restT = {};
    const restQ = {};
    const limits = {};
    for (const b of bones) {
      names.push(b.name);
      parent[b.name] = b.parent && set.has(b.parent.name) ? b.parent.name : null;
      restT[b.name] = [b.position.x, b.position.y, b.position.z];
      restQ[b.name] = [b.quaternion.x, b.quaternion.y, b.quaternion.z, b.quaternion.w];
      if (b.userData && b.userData.joint_limit) limits[b.name] = b.userData.joint_limit;
    }
    return new Rig({ names, parent, restT, restQ, limits });
  }
}

/** Write a pose into three.js bones (by name). Bones not in the pose are left untouched. */
export function applyPoseToThree(skeleton, pose) {
  for (const b of skeleton.bones || skeleton) {
    const q = pose.q[b.name];
    if (q) b.quaternion.set(q[0], q[1], q[2], q[3]);
    if (b.name === 'Hips' && pose.hips) b.position.set(pose.hips[0], pose.hips[1], pose.hips[2]);
  }
}

export function clonePose(p) {
  const q = {};
  for (const k in p.q) q[k] = p.q[k].slice();
  return { hips: p.hips ? p.hips.slice() : undefined, q };
}

// ---------------------------------------------------------------------------------------------
// clips: sampling and transitions

/**
 * Pose of a clip (format character-motion-clip v1) at time t in seconds, with slerp between
 * frames. A loop wraps and keeps advancing along +Z by `avance_m` per cycle unless inPlace.
 * In slow motion call it with the scaled time: every displayed frame is a real in-between.
 */
export function sampleClip(clip, t, { inPlace = false } = {}) {
  const F = clip.frames.length;
  const dur = F / clip.fps;
  let cycles = 0;
  let tt = t;
  if (clip.loop) {
    cycles = Math.floor(t / dur);
    tt = t - cycles * dur;
  } else {
    tt = Math.min(Math.max(t, 0), (F - 1) / clip.fps);
  }
  const x = tt * clip.fps;
  const i0 = Math.floor(x);
  const a = clip.frames[Math.min(i0, F - 1)];
  const i1 = clip.loop ? (i0 + 1) % F : Math.min(i0 + 1, F - 1);
  const b = clip.frames[i1];
  const f = x - i0;
  const q = {};
  for (const n in a.q) q[n] = Q.norm(Q.slerp(a.q[n], b.q[n], f));
  let hb = b.hips;
  if (clip.loop && i1 === 0) hb = [hb[0], hb[1], hb[2] + (clip.en_sitio ? 0 : clip.avance_m)];
  const hips = V.lerp(a.hips, hb, f);
  if (clip.loop && !clip.en_sitio && !inPlace) hips[2] += cycles * clip.avance_m;
  const phase = a.fase === undefined ? undefined : lerpPhase(a.fase, b.fase, f);
  return { hips, q, phase };
}

function lerpPhase(a, b, f) {
  let d = b - a;
  if (d < -0.5) d += 1;
  if (d > 0.5) d -= 1;
  return (((a + d * f) % 1) + 1) % 1;
}

const MATCH_BONES = {
  Hips: 1.5, Spine: 1, Chest: 1, UpperChest: 0.5, Head: 0.3,
  LeftUpperLeg: 1.5, LeftLowerLeg: 1.2, LeftFoot: 0.6, RightUpperLeg: 1.5, RightLowerLeg: 1.2, RightFoot: 0.6,
  LeftUpperArm: 0.5, LeftLowerArm: 0.3, RightUpperArm: 0.5, RightLowerArm: 0.3,
};

/**
 * Time inside `clip` (within window [t0, t1] seconds) whose pose is closest to `pose`.
 * The Hips rotation is compared without its yaw (heading is placed by the caller).
 * With `phase` (0..1) the stride phase also has to match (clips carry `fase`).
 */
export function bestStart(clip, pose, { window = [0, 0.6], phase, weights = MATCH_BONES, phaseWeight = 4 } = {}) {
  const F = clip.frames.length;
  const i0 = Math.max(0, Math.floor(window[0] * clip.fps));
  const i1 = Math.min(F - 1, Math.ceil(window[1] * clip.fps));
  let best = { t: window[0], cost: Infinity };
  for (let i = i0; i <= i1; i++) {
    const fr = clip.frames[i];
    let cost = 0;
    for (const n in weights) {
      if (!fr.q[n] || !pose.q[n]) continue;
      const a = n === 'Hips' ? dropYaw(pose.q[n]) : pose.q[n];
      const b = n === 'Hips' ? dropYaw(fr.q[n]) : fr.q[n];
      cost += weights[n] * Q.angle(a, b) ** 2;
    }
    if (phase !== undefined && fr.fase !== undefined) {
      let d = Math.abs(fr.fase - phase);
      d = Math.min(d, 1 - d);
      cost += phaseWeight * d * d;
    }
    if (cost < best.cost) best = { t: i / clip.fps, cost };
  }
  return best;
}

/** Yaw (radians) of a rotation's forward (+Z) axis about +Y. */
export function yawOf(q) {
  const f = Q.rotate(q, [0, 0, 1]);
  return Math.atan2(f[0], f[2]);
}

function dropYaw(q) {
  return Q.norm(Q.mul(Q.axisAngle([0, 1, 0], -yawOf(q)), q));
}

function smootherstep(x) {
  x = Math.min(Math.max(x, 0), 1);
  return x * x * x * (x * (x * 6 - 15) + 10);
}

/**
 * Plays clips one after the other without pops ("dead blending": the outgoing pose keeps
 * moving with its own velocity, decaying, while the new clip fades in with a smooth curve).
 * Root placement: each new clip is turned and moved so that its start lines up with where
 * the character is (heading from the Hips yaw), unless `place: false`.
 */
export class MotionPlayer {
  constructor({ blend = 0.3, decay = 0.08 } = {}) {
    this.blend = blend;
    this.decay = decay;
    this.clip = null;
    this.t = 0;
    this.pose = null;
    this.prev = null;
    this.vel = null; // per-bone angular velocity (rotvec rad/s) and hips velocity
    this.fade = null;
    this.xf = { yaw: 0, off: [0, 0, 0] };
  }

  /**
   * Switch to `clip`. Options: at (seconds; default chosen by matching), blend (seconds),
   * match (window [t0, t1] to search for the closest pose; false to start at `at`),
   * place (line up the root, default true).
   */
  play(clip, { at, blend = this.blend, match = [0, 0.6], place = true } = {}) {
    let start = at ?? 0;
    if (this.pose && match && at === undefined) {
      start = bestStart(clip, this.pose, { window: match, phase: this.pose.phase }).t;
    }
    if (this.pose && place) {
      const first = sampleClip(clip, start);
      const yaw = yawOf(this.pose.q.Hips) - yawOf(first.q.Hips);
      const r = Q.axisAngle([0, 1, 0], yaw);
      const h = Q.rotate(r, first.hips);
      this.xf = { yaw, off: [this.pose.hips[0] - h[0], 0, this.pose.hips[2] - h[2]] };
    } else if (!this.pose) {
      this.xf = { yaw: 0, off: [0, 0, 0] };
    }
    if (this.pose && blend > 0) this.fade = { from: clonePose(this.pose), vel: this.vel, t: 0, dur: blend };
    else this.fade = null;
    this.clip = clip;
    this.t = start;
    return start;
  }

  _placed(p) {
    const r = Q.axisAngle([0, 1, 0], this.xf.yaw);
    const q = { ...p.q, Hips: Q.norm(Q.mul(r, p.q.Hips)) };
    return { hips: V.add(Q.rotate(r, p.hips), this.xf.off), q, phase: p.phase };
  }

  /** Advance by dt seconds of clip time (already scaled by the time ramp) and return the pose. */
  update(dt) {
    this.t += dt;
    let pose = this._placed(sampleClip(this.clip, this.t));
    if (this.fade) {
      const f = this.fade;
      f.t += dt;
      const w = smootherstep(f.t / f.dur);
      const k = this.decay * (1 - Math.exp(-f.t / this.decay)); // decaying extrapolation
      const out = { hips: pose.hips, q: {}, phase: pose.phase };
      for (const n in pose.q) {
        let a = f.from.q[n] || pose.q[n];
        if (f.vel && f.vel.q[n]) a = Q.norm(Q.mul(Q.fromRotvec(V.mul(f.vel.q[n], k)), a));
        out.q[n] = Q.norm(Q.slerp(a, Q.near(pose.q[n], a), w));
      }
      let h = f.from.hips;
      if (f.vel) h = V.add(h, V.mul(f.vel.hips, k));
      // the root keeps following the new clip; only the vertical blends (crouch to stand, landing)
      out.hips = [pose.hips[0], h[1] + (pose.hips[1] - h[1]) * w, pose.hips[2]];
      pose = out;
      if (f.t >= f.dur) this.fade = null;
    }
    if (this.pose && dt > 0) {
      const vel = { q: {}, hips: V.mul(V.sub(pose.hips, this.pose.hips), 1 / dt) };
      for (const n in pose.q) {
        if (this.pose.q[n]) vel.q[n] = V.mul(Q.toRotvec(Q.mul(pose.q[n], Q.conj(this.pose.q[n]))), 1 / dt);
      }
      this.vel = vel;
    }
    this.pose = pose;
    return pose;
  }

  done() {
    return this.clip && !this.clip.loop && this.t >= (this.clip.frames.length - 1) / this.clip.fps;
  }
}

// ---------------------------------------------------------------------------------------------
// arms: IK that respects the limits

const ARM = (side) => ({
  shoulder: `${side}Shoulder`, upper: `${side}UpperArm`, lower: `${side}LowerArm`, hand: `${side}Hand`,
});

/**
 * Hand frame data of a rig side, from the rest pose: the axis of a hammer grip (from the
 * little finger toward the index, in hand local space), the direction the fist closes
 * toward (edge of a blade held in it) and the grip centre relative to the wrist.
 */
export function handGrip(rig, side) {
  const h = `${side}Hand`;
  const W = rig.restW[h];
  const P = rig.restP[h];
  const toLocal = (v) => Q.rotate(Q.conj(W), v);
  const idx = rig.restP[`${side}IndexProximal`];
  const lit = rig.restP[`${side}LittleProximal`];
  const mid = rig.restP[`${side}MiddleProximal`];
  const thumb = rig.restP[`${side}ThumbMetacarpal`];
  if (!idx || !lit || !mid) {
    return { axis: [1, 0, 0], edge: [0, 1, 0], offset: [0, 0.06, 0] };
  }
  const axis = V.unit(toLocal(V.sub(idx, lit))); // little -> index
  const along = V.unit(toLocal(V.sub(mid, P))); // wrist -> knuckles
  // palm normal: from the back of the hand toward the palm (thumb side helps pick the sign)
  let palm = V.unit(V.cross(axis, along));
  if (thumb && V.dot(palm, toLocal(V.sub(thumb, P))) < 0) palm = V.mul(palm, -1);
  const edge = V.unit(V.sub(along, V.mul(axis, V.dot(along, axis))));
  const knuckles = V.len(V.sub(mid, P));
  const offset = V.add(V.mul(along, knuckles * 0.75), V.mul(palm, 0.025));
  return { axis, edge, palm, offset };
}

function excessOf(rig, n, local) {
  return rig.limits[n] ? rig.clampLocal(n, local).excess : 0;
}

/**
 * Two-bone arm IK with limits inside the solve.
 *
 * target: {pos: [x,y,z] wrist position (or grip point if `grip` is given), rot?: hand world
 * rotation}. The elbow swivel around the shoulder-wrist line is searched so that the upper
 * arm, forearm and hand stay inside their limits and the forearm does not enter the torso;
 * the hand twist is moved to the forearm (pronation/supination), where it lives anatomically.
 *
 * Returns a new pose and a report {posErr (m), rotErr (deg), excess (deg), swivel (deg)}.
 * Options: grip (offset of the grip point in hand space, from handGrip), pole (world
 * direction the elbow prefers; default: the elbow of the input pose), clavicle (0..1 share
 * of the reach given to the shoulder when the target is far), steps (swivel samples).
 */
export function solveArm(rig, pose, side, target, opts = {}) {
  const b = opts.bones || ARM(side);
  const out = clonePose(pose);
  let { W, P } = rig.fk(out);
  const desiredRot = target.rot ? Q.norm(target.rot) : null;
  let wrist = target.pos;
  if (opts.grip && desiredRot) wrist = V.sub(target.pos, Q.rotate(desiredRot, opts.grip));

  const l1 = V.len(rig.restT[b.lower]);
  const l2 = V.len(rig.restT[b.hand]);

  // shoulder (clavicle) helps when the target is far
  const clav = opts.clavicle ?? 0.5;
  if (clav > 0 && b.shoulder && rig.has(b.shoulder)) {
    const d = V.len(V.sub(wrist, P[b.upper]));
    // eased in from 85% of the arm's reach to 110%: a hard threshold makes the shoulder pop
    // when a fast swing crosses it
    if (d > 0.85 * (l1 + l2)) {
      const sp = P[b.shoulder];
      const from = V.sub(P[b.upper], sp);
      const to = V.sub(wrist, sp);
      const full = Q.between(from, to);
      const part = Q.slerp(ID, full, clav * smootherstep(Math.min(1, (d - 0.85 * (l1 + l2)) / (0.25 * (l1 + l2)))));
      const pw = rig.parent[b.shoulder] ? W[rig.parent[b.shoulder]] : ID;
      const wNew = Q.norm(Q.mul(part, W[b.shoulder]));
      out.q[b.shoulder] = rig.clampLocal(b.shoulder, rig.localFor(pw, wNew)).q;
      ({ W, P } = rig.fk(out));
    }
  }

  const pU = P[b.upper];
  let toW = V.sub(wrist, pU);
  let d = V.len(toW);
  const dMax = (l1 + l2) * 0.9995;
  const dMin = Math.abs(l1 - l2) * 1.05 + 1e-4;
  const dir = V.unit(toW);
  if (d > dMax) d = dMax;
  if (d < dMin) d = dMin;
  const wristReach = V.add(pU, V.mul(dir, d));

  // elbow circle
  const a = (l1 * l1 - l2 * l2 + d * d) / (2 * d);
  const r = Math.sqrt(Math.max(l1 * l1 - a * a, 0));
  const centre = V.add(pU, V.mul(dir, a));
  let pole = opts.elbowHint ? V.unit(V.sub(opts.elbowHint, centre)) : opts.pole ? V.unit(opts.pole) : V.unit(V.sub(P[b.lower], centre));
  if (V.len(pole) < 1e-6 || Math.abs(V.dot(pole, dir)) > 0.999) pole = [0, -1, 0];
  let u = V.unit(V.sub(pole, V.mul(dir, V.dot(pole, dir))));
  if (V.len(u) < 1e-6) u = V.unit(V.cross(dir, [1, 0, 0]));
  const v = V.cross(dir, u);

  const parentW = W[rig.parent[b.upper]] || ID;
  const restUpperW = Q.mul(parentW, rig.restQ[b.upper]);
  const torso = opts.avoid === false ? [] : torsoCapsules(rig, out, side);
  const twistHint = opts.twistHint;

  const tryAngle = (phi) => {
    const elbow = V.add(centre, V.add(V.mul(u, r * Math.cos(phi)), V.mul(v, r * Math.sin(phi))));
    const upDir = V.unit(V.sub(elbow, pU));
    const foreDir = V.unit(V.sub(wristReach, elbow));
    // upper arm: aim +Y at the elbow, roll so the elbow hinge is normal to the arm plane
    const aim = Q.mul(Q.between(Q.rotate(restUpperW, [0, 1, 0]), upDir), restUpperW);
    const qU0 = rig.localFor(parentW, aim);
    // roll about the upper arm: rotate until the forearm (pure flex) points along foreDir
    const rollAxis = upDir;
    const solveRoll = (qUlocal) => {
      const Wu = Q.mul(parentW, qUlocal);
      const flexAngle = Math.acos(Math.max(-1, Math.min(1, V.dot(upDir, foreDir)))) * DEG;
      const lowerLocal = rig.limits[b.lower] ? rig.fromDelta(b.lower, compose(rig.limits[b.lower], flexAngle, 0, 0)) : rig.restQ[b.lower];
      const f = Q.rotate(Q.mul(Wu, lowerLocal), [0, 1, 0]);
      const pf = V.sub(f, V.mul(rollAxis, V.dot(f, rollAxis)));
      const pd = V.sub(foreDir, V.mul(rollAxis, V.dot(foreDir, rollAxis)));
      const ang = Math.atan2(V.dot(V.cross(pf, pd), rollAxis), V.dot(pf, pd));
      return { ang, flexAngle };
    };
    let qU = qU0;
    let flexAngle = 0;
    for (let k = 0; k < 3; k++) {
      const s = solveRoll(qU);
      flexAngle = s.flexAngle;
      const Wu = Q.mul(Q.axisAngle(rollAxis, s.ang), Q.mul(parentW, qU));
      qU = rig.localFor(parentW, Wu);
      if (Math.abs(s.ang) < 1e-5) break;
    }
    const Wu = Q.mul(parentW, qU);
    // forearm: flex from the geometry; twist (pronation) searched so the hand needs the least
    // bending outside its limits — the hand itself cannot twist
    const tl = rig.limits[b.lower];
    const lowerAt = (tw) => (tl ? rig.fromDelta(b.lower, compose(tl, flexAngle, 0, tw)) : rig.restQ[b.lower]);
    let lowerLocal = lowerAt(twistHint ?? 0);
    let handLocal = out.q[b.hand] || rig.restQ[b.hand];
    let handExcess = 0;
    let rotErr = 0;
    if (desiredRot) {
      const evalTwist = (tw) => {
        const ll = lowerAt(tw);
        const Wl = Q.mul(Wu, ll);
        const c = rig.clampLocal(b.hand, rig.localFor(Wl, desiredRot));
        const err = Q.angle(Q.mul(Wl, c.q), desiredRot) * DEG;
        const keep = twistHint === undefined ? 0 : Math.abs(tw - twistHint) * (opts.stickTwist ?? 0.08);
        return { tw, ll, hand: c.q, err, ex: c.excess, cost: err + keep };
      };
      let [lo, hi] = tl ? tl.range.twist : [0, 0];
      if (twistHint !== undefined && opts.maxTwistStep) {
        lo = Math.max(lo, twistHint - opts.maxTwistStep);
        hi = Math.min(hi, twistHint + opts.maxTwistStep);
      }
      let bestT = evalTwist(twistHint ?? 0);
      const n = 16;
      for (let i = 0; i <= n; i++) {
        const c = evalTwist(lo + ((hi - lo) * i) / n);
        if (c.cost < bestT.cost) bestT = c;
      }
      for (let span = (hi - lo) / n / 2; span > 0.05; span /= 2) {
        for (const sg of [1, -1]) {
          const tw = Math.min(hi, Math.max(lo, bestT.tw + sg * span));
          const c = evalTwist(tw);
          if (c.cost < bestT.cost) bestT = c;
        }
      }
      lowerLocal = bestT.ll;
      handLocal = bestT.hand;
      handExcess = bestT.ex;
      rotErr = bestT.err;
    }
    const upperEx = excessOf(rig, b.upper, qU);
    const lowerEx = excessOf(rig, b.lower, lowerLocal);
    // keep the forearm and hand out of the torso
    let inside = 0;
    if (torso.length) {
      const wr = wristReach;
      for (const c of torso) {
        inside += Math.max(0, c.r + 0.045 - segSegDist(elbow, wr, c.a, c.b));
        inside += Math.max(0, c.r + 0.05 - segSegDist(pU, elbow, c.a, c.b)) * 0.5;
      }
    }
    const prefer = Math.abs(phi) * DEG * (opts.stick ?? 0.02);
    const cost = 3 * upperEx + 3 * lowerEx + 0.6 * rotErr + 400 * inside + prefer;
    return { cost, qU, lowerLocal, handLocal, rotErr, excess: Math.max(upperEx, lowerEx, handExcess), phi };
  };

  const steps = opts.steps ?? 24;
  // with an elbow hint and a step limit, only swivels near the previous elbow are allowed
  const span = opts.elbowHint && opts.maxSwivelStep ? Math.min(Math.PI, opts.maxSwivelStep * RAD) : Math.PI;
  let best = tryAngle(0);
  for (let i = 1; i <= steps; i++) {
    for (const s of [1, -1]) {
      const c = tryAngle((s * i * span) / steps);
      if (c.cost < best.cost) best = c;
    }
  }
  for (let h = span / steps / 2; h > 0.002; h /= 2) {
    for (const s of [1, -1]) {
      const phi = Math.max(-span, Math.min(span, best.phi + s * h));
      const c = tryAngle(phi);
      if (c.cost < best.cost) best = c;
    }
  }
  out.q[b.upper] = rig.clampLocal(b.upper, best.qU).q;
  out.q[b.lower] = rig.clampLocal(b.lower, best.lowerLocal).q;
  out.q[b.hand] = best.handLocal;
  const fin = rig.fk(out);
  const handWorld = fin.W[b.hand];
  let reached = fin.P[b.hand];
  if (opts.grip && desiredRot) reached = V.add(reached, Q.rotate(handWorld, opts.grip));
  return {
    pose: out,
    elbow: fin.P[b.lower],
    twist: rig.limits[b.lower] ? rig.angles(b.lower, out.q[b.lower])[2] : 0,
    report: {
      posErr: V.len(V.sub(reached, target.pos)),
      rotErr: desiredRot ? Q.angle(handWorld, desiredRot) * DEG : 0,
      excess: best.excess,
      swivel: best.phi * DEG,
    },
  };
}

// ---------------------------------------------------------------------------------------------
// legs: planted feet that respect the ankle

const LEG = (side) => ({ upper: `${side}UpperLeg`, lower: `${side}LowerLeg`, hand: `${side}Foot`, toes: `${side}Toes` });

/**
 * Plant a foot on the ground with the hip, knee and ankle inside their limits.
 *
 * target: {ball: [x,y,z] world point under the ball of the foot (where the toes bend),
 * yaw?: degrees the toes turn about +Y from where they point at rest (default: keep the
 * current heading of the foot), normal?: ground normal (default [0,1,0]), heel?: fixed heel
 * lift in degrees}. The knee swivel is searched so the shin faces the foot (a foot turned
 * 30 deg out takes the knee with it instead of twisting the ankle), and when the ankle would
 * have to bend up more than it can (deep lunge, crouch, leg far behind) the heel rises about
 * the ball, as people do; the toes stay flat on the ground.
 * opts: kneeHint/pole/stick/steps as solveArm, maxHeel (deg, default 70).
 * Returns {pose, heel (deg), report: {posErr, rotErr, excess}}.
 */
export function plantFoot(rig, pose, side, target, opts = {}) {
  const b = LEG(side);
  const restFoot = rig.restW[b.hand];
  const hasToes = rig.has(b.toes);
  // ball offset in foot space and the lateral axis the heel lifts about
  const ballLocal = hasToes ? Q.rotate(Q.conj(restFoot), V.sub(rig.restP[b.toes], rig.restP[b.hand])) : [0, 0.12, 0];
  let flat = restFoot;
  if (target.yaw !== undefined) {
    flat = Q.mul(Q.axisAngle([0, 1, 0], target.yaw * RAD), restFoot);
  } else {
    const cur = rig.fk(pose).W[b.hand];
    const fwd = (q) => {
      const f = Q.rotate(q, ballLocal);
      return Math.atan2(f[0], f[2]);
    };
    flat = Q.mul(Q.axisAngle([0, 1, 0], fwd(cur) - fwd(restFoot)), restFoot);
  }
  if (target.normal) flat = Q.mul(Q.between([0, 1, 0], V.unit(target.normal)), flat);
  const toeDir = V.unit(Q.rotate(flat, ballLocal));
  const up = target.normal ? V.unit(target.normal) : [0, 1, 0];
  const lateral = V.unit(V.cross(up, toeDir));

  const solveAt = (heel) => {
    const rot = Q.mul(Q.axisAngle(lateral, heel * RAD), flat);
    const ankle = V.sub(target.ball, Q.rotate(rot, ballLocal));
    const r = solveArm(rig, pose, side, { pos: ankle, rot }, {
      ...opts,
      bones: b,
      clavicle: 0,
      avoid: false,
      elbowHint: opts.kneeHint,
      steps: opts.steps ?? 10,
    });
    const rep = r.report;
    const cost = 3 * rep.excess + 0.6 * rep.rotErr + 300 * rep.posErr + 0.03 * heel;
    return { r, heel, cost };
  };
  let best;
  if (target.heel !== undefined) best = solveAt(target.heel);
  else {
    const maxHeel = opts.maxHeel ?? 70;
    best = solveAt(0);
    // flat foot already fine: done (the common case, standing and walking)
    if (best.r.report.excess > 0.5 || best.r.report.posErr > 0.003) {
      // the heel needs to rise about as much as the flat foot misses its rotation
      const guess = Math.min(maxHeel, Math.max(5, best.r.report.rotErr));
      for (const h of [guess, guess + 10, guess - 10, maxHeel]) {
        if (h <= 0 || h > maxHeel) continue;
        const c = solveAt(h);
        if (c.cost < best.cost) best = c;
      }
    }
    for (let span = best.heel > 0 ? 5 : 0; span > 0.6; span /= 2) {
      for (const sg of [1, -1]) {
        const h = Math.min(maxHeel, Math.max(0, best.heel + sg * span));
        const c = solveAt(h);
        if (c.cost < best.cost) best = c;
      }
    }
  }
  const out = best.r.pose;
  // toes stay flat on the ground when the heel is up
  if (hasToes) {
    const fin = rig.fk(out);
    const flatToes = Q.mul(flat, Q.mul(Q.conj(restFoot), rig.restW[b.toes]));
    out.q[b.toes] = rig.clampLocal(b.toes, rig.localFor(fin.W[b.hand], flatToes)).q;
  }
  const fin = rig.fk(out);
  const ball = hasToes ? fin.P[b.toes] : V.add(fin.P[b.hand], Q.rotate(fin.W[b.hand], ballLocal));
  return {
    pose: out,
    heel: best.heel,
    knee: best.r.elbow,
    report: { posErr: V.len(V.sub(ball, target.ball)), rotErr: best.r.report.rotErr, excess: best.r.report.excess },
  };
}

/**
 * plantFoot with memory between frames, for a foot planted over many frames (a stance, a
 * landing, a lunge). Without it each frame searches the knee swivel and the heel lift from
 * scratch and the leg shivers. FootPlanter keeps the last knee as the hint, moves the heel at
 * most maxHeelSpeed deg/s and runs the leg bones through a SpeedLimiter.
 *   const lf = new FootPlanter(rig, 'Left', { fps: 60 });
 *   pose = lf.plant(pose, { ball }).pose;   // every frame; lf.reset() when the foot lifts
 */
export class FootPlanter {
  constructor(rig, side, { fps = 60, maxHeelSpeed = 360, caps = SPEED_CAPS, accel = ACCEL_CAPS, ...opts } = {}) {
    this.rig = rig;
    this.side = side;
    this.fps = fps;
    this.maxHeelSpeed = maxHeelSpeed;
    this.opts = opts;
    const b = LEG(side);
    this.limiter = new SpeedLimiter(rig, [b.upper, b.lower, b.hand, b.toes].filter((n) => rig.has(n)), { fps, caps, accel });
    this.reset();
  }

  reset() {
    this.knee = undefined;
    this.heel = undefined;
    this.limiter.reset();
  }

  plant(pose, target, opts = {}) {
    const rate = opts.rate ?? 1;
    const o = { ...this.opts, ...opts };
    if (this.knee) Object.assign(o, { kneeHint: this.knee, stick: o.stick ?? 0.2, maxSwivelStep: (SPEED_CAPS.leg * 0.9 * rate) / this.fps });
    let r = plantFoot(this.rig, pose, this.side, target, o);
    if (this.heel !== undefined && target.heel === undefined) {
      const step = (this.maxHeelSpeed * rate) / this.fps;
      const heel = Math.min(this.heel + step, Math.max(this.heel - step, r.heel));
      if (Math.abs(heel - r.heel) > 0.05) r = plantFoot(this.rig, pose, this.side, { ...target, heel }, o);
    }
    r.pose = this.limiter.apply(r.pose, rate);
    this.knee = r.knee;
    this.heel = r.heel;
    return r;
  }
}

// sign that maps a hand twist (about its own twist axis) onto the forearm twist axis
function signTwist(rig, lower, hand) {
  const a = rig.limits[lower];
  const h = rig.limits[hand];
  if (!a || !h) return 1;
  const wa = Q.rotate(rig.restW[lower], Q.rotate(a.neutral || ID, a.axes.twist));
  const wh = Q.rotate(rig.restW[hand], Q.rotate(h.neutral || ID, h.axes.twist));
  return V.dot(wa, wh) >= 0 ? 1 : -1;
}

/**
 * Both hands on one handle (katana, staff, bat).
 * weapon: {pos: grip point of the leading hand, axis: unit vector of the handle toward the
 * blade, edge: unit vector the cutting edge faces}. opts: lead ('Right'), spacing (m between
 * the hands along the handle, default 0.10), torso (true: let the chest turn up to its limits
 * when an arm cannot reach), oneHand (only the lead hand), follow (default true: the second
 * hand grips where the handle really ended up after the lead hand, so both hands always hold
 * the same handle), elbows/twists/fps/caps (frame-to-frame memory, see GripSolver).
 * Returns {pose, report: {Right: {...}, Left: {...}, chest: deg}}.
 */
export function solveTwoHandGrip(rig, pose, weapon, opts = {}) {
  const lead = opts.lead || 'Right';
  const other = lead === 'Right' ? 'Left' : 'Right';
  const spacing = opts.spacing ?? 0.1;
  const axis = V.unit(weapon.axis);
  const edge = V.unit(V.sub(weapon.edge, V.mul(axis, V.dot(weapon.edge, axis))));
  const gl = handGrip(rig, lead);
  const go = handGrip(rig, other);
  const rotFor = (g) => alignPair(g.axis, g.edge, axis, edge);
  const targets = {
    [lead]: { pos: weapon.pos, rot: rotFor(gl) },
    [other]: { pos: V.sub(weapon.pos, V.mul(axis, spacing)), rot: rotFor(go) },
  };
  const hints = opts.elbows || {};
  const solveBoth = (p) => {
    let cur = p;
    const rep = {};
    const elbows = {};
    const twists = {};
    for (const s of opts.oneHand ? [lead] : [lead, other]) {
      const g = s === lead ? gl : go;
      if (s === other && opts.follow !== false) {
        // the second hand goes where the handle really is (after the lead hand's solve)
        const real = weaponFromHand(rig, cur, lead);
        const ax = V.unit(real.axis);
        targets[other] = { pos: V.sub(real.pos, V.mul(ax, spacing)), rot: alignPair(go.axis, go.edge, ax, real.edge) };
      }
      const extra = hints[s] ? { elbowHint: hints[s], stick: opts.stick ?? 0.15 } : {};
      if (opts.twists && opts.twists[s] !== undefined) extra.twistHint = opts.twists[s];
      if (hints[s] && opts.fps) {
        // never faster than the validator allows (forearm/hand and upper arm caps, deg/s)
        const caps = { ...SPEED_CAPS, ...(opts.caps || {}) };
        extra.maxTwistStep = (caps.hand * 0.9) / opts.fps;
        extra.maxSwivelStep = (caps.arm * 0.9) / opts.fps;
        extra.steps = 8;
      }
      const r = solveArm(rig, cur, s, targets[s], { grip: g.offset, ...extra, ...(opts.arm || {}) });
      cur = r.pose;
      rep[s] = r.report;
      elbows[s] = r.elbow;
      twists[s] = r.twist;
    }
    return { pose: cur, rep, elbows, twists };
  };
  let best = solveBoth(pose);
  const errOf = (rep) => Object.values(rep).reduce((m, r) => m + r.posErr * 100 + r.rotErr * 0.05 + r.excess, 0);
  let bestErr = errOf(best.rep);
  let chest = 0;
  if (opts.torso !== false && bestErr > 1 && rig.has('UpperChest')) {
    // turn the upper chest/chest toward the weapon, within their limits
    for (const yaw of [-30, -20, -10, 10, 20, 30]) {
      for (const pitch of [0, 10, 20]) {
        const p = clonePose(pose);
        for (const n of ['Chest', 'UpperChest']) {
          if (!rig.has(n)) continue;
          const local = p.q[n] || rig.restQ[n];
          const turn = Q.mul(Q.axisAngle([0, 1, 0], (yaw / 2) * RAD), Q.axisAngle([1, 0, 0], (pitch / 2) * RAD));
          p.q[n] = rig.clampLocal(n, Q.norm(Q.mul(local, turn))).q;
        }
        const s = solveBoth(p);
        const e = errOf(s.rep);
        if (e < bestErr - 0.25) {
          best = s;
          bestErr = e;
          chest = yaw;
        }
      }
    }
  }
  return { pose: best.pose, elbows: best.elbows, twists: best.twists, report: { ...best.rep, chest } };
}

/**
 * Where the weapon really is after a solve: the grip of the lead hand. Anchor the weapon
 * model to this (not to the requested pose) so it never floats off a hand that could not
 * reach the requested angle. Returns {pos, axis, edge}.
 */
export function weaponFromHand(rig, pose, side = 'Right', fk) {
  const { W, P } = fk || rig.fk(pose);
  const g = handGrip(rig, side);
  const w = W[`${side}Hand`];
  return { pos: V.add(P[`${side}Hand`], Q.rotate(w, g.offset)), axis: Q.rotate(w, g.axis), edge: Q.rotate(w, g.edge) };
}

/**
 * Frame-to-frame grip solver: remembers where the elbows were so the swivel does not jump
 * between two equally valid solutions on consecutive frames. Torso help is off by default
 * here (the captured torso is kept); turn it on with {torso: true}.
 */
/**
 * Path of a weapon drawn from its scabbard, for GripSolver (one hand while it slides out).
 * scabbard: {mouth: [x,y,z] world point of the mouth, axis: unit vector from the mouth toward
 * the scabbard tip, edge: where the edge faces while sheathed}. guard: the weapon frame to end
 * in ({pos, axis, edge}). u: 0..1 progress. The grip first slides straight out along the
 * scabbard (the blade cannot leave it sideways) for `bladeLength` m (until `slide` of the
 * time), then swings to the guard. gripOut: how far the grip point sits outside the mouth
 * when sheathed (default 0.12 m); pullBack: share of the blade the free hand pulls the scabbard
 * back (default 0.55), so the arm does not have to reach the whole blade length.
 * Returns {pos, axis, edge, mouth (where the scabbard mouth is now, for the free hand), out}.
 */
export function drawWeapon(scabbard, guard, bladeLength, u, { slide = 0.55, gripOut = 0.12, pullBack = 0.55, via } = {}) {
  const ax = V.unit(scabbard.axis);
  const start = V.sub(scabbard.mouth, V.mul(ax, gripOut));
  // the free hand pulls the scabbard back while the blade comes out (saya-biki): the grip only
  // travels (1 - pullBack) of the blade length
  const travel = bladeLength * (1 - pullBack);
  const frame = (axis, edge) => {
    const y = V.unit(axis);
    const z = V.unit(V.sub(edge, V.mul(y, V.dot(edge, y))));
    return Q.fromBasis(V.cross(y, z), y, z);
  };
  if (u <= slide) {
    const e = smootherstep(u / slide);
    return {
      pos: V.sub(start, V.mul(ax, travel * e)), axis: ax, edge: V.unit(scabbard.edge), out: false,
      mouth: V.add(scabbard.mouth, V.mul(ax, (bladeLength - travel) * e)),
    };
  }
  const e = smootherstep((u - slide) / (1 - slide));
  const from = V.sub(start, V.mul(ax, travel));
  // the tip swings around the body (about the vertical) through the scabbard side, not along
  // the shortest rotation, which for a ~180 deg turn rolls the blade over the hand
  const q0 = frame(ax, scabbard.edge);
  const q1 = frame(guard.axis, guard.edge);
  const yaw = (v) => Math.atan2(v[0], v[2]);
  const side = via ? V.unit(via) : V.unit([scabbard.mouth[0] - guard.pos[0], 0, scabbard.mouth[2] - guard.pos[2]]);
  const y0 = yaw(ax);
  const y1 = yaw(guard.axis);
  const ys = yaw(side);
  const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));
  let dy = wrap(y1 - y0);
  // go the way that passes through the side direction
  const passes = (d) => {
    const t = wrap(ys - y0);
    return d >= 0 ? t >= 0 && t <= d : t <= 0 && t >= d;
  };
  if (!passes(dy)) dy = dy >= 0 ? dy - 2 * Math.PI : dy + 2 * Math.PI;
  const turn = Q.axisAngle([0, 1, 0], dy);
  const rest = Q.mul(q1, Q.conj(Q.mul(turn, q0))); // what remains after the turn
  const q = Q.mul(Q.mul(Q.slerp(ID, Q.near(rest, ID), e), Q.axisAngle([0, 1, 0], dy * e)), q0);
  return {
    pos: V.lerp(from, guard.pos, e), axis: Q.rotate(q, [0, 1, 0]), edge: Q.rotate(q, [0, 0, 1]), out: true,
    mouth: V.add(scabbard.mouth, V.mul(ax, (bladeLength - travel) * (1 - e))),
  };
}

/** Blend some bones of two poses (e.g. the free hand going from the scabbard to the handle). Pass the rig to keep the result inside the limits. */
export function blendBones(a, b, bones, w, rig) {
  const out = clonePose(a);
  const e = smootherstep(Math.min(1, Math.max(0, w)));
  for (const n of bones) {
    const qa = a.q[n] || (rig && rig.restQ[n]);
    const qb = b.q[n] || (rig && rig.restQ[n]);
    if (!qa || !qb) continue;
    const q = Q.slerp(qa, Q.near(qb, qa), e);
    // the in-between of two legal poses can leave a hinge by a degree or two: clamp it back
    out.q[n] = rig ? rig.clampLocal(n, q).q : q;
  }
  return out;
}

export class GripSolver {
  constructor(rig, opts = {}) {
    this.rig = rig;
    this.opts = { torso: false, fps: 60, ...opts };
    this.elbows = null;
  }

  solve(pose, weapon, opts = {}) {
    const o = { ...this.opts, ...opts };
    const r = solveTwoHandGrip(this.rig, pose, weapon, { ...o, elbows: this.elbows || undefined, twists: this.twists || undefined });
    // memory between frames: the solved arm bones never turn faster than the validator allows
    // (an IK that jumps to the other elbow branch becomes a fast but continuous move)
    if (o.fps) {
      const lead = o.lead || 'Right';
      const sides = o.oneHand ? [lead] : ['Left', 'Right'];
      const key = sides.join();
      if (!this.limiter || this.limiter.key !== key) {
        const caps = { ...SPEED_CAPS, ...(o.caps || {}) };
        for (const g in caps) caps[g] *= 0.95;
        const lim = new SpeedLimiter(this.rig, bonesOf(this.rig, ...sides.map((s) => (s === 'Left' ? 'armL' : 'armR'))), { fps: o.fps, caps, accel: { ...ACCEL_CAPS, ...(o.accel || {}) } });
        if (this.limiter) for (const n of lim.bones) if (this.limiter.prev[n]) { lim.prev[n] = this.limiter.prev[n]; lim.step[n] = this.limiter.step[n]; }
        lim.key = key;
        this.limiter = lim;
      }
      r.pose = this.limiter.apply(r.pose, o.rate ?? 1);
    }
    this.elbows = r.elbows;
    this.twists = r.twists;
    return r;
  }

  reset() {
    this.elbows = null;
    this.twists = null;
    this.limiter = null;
  }
}

// ---------------------------------------------------------------------------------------------
// layers: legs from one clip, arms from another, fingers and face on top

const DIGITS = ['Thumb', 'Index', 'Middle', 'Ring', 'Little'];

/** Bone names of a group: legs (with Hips), spine, head, armL, armR, arms, fingersL, fingersR, fingers, all. */
export function groupBones(rig, group) {
  const side = (s) => (n) => n.startsWith(s);
  const finger = (n) => DIGITS.some((d) => n.includes(d));
  const is = {
    legs: (n) => n === 'Hips' || /(UpperLeg|LowerLeg|Foot|Toes)$/.test(n),
    spine: (n) => ['Spine', 'Chest', 'UpperChest'].includes(n),
    head: (n) => ['Neck', 'Head'].includes(n),
    armL: (n) => side('Left')(n) && /(Shoulder|UpperArm|LowerArm|Hand)$/.test(n),
    armR: (n) => side('Right')(n) && /(Shoulder|UpperArm|LowerArm|Hand)$/.test(n),
    fingersL: (n) => side('Left')(n) && finger(n),
    fingersR: (n) => side('Right')(n) && finger(n),
  };
  is.arms = (n) => is.armL(n) || is.armR(n);
  is.fingers = (n) => is.fingersL(n) || is.fingersR(n);
  is.all = () => true;
  if (!is[group]) throw new Error(`grupo desconocido: ${group}`);
  return rig.names.filter(is[group]);
}

/** Bones of several groups, e.g. bonesOf(rig, 'armL', 'armR', 'spine'). */
export function bonesOf(rig, ...groups) {
  return [...new Set(groups.flatMap((g) => groupBones(rig, g)))];
}

/**
 * Stack layers on a base pose. Each layer: {pose, bones, mode: 'replace'|'add', weight 0..1,
 * ref (for 'add': the pose the motion is measured from, usually the layer clip's first frame)}.
 * replace: the layer's local rotation (slerped by weight). add: only what the layer moves away
 * from its ref is applied on top of the base (a cut's shoulder turn on top of a run's sway).
 * Hips translation is never touched by a layer (it belongs to the base). The result is clamped
 * to the joint limits (layer option clamp: false to skip).
 */
export function stackLayers(rig, base, layers) {
  const out = clonePose(base);
  for (const L of layers) {
    const w = L.weight ?? 1;
    if (w <= 0) continue;
    for (const n of L.bones) {
      const b = out.q[n] || rig.restQ[n];
      const l = L.pose.q[n] || rig.restQ[n];
      let q;
      if ((L.mode || 'replace') === 'add') {
        const r = (L.ref && L.ref.q[n]) || rig.restQ[n];
        const d = Q.near(Q.mul(Q.conj(r), l), ID);
        q = Q.mul(b, Q.slerp(ID, d, w));
      } else {
        q = Q.slerp(b, Q.near(l, b), w);
      }
      q = Q.norm(q);
      // a sum of two valid poses can leave the joint range: clamp unless the layer says clamp: false
      out.q[n] = L.clamp !== false && rig.limits[n] ? rig.clampLocal(n, q).q : q;
    }
  }
  return out;
}

/** Weight envelope: 0 before `a`, eases to 1 over `fadeIn`, 1 until `b`, eases to 0 over `fadeOut`. */
export function envelope(t, a, b, fadeIn = 0.25, fadeOut = 0.25) {
  if (t <= a - 1e-9 || t >= b + fadeOut) return 0;
  const up = fadeIn > 0 ? smootherstep((t - a) / fadeIn) : 1;
  const down = t > b ? 1 - smootherstep((t - b) / Math.max(1e-6, fadeOut)) : 1;
  return Math.min(up, down);
}

/**
 * Time of a layer clip at base time t, so that its events land on the base's events.
 * pairs: [[tBase, tLayer], ...] sorted by tBase (e.g. "the hand takes the handle" in the
 * layer at the base's left foot strike). Linear between pairs, rate 1 outside them.
 */
export function warpTime(t, pairs) {
  if (!pairs.length) return t;
  if (t <= pairs[0][0]) return pairs[0][1] + (t - pairs[0][0]);
  for (let i = 1; i < pairs.length; i++) {
    const [a0, b0] = pairs[i - 1];
    const [a1, b1] = pairs[i];
    if (t <= a1) return b0 + ((t - a0) / (a1 - a0)) * (b1 - b0);
  }
  const [a, b] = pairs[pairs.length - 1];
  return b + (t - a);
}

/** Times where a foot lands (contact goes 0 -> 1) in a baked clip: {L: [s...], R: [s...]}. */
export function footStrikes(clip) {
  const out = { L: [], R: [] };
  const fr = clip.frames;
  for (let i = 1; i < fr.length; i++) {
    for (const k of ['L', 'R']) {
      const c = fr[i].contactos;
      const p = fr[i - 1].contactos;
      if (c && p && c[k] && !p[k]) out[k].push(i / clip.fps);
    }
  }
  return out;
}

/**
 * A weapon (or any frame {pos, axis, edge, ...points}) expressed in the space of a bone, and
 * back. Keep a weapon path in chest space so it rides with the body: running bob and sway
 * move the blade with the torso instead of leaving it behind.
 */
export function toBoneSpace(rig, pose, bone, frame, fk) {
  const { W, P } = fk || rig.fk(pose);
  const inv = Q.conj(W[bone]);
  const out = {};
  for (const [k, v] of Object.entries(frame)) {
    if (!Array.isArray(v) || v.length !== 3) out[k] = v;
    else if (k === 'axis' || k === 'edge') out[k] = Q.rotate(inv, v);
    else out[k] = Q.rotate(inv, V.sub(v, P[bone]));
  }
  return out;
}

export function fromBoneSpace(rig, pose, bone, local, fk) {
  const { W, P } = fk || rig.fk(pose);
  const out = {};
  for (const [k, v] of Object.entries(local)) {
    if (!Array.isArray(v) || v.length !== 3) out[k] = v;
    else if (k === 'axis' || k === 'edge') out[k] = Q.rotate(W[bone], v);
    else out[k] = V.add(P[bone], Q.rotate(W[bone], v));
  }
  return out;
}

const EASE = {
  inout: smootherstep,
  in: (u) => u * u, // speeds up into the next key (the first half of a swing)
  out: (u) => 1 - (1 - u) * (1 - u), // leaves the key fast and stops (the second half)
  linear: (u) => u,
};

/**
 * Interpolate weapon frames {pos, axis, edge} (eased position, slerped orientation).
 * ease: inout (stops at both keys, default) | in | out | linear. A swing through a middle key
 * uses 'in' then 'out' so it does not stop halfway.
 */
export function lerpWeapon(a, b, u, ease = 'inout') {
  const e = (EASE[ease] || EASE.inout)(Math.min(1, Math.max(0, u)));
  const frame = (w) => {
    const y = V.unit(w.axis);
    const z = V.unit(V.sub(w.edge, V.mul(y, V.dot(w.edge, y))));
    return Q.fromBasis(V.cross(y, z), y, z);
  };
  const qa = frame(a);
  const q = Q.slerp(qa, Q.near(frame(b), qa), e);
  return { pos: V.lerp(a.pos, b.pos, e), axis: Q.rotate(q, [0, 1, 0]), edge: Q.rotate(q, [0, 0, 1]) };
}

/** Weapon at time t along keys [{t, pos, axis, edge, ease}] (each key's ease shapes the way into it). */
export function weaponPath(keys, t) {
  if (t <= keys[0].t) return keys[0];
  for (let i = 1; i < keys.length; i++) {
    if (t <= keys[i].t) return lerpWeapon(keys[i - 1], keys[i], (t - keys[i - 1].t) / (keys[i].t - keys[i - 1].t), keys[i].ease);
  }
  return keys[keys.length - 1];
}

/**
 * Finger curl for one hand as local rotations, through the joint-limit axes:
 * curls {Index, Middle, Ring, Little, Thumb} as a share (0..1) of each joint's flex range.
 * FINGER_POSES.grip closes the hand around a handle of ~3 cm.
 */
export const FINGER_POSES = {
  relaxed: { Index: 0.25, Middle: 0.3, Ring: 0.35, Little: 0.4, Thumb: 0.3 },
  grip: { Index: 0.62, Middle: 0.68, Ring: 0.72, Little: 0.76, Thumb: 0.55 },
  open: { Index: 0.05, Middle: 0.05, Ring: 0.05, Little: 0.05, Thumb: 0.1 },
};

export function fingerCurl(rig, side, curls) {
  const q = {};
  for (const [digit, k] of Object.entries(curls)) {
    const segs = digit === 'Thumb' ? ['Metacarpal', 'Proximal', 'Distal'] : ['Proximal', 'Intermediate', 'Distal'];
    segs.forEach((seg, i) => {
      const b = `${side}${digit}${seg}`;
      const e = rig.limits[b];
      if (!e || !rig.has(b) || e.free) return;
      const rest = e.rest || { flex: 0, abd: 0 };
      const flex = digit === 'Thumb' && i === 0 ? Math.max(rest.flex, (15 * k) / 0.45) : Math.max(rest.flex, k * e.range.flex[1]);
      q[b] = rig.fromDelta(b, compose(e, flex, rest.abd || 0, 0));
    });
  }
  return { q };
}

/**
 * Body sanity of one pose: forearms that cross (the left elbow ends up on the right of the right
 * elbow while both hands are close, as when hands swap places on a handle), and arms inside
 * the own torso. Returns [{kind, bone, value}].
 */
export function checkBody(rig, pose, { fk, crossTol = 0.0, insideTol = 0.03 } = {}) {
  const f = fk || rig.fk(pose);
  const out = [];
  const caps = capsules(rig, pose, { fk: f });
  const by = Object.fromEntries(caps.map((c) => [c.name, c]));
  if (by.LeftLowerArm && by.RightLowerArm && rig.has('UpperChest')) {
    const inv = Q.conj(f.W.UpperChest);
    const loc = (p) => Q.rotate(inv, V.sub(p, f.P.UpperChest));
    // character's left is +X in the chest frame of the generator
    const le = loc(f.P.LeftLowerArm);
    const re = loc(f.P.RightLowerArm);
    const lh = loc(f.P.LeftHand);
    const rh = loc(f.P.RightHand);
    // forearms seen from the front (chest X-Y plane) that cross each other while close in depth
    const cross2 = (a, b, c, d) => {
      const o = (p, q, r) => (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]);
      return o(a, b, c) * o(a, b, d) < 0 && o(c, d, a) * o(c, d, b) < 0;
    };
    const near3 = segSegDist(f.P.LeftLowerArm, f.P.LeftHand, f.P.RightLowerArm, f.P.RightHand) < 0.1 * (rig.height / 1.75);
    const swap = re[0] - le[0];
    // or each hand on the other side of the other one with the forearms overlapping in the
    // front view (two bars one over the other also read as an X)
    const flat = (p) => [p[0], p[1], 0];
    const k = rig.height / 1.75;
    const handSwap = rh[0] - lh[0];
    const overlap = segSegDist(flat(le), flat(lh), flat(re), flat(rh)) < 0.05 * k;
    if ((cross2(le, lh, re, rh) && near3) || (swap > crossTol && V.len(V.sub(lh, rh)) < 0.25) || (handSwap > 0.08 * k && overlap && near3)) {
      out.push({ kind: 'arms_crossed', bone: 'LowerArm', value: Math.max(swap, 0.01) });
    }
  }
  for (const side of ['Left', 'Right']) {
    for (const part of ['UpperArm', 'LowerArm', 'Hand']) {
      const c = by[`${side}${part}`];
      if (!c) continue;
      // a hand resting on the belly or the hips is a contact, not a penetration: the capsules
      // are rough, so only deeper overlaps count, and the hips are left out (arms brush them)
      for (const t of ['belly', 'chest']) {
        const T = by[t];
        if (!T) continue;
        if (part === 'UpperArm') continue; // the shoulder joint sits on the chest
        const pen = c.r + T.r - segSegDist(c.a, c.b, T.a, T.b);
        if (pen > insideTol) out.push({ kind: 'arm_in_body', bone: `${side}${part}`, value: pen });
      }
    }
  }
  return out;
}

// ---------------------------------------------------------------------------------------------
// capsules and contacts

const CAPSULES = [
  // [name, from, to, radius at 1.75 m]  — `to` may be [bone, [dx,dy,dz] local offset]
  ['pelvis', 'LeftUpperLeg', 'RightUpperLeg', 0.1],
  ['belly', 'Spine', 'Chest', 0.12],
  ['chest', 'Chest', 'UpperChest', 0.125],
  ['shoulders', 'LeftUpperArm', 'RightUpperArm', 0.075],
  ['neck', 'Neck', 'Head', 0.05],
  ['head', 'Head', ['Head', [0, 0.17, 0.01]], 0.095],
  ['LeftUpperArm', 'LeftUpperArm', 'LeftLowerArm', 0.052],
  ['LeftLowerArm', 'LeftLowerArm', 'LeftHand', 0.042],
  ['LeftHand', 'LeftHand', 'LeftMiddleProximal', 0.04],
  ['RightUpperArm', 'RightUpperArm', 'RightLowerArm', 0.052],
  ['RightLowerArm', 'RightLowerArm', 'RightHand', 0.042],
  ['RightHand', 'RightHand', 'RightMiddleProximal', 0.04],
  ['LeftUpperLeg', 'LeftUpperLeg', 'LeftLowerLeg', 0.075],
  ['LeftLowerLeg', 'LeftLowerLeg', 'LeftFoot', 0.055],
  ['LeftFoot', 'LeftFoot', 'LeftToes', 0.045],
  ['RightUpperLeg', 'RightUpperLeg', 'RightLowerLeg', 0.075],
  ['RightLowerLeg', 'RightLowerLeg', 'RightFoot', 0.055],
  ['RightFoot', 'RightFoot', 'RightToes', 0.045],
];

const TORSO = new Set(['pelvis', 'belly', 'chest', 'shoulders', 'neck', 'head']);

/**
 * World capsules {name, a, b, r} of a posed character. `xf` = {pos, yaw} places the skeleton
 * in the scene (same transform the scene gives the character root). Radii scale with height.
 */
export function capsules(rig, pose, { xf, radii = {}, fk } = {}) {
  const { W, P } = fk || rig.fk(pose);
  const s = rig.height / 1.75;
  const place = xf ? (p) => V.add(Q.rotate(Q.axisAngle([0, 1, 0], xf.yaw || 0), p), xf.pos || [0, 0, 0]) : (p) => p;
  const at = (spec) => {
    if (Array.isArray(spec)) return P[spec[0]] && V.add(P[spec[0]], Q.rotate(W[spec[0]], V.mul(spec[1], s)));
    return P[spec];
  };
  const out = [];
  for (const [name, from, to, r] of CAPSULES) {
    const a = at(from);
    const b = at(to);
    if (!a || !b) continue;
    out.push({ name, a: place(a), b: place(b), r: (radii[name] ?? r) * s });
  }
  return out;
}

function torsoCapsules(rig, pose, side) {
  return capsules(rig, pose).filter((c) => TORSO.has(c.name) && c.name !== 'shoulders' && c.name !== 'neck' && c.name !== 'head')
    .map((c) => (c.name === 'chest' ? c : c));
}

/** Closest distance between segments [p1,q1] and [p2,q2]. */
export function segSegDist(p1, q1, p2, q2) {
  const d1 = V.sub(q1, p1);
  const d2 = V.sub(q2, p2);
  const r = V.sub(p1, p2);
  const a = V.dot(d1, d1);
  const e = V.dot(d2, d2);
  const f = V.dot(d2, r);
  let s;
  let t;
  if (a <= 1e-12 && e <= 1e-12) return V.len(r);
  if (a <= 1e-12) {
    s = 0;
    t = Math.min(Math.max(f / e, 0), 1);
  } else {
    const c = V.dot(d1, r);
    if (e <= 1e-12) {
      t = 0;
      s = Math.min(Math.max(-c / a, 0), 1);
    } else {
      const b = V.dot(d1, d2);
      const den = a * e - b * b;
      s = den > 1e-12 ? Math.min(Math.max((b * f - c * e) / den, 0), 1) : 0;
      t = (b * s + f) / e;
      if (t < 0) {
        t = 0;
        s = Math.min(Math.max(-c / a, 0), 1);
      } else if (t > 1) {
        t = 1;
        s = Math.min(Math.max((b - c) / a, 0), 1);
      }
    }
  }
  const c1 = V.add(p1, V.mul(d1, s));
  const c2 = V.add(p2, V.mul(d2, t));
  return V.len(V.sub(c1, c2));
}

function segSegPoints(p1, q1, p2, q2) {
  // same as segSegDist, returning the closest points (used for push directions)
  const d1 = V.sub(q1, p1);
  const d2 = V.sub(q2, p2);
  let best = { d: Infinity };
  // coarse but robust: sample s, solve t
  for (let i = 0; i <= 8; i++) {
    const s = i / 8;
    const c1 = V.add(p1, V.mul(d1, s));
    const e = V.dot(d2, d2);
    const t = e > 1e-12 ? Math.min(Math.max(V.dot(V.sub(c1, p2), d2) / e, 0), 1) : 0;
    const c2 = V.add(p2, V.mul(d2, t));
    const d = V.len(V.sub(c1, c2));
    if (d < best.d) best = { d, c1, c2 };
  }
  return best;
}

/**
 * Contacts between characters at one moment.
 * chars: [{id, rig, pose, xf: {pos, yaw}}]. exempt: [{a, b, parts?: [capA, capB]}] — wanted
 * contacts (a kick that lands, blades that cross) that must not be pushed apart.
 * Returns [{a, b, capA, capB, depth (m), dir (unit, from a to b, horizontal)}].
 */
export function findContacts(chars, { gap = 0.01, exempt = [] } = {}) {
  const caps = chars.map((c) => capsules(c.rig, c.pose, { xf: c.xf, radii: c.radii }));
  const out = [];
  for (let i = 0; i < chars.length; i++) {
    for (let j = i + 1; j < chars.length; j++) {
      const ex = exempt.filter((e) => (e.a === chars[i].id && e.b === chars[j].id) || (e.a === chars[j].id && e.b === chars[i].id));
      if (ex.some((e) => !e.parts)) continue;
      for (const ca of caps[i]) {
        for (const cb of caps[j]) {
          if (ex.some((e) => e.parts && e.parts.includes(ca.name) && e.parts.includes(cb.name))) continue;
          const p = segSegPoints(ca.a, ca.b, cb.a, cb.b);
          const depth = ca.r + cb.r + gap - p.d;
          if (depth > 0) {
            let dir = V.sub(p.c2, p.c1);
            dir = V.unit([dir[0], 0, dir[2]]);
            if (V.len(dir) < 1e-6) {
              const h = V.sub(chars[j].xf.pos, chars[i].xf.pos);
              dir = V.unit([h[0], 0, h[2]]);
            }
            out.push({ a: chars[i].id, b: chars[j].id, capA: ca.name, capB: cb.name, depth, dir });
          }
        }
      }
    }
  }
  return out;
}

/**
 * Root offsets that separate characters, for a whole timeline (offline pass).
 * frames: array over time of chars arrays (as in findContacts); mass per id (heavier moves
 * less; Infinity pins). The offsets are smoothed and speed-limited (maxSpeed m/s) so the
 * correction never reads as a slide; apply them to the choreography positions (not after
 * foot planting) so locomotion covers the extra distance.
 * Returns {offsets: [{id: [x, 0, z]}], contacts: count per frame}.
 */
export function separateTimeline(frames, { fps = 60, gap = 0.01, mass = {}, exempt = () => [], maxSpeed = 0.6, iterations = 16 } = {}) {
  const ids = [...new Set(frames.flatMap((f) => f.map((c) => c.id)))];
  const raw = frames.map((chars, fi) => {
    const off = Object.fromEntries(ids.map((id) => [id, [0, 0, 0]]));
    let count = 0;
    for (let it = 0; it < iterations; it++) {
      const shifted = chars.map((c) => ({ ...c, xf: { ...c.xf, pos: V.add(c.xf.pos, off[c.id]) } }));
      const cs = findContacts(shifted, { gap, exempt: exempt(fi) });
      if (it === 0) count = cs.length;
      if (!cs.length) break;
      // deepest contact per pair drives the push
      const pairs = {};
      for (const c of cs) {
        const k = `${c.a}|${c.b}`;
        if (!pairs[k] || pairs[k].depth < c.depth) pairs[k] = c;
      }
      for (const c of Object.values(pairs)) {
        const ma = mass[c.a] ?? 1;
        const mb = mass[c.b] ?? 1;
        const wa = ma === Infinity ? 0 : mb === Infinity ? 1 : mb / (ma + mb);
        const wb = 1 - wa;
        off[c.a] = V.sub(off[c.a], V.mul(c.dir, c.depth * wa));
        off[c.b] = V.add(off[c.b], V.mul(c.dir, c.depth * wb));
      }
    }
    return { off, count };
  });
  // smallest offsets that cover every need and change at most maxSpeed: the push starts early
  // enough and eases back after (separately for pushes toward + and toward -)
  const step = maxSpeed / fps;
  const out = raw.map(() => ({}));
  const cover = (need) => {
    const f = need.slice();
    for (let i = 1; i < f.length; i++) f[i] = Math.max(f[i], f[i - 1] - step);
    for (let i = f.length - 2; i >= 0; i--) f[i] = Math.max(f[i], f[i + 1] - step);
    return f;
  };
  for (const id of ids) {
    for (const k of [0, 2]) {
      const need = raw.map((r) => r.off[id][k]);
      const pos = cover(need.map((x) => Math.max(0, x)));
      const neg = cover(need.map((x) => Math.max(0, -x)));
      need.forEach((_, i) => {
        out[i][id] = out[i][id] || [0, 0, 0];
        out[i][id][k] = pos[i] - neg[i];
      });
    }
  }
  return { offsets: out, contacts: raw.map((r) => r.count) };
}

// ---------------------------------------------------------------------------------------------
// speed filter and validation

/** Speed caps in degrees per second (the short's validator thresholds). */
export const SPEED_CAPS = { hand: 1500, arm: 900, leg: 900, spine: 500 };
/** Hips flags: vertical acceleration (m/s², ~8 g: a captured run's foot strikes stay under it) and teleport speed (m/s, over a sprint). */
export const HIPS_ACC = 80;
export const HIPS_TELEPORT = 12;

export function boneGroup(n) {
  if (/Hand$|LowerArm$/.test(n)) return 'hand';
  if (/Shoulder$|UpperArm$/.test(n)) return 'arm';
  if (/UpperLeg$|LowerLeg$|Foot$|Toes$/.test(n)) return 'leg';
  if (/^(Spine|Chest|UpperChest|Neck|Head)$/.test(n)) return 'spine';
  return null; // fingers, eyes, jaw, hips: not capped here
}

/** Angular acceleration caps (deg/s²) for SpeedLimiter: how fast a bone may speed up. */
export const ACCEL_CAPS = { hand: 40000, arm: 25000, leg: 25000, spine: 12000 };

/**
 * Memory between frames for layered or solved bones: each bone turns no faster than its speed
 * cap and speeds up no faster than its acceleration cap (a step that is much bigger than the
 * previous one is what the validator calls a stutter). It never overshoots the target; slowing
 * down is free. apply(pose, rate) filters one frame (rate < 1 = slow motion, in story time).
 */
export class SpeedLimiter {
  constructor(rig, bones, { fps = 60, caps = SPEED_CAPS, accel = ACCEL_CAPS } = {}) {
    this.rig = rig;
    this.bones = bones.filter((n) => boneGroup(n));
    this.fps = fps;
    this.caps = caps;
    this.accel = accel;
    this.reset();
  }

  reset() {
    this.prev = {};
    this.step = {};
  }

  apply(pose, rate = 1) {
    const out = clonePose(pose);
    const dt = Math.max(1e-3, rate) / this.fps;
    for (const n of this.bones) {
      const target = pose.q[n] || this.rig.restQ[n];
      const prev = this.prev[n];
      let q = target;
      if (prev) {
        const g = boneGroup(n);
        const ang = Q.angle(prev, target) * DEG;
        const max = Math.min(0.995 * this.caps[g] * dt, (this.step[n] || 0) + this.accel[g] * dt * dt);
        if (ang > max) {
          q = Q.norm(Q.slerp(prev, Q.near(target, prev), max / ang));
          // halfway between two valid poses can be outside the range (swing and twist mix)
          if (this.rig.limits[n]) q = this.rig.clampLocal(n, q).q;
        }
        this.step[n] = Q.angle(prev, q) * DEG;
      }
      out.q[n] = q;
      this.prev[n] = q;
    }
    return out;
  }
}

/**
 * Offline version of SpeedLimiter for a whole track (a composition rendered to a clip):
 * one pass forward in time (it lags behind a fast move) and one backward (it leads it),
 * averaged. The result has no time shift, eases in and out of every fast move instead of
 * starting or stopping dead, and keeps the speed caps. Only `bones` change.
 */
export function smoothTrack(rig, poses, bones, { fps = 60, caps = SPEED_CAPS, accel = ACCEL_CAPS, rate = () => 1 } = {}) {
  const fwd = new SpeedLimiter(rig, bones, { fps, caps, accel });
  const a = poses.map((p, i) => fwd.apply(p, rate(i)));
  const back = new SpeedLimiter(rig, bones, { fps, caps, accel });
  const b = new Array(poses.length);
  for (let i = poses.length - 1; i >= 0; i--) b[i] = back.apply(poses[i], rate(Math.min(poses.length - 1, i + 1)));
  return poses.map((p, i) => {
    const q = { ...p.q };
    for (const n of fwd.bones) {
      let m = Q.norm(Q.slerp(a[i].q[n], Q.near(b[i].q[n], a[i].q[n]), 0.5));
      if (rig.limits[n]) m = rig.clampLocal(n, m).q;
      q[n] = m;
    }
    return { ...p, q };
  });
}

/**
 * Limit the angular speed of each bone between two consecutive poses (dt seconds of screen
 * time). Returns the filtered pose; bones above their cap are slerped part of the way.
 */
export function limitSpeed(prev, pose, dt, caps = SPEED_CAPS) {
  if (!prev || dt <= 0) return pose;
  const out = clonePose(pose);
  for (const n in pose.q) {
    const g = boneGroup(n);
    if (!g || !prev.q[n]) continue;
    const ang = Q.angle(prev.q[n], pose.q[n]) * DEG;
    const max = caps[g] * dt;
    if (ang > max) out.q[n] = Q.norm(Q.slerp(prev.q[n], Q.near(pose.q[n], prev.q[n]), max / ang));
  }
  return out;
}

/** Joints outside their limits by more than tol degrees: [{bone, excess, axes}]. */
export function checkPose(rig, pose, tol = 1) {
  const out = [];
  for (const n in pose.q) {
    if (!rig.limits[n] || rig.limits[n].free) continue;
    const { excess, info } = rig.clampLocal(n, Q.norm(pose.q[n]));
    if (excess > tol) out.push({ bone: n, excess, axes: info.axes_excess });
  }
  return out;
}

/**
 * Validate a sequence of poses at `fps` (screen time). Same rules as the short's validator:
 * limits (> tol deg), angular speed caps, isolated spikes (a frame step > 4x the median of
 * the +-3 neighbours and > 3 deg), |q|-1 > 1e-3 or NaN, Hips vertical jump > 2 cm/frame.
 * Returns {ok, counts, worst: [...]} with at most `keep` worst items.
 */
export function checkTrack(rig, poses, { fps = 60, tol = 1, caps = SPEED_CAPS, keep = 20, label = (i) => i, rate = () => 1 } = {}) {
  // rate(i): story seconds per shown second at frame i (0.25 in a 4x slow motion). Speeds are
  // measured in story time, so slow motion does not hide a too-fast move.
  const items = [];
  const counts = { limits: 0, speed: 0, spike: 0, stutter: 0, quat: 0, hips: 0 };
  const steps = {};
  poses.forEach((p, i) => {
    for (const v of checkPose(rig, p, tol)) {
      counts.limits++;
      items.push({ kind: 'limits', frame: i, at: label(i), bone: v.bone, value: v.excess });
    }
    for (const n in p.q) {
      const q = p.q[n];
      const len = Math.hypot(...q);
      if (!Number.isFinite(len) || Math.abs(len - 1) > 1e-3) {
        counts.quat++;
        items.push({ kind: 'quat', frame: i, at: label(i), bone: n, value: len });
      }
      if (i > 0 && poses[i - 1].q[n]) {
        const st = Q.angle(poses[i - 1].q[n], q) * DEG;
        (steps[n] = steps[n] || [])[i] = st;
        const g = boneGroup(n);
        const speed = (st * fps) / Math.max(1e-3, rate(i));
        if (g && speed > caps[g]) {
          counts.speed++;
          items.push({ kind: 'speed', frame: i, at: label(i), bone: n, value: speed });
        }
      }
    }
    // hips: a jump in vertical velocity (more than HIPS_ACC in one frame) or a teleport (> HIPS_TELEPORT)
    if (i > 1 && p.hips && poses[i - 1].hips && poses[i - 2].hips) {
      const r = Math.max(1e-3, rate(i));
      const v1 = ((poses[i - 1].hips[1] - poses[i - 2].hips[1]) * fps) / r;
      const v2 = ((p.hips[1] - poses[i - 1].hips[1]) * fps) / r;
      const acc = Math.abs(v2 - v1) * fps;
      const moved = V.len(V.sub(p.hips, poses[i - 1].hips)) * fps / r;
      if (acc > HIPS_ACC * Math.max(1, 1 / r) || moved > HIPS_TELEPORT) {
        counts.hips++;
        items.push({ kind: 'hips', frame: i, at: label(i), bone: 'Hips', value: Math.max(acc / HIPS_ACC, moved / HIPS_TELEPORT) });
      }
    }
  });
  // spike: the bone goes somewhere for one frame and comes back (jitter, a pop).
  // stutter: one big step between frames that barely move — a layer that is not interpolated
  // (keys or a solver stepping at a lower rate); very visible in slow motion.
  for (const n in steps) {
    const s = steps[n];
    for (let i = 1; i < s.length; i++) {
      if (s[i] === undefined || s[i] < 3) continue;
      const nb = [];
      for (let j = i - 3; j <= i + 3; j++) if (j !== i && s[j] !== undefined) nb.push(s[j]);
      nb.sort((a, b) => a - b);
      const med = nb.length ? nb[Math.floor(nb.length / 2)] : 0;
      if (s[i] <= 4 * med) continue;
      const next = poses[i + 1] && poses[i + 1].q[n];
      const back = next && s[i + 1] !== undefined && Q.angle(poses[i - 1].q[n], next) * DEG < 0.5 * (s[i] + s[i + 1]);
      const kind = back ? 'spike' : 'stutter';
      counts[kind]++;
      items.push({ kind, frame: i, at: label(i), bone: n, value: s[i] });
    }
  }
  const scale = { limits: 1, speed: 1 / 100, spike: 1, stutter: 0.5, quat: 1000, hips: 10 };
  items.sort((a, b) => b.value * scale[b.kind] - a.value * scale[a.kind]);
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  return { ok: total === 0, total, counts, worst: items.slice(0, keep) };
}

/** Throw (with the worst items) unless the track is clean: use it right before rendering. */
export function assertTrack(rig, poses, opts = {}) {
  const r = checkTrack(rig, poses, opts);
  if (!r.ok) {
    const lines = r.worst.slice(0, 10).map((w) => `  ${w.kind} ${w.bone} @${w.at}: ${w.value.toFixed(2)}`);
    const err = new Error(`movimiento inválido: ${r.total} problemas ${JSON.stringify(r.counts)}\n${lines.join('\n')}`);
    err.report = r;
    throw err;
  }
  return r;
}

// ---------------------------------------------------------------------------------------------
// face

const LIP_CLOSERS = ['mouthPressLeft', 'mouthPressRight', 'mouthRollLower', 'mouthPucker', 'mouthFunnel'];
export const FACE_LIMITS = { jaw_open: [0, 25], eye_yaw: [-12, 12], eye_pitch: [-10, 10] };

/**
 * Mix facial layers [{values, weight}] (values as presets/face_expressions.json resolves
 * them: morph weights 0..1, jaw_open/eye_* in degrees). Rules:
 *  - morphs add up and are clamped to 0..1; jaw and eyes add up and stay in their ranges;
 *  - lip-closing morphs fade out as the jaw opens past 8 deg (pressed lips on an open jaw
 *    read as a stretched, toothy mouth);
 *  - maxJaw caps the opening (a shout in a fight rarely needs more than ~18 deg).
 */
export function faceMix(layers, { maxJaw = 25 } = {}) {
  const out = {};
  for (const { values, weight = 1 } of layers) {
    for (const k in values) out[k] = (out[k] || 0) + values[k] * weight;
  }
  for (const k in out) {
    const lim = FACE_LIMITS[k];
    out[k] = lim ? Math.min(lim[1], Math.max(lim[0], out[k])) : Math.min(1, Math.max(0, out[k]));
  }
  if (out.jaw_open !== undefined) out.jaw_open = Math.min(out.jaw_open, maxJaw);
  const jaw = out.jaw_open || 0;
  const fade = 1 - smootherstep((jaw - 8) / 10);
  for (const k of LIP_CLOSERS) if (out[k]) out[k] *= fade;
  return out;
}

/** Smooths facial values over time: morphs move at most `morphRate`/s, jaw `jawRate` deg/s. */
export class FaceAnimator {
  constructor({ morphRate = 6, jawRate = 220, eyeRate = 400 } = {}) {
    this.rates = { morph: morphRate, jaw: jawRate, eye: eyeRate };
    this.cur = {};
  }

  update(target, dt) {
    const keys = new Set([...Object.keys(this.cur), ...Object.keys(target)]);
    for (const k of keys) {
      const to = target[k] || 0;
      const from = this.cur[k] ?? to;
      const rate = k === 'jaw_open' ? this.rates.jaw : k.startsWith('eye_') ? this.rates.eye : this.rates.morph;
      const step = rate * dt;
      this.cur[k] = from + Math.max(-step, Math.min(step, to - from));
    }
    return { ...this.cur };
  }
}

/**
 * Set facial values on a three.js character: every mesh by its OWN morphTargetDictionary
 * (the face is split in several meshes and each has a different list and order of morphs),
 * Jaw and eyes through their joint-limit axes. `rest` = {Jaw: quat, LeftEye: quat, ...} as
 * loaded. Morphs not named in values are set to 0 when reset is true.
 */
export function applyFace(root, values, { rest = {}, reset = true } = {}) {
  root.traverse((o) => {
    const dict = o.morphTargetDictionary;
    if (!dict || !o.morphTargetInfluences) return;
    for (const name in dict) {
      const v = values[name];
      if (v !== undefined) o.morphTargetInfluences[dict[name]] = Math.min(1, Math.max(0, v));
      else if (reset) o.morphTargetInfluences[dict[name]] = 0;
    }
  });
  const set = (name, flex, abd) => {
    const bone = root.getObjectByName && root.getObjectByName(name);
    if (!bone) return;
    const e = bone.userData && bone.userData.joint_limit;
    const r = rest[name] || [bone.quaternion.x, bone.quaternion.y, bone.quaternion.z, bone.quaternion.w];
    const delta = e ? compose(e, flex, abd, 0) : ID;
    const q = Q.norm(Q.mul(r, delta));
    bone.quaternion.set(q[0], q[1], q[2], q[3]);
  };
  if (values.jaw_open !== undefined) set('Jaw', Math.min(25, Math.max(0, values.jaw_open)), 0);
  if (values.eye_yaw !== undefined || values.eye_pitch !== undefined) {
    // face presets: eye_pitch > 0 looks up, eye_yaw > 0 looks to the character's left
    // (skills/face); limits: flex > 0 looks down, abd > 0 looks to the left
    for (const e of ['LeftEye', 'RightEye']) set(e, -(values.eye_pitch || 0), values.eye_yaw || 0);
  }
}
