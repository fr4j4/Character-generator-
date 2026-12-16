/**
 * Joint limits resolver for the `character-joint-limits` format (docs/joint_limits.md).
 * Dependency-free port of scripts/joint_limits.py: same math, same conventions.
 *
 * Quaternions are plain arrays [x, y, z, w] (glTF order). Angles are in degrees.
 * local rotation = rest * delta, delta = neutral * anatomical,
 * anatomical = swing * twist around axes.twist.
 */

const AXES = ['flex', 'abd', 'twist'];
const DEG = 180 / Math.PI;
const EPS_DEG = 1e-9; // excess below this is numeric noise

/** Hamilton product a*b (b is applied first). */
function qmul(a, b) {
  const [ax, ay, az, aw] = a;
  const [bx, by, bz, bw] = b;
  return [
    aw * bx + ax * bw + ay * bz - az * by,
    aw * by - ax * bz + ay * bw + az * bx,
    aw * bz + ax * by - ay * bx + az * bw,
    aw * bw - ax * bx - ay * by - az * bz,
  ];
}

function qconj(q) {
  return [-q[0], -q[1], -q[2], q[3]];
}

function qnorm(q) {
  const n = Math.hypot(q[0], q[1], q[2], q[3]);
  return n < 1e-12 ? [0, 0, 0, 1] : [q[0] / n, q[1] / n, q[2] / n, q[3] / n];
}

function dot3(a, b) {
  return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}

function unit(v) {
  const n = Math.hypot(v[0], v[1], v[2]);
  return n > 1e-12 ? [v[0] / n, v[1] / n, v[2] / n] : [v[0], v[1], v[2]];
}

/** Rotation of `angle` radians around `axis` (any length). */
function axisAngle(axis, angle) {
  const n = Math.hypot(axis[0], axis[1], axis[2]);
  if (n < 1e-12) return [0, 0, 0, 1];
  const s = Math.sin(angle / 2) / n;
  return [axis[0] * s, axis[1] * s, axis[2] * s, Math.cos(angle / 2)];
}

/** Rotation vector (axis * angle, radians) of the shortest rotation equal to q. */
function toRotvec(q) {
  q = qnorm(q);
  if (q[3] < 0) q = [-q[0], -q[1], -q[2], -q[3]];
  const n = Math.hypot(q[0], q[1], q[2]);
  if (n < 1e-12) return [2 * q[0], 2 * q[1], 2 * q[2]];
  const k = (2 * Math.atan2(n, q[3])) / n;
  return [q[0] * k, q[1] * k, q[2] * k];
}

function frame(entry) {
  const ax = entry.axes;
  return {
    flex: unit(ax.flex),
    abd: unit(ax.abd),
    twist: unit(ax.twist),
    neutral: qnorm(entry.neutral || [0, 0, 0, 1]),
  };
}

/**
 * Anatomical angles of a local delta quaternion.
 * @param {object} entry Table entry for one bone (not a free joint).
 * @param {number[]} delta Quaternion [x, y, z, w] = rest^-1 * local.
 * @returns {number[]} [flex, abd, twist] in degrees.
 */
export function decompose(entry, delta) {
  const f = frame(entry);
  let anat = qnorm(qmul(qconj(f.neutral), qnorm(delta)));
  if (anat[3] < 0) anat = [-anat[0], -anat[1], -anat[2], -anat[3]];
  const p = dot3(anat, f.twist);
  const twistAngle = 2 * Math.atan2(p, anat[3]);
  const swing = qmul(anat, qconj(axisAngle(f.twist, twistAngle)));
  const rv = toRotvec(swing);
  return [dot3(rv, f.flex) * DEG, dot3(rv, f.abd) * DEG, twistAngle * DEG];
}

/**
 * Local delta quaternion for anatomical angles: neutral * swing * twist.
 * @param {object} entry Table entry for one bone.
 * @param {number} flex Degrees.
 * @param {number} abd Degrees.
 * @param {number} twist Degrees.
 * @returns {number[]} Quaternion [x, y, z, w].
 */
export function compose(entry, flex, abd, twist) {
  const f = frame(entry);
  const a = (flex / DEG), b = (abd / DEG);
  const rv = [0, 1, 2].map((i) => a * f.flex[i] + b * f.abd[i]);
  const n = Math.hypot(rv[0], rv[1], rv[2]);
  const swing = axisAngle(rv, n);
  const tw = axisAngle(f.twist, twist / DEG);
  return qnorm(qmul(f.neutral, qmul(swing, tw)));
}

