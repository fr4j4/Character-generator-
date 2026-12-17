// Mezcla por capas de ejemplo: desenvainar corriendo, frenar y cortar.
//
//   node examples/Movimiento/mezclas/desenvainar_corriendo.mjs --glb personaje.glb --clips <carpeta horneada> --out salida.json
//       [--rival rival.json [--rival-glb otro.glb --rival-clips <carpeta horneada para ese personaje>]]
//
// Piernas, cadera y torso salen de dos clips capturados (correr_arma_baja y frenado_brusco_arma_baja
// de combate.json). Encima:
//   - brazos: desenvaine que empieza en un apoyo del pie izquierdo, katana a dos manos y un corte
//     diagonal mientras frena (GripSolver; trayectoria del arma guardada respecto del pecho);
//   - columna: giro sumado para cargar y soltar el corte;
//   - dedos: agarre;
//   - vaina en la cadera izquierda, que la mano libre tira hacia atrás al desenvainar.
// La salida es un clip con frames {hips, q} y "props" (katana y vaina) para tools/motion_props.py.
// Con --rival sale también el rival: espera en guardia frente a ella y, cuando la hoja le cruza el
// cuerpo, entra una caída capturada (caer_rodillas_desplomarse), ya puesto en el lugar del encuentro.
import fs from 'node:fs';
import path from 'node:path';
import {
  Rig, V, Q, sampleClip, MotionPlayer, GripSolver, drawWeapon, solveArm, blendBones, stackLayers, bonesOf,
  envelope, footStrikes, toBoneSpace, fromBoneSpace, weaponPath, fingerCurl, FINGER_POSES, checkTrack, checkBody,
  weaponFromHand, clonePose, smoothTrack,
} from '../../../tools/motion_runtime.mjs';

const args = Object.fromEntries(process.argv.slice(2).reduce((a, x, i, all) => (x.startsWith('--') ? [...a, [x.slice(2), all[i + 1]]] : a), []));
const buf = fs.readFileSync(args.glb);
const rig = Rig.fromGltfJson(JSON.parse(buf.subarray(20, 20 + buf.readUInt32LE(12)).toString()));
const load = (id) => JSON.parse(fs.readFileSync(path.join(args.clips, `${id}.json`), 'utf8'));
const run = load('correr_arma_baja');
const stop = load('frenado_brusco_arma_baja');
const fps = 60;
const h = rig.height / 1.69;
const BLADE = 0.72 * h;

// --- timing (s): the hand takes the handle on a left foot strike of the run ---------------------
const strikes = footStrikes(run).L.flatMap((t) => [t, t + run.frames.length / run.fps, t + (2 * run.frames.length) / run.fps]);
const T_GRAB = strikes.find((t) => t >= 0.35);
const T_DRAWN = T_GRAB + 0.75; // tip out and in guard
const T_JOIN = T_DRAWN + 0.25; // left hand on the handle
const T_STOP = 1.9; // start braking
const T_RAISE = T_STOP + 0.35;
const T_CUT = T_RAISE + 0.3; // furikaburi -> diagonal cut (0.24 s through a forward middle key)
const T_CUT_MID = T_CUT + 0.11;
const T_HIT = T_CUT_MID + 0.04; // the blade crosses the rival: his fall starts a beat later
const T_CUT_END = T_CUT + 0.24;
const T_BACK = T_CUT_END + 0.6;
const T_END = T_BACK + 0.5;

// --- weapon frames, in the space of the bone that carries them (taken from the rest pose) --------
const rest = { hips: rig.restT.Hips.slice(), q: {} };
const hip = rig.restP.LeftUpperLeg;
const scabbardHips = toBoneSpace(rig, rest, 'Hips', {
  mouth: V.add(hip, [0.06 * h, 0.06 * h, 0.12 * h]), axis: V.unit([0.15, -0.35, -0.92]), edge: V.unit([0, -0.93, 0.35]),
});
const chest = (w) => toBoneSpace(rig, rest, 'UpperChest', w);
const GUARD = chest({ pos: [0, 1.02 * h, 0.3 * h], axis: V.unit([0, 0.6, 0.8]), edge: V.unit([0, -0.8, 0.6]) });
// furikaburi: hands above the forehead, blade back over the head; the handle points straight back
// so the left hand (pommel) stays on the left-front of the right one and the forearms never cross
const RAISED = chest({ pos: [0.02 * h, 1.86 * h, 0.2 * h], axis: V.unit([-0.08, 0.6, -0.8]), edge: V.unit([0, 0.8, 0.6]) });
// diagonal cut from the left shoulder down to the right knee (character's right is -X)
const CUT_END = chest({ pos: [-0.12 * h, 0.86 * h, 0.34 * h], axis: V.unit([-0.5, -0.4, 0.77]), edge: V.unit([-0.25, -0.88, -0.4]) });
// the hands travel forward in an arc (out at arm's length in front of the chest), not straight
// down past the face: the cut speeds up into this key and slows down after it
const CUT_MID = chest({ pos: [-0.06 * h, 1.24 * h, 0.5 * h], axis: V.unit([-0.3, 0.45, 0.84]), edge: V.unit([-0.15, -0.85, 0.5]) });
const cutKeys = [
  { t: T_RAISE - 0.3, ...GUARD }, { t: T_CUT, ...RAISED }, { t: T_CUT_MID, ...CUT_MID, ease: 'in' }, { t: T_CUT_END, ...CUT_END, ease: 'out' },
  { t: T_CUT_END + 0.15, ...CUT_END }, { t: T_BACK, ...GUARD },
];

