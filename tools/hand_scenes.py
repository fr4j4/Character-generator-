"""Hand videos from a generated .blend, one PNG per frame plus a caption timeline.

blender -b Mateo-150000.blend -P tools/hand_scenes.py -- MODE PLAN CONTROL OUT [--frames A-B] [--size WxH] [--samples N]

MODE is rps (two players face to face, rock paper scissors) or catalog (one hand
going through captioned poses). PLAN is the JSON in examples/Manos, CONTROL the
character's -control.json (hand axes). Writes OUT/fNNNN.png and OUT/timeline.json;
tools/caption_frames.py draws the captions afterwards.
"""
import bpy, sys, json, math
from pathlib import Path
from mathutils import Vector, Quaternion, Matrix
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT/'scripts'))
import numpy as np
import hand as H
import rig

argv = sys.argv[sys.argv.index('--')+1:]
mode, plan_path, control_path, out = argv[:4]
opts = dict(zip(argv[4::2], argv[5::2]))
plan = json.loads(Path(plan_path).read_text())
out = Path(out); out.mkdir(parents=True, exist_ok=True)
control = json.loads(Path(control_path).read_text())[0]
axes = {k: dict(flex_axis=np.array(v['flex_axis']), abd_axis=np.array(v['abd_axis']),
                rest_flex=v['rest_flex'], rest_abd=v['rest_abd']) for k, v in control['hands']['axes'].items()}
recipe = json.loads(next(Path(control_path).parent.glob('*-receta.json')).read_text())
laxity = recipe.get('joint_laxity', 1.)
presets = H.load_presets()

sc = bpy.context.scene
w, h = map(int, opts.get('--size', '1280x720').split('x'))
sc.render.resolution_x, sc.render.resolution_y = w, h
sc.cycles.samples = int(opts.get('--samples', '24'))
sc.cycles.use_denoising = True
# Use a GPU when Blender finds one, otherwise the CPU.
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type == kind]
        if gpus:
            for d in prefs.devices:
                d.use = d.type == kind
            sc.cycles.device = 'GPU'
            break
except Exception:
    pass

arm = next(o for o in sc.objects if o.type == 'ARMATURE')
arm.animation_data_clear()

def turn(a, name, axis, deg):
    p = a.pose.bones[name]; p.rotation_mode = 'QUATERNION'
    q = p.bone.matrix_local.to_quaternion()
    p.rotation_quaternion = q.inverted()@Quaternion(axis, math.radians(deg))@q

def resolve(spec):
    return H.resolve(spec, laxity, presets)['angles']

def blend(a, b, s):
    s = s*s*(3-2*s)
    return {k: a[k]+(b[k]-a[k])*s for k in a}

def raise_arm(a, lift=0.):
    turn(a, 'RightUpperArm', (1, 0, 0), -28)
    turn(a, 'RightLowerArm', (1, 0, 0), -95-lift)

frames_wanted = None
if '--frames' in opts:
    a, b = map(int, opts['--frames'].split('-'))
    frames_wanted = range(a, b+1)

def render(frame):
    sc.render.filepath = str(out/f'f{frame:04d}.png')
    bpy.ops.render.render(write_still=True)

timeline = []
fps = plan.get('fps', 24)
sc.render.fps = fps

