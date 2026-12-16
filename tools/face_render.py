"""Renders de revisión del rig facial: lámina de expresiones y video con transiciones suaves.

blender -b personaje.blend -P tools/face_render.py -- <salida> sheet <muestras> <lado_px> [ángulos]
blender -b personaje.blend -P tools/face_render.py -- <salida> video <muestras> <lado_px> <secuencia.json>
blender -b personaje.blend -P tools/face_render.py -- <salida> closeup <muestras> <lado_px> <eyes|eye|mouth> <expresiones> [ángulos]
blender -b personaje.blend -P tools/face_render.py -- <salida> track <muestras> <lado_px> <pista.json> [ángulo]

La secuencia es una lista [{"pose": <expresión o {"base":..., ...}>, "hold": cuadros, "blend": cuadros}].
Entre dos poses se interpola cada valor (morfos y grados de mandíbula y mirada) con una curva
suave (smootherstep). Los valores salen de scripts/face.py, igual que en cualquier otro uso.
La pista (track) trae un valor resuelto por cuadro, por ejemplo la de scripts/lipsync.py."""
import json, math, os, sys
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'scripts'), str(ROOT/'tools')]
import face as fc
import render_device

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
    """Cámara ortográfica sobre el rostro (de las cejas al mentón), los ojos, el ojo izquierdo o la boca, girada `angle` grados."""
    span = eye.z-chin.z
    z = {'eyes': eye.z+.08*span, 'eye': eye.z, 'mouth': chin.z+.38*span}.get(region, (eye.z+chin.z)/2+.01)
    size = size or {'eyes': .9*span, 'eye': .38*span, 'mouth': .9*span}.get(region, 2.15*span)
    t = Vector((eye.x if region == 'eye' else 0, (head.y+chin.y)/2, z))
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
            # Los cuadros quietos se copian: el render es determinista.
            src = out/f'f{n-1:04d}.png'
            (out/f'f{n:04d}.png').write_bytes(src.read_bytes()) if n > 1 else still(out/f'f{n:04d}.png', values)
            n += 1
        prev = values
    print('FRAMES', n-1)
elif mode == 'track':
    frames = json.loads(Path(args[4]).read_text())['frames']
    # Cabeza: el cuello lleva el 40 % del giro y la cabeza el resto. Mismo convenio que eye_pitch y
    # eye_yaw: head_pitch negativo baja la cara y head_yaw positivo gira hacia la izquierda del
    # personaje, el mismo lado que la mirada. head_roll positivo inclina la cabeza hacia su hombro
    # derecho. Los huesos apuntan hacia arriba: X local = cabeceo, Y local = giro, Z local = inclinación.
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