// --- base: run, then the captured hard stop (blended, phase-matched) ---------------------------
const player = new MotionPlayer({ blend: 0.3 });
player.play(run);
// clavicle: half the default help, the cut swings through reach and a full shrug twitches
const grip = new GripSolver(rig, { caps: { arm: 1400, hand: 2200 }, arm: { clavicle: 0.25 } });
const grip2 = new GripSolver(rig, { caps: { arm: 1400, hand: 2200 }, arm: { clavicle: 0.25 } });
const SPINE = ['Spine', 'Chest', 'UpperChest'];
const turn = (axis, deg) => ({ q: Object.fromEntries(SPINE.map((n) => [n, Q.mul(rig.restQ[n], Q.axisAngle(axis, (deg * Math.PI) / 180))])) });
const twist = (deg) => turn([0, 1, 0], deg);
const ease = (u) => { const x = Math.min(1, Math.max(0, u)); return x * x * (3 - 2 * x); };
const fingers = { R: fingerCurl(rig, 'Right', FINGER_POSES.grip), L: fingerCurl(rig, 'Left', FINGER_POSES.grip) };
const relaxedL = fingerCurl(rig, 'Left', FINGER_POSES.relaxed);

const frames = [];
const state = [];
const props = { katana: [], vaina: [] };
let leftElbow;
let stopped = false;
const N = Math.round(T_END * fps);
for (let i = 0; i <= N; i++) {
  const t = i / fps;
  if (!stopped && t >= T_STOP) {
    player.play(stop, { blend: 0.3, match: [0, 0.5] });
    stopped = true;
  }
  const base = player.update(i === 0 ? 0 : 1 / fps);
  const fk = rig.fk(base);

  // spine: load the cut (turn right), release it (turn left), back to neutral — added on the base
  const load = envelope(t, T_RAISE - 0.2, T_CUT - 0.05, 0.25, 0.08);
  const release = envelope(t, T_CUT - 0.02, T_CUT_END + 0.1, 0.12, 0.45);
  let pose = stackLayers(rig, base, [
    { pose: twist(-6), ref: rest, bones: SPINE, mode: 'add', weight: load },
    { pose: twist(9), ref: rest, bones: SPINE, mode: 'add', weight: release },
    // the cut ends low and forward: the trunk bends into it instead of the shoulders shrugging
    { pose: turn([1, 0, 0], 6), ref: rest, bones: SPINE, mode: 'add', weight: envelope(t, T_CUT, T_CUT_END + 0.15, 0.15, 0.45) },
  ]);
  const pfk = rig.fk(pose);

  // weapon in world: scabbard rides the hips, the guard and the cut ride the chest
  const scab = fromBoneSpace(rig, pose, 'Hips', scabbardHips, pfk);
  let weapon;
  let mouth = scab.mouth;
  let oneHand = true;
  if (t < T_GRAB) weapon = null;
  else if (t < T_DRAWN) {
    const guardW = fromBoneSpace(rig, pose, 'UpperChest', GUARD, pfk);
    weapon = drawWeapon(scab, guardW, BLADE, ease((t - T_GRAB) / (T_DRAWN - T_GRAB)));
    mouth = weapon.mouth;
  } else {
    weapon = fromBoneSpace(rig, pose, 'UpperChest', t < cutKeys[0].t ? GUARD : weaponPath(cutKeys, t), pfk);
    oneHand = t < T_DRAWN;
  }

  if (weapon) {
    const r = grip.solve(pose, weapon, { oneHand: true });
    pose = r.pose;
    if (t < T_DRAWN + 0.05) {
      const la = solveArm(rig, pose, 'Left', { pos: mouth }, leftElbow ? { elbowHint: leftElbow, maxSwivelStep: 15 } : {});
      leftElbow = la.elbow;
      pose = la.pose;
    } else {
      const two = grip2.solve(pose, weapon);
      pose = blendBones(pose, two.pose, bonesOf(rig, 'armL'), ease((t - T_DRAWN) / (T_JOIN - T_DRAWN)), rig);
      if (t < T_JOIN) {
        const la = solveArm(rig, pose, 'Left', { pos: mouth }, leftElbow ? { elbowHint: leftElbow, maxSwivelStep: 15 } : {});
        pose = blendBones(la.pose, pose, bonesOf(rig, 'armL'), ease((t - T_DRAWN) / (T_JOIN - T_DRAWN)), rig);
      }
    }
  } else {
    // reach for the handle: the right hand goes to it over 0.3 s, the left to the scabbard mouth
    const u = envelope(t, T_GRAB - 0.3, T_GRAB, 0.3, 0);
    const handle = drawWeapon(scab, scab, BLADE, 0);
    const rr = grip.solve(pose, handle, { oneHand: true });
    pose = blendBones(pose, rr.pose, bonesOf(rig, 'armR'), u, rig);
    const la = solveArm(rig, pose, 'Left', { pos: scab.mouth }, leftElbow ? { elbowHint: leftElbow, maxSwivelStep: 15 } : {});
    leftElbow = la.elbow;
    pose = blendBones(pose, la.pose, bonesOf(rig, 'armL'), u, rig);
  }
  // fingers: grip on the right from the grab, on the left once it joins
  pose = stackLayers(rig, pose, [
    { pose: fingers.R, bones: bonesOf(rig, 'fingersR'), weight: envelope(t, T_GRAB - 0.1, 99, 0.12, 0) },
    { pose: relaxedL, bones: bonesOf(rig, 'fingersL'), weight: 1 },
    { pose: fingers.L, bones: bonesOf(rig, 'fingersL'), weight: envelope(t, T_DRAWN, 99, T_JOIN - T_DRAWN, 0) },
  ]);

  frames.push({ hips: pose.hips, q: pose.q, contactos: base.contactos });
  state.push({ armed: !!weapon, mouth: weapon && t < T_JOIN ? mouth : null });
}

