// node --test tests/motion_runtime.test.mjs   (MOTION_GLB=<generator GLB> adds the arm tests)
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {
  Q, V, Rig, sampleClip, MotionPlayer, faceMix, FaceAnimator, limitSpeed, checkTrack, segSegDist,
  findContacts, separateTimeline, solveTwoHandGrip, GripSolver, checkPose, weaponFromHand, alignPair,
  plantFoot, drawWeapon, blendBones, solveArm, stackLayers, bonesOf, envelope, warpTime, SpeedLimiter,
  smoothTrack, checkBody, FootPlanter, weaponPath,
} from '../tools/motion_runtime.mjs';

const near = (a, b, eps = 1e-6) => assert.ok(Math.abs(a - b) < eps, `${a} != ${b}`);

// a blocky humanoid with identity rest rotations (for capsules and contacts)
function toyRig() {
  const T = {
    Hips: [0, 1, 0], Spine: [0, 0.1, 0], Chest: [0, 0.15, 0], UpperChest: [0, 0.15, 0], Neck: [0, 0.12, 0], Head: [0, 0.1, 0],
  };
  const parent = { Hips: null, Spine: 'Hips', Chest: 'Spine', UpperChest: 'Chest', Neck: 'UpperChest', Head: 'Neck' };
  for (const [s, x] of [['Left', 1], ['Right', -1]]) {
    Object.assign(T, {
      [`${s}UpperLeg`]: [0.1 * x, -0.05, 0], [`${s}LowerLeg`]: [0, -0.45, 0], [`${s}Foot`]: [0, -0.42, 0], [`${s}Toes`]: [0, -0.05, 0.12],
      [`${s}Shoulder`]: [0.05 * x, 0.1, 0], [`${s}UpperArm`]: [0.12 * x, 0, 0], [`${s}LowerArm`]: [0.28 * x, 0, 0], [`${s}Hand`]: [0.25 * x, 0, 0],
      [`${s}MiddleProximal`]: [0.09 * x, 0, 0],
    });
    Object.assign(parent, {
      [`${s}UpperLeg`]: 'Hips', [`${s}LowerLeg`]: `${s}UpperLeg`, [`${s}Foot`]: `${s}LowerLeg`, [`${s}Toes`]: `${s}Foot`,
      [`${s}Shoulder`]: 'UpperChest', [`${s}UpperArm`]: `${s}Shoulder`, [`${s}LowerArm`]: `${s}UpperArm`, [`${s}Hand`]: `${s}LowerArm`,
      [`${s}MiddleProximal`]: `${s}Hand`,
    });
  }
  const names = Object.keys(T);
  return new Rig({ names, parent, restT: T, restQ: Object.fromEntries(names.map((n) => [n, [0, 0, 0, 1]])) });
}

function clip(frames, { loop = false, fps = 60, advance = 0 } = {}) {
  return { fps, loop, en_sitio: false, avance_m: advance, frames };
}

test('quaternion kit', () => {
  const q = Q.axisAngle([0, 1, 0], Math.PI / 2);
  const v = Q.rotate(q, [0, 0, 1]);
  near(v[0], 1);
  near(Q.angle(q, Q.slerp(q, Q.axisAngle([0, 1, 0], 0), 0)), 0, 1e-6);
  const r = alignPair([1, 0, 0], [0, 1, 0], [0, 0, 1], [0, 1, 0]);
  const a = Q.rotate(r, [1, 0, 0]);
  near(a[2], 1);
  near(segSegDist([0, 0, 0], [1, 0, 0], [0.5, 1, -1], [0.5, 1, 1]), 1);
});

