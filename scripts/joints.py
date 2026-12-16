"""Anatomical joint limits of the FK rig, embedded in the GLB (docs/joint_limits.md).

Pure Python and NumPy, no Blender. The generator knows every bone in source
coordinates (centimetres, left +X, front +Y, up +Z). The GLB gives the local rest
rotation of every bone node. From both, this module computes for each joint the
anatomical axes, the neutral rotation, the rest angles and the ranges, all in the
local frame of the bone node, and writes them into the GLB's extras without
touching the rest of the file.

Conventions
-----------
"Character space" is the glTF space of the export: +X is the character's left, +Y up,
+Z front. It is right-handed, unlike the source coordinates, so rotations are
computed there. Rotation matrices act on column vectors; quaternions are [x, y, z, w].

Neutral. For every bone, W is the world rotation that takes the bind pose of that
bone to its anatomical neutral posture (applied about the bone head, before the
bind rotation). Only rotations change: joint positions follow from the hierarchy.
With F the world rest rotation of the node (from the GLB) and Wp the neutral
rotation of its parent:

    neutral (local, in the doc) = F^T Wp^T W F
    axes (in the frame after neutral) = F^T W^T v   for a world vector v at neutral

so applying every bone's neutral at once gives exactly the neutral posture. The
anatomical angles of a bone are measured relative to its parent. That is why N is
computed against the neutral of the parent and not against its bind pose: a bone
that is "in line with" its parent stays in line however the parent is posed.
The neutral does not depend on the roll that Blender gave to each bone.
"""
import json
import math
import struct
from pathlib import Path

import numpy as np

import hand as H

SCHEMA = 'character-joint-limits'
VERSION = 1
FREE = ('Root', 'Hips')
I3 = np.eye(3)
FRONT = np.array([0., 0., 1.])
UP = np.array([0., 1., 0.])
LEFT = np.array([1., 0., 0.])

# base bone -> (flex, abd, twist) at laxity 1, degrees from the neutral. Hand and digits come from hand.JOINTS.
RANGES = {
    'Spine': ((-10, 25), (-10, 10), (-5, 5)),
    'Chest': ((-10, 20), (-10, 10), (-12, 12)),
    'UpperChest': ((-8, 15), (-8, 8), (-15, 15)),
    'Neck': ((-30, 25), (-25, 25), (-40, 40)),
    'Head': ((-25, 20), (-15, 15), (-35, 35)),
    'Shoulder': ((-15, 25), (-10, 35), (-10, 10)),
    'UpperArm': ((-50, 170), (-30, 170), (-90, 70)),
    'LowerArm': ((0, 145), (0, 0), (-85, 80)),
    'UpperLeg': ((-20, 120), (-25, 45), (-45, 40)),
    'LowerLeg': ((0, 140), (0, 0), (-10, 10)),
    'Foot': ((-20, 50), (-10, 20), (-15, 35)),
    'Toes': ((-60, 40), (0, 0), (0, 0)),
    'Jaw': ((0, 30), (-8, 8), (0, 0)),
    'Eye': ((-25, 25), (-35, 35), (0, 0)),
}
TRUNK = ('Spine', 'Chest', 'UpperChest', 'Neck', 'Head')
HAND_BONES = {'Hand'} | {b for names in H.BONES.values() for b in names}
# Bones whose neutral is a posture of its own: the world direction of the bone at neutral.
VERTICAL = ('UpperArm', 'LowerArm', 'UpperLeg', 'LowerLeg')


# ---------------------------------------------------------------- algebra

def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    if n < 1e-12:
        raise ValueError('Vector nulo al calcular los ejes articulares')
    return v/n


def perp(v, *against):
    v = np.asarray(v, float)
    for a in against:
        v = v-(v@a)*a
    return unit(v)


def quat_to_mat(q):
    x, y, z, w = np.asarray(q, float)/np.linalg.norm(q)
    return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                     [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                     [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])


def mat_to_quat(m):
    t = m[0, 0]+m[1, 1]+m[2, 2]
    if t > 0:
        s = 2*math.sqrt(t+1)
        q = [(m[2, 1]-m[1, 2])/s, (m[0, 2]-m[2, 0])/s, (m[1, 0]-m[0, 1])/s, s/4]
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = 2*math.sqrt(1+m[0, 0]-m[1, 1]-m[2, 2])
        q = [s/4, (m[0, 1]+m[1, 0])/s, (m[0, 2]+m[2, 0])/s, (m[2, 1]-m[1, 2])/s]
    elif m[1, 1] > m[2, 2]:
        s = 2*math.sqrt(1+m[1, 1]-m[0, 0]-m[2, 2])
        q = [(m[0, 1]+m[1, 0])/s, s/4, (m[1, 2]+m[2, 1])/s, (m[0, 2]-m[2, 0])/s]
    else:
        s = 2*math.sqrt(1+m[2, 2]-m[0, 0]-m[1, 1])
        q = [(m[0, 2]+m[2, 0])/s, (m[1, 2]+m[2, 1])/s, s/4, (m[1, 0]-m[0, 1])/s]
    q = np.array(q)/np.linalg.norm(q)
    return q if q[3] >= 0 else -q