// last pass over the whole track: arms and spine ease in and out of every fast move
// (no steps between frames, no dead stops), then the props ride the final pose
const smoothed = smoothTrack(rig, frames, bonesOf(rig, 'armL', 'armR', 'spine'), { fps, caps: { hand: 2100, arm: 1330, leg: 900, spine: 475 }, accel: { hand: 15000, arm: 12000, leg: 12000, spine: 8000 } });
frames.splice(0, frames.length, ...smoothed);
// the two hands lag differently in that pass: once both hold the katana, the left hand goes
// back onto the handle where the (smoothed) right hand really has it
const closer = new GripSolver(rig, { lead: 'Left', oneHand: true, caps: { arm: 1400, hand: 2200 }, arm: { clavicle: 0.25 } });
frames.forEach((pose, i) => {
  if (i / fps < T_JOIN) return;
  const w = weaponFromHand(rig, pose, 'Right');
  frames[i] = { ...pose, q: closer.solve(pose, { pos: V.sub(w.pos, V.mul(V.unit(w.axis), 0.1)), axis: w.axis, edge: w.edge }).pose.q };
});
// and a light pass on that arm alone (the IK answer can still jerk at the wrist in the cut)
frames.splice(0, frames.length, ...smoothTrack(rig, frames, bonesOf(rig, 'armL'), { fps, caps: { hand: 2100, arm: 1330, leg: 900, spine: 475 }, accel: { hand: 25000, arm: 20000, leg: 12000, spine: 8000 } }));
const frameOf = (w) => {
  const y = V.unit(w.axis);
  const z = V.unit(V.sub(w.edge, V.mul(y, V.dot(w.edge, y))));
  return Q.fromBasis(V.cross(y, z), y, z);
};
frames.forEach((pose, i) => {
  const fin = rig.fk(pose);
  const vainaNow = fromBoneSpace(rig, pose, 'Hips', scabbardHips, fin);
  const held = state[i].armed ? weaponFromHand(rig, pose, 'Right', fin) : drawWeapon(vainaNow, vainaNow, BLADE, 0);
  props.katana.push({ pos: held.pos, q: frameOf(held) });
  props.vaina.push({ pos: state[i].mouth || vainaNow.mouth, q: frameOf(vainaNow) });
});