test('sampleClip slerps between frames and loops forward', () => {
  const f = (deg, z) => ({ hips: [0, 1, z], q: { Spine: Q.axisAngle([1, 0, 0], (deg * Math.PI) / 180) } });
  const c = clip([f(0, 0), f(10, 0.1)], { loop: true, advance: 0.2 });
  const p = sampleClip(c, 0.5 / 60);
  near(Q.angle(p.q.Spine, Q.axisAngle([1, 0, 0], (5 * Math.PI) / 180)), 0, 1e-6);
  near(p.hips[2], 0.05);
  const later = sampleClip(c, 2 / 60); // one full cycle later
  near(later.hips[2], 0.2);
});

test('MotionPlayer switches clips without a pop', () => {
  const pose = (deg) => ({ hips: [0, 1, 0], q: { Hips: [0, 0, 0, 1], Spine: Q.axisAngle([1, 0, 0], (deg * Math.PI) / 180) } });
  const a = clip(Array.from({ length: 30 }, () => pose(0)));
  const b = clip(Array.from({ length: 30 }, () => pose(40)));
  const pl = new MotionPlayer({ blend: 0.3 });
  pl.play(a);
  let prev = pl.update(1 / 60);
  for (let i = 0; i < 10; i++) prev = pl.update(1 / 60);
  pl.play(b, { at: 0 });
  let maxStep = 0;
  for (let i = 0; i < 30; i++) {
    const p = pl.update(1 / 60);
    maxStep = Math.max(maxStep, (Q.angle(prev.q.Spine, p.q.Spine) * 180) / Math.PI);
    prev = p;
  }
  assert.ok(maxStep < 6, `step ${maxStep}`); // 40 deg spread over the blend, not in one frame
  near((Q.angle(prev.q.Spine, pose(40).q.Spine) * 180) / Math.PI, 0, 0.5);
});

test('faceMix clamps, caps the jaw and opens pressed lips', () => {
  const m = faceMix([{ values: { mouthPressLeft: 0.9, jaw_open: 20, browDownLeft: 0.8 } }, { values: { browDownLeft: 0.8, jaw_open: 15 } }], { maxJaw: 18 });
  near(m.jaw_open, 18);
  near(m.browDownLeft, 1);
  assert.ok(m.mouthPressLeft < 0.1);
  const fa = new FaceAnimator({ jawRate: 120 });
  fa.update({ jaw_open: 0 }, 1 / 60);
  const v = fa.update({ jaw_open: 20 }, 1 / 60);
  near(v.jaw_open, 2);
});

test('limitSpeed and checkTrack catch spikes', () => {
  const p = (deg) => ({ hips: [0, 1, 0], q: { LeftUpperArm: Q.axisAngle([1, 0, 0], (deg * Math.PI) / 180) } });
  const filtered = limitSpeed(p(0), p(60), 1 / 60);
  near((Q.angle(filtered.q.LeftUpperArm, p(0).q.LeftUpperArm) * 180) / Math.PI, 15, 1e-3);
  const rig = toyRig();
  const track = [0, 1, 2, 3, 30, 4, 5, 6, 7].map(p);
  const r = checkTrack(rig, track, { fps: 60 });
  assert.ok(r.counts.spike >= 1 && r.counts.speed >= 1);
  assert.equal(checkTrack(rig, [0, 1, 2, 3, 4].map(p)).ok, true);
  // a held layer in slow motion: steps 0,0,0,6,0,0,0 is a stutter, not a spike
  const held = [0, 0, 0, 0, 6, 6, 6, 6].map(p);
  const h = checkTrack(rig, held, { fps: 60, rate: () => 0.25 });
  assert.equal(h.counts.stutter, 1);
  assert.equal(h.counts.spike, 0);
  // speeds count in story time: 1 deg per shown frame at 4x slow motion is 240 deg/s
  const slow = checkTrack(rig, [0, 1, 2, 3, 4, 5].map((d) => p(d * 4)), { fps: 60, rate: () => 0.25 });
  assert.equal(slow.counts.speed, 5);
  // a fast start from rest is neither a spike nor a stutter
  assert.equal(checkTrack(rig, [0, 0, 0, 0, 4, 8, 12, 16].map(p)).counts.stutter, 0);
  // hips: a real jump arc passes, a teleport does not
  const arc = Array.from({ length: 40 }, (_, i) => ({ hips: [0, 1 + 3 * (i / 60) - 4.9 * (i / 60) ** 2, 0], q: {} }));
  assert.equal(checkTrack(rig, arc).counts.hips, 0);
  arc[20].hips = [0, arc[20].hips[1] + 0.15, 0];
  assert.ok(checkTrack(rig, arc).counts.hips >= 1);
});

