"""Face rig review renders: expression sheet, close-ups, transition videos and per-frame tracks.

blender -b character.blend -P tools/face_render.py -- <out> sheet <samples> <side_px> [angles]
blender -b character.blend -P tools/face_render.py -- <out> video <samples> <side_px> <sequence.json>
blender -b character.blend -P tools/face_render.py -- <out> closeup <samples> <side_px> <eyes|eye|mouth> <expressions> [angles]
blender -b character.blend -P tools/face_render.py -- <out> track <samples> <side_px> <track.json> [angle]

A sequence is a list [{"pose": <expression or {"base":..., ...}>, "hold": frames, "blend": frames}].
Between two poses every value (morphs and jaw and gaze degrees) is interpolated with a smootherstep
curve. Values come from scripts/face.py, as in any other use.
A track holds one resolved value set per frame, such as the output of scripts/lipsync.py."""
import json, math, os, sys
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'scripts'), str(ROOT/'tools')]
import face as fc
import render_device
import portrait

args = sys.argv[sys.argv.index('--')+1:]
out, mode, samples, side = Path(args[0]), args[1], int(args[2]), int(args[3])
out.mkdir(parents=True, exist_ok=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.samples = samples
print('DEVICE', render_device.setup(sc))
sc.render.resolution_x = sc.render.resolution_y = side
sc.render.resolution_percentage = 100
sc.frame_set(1)
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
jaw = rig.data.bones['Jaw']
head, chin = rig.matrix_world @ jaw.head_local, rig.matrix_world @ jaw.tail_local
eye = rig.matrix_world @ rig.data.bones['LeftEye'].head_local
cam = sc.camera


def frame(angle, size=None, region=None):
    """Frame a portrait or an orthographic inspection of the eyes, left eye or mouth."""
    span = eye.z-chin.z
    z = {'eyes': eye.z+.08*span, 'eye': eye.z, 'mouth': chin.z+.38*span}.get(region, (eye.z+chin.z)/2+.01)
    size = size or {'eyes': 1.2*span, 'eye': .44*span, 'mouth': .9*span}.get(region, 2.15*span)
    t = Vector((eye.x if region == 'eye' else 0, (head.y+chin.y)/2, z))
    # Aim at the front of the eyeballs so oblique close-ups keep the far eye in frame.
    if region in ('eyes', 'eye'):
        t.y = eye.y - .15*span
    if region is None and sc.get('acabado_natural'):
        # Close-up inspection stays orthographic. Performance shots use the portrait lens.
        t.y = eye.y+.028
        t.z = eye.z-.023
        floor = bpy.data.objects.get('Fondo')
        if floor:
            floor.visible_camera = False
        portrait.place_camera(cam, t, angle, 3.3*span, .044)
        return
    a = math.radians(angle)
    cam.location = t+4*Vector((math.sin(a), -math.cos(a), .06))
    cam.rotation_euler = (t-cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = size


def still(path, values):
    fc.apply_pose(None, values)
    bpy.context.view_layer.update()
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


presets = fc.load_presets()
if mode == 'sheet':
    angles = [float(a) for a in (args[4] if len(args) > 4 else '0,30').split(',')]
    for angle in angles:
        frame(angle)
        for name in presets:
            still(out/f'{name}_{int(angle)}.png', fc.resolve(name, presets)[0])
    (out/'names.json').write_text(json.dumps({'presets': list(presets), 'angles': angles}))
elif mode == 'closeup':
    region, names = args[4], args[5].split(',')
    for angle in [float(a) for a in (args[6] if len(args) > 6 else '0,35').split(',')]:
        frame(angle, region=region)
        for name in names:
            still(out/f'{region}_{name}_{int(angle)}.png', fc.resolve(name, presets)[0])
elif mode == 'video':
    seq = json.loads(Path(args[4]).read_text())
    frame(float(seq[0].get('angle', 12)) if isinstance(seq[0], dict) else 12)
    keys = []
    for item in seq:
        values, warnings = fc.resolve(item['pose'], presets)
        if warnings:print('AVISO', warnings)
        keys.append((values, int(item.get('blend', 12)), int(item.get('hold', 18))))
    n = 1
    prev = keys[0][0]
    for values, blend, hold in keys:
        for i in range(blend):
            u = (i+1)/blend
            s = u*u*u*(u*(6*u-15)+10)
            still(out/f'f{n:04d}.png', {k: prev[k]+(values[k]-prev[k])*s for k in values})
            n += 1
        for i in range(hold):
            # Still frames are copied: rendering is deterministic.
            src = out/f'f{n-1:04d}.png'
            (out/f'f{n:04d}.png').write_bytes(src.read_bytes()) if n > 1 else still(out/f'f{n:04d}.png', values)
            n += 1
        prev = values
    print('FRAMES', n-1)
elif mode == 'track':
    frames = json.loads(Path(args[4]).read_text())['frames']
    # Head: the neck takes 40 % of the rotation and the head the rest. Same convention as eye_pitch
    # and eye_yaw: negative head_pitch lowers the face and positive head_yaw turns toward the
    # character's left, the same side as the gaze. Positive head_roll tilts the head toward its right
    # shoulder. The bones point up: local X = pitch, local Y = yaw, local Z = roll.

    neck_head = [(rig.pose.bones[n], w) for n, w in (('Neck', .4), ('Head', .6)) if n in rig.pose.bones]

    def still(path, values, _still=still):
        for bone, w in neck_head:
            bone.rotation_mode = 'XYZ'
            bone.rotation_euler = tuple(math.radians(w*sign*values.get(k, 0.))
                                        for k, sign in (('head_pitch', -1), ('head_yaw', 1), ('head_roll', 1)))
        _still(path, values)
    frame(float(args[5]) if len(args) > 5 else 12)
    prev = None
    for n, values in enumerate(frames, 1):
        path = out/f'f{n:04d}.png'
        if values == prev:
            path.write_bytes((out/f'f{n-1:04d}.png').read_bytes())
        else:
            still(path, values)
        prev = values
    print('FRAMES', len(frames))
else:
    raise SystemExit('modo: sheet, closeup, video o track')