const rep = checkTrack(rig, frames, { fps, caps: { hand: 2200, arm: 1400, leg: 900, spine: 500 } });
const body = {};
frames.forEach((f, i) => checkBody(rig, f).forEach((x) => { body[`${x.kind}:${x.bone}`] = (body[`${x.kind}:${x.bone}`] || 0) + 1; }));
console.log(JSON.stringify({ counts: rep.counts, body, worst: rep.worst.slice(0, 6).map((w) => `${w.kind} ${w.bone} @${(w.frame / fps).toFixed(2)}s ${w.value.toFixed(1)}`) }));
const out = {
  schema: 'character-motion-clip', version: 1, fps, loop: false, en_sitio: false, duracion_s: N / fps, avance_m: 0,
  meta: { id: path.basename(args.out, '.json'), mezcla: 'correr_arma_baja + frenado_brusco_arma_baja + brazos de katana', eventos: { T_GRAB, T_DRAWN, T_JOIN, T_STOP, T_CUT, T_HIT, T_CUT_END } },
  huesos: Object.keys(frames[0].q),
  frames: frames.map((f) => ({ hips: f.hips.map((x) => +x.toFixed(5)), q: Object.fromEntries(Object.entries(f.q).map(([k, q]) => [k, q.map((x) => +x.toFixed(5))])), contactos: f.contactos })),
  props: { katana: { shape: 'katana', blade: BLADE, frames: props.katana }, vaina: { shape: 'vaina', length: BLADE + 0.04, frames: props.vaina } },
};
fs.writeFileSync(args.out, JSON.stringify(out));

// --- the rival: waits in guard in front of where she stops, falls when the cut lands -------------
if (args.rival) {
  // the rival can be another character: its own rig and its own baked clips
  const rigM = rig;
  const rig2 = args['rival-glb'] ? (() => {
    const b2 = fs.readFileSync(args['rival-glb']);
    return Rig.fromGltfJson(JSON.parse(b2.subarray(20, 20 + b2.readUInt32LE(12)).toString()));
  })() : rigM;
  const load2 = (id) => JSON.parse(fs.readFileSync(path.join(args['rival-clips'] || args.clips, `${id}.json`), 'utf8'));
  const guard = load2('guardia_espera');
  const fall = load2('caer_rodillas_desplomarse');
  // facing her (yaw 180 deg) where she ends up: hips 1.6 m apart, the tip of the blade reaches him
  const at = frames[frames.length - 1].hips;
  const yaw = Q.axisAngle([0, 1, 0], Math.PI);
  const place = [at[0], 0, at[2] + 1.6 * h];
  const rp = new MotionPlayer({ blend: 0.15 });
  rp.play(guard, { at: 0, match: false });
  const rival = [];
  let falling = false;
  const T_RIVAL_END = Math.max(T_END, T_HIT + fall.frames.length / fall.fps);
  for (let i = 0; i <= Math.round(T_RIVAL_END * fps); i++) {
    const t = i / fps;
    if (!falling && t >= T_HIT) {
      rp.play(fall, { at: 0, match: false, blend: 0.12 });
      falling = true;
    }
    const p = rp.update(i === 0 ? 0 : 1 / fps);
    const local = V.sub(p.hips, [guard.frames[0].hips[0], 0, guard.frames[0].hips[2]]);
    const q = { ...p.q, Hips: Q.norm(Q.mul(yaw, p.q.Hips || rig2.restQ.Hips)) };
    rival.push({ hips: V.add(place, Q.rotate(yaw, local)), q, contactos: p.contactos });
  }
  // the captured fall has a pop in the left wrist (hand hitting the floor) and in the toes
  rival.splice(0, rival.length, ...smoothTrack(rig2, rival, [...bonesOf(rig2, 'armL', 'armR'), 'LeftToes', 'RightToes'].filter((n) => rig2.has(n)), { fps }));
  const rrep = checkTrack(rig2, rival, { fps });
  console.log(JSON.stringify({ rival: rrep.counts, worst: rrep.worst.slice(0, 3).map((w) => `${w.kind} ${w.bone} @${(w.frame / fps).toFixed(2)}s ${w.value.toFixed(1)}`) }));
  fs.writeFileSync(args.rival, JSON.stringify({
    schema: 'character-motion-clip', version: 1, fps, loop: false, en_sitio: false, duracion_s: (rival.length - 1) / fps, avance_m: 0,
    meta: { id: path.basename(args.rival, '.json'), mezcla: 'guardia_espera + caer_rodillas_desplomarse', eventos: { T_HIT } },
    huesos: Object.keys(rival[0].q),
    frames: rival.map((f) => ({ hips: f.hips.map((x) => +x.toFixed(5)), q: Object.fromEntries(Object.entries(f.q).map(([k, v]) => [k, v.map((x) => +x.toFixed(5))])), contactos: f.contactos })),
  }));
}