test('contacts push overlapping characters apart, smoothly', () => {
  const rig = toyRig();
  const rest = { hips: [0, 1, 0], q: {} };
  const at = (x) => ({ pos: [x, 0, 0], yaw: 0 });
  const frames = Array.from({ length: 60 }, (_, i) => [
    { id: 'A', rig, pose: rest, xf: at(0) },
    { id: 'B', rig, pose: rest, xf: at(i >= 20 && i < 40 ? 0.3 : 2.0) },
  ]);
  assert.ok(findContacts(frames[30]).length > 0);
  assert.equal(findContacts(frames[0]).length, 0);
  const { offsets } = separateTimeline(frames, { fps: 60, maxSpeed: 0.6 });
  for (let i = 20; i < 40; i++) {
    const moved = frames[i].map((c) => ({ ...c, xf: { ...c.xf, pos: V.add(c.xf.pos, offsets[i][c.id]) } }));
    assert.equal(findContacts(moved).length, 0, `frame ${i}`);
  }
  for (let i = 1; i < 60; i++) {
    const d = V.len(V.sub(offsets[i].B, offsets[i - 1].B));
    assert.ok(d <= 0.6 / 60 * Math.SQRT2 + 1e-9, `jump ${d} at ${i}`);
  }
  // a wanted hit is left alone
  assert.equal(findContacts(frames[30], { exempt: [{ a: 'A', b: 'B' }] }).length, 0);
});

test('layers: groups, replace and add, envelopes and time warp', () => {
  const rig = toyRig();
  assert.deepEqual(bonesOf(rig, 'armL'), ['LeftShoulder', 'LeftUpperArm', 'LeftLowerArm', 'LeftHand']);
  assert.ok(bonesOf(rig, 'legs').includes('Hips') && !bonesOf(rig, 'legs').includes('LeftHand'));
  const yaw = (d) => Q.axisAngle([0, 1, 0], (d * Math.PI) / 180);
  const base = { hips: [0, 1, 0], q: { Spine: yaw(10), LeftUpperArm: yaw(5) } };
  const layer = { q: { Spine: yaw(30), LeftUpperArm: yaw(40) } };
  // replace: the layer's rotation, only on its bones
  const r = stackLayers(rig, base, [{ pose: layer, bones: ['LeftUpperArm'] }]);
  near(Q.angle(r.q.LeftUpperArm, yaw(40)), 0);
  near(Q.angle(r.q.Spine, yaw(10)), 0);
  // add: what the layer moves from its ref goes on top of the base (10 + (30 - 20))
  const a = stackLayers(rig, base, [{ pose: layer, ref: { q: { Spine: yaw(20) } }, bones: ['Spine'], mode: 'add', weight: 1 }]);
  near(Q.angle(a.q.Spine, yaw(20)), 0, 1e-6);
  // half weight goes halfway
  const h = stackLayers(rig, base, [{ pose: layer, bones: ['Spine'], weight: 0.5 }]);
  near(Q.angle(h.q.Spine, yaw(20)), 0, 1e-6);
  assert.deepEqual(r.hips, base.hips);
  // envelope: 0 outside, 1 inside, eased edges
  assert.equal(envelope(0.9, 1, 2), 0);
  assert.equal(envelope(1.5, 1, 2), 1);
  assert.ok(envelope(1.1, 1, 2, 0.2) > 0 && envelope(1.1, 1, 2, 0.2) < 1);
  assert.equal(envelope(2.3, 1, 2, 0.2, 0.2), 0);
  // warpTime: the layer event lands on the base event
  near(warpTime(1.0, [[1.0, 0.4], [2.0, 1.4]]), 0.4);
  near(warpTime(1.5, [[1.0, 0.4], [2.0, 1.4]]), 0.9);
});

