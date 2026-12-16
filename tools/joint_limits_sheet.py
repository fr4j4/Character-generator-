"""Contact sheet of extreme poses, each one raw ("pedido") and clamped ("con límites").

Render (inside Blender):
  blender -b Personaje-30000.blend -P tools/joint_limits_sheet.py -- OUT
          [--poses examples/Limites/poses_extremas.json] [--size 360] [--samples 12]
          [--only a,b] [--limits Personaje-30000.glb] [--verify-axes]
Compose the sheet (plain Python with Pillow, after the render):
  python3 tools/joint_limits_sheet.py --compose OUT

tools/joint_limits_sheet.sh runs both. Poses are anatomical angles per bone relative
to the neutral position (docs/joint_limits.md). "pedido" composes the raw angles,
"con límites" clamps them with scripts/joint_limits.py. Bones that a pose does not
list stay at the rest (bind) pose.

Axis conversion: the GLB node frame of every bone is the Blender bone frame (only the
Y-up/Z-up swap differs), so the delta quaternion [x, y, z, w] of the table is the pose
bone rotation_quaternion (w, x, y, z) unchanged. --verify-axes checks it numerically:
it compares every joint position of the posed Blender rig against forward kinematics
computed from the GLB nodes (rest rotation * delta).

The pure helpers (load_poses, resolve_pose, glb_joint_positions) need no Blender.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import joint_limits as J

DEFAULT_POSES = ROOT/'examples'/'Limites'/'poses_extremas.json'
POSES_SCHEMA = 'character-joint-poses'
AXES = J.AXES
RAW, CLAMPED = 'pedido', 'con límites'
FILE_KEY = {RAW: 'pedido', CLAMPED: 'limites'}
# Camera azimuth in degrees: 0 looks at the front, +90 from the character's left, -90 from the right.
CELL_ASPECT = 1.25  # cell height / width


class PoseError(ValueError):
    """Invalid poses file or a pose that does not fit the rig."""


# --- Poses and angles (pure Python) ---------------------------------------------------


def load_poses(path, table=None):
    """Read and validate a poses file. With a limits `table`, every bone must exist in it."""
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as e:
        raise PoseError(f'{path}: no se pudo leer el JSON ({e})')
    if not isinstance(data, dict) or data.get('schema') != POSES_SCHEMA:
        raise PoseError(f'{path}: se esperaba schema "{POSES_SCHEMA}"')
    if data.get('version') != 1:
        raise PoseError(f'{path}: versión {data.get("version")!r} no compatible (se espera 1)')
    poses = data.get('poses')
    if not isinstance(poses, list) or not poses:
        raise PoseError(f'{path}: falta la lista "poses"')
    seen = set()
    for p in poses:
        name = p.get('name')
        if not name or name in seen:
            raise PoseError(f'{path}: pose sin nombre o repetida: {name!r}')
        seen.add(name)
        bones = p.get('bones')
        if not isinstance(bones, dict) or not bones:
            raise PoseError(f'{path}: la pose {name} no tiene "bones"')
        for bone, angles in bones.items():
            bad = set(angles) - set(AXES)
            if bad:
                raise PoseError(f'{path}: {name}/{bone}: ejes desconocidos {sorted(bad)} (usar flex, abd, twist)')
            if any(not isinstance(v, (int, float)) for v in angles.values()):
                raise PoseError(f'{path}: {name}/{bone}: los ángulos deben ser números')
            if table is not None and bone not in table['joints']:
                raise PoseError(f'{path}: {name}: el hueso {bone} no está en la tabla de límites')
            if table is not None and J.is_free(table['joints'][bone]):
                raise PoseError(f'{path}: {name}: el hueso {bone} no tiene límites (free)')
        cam = p.get('camera', {})
        if not isinstance(cam, dict) or set(cam) - {'azimuth', 'elevation'}:
            raise PoseError(f'{path}: {name}: "camera" admite solo azimuth y elevation')
    return data


def resolve_pose(table, pose):
    """Raw and clamped local deltas of one pose.

    Returns {bone: {'raw': angles, 'clamped': angles, 'raw_delta': [x, y, z, w],
    'clamped_delta': [x, y, z, w], 'axes_excess': {axis: deg}, 'excess': deg}} and
    keeps the raw angles as given: wrapping them to the shortest rotation would hide a
    200 degree twist. `clamped_excess` is the excess left after clamping (always 0).
    """
    out = {}
    for bone, given in pose['bones'].items():
        entry = table['joints'][bone]
        raw = tuple(float(given.get(k, 0.)) for k in AXES)
        clamped = J.clamp_angles(entry, *raw)
        excess = {k: abs(a - c) for k, a, c in zip(AXES, raw, clamped)}
        raw_q = J.compose(entry, *raw)
        clamped_q = J.compose(entry, *clamped)
        _, again = J.clamp(entry, clamped_q)
        out[bone] = {'raw': dict(zip(AXES, raw)), 'clamped': dict(zip(AXES, clamped)),
                     'raw_delta': [float(v) for v in raw_q], 'clamped_delta': [float(v) for v in clamped_q],
                     'axes_excess': excess, 'excess': max(excess.values()),
                     'clamped_excess': again['excess']}
    return out


def worst_excess(resolved):
    """(degrees, bone, axis) of the largest excess in a resolved pose."""
    best = (0., None, None)
    for bone, r in resolved.items():
        for axis, v in r['axes_excess'].items():
            if v > best[0]:
                best = (v, bone, axis)
    return best


def glb_joint_positions(glb, deltas):
    """Forward kinematics of the GLB skeleton: world position of every named node.

    `deltas` maps bone name -> delta quaternion [x, y, z, w]; local rotation = rest * delta
    and the other nodes keep their rest rotation. Positions are in glTF axes (Y up).
    """
    import joints as JT  # scripts/joints.py (quat_to_mat)
    nodes = glb.json['nodes']
    parent = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}
    cache = {}

    def world(i):
        if i in cache:
            return cache[i]
        n = nodes[i]
        rot = n.get('rotation', [0., 0., 0., 1.])
        q = J.qmul(J.qnorm(rot), J.qnorm(deltas[n['name']])) if n.get('name') in deltas else J.qnorm(rot)
        r = JT.quat_to_mat(q)
        t = np.array(n.get('translation', [0., 0., 0.]), dtype=float)
        s = np.array(n.get('scale', [1., 1., 1.]), dtype=float)
        if i in parent:
            pr, pp = world(parent[i])
            res = (pr@r, pp + pr@(t*1.0))
        else:
            res = (r, t)
        if not np.allclose(s, 1.):
            raise PoseError(f'el nodo {n.get("name")} tiene escala; la cinemática de verificación no la admite')
        cache[i] = res
        return res

    return {n['name']: world(i)[1] for i, n in enumerate(nodes) if 'name' in n and n.get('skin') is None
            and n.get('mesh') is None}


# --- Blender side ----------------------------------------------------------------------

VIEW_DEFAULT = {'azimuth': 0., 'elevation': 5.}


def _blender_to_gltf(v):
    """Blender (x, y, z) to glTF (x, z, -y)."""
    return np.array([v[0], v[2], -v[1]])


def _pose_rig(arm, deltas):
    """Rest pose everywhere, then the given {bone: [x, y, z, w]} as bone rotations."""
    for p in arm.pose.bones:
        p.rotation_mode = 'QUATERNION'
        p.rotation_quaternion = (1., 0., 0., 0.)
        p.location = (0., 0., 0.)
        p.scale = (1., 1., 1.)
    for bone, q in deltas.items():
        arm.pose.bones[bone].rotation_quaternion = (q[3], q[0], q[1], q[2])


def _points(meshes):
    import bpy
    dg = bpy.context.evaluated_depsgraph_get()
    chunks = []
    for ob in meshes:
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        flat = np.empty(len(me.vertices)*3)
        me.vertices.foreach_get('co', flat)
        m = np.array(ob.matrix_world)
        chunks.append(flat.reshape(-1, 3)@m[:3, :3].T + m[:3, 3])
        ev.to_mesh_clear()
    return np.concatenate(chunks)


def _frame_camera(cam, pts, azimuth, elevation, size_ratio=CELL_ASPECT, margin=1.10):
    """Orthographic camera looking at the points from the given azimuth and elevation."""
    from mathutils import Vector
    a, b = math.radians(azimuth), math.radians(elevation)
    to_cam = np.array([math.sin(a)*math.cos(b), -math.cos(a)*math.cos(b), math.sin(b)])
    fwd = -to_cam
    right = np.cross(fwd, [0., 0., 1.])
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    c0 = (pts.min(axis=0) + pts.max(axis=0))/2
    x, y = (pts-c0)@right, (pts-c0)@up
    cx, cy = (x.min()+x.max())/2, (y.min()+y.max())/2
    w, h = x.max()-x.min(), y.max()-y.min()
    target = c0 + right*cx + up*cy
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = float(max(h, w*size_ratio)*margin)
    cam.data.clip_start, cam.data.clip_end = .1, 60.
    cam.location = Vector(target + to_cam*8)
    cam.rotation_euler = (Vector(target)-cam.location).to_track_quat('-Z', 'Y').to_euler()


def _aim_studio(azimuth):
    """Rotate the studio lights with the camera so every view is lit like the front one."""
    import bpy
    from mathutils import Euler, Matrix, Vector
    rot = Euler((0., 0., math.radians(azimuth))).to_matrix()
    for o in bpy.context.scene.objects:
        if o.type != 'LIGHT':
            continue
        if 'base_loc' not in o:  # matrix_world is stale in background mode: use loc/rot
            o['base_loc'] = list(o.location)
            o['base_rot'] = list(o.rotation_euler)
        o.location = rot @ Vector(o['base_loc'])
        o.rotation_euler = (rot @ Euler(o['base_rot']).to_matrix()).to_euler()


def verify_axes(arm, glb, table, resolved_by_pose):
    """Per pose and variant: max distance (mm) between joint positions of the posed Blender rig
    and the GLB forward kinematics, and how far (mm) the pose moved a joint from rest, so a
    zero error cannot come from a pose that did nothing."""
    import bpy
    worst = {}
    rest = glb_joint_positions(glb, {})
    for name, resolved in resolved_by_pose.items():
        for kind in ('raw_delta', 'clamped_delta'):
            deltas = {b: r[kind] for b, r in resolved.items()}
            _pose_rig(arm, deltas)
            bpy.context.view_layer.update()
            fk = glb_joint_positions(glb, deltas)
            err = moved = 0.
            for pb in arm.pose.bones:
                if pb.name in fk:
                    err = max(err, float(np.linalg.norm(_blender_to_gltf(arm.matrix_world@pb.head) - fk[pb.name])))
                    moved = max(moved, float(np.linalg.norm(fk[pb.name] - rest[pb.name])))
            worst[f'{name}/{kind}'] = {'error_mm': err*1000, 'moved_mm': moved*1000}
    return worst


def render_all(argv):
    import bpy
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import render_device
    ap = argparse.ArgumentParser(prog='joint_limits_sheet.py')
    ap.add_argument('out')
    ap.add_argument('--poses', default=str(DEFAULT_POSES))
    ap.add_argument('--size', type=int, default=360, help='ancho de cada celda en px (alto = 1,25 x ancho)')
    ap.add_argument('--samples', type=int, default=12)
    ap.add_argument('--only', help='nombres de pose separados por coma')
    ap.add_argument('--limits', help='GLB con la tabla de límites (por omisión, el .glb junto al .blend)')
    ap.add_argument('--verify-axes', action='store_true', help='comprueba la conversión de ejes y termina')
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    sc = bpy.context.scene
    arm = next(o for o in sc.objects if o.type == 'ARMATURE')
    meshes = [o for o in sc.objects if o.type == 'MESH' and o.name != 'Fondo' and not o.hide_render]
    blend = Path(bpy.data.filepath)
    glb_path = Path(args.limits) if args.limits else blend.with_suffix('.glb')
    if glb_path.exists():
        table, glb = J.load_limits(glb_path), J.read_glb(glb_path)
        source = glb_path.name
    else:
        table, glb, source = J.validate_table(json.loads(arm['joint_limits']), 'armature'), None, 'propiedad joint_limits del .blend'
    data = load_poses(args.poses, table)
    poses = data['poses']
    if args.only:
        want = args.only.split(',')
        missing = [n for n in want if n not in {p['name'] for p in poses}]
        if missing:
            sys.exit(f'Poses desconocidas: {missing}')
        poses = [p for p in poses if p['name'] in want]
    resolved = {p['name']: resolve_pose(table, p) for p in poses}

    if arm.animation_data:
        arm.animation_data.action = None
        for t in arm.animation_data.nla_tracks:
            t.mute = True
    if args.verify_axes:
        if glb is None:
            sys.exit('--verify-axes necesita el .glb del personaje')
        worst = verify_axes(arm, glb, table, resolved)
        (out/'verificacion_ejes.json').write_text(json.dumps(worst, indent=1), encoding='utf-8')
        print('VERIFY max joint error (mm):', round(max(v['error_mm'] for v in worst.values()), 4))
        return

    print('Render device:', render_device.setup(sc))
    sc.render.resolution_x = args.size
    sc.render.resolution_y = int(round(args.size*CELL_ASPECT))
    sc.render.resolution_percentage = 100
    sc.cycles.samples = args.samples
    cam = sc.camera
    cells = []
    for pose in poses:
        res = resolved[pose['name']]
        view = {**VIEW_DEFAULT, **pose.get('camera', {})}
        pts = []
        for kind in ('raw_delta', 'clamped_delta'):
            _pose_rig(arm, {b: r[kind] for b, r in res.items()})
            bpy.context.view_layer.update()
            pts.append(_points(meshes))
        _frame_camera(cam, np.concatenate(pts), view['azimuth'], view['elevation'])
        _aim_studio(view['azimuth'])
        excess, wbone, waxis = worst_excess(res)
        for label, kind in ((RAW, 'raw_delta'), (CLAMPED, 'clamped_delta')):
            _pose_rig(arm, {b: r[kind] for b, r in res.items()})
            bpy.context.view_layer.update()
            fname = f'{pose["name"]}_{FILE_KEY[label]}.png'
            sc.render.filepath = str(out/fname)
            bpy.ops.render.render(write_still=True)
            clamped = label == CLAMPED
            cells.append({
                'pose': pose['name'], 'title': pose.get('title', pose['name']), 'variant': label, 'file': fname,
                'excess': max(r['clamped_excess'] for r in res.values()) if clamped else excess,
                'worst_bone': None if clamped else wbone, 'worst_axis': None if clamped else waxis,
                'bones': {b: {'angles': r['clamped' if clamped else 'raw'],
                              'excess': 0. if clamped else r['excess']} for b, r in res.items()}})
    (out/'informe.json').write_text(json.dumps({'limits': source, 'poses_file': str(args.poses),
                                               'size': args.size, 'samples': args.samples, 'cells': cells},
                                              indent=1, ensure_ascii=False), encoding='utf-8')
    print('Listo:', out)


# --- Sheet (plain Python + Pillow) --------------------------------------------------------


def _font(size):
    from PIL import ImageFont
    for p in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


def compose(out, columns=4):
    """Build lamina_limites.png in `out` from informe.json and the rendered cells."""
    from PIL import Image, ImageDraw
    out = Path(out)
    rep = json.loads((out/'informe.json').read_text(encoding='utf-8'))
    cells = rep['cells']
    first = Image.open(out/cells[0]['file'])
    w, h = first.size
    pad, head, foot = 6, int(h*.115), int(h*.09)
    cw, ch = w, head + h + foot
    rows = math.ceil(len(cells)/columns)
    sheet = Image.new('RGB', (columns*cw + (columns+1)*pad, rows*ch + (rows+1)*pad + 0), (18, 18, 20))
    d = ImageDraw.Draw(sheet)
    f_title, f_tag, f_small = _font(max(11, h//26)), _font(max(11, h//27)), _font(max(9, h//36))
    for i, c in enumerate(cells):
        x, y = pad + (i % columns)*(cw+pad), pad + (i//columns)*(ch+pad)
        raw = c['variant'] == RAW
        color = (240, 110, 100) if raw else (120, 220, 140)
        d.rectangle([x, y, x+cw-1, y+ch-1], fill=(30, 30, 34), outline=color, width=2)
        d.text((x+8, y+5), c['title'], font=f_title, fill=(240, 240, 240))
        d.text((x+8, y+5+h//20+4), c['variant'], font=f_tag, fill=color)
        sheet.paste(Image.open(out/c['file']).convert('RGB'), (x, y+head))
        if raw:
            msg = f'sobran {c["excess"]:.0f}°  ({c["worst_bone"]} {c["worst_axis"]})'
        else:
            msg = f'exceso {c["excess"]:.0f}°  (dentro de los límites)'
        d.text((x+8, y+head+h+5), msg, font=f_small, fill=color)
    path = out/'lamina_limites.png'
    sheet.save(path)
    return path


def main():
    if '--' in sys.argv:  # running inside Blender
        render_all(sys.argv[sys.argv.index('--')+1:])
        return 0
    ap = argparse.ArgumentParser(description='Arma la lámina de poses extremas a partir de los renders.')
    ap.add_argument('--compose', required=True, metavar='CARPETA')
    ap.add_argument('--columns', type=int, default=4)
    args = ap.parse_args()
    print('Lámina:', compose(args.compose, args.columns))
    return 0


if __name__ == '__main__':
    sys.exit(main())