def rotvec_to_mat(r):
    """Rotation matrix of the rotation vector r (axis times angle, radians)."""
    angle = np.linalg.norm(r)
    if angle < 1e-12:
        return I3.copy()
    k = r/angle
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return I3+math.sin(angle)*K+(1-math.cos(angle))*K@K


def axis_angle_to_mat(axis, degrees):
    return rotvec_to_mat(unit(axis)*math.radians(degrees))


def decompose(axes, m):
    """Swing-twist angles (flex, abd, twist) in degrees of the rotation matrix m, as in the doc."""
    q = mat_to_quat(m)
    s = np.asarray(axes['twist'], float)
    w, v = q[3], q[:3]
    twist = 2*math.atan2(v@s, w)
    half = twist/2
    qt = np.array([*(math.sin(half)*s), math.cos(half)])
    swing = mat_to_quat(m@quat_to_mat(qt).T)
    angle = 2*math.atan2(np.linalg.norm(swing[:3]), swing[3])
    vec = np.zeros(3) if angle < 1e-12 else swing[:3]/np.linalg.norm(swing[:3])*angle
    return (math.degrees(vec@axes['flex']), math.degrees(vec@axes['abd']), math.degrees(twist))


def compose(axes, flex=0., abd=0., twist=0.):
    """Inverse of decompose: swing * twist, in the local frame after neutral."""
    swing = rotvec_to_mat(math.radians(flex)*np.asarray(axes['flex'], float)+math.radians(abd)*np.asarray(axes['abd'], float))
    return swing@axis_angle_to_mat(axes['twist'], twist)


def to_character(v, scale=None):
    """Source (cm, X left, Y front, Z up; left-handed) to character space (glTF axes, right-handed)."""
    v = np.asarray(v, float)
    if scale is not None:
        v = v*scale
    return np.array([v[0], v[2], -v[1]])


def blender_to_character(v):
    """Directions in the Blender armature space (the hand frames) to character space."""
    v = np.asarray(v, float)
    return np.array([v[0], v[2], -v[1]])


def frame(t, d_flex, d_abd):
    """Orthonormal columns (twist, flex, abd) of a bone pointing along t.

    +flex moves the tail toward d_flex, +abd toward d_abd (each projected perpendicular to t).
    A rotation of +angle about axis a moves the tail along a x t, so a = t x d.
    """
    t = unit(t)
    f = np.cross(t, d_flex)
    a = np.cross(t, d_abd)
    if np.linalg.norm(f) < .3 or np.linalg.norm(a) < .3:
        raise ValueError('Dirección de articulación paralela al hueso')
    f = unit(f)
    a = perp(a, f, t)
    return np.stack([t, f, a], axis=1)


def split(name):
    """(base bone, side) with side +1 left, -1 right, 0 on the midline."""
    for prefix, side in (('Left', 1), ('Right', -1)):
        if name.startswith(prefix):
            base = name[len(prefix):]
            return base, side
    return name, 0


# ---------------------------------------------------------------- anatomy

def semantics(base, s):
    """Directions of the documented positive senses at neutral, in character space.

    Returns (flex, abd, twist). flex and abd: where the tail goes. twist: (reference, toward),
    a vector of the bone surface that moves toward another direction. s: +1 left, -1 right.
    """
    out, medial = s*LEFT, -s*LEFT
    if base in TRUNK:
        return FRONT, LEFT, (FRONT, LEFT)
    if base == 'Shoulder':
        return FRONT, UP, (UP, FRONT)
    if base in ('UpperArm', 'LowerArm', 'UpperLeg'):
        return FRONT, out, (FRONT, medial)
    if base == 'LowerLeg':
        return -FRONT, out, (FRONT, medial)
    if base == 'Foot':
        return -UP, medial, (-UP, medial)
    if base == 'Toes':
        return -UP, medial, None
    if base in ('Jaw', 'Eye'):
        return -UP, LEFT, None
    raise ValueError('Hueso sin semántica articular: '+base)


def check_known(name):
    if name in FREE:
        return
    base, _ = split(name)
    if base not in RANGES and base not in HAND_BONES:
        raise ValueError('Hueso sin límites articulares: '+name)