test('weapon keys: a swing through a middle key does not stop there', () => {
  const k = (t, x, ease) => ({ t, pos: [x, 0, 0], axis: [0, 1, 0], edge: [0, 0, 1], ease });
  const keys = [k(0, 0), k(1, 1, 'in'), k(2, 2, 'out')];
  const v = (t) => (weaponPath(keys, t + 1e-3).pos[0] - weaponPath(keys, t - 1e-3).pos[0]) / 2e-3;
  near(v(1), 2, 0.01); // full speed through the middle key
  near(v(0.001), 0, 0.01);
  near(v(1.999), 0, 0.01);
});

test('SpeedLimiter and smoothTrack turn a step into an eased move', () => {
  const rig = toyRig();
  const yaw = (d) => Q.axisAngle([0, 1, 0], (d * Math.PI) / 180);
  // a layer that jumps 60 deg in one frame
  const raw = [];
  for (let i = 0; i < 60; i++) raw.push({ hips: [0, 1, 0], q: { LeftUpperArm: yaw(i < 20 ? 0 : 60) } });
  const before = checkTrack(rig, raw, { fps: 60 });
  assert.ok(before.counts.speed > 0);
  const lim = new SpeedLimiter(rig, ['LeftUpperArm'], { fps: 60 });
  const on = raw.map((p) => lim.apply(p));
  assert.equal(checkTrack(rig, on, { fps: 60 }).counts.speed, 0);
  near(Q.angle(on[59].q.LeftUpperArm, yaw(60)), 0, 1e-6); // gets there, no overshoot
  const off = smoothTrack(rig, raw, ['LeftUpperArm'], { fps: 60 });
  const rep = checkTrack(rig, off, { fps: 60 });
  assert.equal(rep.counts.speed + rep.counts.stutter + rep.counts.spike, 0, JSON.stringify(rep.worst.slice(0, 3)));
  near(Q.angle(off[59].q.LeftUpperArm, yaw(60)), 0, 1e-6);
  near(Q.angle(off[0].q.LeftUpperArm, yaw(0)), 0, 1e-6);
});

const GLB = process.env.MOTION_GLB;
test('two-hand katana grips stay inside the limits', { skip: !GLB && 'MOTION_GLB sin definir' }, () => {
  const buf = fs.readFileSync(GLB);
  const rig = Rig.fromGltfJson(JSON.parse(buf.subarray(20, 20 + buf.readUInt32LE(12)).toString()));
  const pose = { hips: rig.restT.Hips.slice(), q: {} };
  const h = rig.height / 1.69;
  const chudan = { pos: [0, 1.02 * h, 0.3 * h], axis: V.unit([0, 0.6, 0.8]), edge: V.unit([0, -0.8, 0.6]) };
  const jodan = { pos: [0, 1.78 * h, 0.25 * h], axis: V.unit([0, 0.7, -0.7]), edge: V.unit([0, 0.7, 0.7]) };
  for (const w of [chudan, jodan]) {
    const r = solveTwoHandGrip(rig, pose, w);
    assert.equal(checkPose(rig, r.pose).length, 0);
    assert.ok(r.report.Right.posErr < 0.01 && r.report.Right.rotErr < 5, JSON.stringify(r.report));
    assert.ok(r.report.Left.posErr < 0.02, JSON.stringify(r.report));
    const real = weaponFromHand(rig, r.pose, 'Right');
    assert.ok(V.len(V.sub(real.pos, w.pos)) < 0.01);
  }
  // a guard-to-guard move solved frame by frame: no limits, no speed jumps
  const gs = new GripSolver(rig);
  const poses = [];
  for (let i = 0; i <= 30; i++) {
    const u = i / 30;
    const w = { pos: V.lerp(chudan.pos, jodan.pos, u), axis: V.unit(V.lerp(chudan.axis, jodan.axis, u)), edge: V.unit(V.lerp(chudan.edge, jodan.edge, u)) };
    poses.push(gs.solve(pose, w).pose);
  }
  const rep = checkTrack(rig, poses, { fps: 60 });
  assert.equal(rep.counts.limits + rep.counts.speed, 0, JSON.stringify(rep.worst.slice(0, 3)));
});