function clampInterval(x, lo, hi) {
  return Math.min(Math.max(x, lo), hi);
}

/**
 * Clamp anatomical angles: twist to its interval, (flex, abd) to a per-quadrant
 * ellipse with radial projection; a zero semi-axis forces that component to 0.
 * @param {object} entry Table entry.
 * @param {number[]} angles [flex, abd, twist] in degrees.
 * @returns {number[]} Clamped [flex, abd, twist].
 */
export function clampAngles(entry, [flex, abd, twist]) {
  const r = entry.range;
  twist = clampInterval(twist, r.twist[0], r.twist[1]);
  const [fLo, fHi] = r.flex;
  const [aLo, aHi] = r.abd;
  const sf = Math.max(flex >= 0 ? fHi : -fLo, 0);
  const sa = Math.max(abd >= 0 ? aHi : -aLo, 0);
  if (sf === 0 || sa === 0) {
    flex = sf === 0 ? 0 : clampInterval(flex, fLo, fHi);
    abd = sa === 0 ? 0 : clampInterval(abd, aLo, aHi);
  } else {
    const q = (flex / sf) ** 2 + (abd / sa) ** 2;
    if (q > 1) {
      const k = 1 / Math.sqrt(q);
      flex *= k;
      abd *= k;
    }
  }
  return [flex, abd, twist];
}

/**
 * Clamp a local delta quaternion to a bone's limits.
 * @param {object} entry Table entry (`{free: true}` passes through).
 * @param {number[]} delta Quaternion [x, y, z, w] = rest^-1 * local.
 * @returns {{delta: number[], info: {angles: object, clamped: object, axes_excess: object,
 *   excess: number, free: boolean}}} `excess` is the largest per-axis excess in degrees.
 */
export function clamp(entry, delta) {
  delta = qnorm(delta);
  if (entry.free) {
    const zero = () => ({ flex: 0, abd: 0, twist: 0 });
    return { delta, info: { angles: zero(), clamped: zero(), axes_excess: zero(), excess: 0, free: true } };
  }
  const angles = decompose(entry, delta);
  const clamped = clampAngles(entry, angles);
  const obj = (v) => Object.fromEntries(AXES.map((k, i) => [k, v[i]]));
  const excess = angles.map((a, i) => (Math.abs(a - clamped[i]) > EPS_DEG ? Math.abs(a - clamped[i]) : 0));
  const max = Math.max(...excess);
  const info = { angles: obj(angles), clamped: obj(clamped), axes_excess: obj(excess), excess: max, free: false };
  return { delta: max === 0 ? delta : compose(entry, ...clamped), info };
}

function toArray(q) {
  return Array.isArray(q) ? q : [q.x, q.y, q.z, q.w];
}

/**
 * Clamp a three.js-like bone in place. Uses only duck typing: `bone.quaternion`
 * (x, y, z, w and set(x, y, z, w)) and `bone.userData.joint_limit`.
 * Bones without a limit entry are left alone.
 * @param {{quaternion: object, userData: object}} bone
 * @param {object|number[]} restQuaternion Rest rotation (quaternion object or [x, y, z, w]).
 * @returns {object|null} The info object of `clamp`, or null when the bone has no entry.
 */
export function clampBone(bone, restQuaternion) {
  const entry = bone.userData && bone.userData.joint_limit;
  if (!entry) return null;
  const rest = qnorm(toArray(restQuaternion));
  const q = qnorm(toArray(bone.quaternion));
  const { delta, info } = clamp(entry, qmul(qconj(rest), q));
  if (info.excess > 0) {
    let out = qnorm(qmul(rest, delta));
    if (out[0] * q[0] + out[1] * q[1] + out[2] * q[2] + out[3] * q[3] < 0) out = out.map((v) => -v);
    bone.quaternion.set(out[0], out[1], out[2], out[3]);
  }
  return info;
}

/**
 * The limits table that GLTFLoader leaves in the scene's userData.
 * @param {{scene: {userData: object}}} gltf
 * @returns {object|undefined} Header plus `joints`, or undefined when absent.
 */
export function limitsFromGltf(gltf) {
  return gltf && gltf.scene && gltf.scene.userData ? gltf.scene.userData.joint_limits : undefined;
}