def ranges(base, laxity):
    """(flex, abd, twist) ranges of a bone with laxity applied. Zero stays zero."""
    if base in HAND_BONES:
        lim = H.limits(laxity)
        out = {'flex': (0., 0.), 'abd': (0., 0.), 'twist': (0., 0.)}
        for key, (bone, axis, _, _) in H.JOINTS.items():
            if bone == base:
                out['flex' if axis == 'flex' else 'abd'] = lim[key]
        return out['flex'], out['abd'], out['twist']
    return tuple((lo*laxity, hi*laxity) for lo, hi in RANGES[base])


def solve(bones, scale, frames, rotations, laxity=1.):
    """Joint model per bone, in the local frame of each bone node.

    bones: name -> (head, tail, parent) in source coordinates.
    scale: source to Blender metres (only its signs and the y mirror matter here).
    frames: hand.axes output (Blender armature space) for the hand and digit bones.
    rotations: name -> 3x3 world rotation of the node at rest, from the GLB.
    Returns name -> dict(axes, neutral, rest, range, parent, W, F, direction). Free bones: dict(free=True).
    """
    scale = np.asarray(scale, float)
    direction = {n: unit(to_character(np.asarray(t, float)-np.asarray(h, float), scale)) for n, (h, t, _) in bones.items()}
    W, out, pairs = {}, {}, {}   # pairs: bind and neutral frames (twist, flex, abd) of the bones with a posture
    for name, (_, _, parent) in bones.items():
        if parent is not None and parent not in W:
            raise ValueError(f'{name}: el padre {parent} debe ir antes en el esqueleto')
        Wp = W[parent] if parent else I3
        F = rotations[name]
        check_known(name)
        t_b = direction[name]
        if name in FREE:
            W[name] = Wp
            out[name] = dict(free=True, F=F, direction=t_b)
            continue
        base, side = split(name)
        if base in HAND_BONES:
            # Axes and rest angles are those of hand.py. The neutral is the extended digit (angle 0).
            fr = frames[name]
            f_b = perp(blender_to_character(fr['flex_axis']), t_b)
            a_b = perp(blender_to_character(fr['abd_axis']), f_b, t_b)
            axes = dict(twist=F.T@t_b, flex=F.T@f_b, abd=F.T@a_b)
            neutral = rotvec_to_mat(-math.radians(fr['rest_flex'])*axes['flex']-math.radians(fr['rest_abd'])*axes['abd'])
            W[name] = Wp@F@neutral@F.T
            twist_sign = 1.
        else:
            d_flex, d_abd, twist = semantics(base, side)
            Mb = frame(t_b, d_flex, d_abd)
            if base in VERTICAL or base == 'Foot':
                if base == 'Foot':
                    # Straight forward with the sole as flat as in the bind pose: a yaw, no pitch.
                    t_n = unit([0., t_b[1], math.hypot(t_b[0], t_b[2])])
                else:
                    t_n = -UP
                if base in ('LowerArm', 'LowerLeg'):
                    # In line with the parent, keeping only its sideways bend: these joints have no
                    # abduction to give, so the bind pose must not read as one outside the range.
                    Pb, Pn = pairs[parent]
                    side_b, side_n = np.cross(Pb[:, 2], Pb[:, 0]), np.cross(Pn[:, 2], Pn[:, 0])
                    t_n = unit((t_b@Pb[:, 0])*Pn[:, 0]+(t_b@side_b)*side_n)
                Mn = frame(t_n, d_flex, d_abd)
                world = Mn     # twist, flex, abd at neutral
                if base == 'LowerArm':
                    # Mid-pronation: the thumb (radial side of the hand) points forward.
                    hand = name.replace('LowerArm', 'Hand')
                    radial = np.cross(direction[hand], blender_to_character(frames[hand]['abd_axis']))
                    r = perp(radial, t_b)
                    Mb = np.stack([t_b, r, np.cross(t_b, r)], axis=1)
                    front = perp(FRONT, t_n)
                    Mn = np.stack([t_n, front, np.cross(t_n, front)], axis=1)
                if np.linalg.det(Mb)*np.linalg.det(Mn) < 0:
                    raise ValueError('Marco articular invertido en '+name)
                W[name] = Mn@Mb.T
                pairs[name] = (frame(t_b, d_flex, d_abd), world)
            else:
                W[name] = Wp
                world = Wp@Mb
            twist_sign = 1.
            if twist:
                twist_sign = 1. if np.cross(world[:, 0], twist[0])@twist[1] > 0 else -1.
            Wb = W[name]
            axes = dict(twist=twist_sign*(F.T@Wb.T@world[:, 0]), flex=F.T@Wb.T@world[:, 1], abd=F.T@Wb.T@world[:, 2])
            neutral = F.T@Wp.T@Wb@F
        rest = decompose(axes, neutral.T)
        lo = ranges(base, laxity)
        out[name] = dict(axes=axes, neutral=neutral, rest=rest, range=dict(zip(('flex', 'abd', 'twist'), lo)),
                         parent=parent, W=W[name], F=F, direction=t_b)
    return out