test('planted feet keep the ankle inside its limits (heel rises when it must)', { skip: !GLB && 'MOTION_GLB sin definir' }, () => {
  const buf = fs.readFileSync(GLB);
  const rig = Rig.fromGltfJson(JSON.parse(buf.subarray(20, 20 + buf.readUInt32LE(12)).toString()));
  const P = rig.restP;
  const rest = { hips: rig.restT.Hips.slice(), q: {} };
  const low = (dy, dz) => ({ hips: V.add(rig.restT.Hips, [0, dy, dz]), q: {} });
  const cases = [
    ['standing', rest, 'Left', { ball: P.LeftToes }, 0],
    ['foot turned out', rest, 'Right', { ball: P.RightToes, yaw: -35 }, 0],
    ['deep crouch', low(-0.3, 0), 'Left', { ball: P.LeftToes }, 10],
    ['rear leg of a lunge', low(-0.25, 0.25), 'Right', { ball: V.add(P.RightToes, [0, 0, -0.3]) }, 20],
  ];
  for (const [name, pose, side, tgt, minHeel] of cases) {
    const r = plantFoot(rig, pose, side, tgt);
    assert.ok(r.report.posErr < 0.003 && r.report.excess < 1, `${name}: ${JSON.stringify(r.report)}`);
    assert.ok(r.heel >= minHeel, `${name}: heel ${r.heel}`);
    const bad = checkPose(rig, r.pose);
    assert.equal(bad.length, 0, `${name}: ${JSON.stringify(bad)}`);
    // a flat foot here would break the ankle
    if (minHeel) assert.ok(plantFoot(rig, pose, side, { ...tgt, heel: 0 }).report.excess > 10);
  }
});

test('drawing a katana from the left hip reaches the handle inside the limits', { skip: !GLB && 'MOTION_GLB sin definir' }, () => {
  const buf = fs.readFileSync(GLB);
  const rig = Rig.fromGltfJson(JSON.parse(buf.subarray(20, 20 + buf.readUInt32LE(12)).toString()));
  const h = rig.height / 1.69;
  const pose = { hips: rig.restT.Hips.slice(), q: {} };
  const hip = rig.restP.LeftUpperLeg;
  const scabbard = { mouth: V.add(hip, [0.06 * h, 0.06 * h, 0.12 * h]), axis: V.unit([0.15, -0.35, -0.92]), edge: V.unit([0, -0.93, 0.35]) };
  const chudan = { pos: [0, 1.02 * h, 0.3 * h], axis: V.unit([0, 0.6, 0.8]), edge: V.unit([0, -0.8, 0.6]) };
  const gs = new GripSolver(rig, { caps: { arm: 1400, hand: 2200 } });
  const N = 36;
  const B = 15;
  const poses = [];
  let elbow;
  let worst = 0;
  for (let i = 0; i <= N + B; i++) {
    const w = drawWeapon(scabbard, chudan, 0.72 * h, Math.min(1, i / N));
    const one = gs.solve(pose, w, { oneHand: true });
    worst = Math.max(worst, one.report.Right.posErr);
    const left = solveArm(rig, one.pose, 'Left', { pos: w.mouth }, elbow ? { elbowHint: elbow, maxSwivelStep: 15 } : {});
    elbow = left.elbow;
    let p = left.pose;
    if (i > N) p = blendBones(p, new GripSolver(rig).solve(one.pose, w).pose, ['LeftShoulder', 'LeftUpperArm', 'LeftLowerArm', 'LeftHand'], (i - N) / B, rig);
    poses.push(p);
  }
  assert.ok(worst < 0.05, `grip ${worst}`);
  const end = drawWeapon(scabbard, chudan, 0.72 * h, 1);
  assert.ok(V.len(V.sub(end.pos, chudan.pos)) < 1e-6);
  const rep = checkTrack(rig, poses, { fps: 60, caps: { hand: 2200, arm: 1400, leg: 900, spine: 500 } });
  assert.equal(rep.counts.limits + rep.counts.spike, 0, JSON.stringify(rep.worst.slice(0, 3)));
});