if mode == 'rps':
    # Player B: a second copy of the character, turned to face player A.
    kids = [o for o in sc.objects if o.parent == arm]
    arm_b = arm.copy(); sc.collection.objects.link(arm_b)
    for o in kids:
        c = o.copy(); sc.collection.objects.link(c); c.parent = arm_b
        for m in c.modifiers:
            if m.type == 'ARMATURE':
                m.object = arm_b
    raise_arm(arm); rig.pose_hands(arm, {'right': resolve('fist')}, axes)
    bpy.context.view_layer.update()
    hand_a = arm.matrix_world@arm.pose.bones['RightHand'].tail
    gap = .2*recipe['height']/181
    turn_b = Matrix.Rotation(math.pi, 4, 'Z')
    target = hand_a+Vector((0, -gap, 0))
    arm_b.matrix_world = Matrix.Translation(target-(turn_b@hand_a))@turn_b
    bpy.context.view_layer.update()
    mid = hand_a+Vector((0, -gap/2, 0))
    cam = sc.camera; cam.data.type = 'PERSP'; cam.data.lens = 40
    cam.location = mid+Vector((-.95, 0, .12))*recipe['height']/181
    cam.rotation_euler = (mid-cam.location).to_track_quat('-Z', 'Y').to_euler()

    moves = plan['moves']; players = plan['players']
    INTRO, BEAT, REVEAL, HOLD, BACK, OUTRO = 24, 12, 6, 36, 12, 54
    events = []  # (start frame, move a, move b)
    score = [0, 0]; frame = 1 + INTRO; results = []
    for ra, rb in plan['rounds']:
        if max(score) >= 2:
            break
        beats = frame
        reveal = beats+3*BEAT
        win = {('piedra', 'tijera'), ('tijera', 'papel'), ('papel', 'piedra')}
        outcome = 0 if (ra, rb) in win else 1 if (rb, ra) in win else None
        if outcome is not None:
            score[outcome] += 1
        results.append(dict(start=beats, reveal=reveal, moves=(ra, rb), outcome=outcome, score=list(score)))
        frame = reveal+REVEAL+HOLD+BACK
    last = frame+OUTRO-1
    fist = resolve('fist')
    poses = {k: resolve(v) for k, v in moves.items()}
    chant = ['Piedra…', 'papel…', 'o tijera…']
    for f in range(1, last+1):
        rec = dict(frame=f, round=None, score=[0, 0], center='', bottom='', players=players)
        angles = [fist, fist]; lift = [0., 0.]
        rec['center'] = '¡Al mejor de 3!' if f <= INTRO else ''
        for n, r in enumerate(results):
            if f >= r['start']:
                rec['round'] = n+1
                rec['score'] = results[n-1]['score'] if n else [0, 0]
            if r['start'] <= f < r['reveal']:
                k = (f-r['start'])//BEAT; u = (f-r['start'])%BEAT/BEAT
                lift = [14*math.sin(math.pi*u)]*2
                rec['center'] = chant[k]
            elif r['reveal'] <= f < r['reveal']+REVEAL+HOLD+BACK:
                t = f-r['reveal']
                targets = [poses[m] for m in r['moves']]
                if t < REVEAL:
                    angles = [blend(fist, p, (t+1)/REVEAL) for p in targets]
                elif t < REVEAL+HOLD:
                    angles = targets
                else:
                    angles = [blend(p, fist, (t-REVEAL-HOLD+1)/BACK) for p in targets]
                rec['center'] = '¡Ya!' if t < REVEAL+8 else ''
                rec['moves'] = [m.capitalize() for m in r['moves']]
                if t >= REVEAL+8:
                    rec['score'] = r['score']
                    rec['bottom'] = 'Empate, se repite' if r['outcome'] is None else f"Gana la ronda {players[r['outcome']]}"
        if f >= last-OUTRO+1:
            final = results[-1]['score']
            rec['score'] = final; rec['round'] = None
            rec['center'] = f"¡Gana {players[final.index(max(final))]} {max(final)}–{min(final)}!"
        timeline.append(rec)
        if frames_wanted is None or f in frames_wanted:
            for a, ang, l in zip((arm, arm_b), angles, lift):
                raise_arm(a, l)
                rig.pose_hands(a, {'right': ang}, axes)
            bpy.context.view_layer.update()
            render(f)

elif mode == 'catalog':
    HOLD, MOVE = plan.get('hold', 40), plan.get('transition', 30)
    items = plan['poses']
    angles = [resolve(p['pose']) for p in items]
    raise_arm(arm); bpy.context.view_layer.update()
    pb = arm.pose.bones['RightHand']
    target = arm.matrix_world@(pb.head+(pb.tail-pb.head)*1.3)
    cam = sc.camera; cam.data.type = 'PERSP'; cam.data.lens = 50
    total = len(items)*HOLD+(len(items)-1)*MOVE
    for f in range(1, total+1):
        n, t = divmod(f-1, HOLD+MOVE)
        if t < HOLD or n == len(items)-1:
            current, ang, alpha = n, angles[n], 1.
        else:
            s = (t-HOLD+1)/MOVE
            current, ang = n+1, blend(angles[n], angles[n+1], s)
            alpha = 0. if s < .5 else (s-.5)*2
        rec = dict(frame=f, title=items[current]['title'], text=items[current]['text'], alpha=alpha,
                   index=current+1, count=len(items))
        timeline.append(rec)
        if frames_wanted is None or f in frames_wanted:
            # A slow orbit so each pose is seen from a slightly different side.
            a = math.radians(-25+50*(f-1)/max(1, total-1))
            off = Vector((.62, -.25, .15)).normalized()
            off = Matrix.Rotation(a, 3, 'Z')@off*.68*recipe['height']/181
            cam.location = target+off
            cam.rotation_euler = (target-cam.location).to_track_quat('-Z', 'Y').to_euler()
            raise_arm(arm); rig.pose_hands(arm, {'right': ang}, axes)
            bpy.context.view_layer.update()
            render(f)
else:
    raise SystemExit('MODE: rps o catalog')

(out/'timeline.json').write_text(json.dumps(dict(mode=mode, fps=fps, frames=timeline), ensure_ascii=False))