# ---------------------------------------------------------------- table

def _num(x, digits):
    return round(float(x), digits)+0.   # +0. turns -0.0 into 0.0


def _vec(v):
    return [_num(x, 6) for x in v]


def entry(model):
    """The JSON entry of the doc for one solved bone."""
    if model.get('free'):
        return {'free': True}
    q = mat_to_quat(model['neutral'])
    return {'axes': {k: _vec(model['axes'][k]) for k in ('flex', 'abd', 'twist')},
            'neutral': _vec(q),
            'rest': dict(zip(('flex', 'abd', 'twist'), (_num(a, 2) for a in model['rest']))),
            'range': {k: [_num(model['range'][k][0], 2), _num(model['range'][k][1], 2)] for k in ('flex', 'abd', 'twist')}}


def table(model, laxity=1.):
    return {'schema': SCHEMA, 'version': VERSION, 'laxity': float(laxity), 'units': 'deg', 'rotation': 'local_delta',
            'joints': {name: entry(m) for name, m in model.items()}}


# ---------------------------------------------------------------- GLB

JSON_CHUNK = 0x4E4F534A


def read_glb(path):
    """(json document, [(type, bytes) of the remaining chunks, byte for byte])."""
    raw = Path(path).read_bytes()
    magic, version, length = struct.unpack_from('<4sII', raw)
    if magic != b'glTF' or version != 2 or length != len(raw):
        raise ValueError('Cabecera GLB inválida: '+str(path))
    pos, doc, chunks = 12, None, []
    while pos < length:
        size, kind = struct.unpack_from('<II', raw, pos)
        body = raw[pos+8:pos+8+size]
        if kind == JSON_CHUNK and doc is None:
            doc = json.loads(body)
        else:
            chunks.append((kind, body))
        pos += 8+size
    if doc is None:
        raise ValueError('El GLB no tiene bloque JSON: '+str(path))
    return doc, chunks


def write_glb(path, doc, chunks):
    body = json.dumps(doc, separators=(',', ':'), ensure_ascii=False).encode()
    body += b' '*(-len(body) % 4)
    parts = [struct.pack('<II', len(body), JSON_CHUNK), body]
    for kind, data in chunks:
        parts += [struct.pack('<II', len(data), kind), data]
    payload = b''.join(parts)
    Path(path).write_bytes(struct.pack('<4sII', b'glTF', 2, 12+len(payload))+payload)


def node_rotations(doc, names):
    """World rest rotation (3x3) of each named node, from the node rotations of the hierarchy."""
    nodes = doc['nodes']
    parent = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}
    index = {}
    for i, n in enumerate(nodes):
        if n.get('name') in names:
            if n['name'] in index:
                raise ValueError('Nombre de hueso repetido en el GLB: '+n['name'])
            index[n['name']] = i
    missing = [n for n in names if n not in index]
    if missing:
        raise ValueError('El GLB no tiene los huesos: '+', '.join(missing))
    cache = {}
    def world(i):
        if i not in cache:
            local = quat_to_mat(nodes[i].get('rotation', [0, 0, 0, 1]))
            cache[i] = local if i not in parent else world(parent[i])@local
        return cache[i]
    return {n: world(i) for n, i in index.items()}


def from_glb(skeleton, path, laxity=1.):
    """Solve the joints of the character in a GLB. skeleton: the dict that export.py writes (skeleton.json)."""
    doc, _ = read_glb(path)
    bones = {n: (np.array(h, float), np.array(t, float), p) for n, (h, t, p) in skeleton['bones'].items()}
    frames = {n: dict(flex_axis=np.array(f['flex_axis']), abd_axis=np.array(f['abd_axis']),
                      rest_flex=f['rest_flex'], rest_abd=f['rest_abd']) for n, f in skeleton['frames'].items()}
    return solve(bones, skeleton['scale'], frames, node_rotations(doc, list(bones)), laxity)


def patch_glb(path, tab):
    """Add the table to scenes[0].extras.joint_limits and each entry to nodes[i].extras.joint_limit."""
    doc, chunks = read_glb(path)
    scene = doc['scenes'][doc.get('scene', 0)]
    scene.setdefault('extras', {})['joint_limits'] = tab
    named = {}
    for node in doc['nodes']:
        if node.get('name') in tab['joints']:
            named[node['name']] = node
            node.setdefault('extras', {})['joint_limit'] = tab['joints'][node['name']]
    if len(named) != len(tab['joints']):
        raise ValueError('Faltan huesos en el GLB: '+', '.join(sorted(set(tab['joints'])-set(named))))
    write_glb(path, doc, chunks)


def embed(skeleton, path, laxity=1.):
    """Compute the table of a GLB written by export.py, patch the file and return the table."""
    tab = table(from_glb(skeleton, path, laxity), laxity)
    patch_glb(path, tab)
    return tab