test('checkBody: crossed forearms are caught, a guard is not', { skip: !GLB && 'MOTION_GLB sin definir' }, () => {
  const buf = fs.readFileSync(GLB);
  const rig = Rig.fromGltfJson(JSON.parse(buf.subarray(20, 20 + buf.readUInt32LE(12)).toString()));
  const h = rig.height / 1.69;
  const rest = { hips: rig.restT.Hips.slice(), q: {} };
  assert.equal(checkBody(rig, rest).length, 0);
  const chudan = { pos: [0, 1.02 * h, 0.3 * h], axis: V.unit([0, 0.6, 0.8]), edge: V.unit([0, -0.8, 0.6]) };
  assert.equal(checkBody(rig, solveTwoHandGrip(rig, rest, chudan).pose).length, 0);
  // each hand on the other side, forearms over each other (character's left is +X)
  let p = solveArm(rig, rest, 'Right', { pos: [0.16 * h, 1.2 * h, 0.3 * h] }).pose;
  p = solveArm(rig, p, 'Left', { pos: [-0.16 * h, 1.24 * h, 0.32 * h] }).pose;
  assert.ok(checkBody(rig, p).some((x) => x.kind === 'arms_crossed'));
});

test('FootPlanter keeps a planted leg still between frames', { skip: !GLB && 'MOTION_GLB sin definir' }, () => {
  const buf = fs.readFileSync(GLB);
  const rig = Rig.fromGltfJson(JSON.parse(buf.subarray(20, 20 + buf.readUInt32LE(12)).toString()));
  const ball = V.add(rig.restP.RightToes, [0, 0, -0.3]);
  // the rear leg of a lunge while the hips sink, with a little capture noise
  const hipsAt = (i) => V.add(rig.restT.Hips, [0.004 * Math.sin(i * 2.3), -0.25 * Math.min(1, i / 40), 0.25 * Math.min(1, i / 40)]);
  const free = [];
  const kept = [];
  const fp = new FootPlanter(rig, 'Right', { fps: 60 });
  for (let i = 0; i < 60; i++) {
    const pose = { hips: hipsAt(i), q: {} };
    free.push(plantFoot(rig, pose, 'Right', { ball }).pose);
    const r = fp.plant(pose, { ball });
    assert.ok(r.report.posErr < 0.01, `frame ${i}: ${JSON.stringify(r.report)}`);
    kept.push(r.pose);
  }
  const shiver = (poses) => {
    let s = 0;
    for (let i = 2; i < poses.length; i++) {
      for (const n of ['RightUpperLeg', 'RightLowerLeg', 'RightFoot']) {
        const a = Q.angle(poses[i - 1].q[n], poses[i].q[n]);
        const b = Q.angle(poses[i - 2].q[n], poses[i - 1].q[n]);
        s += Math.abs(a - b);
      }
    }
    return s;
  };
  assert.ok(shiver(kept) <= shiver(free) + 1e-9, `${shiver(kept)} > ${shiver(free)}`);
  const rep = checkTrack(rig, kept, { fps: 60 });
  assert.equal(rep.counts.limits + rep.counts.spike, 0, JSON.stringify(rep.worst.slice(0, 3)));
});
