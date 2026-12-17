"""Close-ups of the right hand to check skin: fingertips and the webs between fingers.

blender -b Personaje.blend -P tools/hand_closeups.py -- OUT [--clip NAME] [--frames rest,1,35]
        [--views web_dorsal,web_palmar,tips_dorsal,tips_palmar,tips_side] [--size 420] [--samples 12]

The arm is raised so the hand fills the frame. "rest" is the bind pose; a number is
a frame of the clip pose_<NAME> (the first pose_ clip when --clip is missing).
Writes OUT/<frame>_<view>.png. tools/hand_closeups.sh puts them on one sheet.
"""
import bpy, sys, math
from pathlib import Path
from mathutils import Quaternion
sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_device

argv = sys.argv[sys.argv.index('--')+1:]
out = Path(argv[0]); out.mkdir(parents=True, exist_ok=True)
opts = dict(zip(argv[1::2], argv[2::2]))
frames = opts.get('--frames', 'rest,1').split(',')
views = opts.get('--views', 'web_dorsal,web_palmar,tips_dorsal,tips_palmar,tips_side').split(',')
size = int(opts.get('--size', 420))

sc = bpy.context.scene
arm = next(o for o in sc.objects if o.type == 'ARMATURE')
clip = None
if '--clip' in opts:
    clip = bpy.data.actions.get('pose_'+opts['--clip'])
    if clip is None:
        sys.exit(f"No existe el clip pose_{opts['--clip']}")
else:
    clip = next((a for a in bpy.data.actions if a.name.startswith('pose_')), None)
if arm.animation_data:
    for t in arm.animation_data.nla_tracks:
        t.mute = True
print('Render device:', render_device.setup(sc))
sc.render.resolution_x = sc.render.resolution_y = size
sc.cycles.samples = int(opts.get('--samples', 12))
cam = sc.camera
cam.data.type = 'PERSP'
cam.data.lens = 85


def turn(name, axis, deg):
    p = arm.pose.bones[name]
    p.rotation_mode = 'QUATERNION'
    q = p.bone.matrix_local.to_quaternion()
    p.rotation_quaternion = q.inverted() @ Quaternion(axis, math.radians(deg)) @ q


def shoot(path, target, offset, distance):
    cam.location = target+offset.normalized()*distance
    cam.rotation_euler = (target-cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


for frame in frames:
    arm.animation_data_create()
    if frame == 'rest' or clip is None:
        arm.animation_data.action = None
        for p in arm.pose.bones:
            p.rotation_mode = 'QUATERNION'
            p.rotation_quaternion = (1, 0, 0, 0)
        sc.frame_set(1)
    else:
        arm.animation_data.action = clip
        sc.frame_set(int(frame))
    turn('RightUpperArm', (1, 0, 0), -28)
    turn('RightLowerArm', (1, 0, 0), -95)
    bpy.context.view_layer.update()
    W, pb = arm.matrix_world, arm.pose.bones
    wrist = W@pb['RightHand'].head
    index = W@pb['RightIndexProximal'].head
    middle = W@pb['RightMiddleProximal'].head
    little = W@pb['RightLittleProximal'].head
    dorsal = (index-wrist).cross(little-wrist).normalized()
    if (W@pb['RightThumbDistal'].tail-wrist).dot(dorsal) > 0:
        dorsal = -dorsal
    forward = ((index+middle)/2-wrist).normalized()
    web = (index+middle)/2+forward*.012
    tip = W@pb['RightMiddleIntermediate'].tail
    side = forward.cross(dorsal).normalized()
    shots = {
        'web_dorsal': (web, dorsal+forward*.35, .16),
        'web_palmar': (web, -dorsal+forward*.35, .16),
        'tips_dorsal': (tip, dorsal+forward*.3, .22),
        'tips_palmar': (tip, -dorsal+forward*.3, .22),
        'tips_side': (tip, side+dorsal*.15, .22),
    }
    for view in views:
        if view not in shots:
            sys.exit(f'Vista desconocida {view!r}: '+', '.join(shots))
        shoot(out/f'{frame}_{view}.png', *shots[view])
