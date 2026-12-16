"""Reference resolver and validator for the `character-joint-limits` format.

Pure Python and NumPy, no Blender. Implements the contract in docs/joint_limits.md:
local rotation = rest * delta, delta = neutral * anatomical, anatomical = swing * twist
around axes.twist. Quaternions are [x, y, z, w] like glTF, angles are in degrees.

Library: quaternion helpers, decompose/compose/clamp for one table entry, load_limits,
a minimal GLB reader/writer, check_glb, fix_glb and check_pose. CLI: check, fix, pose.
"""
import argparse
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np

SCHEMA = 'character-joint-limits'
VERSION = 1
AXES = ('flex', 'abd', 'twist')
IDENTITY = np.array([0., 0., 0., 1.])
EPS_DEG = 1e-9  # excess below this is numeric noise

# --- Quaternions [x, y, z, w] -------------------------------------------------


def qnorm(q):
    q = np.asarray(q, dtype=float)
    n = np.linalg.norm(q)
    return IDENTITY.copy() if n < 1e-12 else q/n


def qmul(a, b):
    """Hamilton product a*b: b is applied first."""
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return np.array([aw*bx + ax*bw + ay*bz - az*by,
                     aw*by - ax*bz + ay*bw + az*bx,
                     aw*bz + ax*by - ay*bx + az*bw,
                     aw*bw - ax*bx - ay*by - az*bz])


def qconj(q):
    return np.array([-q[0], -q[1], -q[2], q[3]])


def qaxis_angle(axis, angle):
    """Rotation of `angle` radians around the (not necessarily unit) axis."""
    axis = np.asarray(axis, dtype=float)
    n = np.linalg.norm(axis)
    if n < 1e-12:
        return IDENTITY.copy()
    s = math.sin(angle/2)/n
    return np.array([axis[0]*s, axis[1]*s, axis[2]*s, math.cos(angle/2)])


def qfrom_rotvec(v):
    v = np.asarray(v, dtype=float)
    return qaxis_angle(v, float(np.linalg.norm(v)))


def qto_rotvec(q):
    """Rotation vector (axis * angle, radians) of the shortest rotation equal to q."""
    q = qnorm(q)
    if q[3] < 0:
        q = -q
    n = float(np.linalg.norm(q[:3]))
    if n < 1e-12:
        return 2*q[:3]
    return q[:3]/n*(2*math.atan2(n, q[3]))


def qdot(a, b):
    return float(np.dot(a, b))


def qangle_deg(a, b):
    """Angle in degrees between two rotations (sign invariant)."""
    d = min(1., abs(qdot(qnorm(a), qnorm(b))))
    return math.degrees(2*math.acos(d))


# --- One table entry ------------------------------------------------------------


def is_free(entry):
    return bool(entry.get('free'))


def _unit(v):
    v = np.asarray(v, dtype=float)
    n = np.linalg.norm(v)
    return v/n if n > 1e-12 else v


def _frame(entry):
    ax = entry['axes']
    return (_unit(ax['flex']), _unit(ax['abd']), _unit(ax['twist']),
            qnorm(entry.get('neutral', IDENTITY)))


def decompose(entry, delta):
    """Anatomical angles (flex, abd, twist) in degrees of a local delta quaternion.

    The swing vector is exact while its angle stays under 180 degrees, which the
    per-quadrant ellipse guarantees for any in-range pose.
    """
    flex, abd, tw, neutral = _frame(entry)
    anat = qnorm(qmul(qconj(neutral), qnorm(delta)))
    if anat[3] < 0:
        anat = -anat
    p = float(np.dot(anat[:3], tw))
    twist_angle = 2*math.atan2(p, anat[3])
    twist = qaxis_angle(tw, twist_angle)
    swing = qmul(anat, qconj(twist))
    rv = qto_rotvec(swing)
    return (math.degrees(float(np.dot(rv, flex))), math.degrees(float(np.dot(rv, abd))),
            math.degrees(twist_angle))


def compose(entry, flex, abd, twist):
    """Local delta quaternion for the anatomical angles (degrees): neutral * swing * twist."""
    fx, ab, tw, neutral = _frame(entry)
    swing = qfrom_rotvec(math.radians(flex)*fx + math.radians(abd)*ab)
    twist_q = qaxis_angle(tw, math.radians(twist))
    return qnorm(qmul(neutral, qmul(swing, twist_q)))


def _clamp_interval(x, lo, hi):
    return min(max(x, lo), hi)


def clamp_angles(entry, flex, abd, twist):
    """Clamp anatomical angles to the entry's range. Returns (flex, abd, twist)."""
    rng = entry['range']
    twist = _clamp_interval(twist, *rng['twist'])
    f_lo, f_hi = rng['flex']
    a_lo, a_hi = rng['abd']
    sf = f_hi if flex >= 0 else -f_lo
    sa = a_hi if abd >= 0 else -a_lo
    sf, sa = max(sf, 0.), max(sa, 0.)
    if sf == 0 or sa == 0:
        flex = 0. if sf == 0 else _clamp_interval(flex, f_lo, f_hi)
        abd = 0. if sa == 0 else _clamp_interval(abd, a_lo, a_hi)
    else:
        r = (flex/sf)**2 + (abd/sa)**2
        if r > 1:
            k = 1/math.sqrt(r)
            flex, abd = flex*k, abd*k
    return flex, abd, twist


def clamp(entry, delta):
    """Clamp a local delta quaternion to the entry's limits.

    Returns (clamped_delta, info). info: `angles` and `clamped` (flex/abd/twist in
    degrees before and after), `axes_excess` (degrees beyond the range per axis, 0 if
    inside), `excess` (their maximum) and `free`. Free joints pass through untouched.
    """
    delta = qnorm(delta)
    if is_free(entry):
        zero = dict.fromkeys(AXES, 0.)
        return delta, {'angles': dict(zero), 'clamped': dict(zero), 'axes_excess': dict(zero),
                       'excess': 0., 'free': True}
    angles = decompose(entry, delta)
    clamped = clamp_angles(entry, *angles)
    # float noise from the quaternion round trip must not count as a violation
    axes_excess = {k: (abs(a - c) if abs(a - c) > EPS_DEG else 0.) for k, a, c in zip(AXES, angles, clamped)}
    excess = max(axes_excess.values())
    info = {'angles': dict(zip(AXES, angles)), 'clamped': dict(zip(AXES, clamped)),
            'axes_excess': axes_excess, 'excess': excess, 'free': False}
    if excess == 0:
        return delta, info
    return compose(entry, *clamped), info


# --- Limits tables ----------------------------------------------------------------


class LimitsError(ValueError):
    """Invalid or incompatible limits table."""


def validate_table(table, source='tabla'):
    if not isinstance(table, dict):
        raise LimitsError(f'{source}: la tabla de límites no es un objeto JSON')
    if table.get('schema') != SCHEMA:
        raise LimitsError(f'{source}: esquema "{table.get("schema")}" no reconocido '
                          f'(se esperaba "{SCHEMA}")')
    ver = table.get('version')
    if not isinstance(ver, int) or isinstance(ver, bool):
        raise LimitsError(f'{source}: versión inválida: {ver!r}')
    if ver != VERSION:
        raise LimitsError(f'{source}: versión {ver} no compatible (este lector entiende la {VERSION})')
    if not isinstance(table.get('joints'), dict):
        raise LimitsError(f'{source}: falta "joints" en la tabla')
    for name, e in table['joints'].items():
        if is_free(e):
            continue
        for key in ('axes', 'range'):
            if key not in e:
                raise LimitsError(f'{source}: el hueso {name} no tiene "{key}"')
        if any(k not in e['axes'] or k not in e['range'] for k in AXES):
            raise LimitsError(f'{source}: el hueso {name} no define flex, abd y twist')
    return table


def load_limits(path):
    """Read a limits table from a .glb (scene extras), a -control.json or a bare table json."""
    path = Path(path)
    if path.suffix.lower() == '.glb' or path.read_bytes()[:4] == b'glTF':
        glb = read_glb(path)
        scenes = glb.json.get('scenes') or [{}]
        table = (scenes[0].get('extras') or {}).get('joint_limits')
        if table is None:
            raise LimitsError(f'{path}: el GLB no trae scenes[0].extras.joint_limits')
        return validate_table(table, str(path))
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as e:
        raise LimitsError(f'{path}: no se pudo leer el JSON ({e})')
    if isinstance(data, list):  # control.json: list of LOD reports
        for lod in data:
            if isinstance(lod, dict) and lod.get('joint_limits'):
                return validate_table(lod['joint_limits'], str(path))
        raise LimitsError(f'{path}: ningún LOD trae "joint_limits"')
    if isinstance(data, dict) and 'joints' not in data and isinstance(data.get('joint_limits'), dict):
        data = data['joint_limits']
    return validate_table(data, str(path))


# --- Minimal GLB reader / writer -------------------------------------------------------

_JSON_CHUNK, _BIN_CHUNK = 0x4E4F534A, 0x004E4942
_DTYPES = {5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
_NCOMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT2': 4, 'MAT3': 9, 'MAT4': 16}


class Glb:
    """A parsed GLB: `json` (dict) and `bin` (bytes of the first BIN chunk)."""

    def __init__(self, json_data, bin_data):
        self.json = json_data
        self.bin = bin_data

    def node_names(self):
        return {n['name']: i for i, n in enumerate(self.json.get('nodes', [])) if 'name' in n}

    def rest_rotation(self, node):
        return qnorm(self.json['nodes'][node].get('rotation', IDENTITY))

    def read_accessor(self, index):
        """Accessor data as a float64 array of shape (count, components); honours byteStride."""
        acc = self.json['accessors'][index]
        if 'bufferView' not in acc or 'sparse' in acc:
            raise ValueError(f'accessor {index}: sin bufferView o disperso (no soportado)')
        bv = self.json['bufferViews'][acc['bufferView']]
        dtype = np.dtype(_DTYPES[acc['componentType']])
        n = _NCOMP[acc['type']]
        stride = bv.get('byteStride') or dtype.itemsize*n
        offset = bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
        arr = np.ndarray((acc['count'], n), dtype=dtype, buffer=self.bin, offset=offset,
                         strides=(stride, dtype.itemsize))
        return arr.astype(float)

    def append_vec4(self, values):
        """Append float32 VEC4 data as a new bufferView + accessor; returns the accessor index."""
        data = np.asarray(values, dtype='<f4').reshape(-1, 4).tobytes()
        pad = (-len(self.bin)) % 4
        self.bin = self.bin + b'\0'*pad
        views = self.json.setdefault('bufferViews', [])
        views.append({'buffer': 0, 'byteOffset': len(self.bin), 'byteLength': len(data)})
        self.bin = self.bin + data
        self.json['buffers'][0]['byteLength'] = len(self.bin)
        accs = self.json.setdefault('accessors', [])
        accs.append({'bufferView': len(views) - 1, 'componentType': 5126,
                     'count': len(data)//16, 'type': 'VEC4'})
        return len(accs) - 1


def parse_glb(blob):
    if len(blob) < 20 or blob[:4] != b'glTF':
        raise ValueError('no es un GLB (falta la cabecera glTF)')
    version, length = struct.unpack_from('<II', blob, 4)
    if version != 2:
        raise ValueError(f'versión de GLB no soportada: {version}')
    pos, js, bn = 12, None, b''
    end = min(length, len(blob))
    while pos + 8 <= end:
        size, kind = struct.unpack_from('<II', blob, pos)
        body = blob[pos + 8:pos + 8 + size]
        if kind == _JSON_CHUNK and js is None:
            js = json.loads(body.decode('utf-8'))
        elif kind == _BIN_CHUNK and not bn:
            bn = bytes(body)
        pos += 8 + size
    if js is None:
        raise ValueError('el GLB no tiene bloque JSON')
    return Glb(js, bn)


def read_glb(path):
    return parse_glb(Path(path).read_bytes())


def glb_bytes(glb):
    js = json.dumps(glb.json, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    js += b' '*((-len(js)) % 4)
    bn = glb.bin + b'\0'*((-len(glb.bin)) % 4)
    total = 12 + 8 + len(js) + (8 + len(bn) if bn else 0)
    out = struct.pack('<4sII', b'glTF', 2, total) + struct.pack('<II', len(js), _JSON_CHUNK) + js
    if bn:
        out += struct.pack('<II', len(bn), _BIN_CHUNK) + bn
    return out


def write_glb(glb, path):
    Path(path).write_bytes(glb_bytes(glb))


# --- Animation channels ---------------------------------------------------------------------


def _rotation_channels(glb, joints):
    """Yield (anim_index, clip, channel, node_index, bone, entry) for limited rotation channels."""
    nodes = glb.json.get('nodes', [])
    for ai, anim in enumerate(glb.json.get('animations', [])):
        clip = anim.get('name', f'animation_{ai}')
        for ch in anim.get('channels', []):
            tgt = ch.get('target', {})
            if tgt.get('path') != 'rotation' or 'node' not in tgt:
                continue
            bone = nodes[tgt['node']].get('name')
            entry = joints.get(bone)
            if entry is None or is_free(entry):
                continue
            yield ai, clip, ch, tgt['node'], bone, entry


def _sampler(glb, ai, ch):
    return glb.json['animations'][ai]['samplers'][ch['sampler']]


def _value_rows(sampler, count):
    """Row indices of the keyframe values in the output accessor (CUBICSPLINE has 3 per key)."""
    if sampler.get('interpolation') == 'CUBICSPLINE':
        return np.arange(count)*3 + 1
    return np.arange(count)


def _as_table(limits):
    return limits if 'joints' in limits else validate_table(limits)


def _report(items, tolerance, source):
    items.sort(key=lambda v: -v['excess'])
    bones = {}
    for v in items:
        bones.setdefault(v['bone'], []).append(v)
    summary = [{'bone': b, 'violations': len(vs), 'worst': vs[0]['excess'], 'worst_item': vs[0]}
               for b, vs in bones.items()]
    summary.sort(key=lambda s: -s['worst'])
    return {'source': str(source), 'tolerance_deg': tolerance, 'violation_count': len(items),
            'bone_count': len(bones), 'bones': summary, 'violations': items}


def check_glb(anim_glb, limits, tolerance_deg=0.5):
    """Report every rotation keyframe outside the limits.

    `anim_glb` is a path or a Glb. Bones are matched by node name, and each node's
    own rotation in that file is the rest pose. Returns a dict with `violations`
    (worst first: clip, bone, frame, time, angles, axes_excess, excess) and a summary.
    """
    glb = anim_glb if isinstance(anim_glb, Glb) else read_glb(anim_glb)
    joints = _as_table(limits)['joints']
    items = []
    for ai, clip, ch, node, bone, entry in _rotation_channels(glb, joints):
        smp = _sampler(glb, ai, ch)
        times = glb.read_accessor(smp['input'])[:, 0]
        out = glb.read_accessor(smp['output'])
        rows = _value_rows(smp, len(times))
        rest_inv = qconj(glb.rest_rotation(node))
        for frame, row in enumerate(rows):
            _, info = clamp(entry, qmul(rest_inv, qnorm(out[row])))
            if info['excess'] > tolerance_deg:
                items.append({'clip': clip, 'bone': bone, 'frame': frame, 'time': float(times[frame]),
                              'angles': info['angles'], 'axes_excess': info['axes_excess'],
                              'excess': info['excess']})
    return _report(items, tolerance_deg, anim_glb if not isinstance(anim_glb, Glb) else 'glb')


def fix_glb(anim_glb, limits, out, epsilon_deg=1e-3):
    """Clamp every limited rotation keyframe and write a new GLB to `out`.

    Changed channels get a new sampler pointing at a new accessor appended to the BIN
    chunk; the original BIN bytes and every other part of the file stay as they were.
    Quaternions are normalized and sign-continuous between consecutive keys. Keys
    that exceed the range by less than `epsilon_deg` (float32 noise) are left as they are.
    Returns {'channels': changed channel count, 'keys': keys that were clamped}.
    """
    glb = anim_glb if isinstance(anim_glb, Glb) else read_glb(anim_glb)
    joints = _as_table(limits)['joints']
    channels = changed_keys = 0
    for ai, clip, ch, node, bone, entry in list(_rotation_channels(glb, joints)):
        smp = _sampler(glb, ai, ch)
        out_data = glb.read_accessor(smp['output'])
        rows = _value_rows(smp, glb.json['accessors'][smp['input']]['count'])
        rest = glb.rest_rotation(node)
        rest_inv = qconj(rest)
        new = out_data.copy()
        prev = None
        n_clamped = 0
        for row in rows:
            q = qnorm(out_data[row])
            cd, info = clamp(entry, qmul(rest_inv, q))
            if info['excess'] > epsilon_deg:  # float32 keys carry ~1e-5 degree noise
                q = qnorm(qmul(rest, cd))
                n_clamped += 1
            ref = out_data[row] if prev is None else prev
            if qdot(q, ref) < 0:
                q = -q
            new[row] = q
            prev = q
        if not np.allclose(new, out_data, atol=1e-7):
            acc = glb.append_vec4(new)
            anim = glb.json['animations'][ai]
            anim['samplers'].append(dict(smp, output=acc))
            ch['sampler'] = len(anim['samplers']) - 1
            channels += 1
            changed_keys += n_clamped
    write_glb(glb, out)
    return {'channels': channels, 'keys': changed_keys}


def check_pose(pose, limits, rest=None):
    """Check {bone: [x, y, z, w]} local rotations. `rest` maps bone -> rest quaternion;
    with rest=None the given quaternions are taken as deltas. Bones missing from the
    table are listed under `unknown`. Returns the same report shape as check_glb."""
    joints = _as_table(limits)['joints']
    items, unknown = [], []
    for bone, q in pose.items():
        entry = joints.get(bone)
        if entry is None:
            unknown.append(bone)
            continue
        if is_free(entry):
            continue
        q = qnorm(q)
        if rest is not None:
            if bone not in rest:
                raise ValueError(f'falta la rotación de reposo de {bone}')
            q = qmul(qconj(qnorm(rest[bone])), q)
        _, info = clamp(entry, q)
        if info['excess'] > 0:
            items.append({'bone': bone, 'angles': info['angles'], 'axes_excess': info['axes_excess'],
                          'excess': info['excess']})
    rep = _report(items, 0., 'pose')
    rep['unknown'] = unknown
    return rep


# --- CLI -----------------------------------------------------------------------------------------


def _plural(n, one, many):
    return f'{n} {one if n == 1 else many}'


def _fmt_axes(angles, excess):
    return ', '.join(f'{k} {angles[k]:+.1f}°' + (f' (sobran {excess[k]:.1f}°)' if excess[k] > 1e-9 else '')
                     for k in AXES)


def print_report(rep, show_all=False, out=sys.stdout):
    n, m = rep['violation_count'], rep['bone_count']
    if n == 0:
        print('Sin violaciones.', file=out)
        return
    print(f'{_plural(n, "violación", "violaciones")} en {_plural(m, "hueso", "huesos")} '
          f'(tolerancia {rep["tolerance_deg"]:g}°, peor primero)', file=out)
    for s in rep['bones']:
        w = s['worst_item']
        where = f'clip "{w["clip"]}", cuadro {w["frame"]}, t={w["time"]:.3f} s' if 'clip' in w else 'pose'
        print(f'  {s["bone"]}: {_plural(s["violations"], "violación", "violaciones")}, '
              f'peor {s["worst"]:.1f}° ({where})', file=out)
        print(f'      {_fmt_axes(w["angles"], w["axes_excess"])}', file=out)
    if show_all:
        print('Todas:', file=out)
        for v in rep['violations']:
            where = f'{v["clip"]}/cuadro {v["frame"]}/t={v["time"]:.3f}' if 'clip' in v else 'pose'
            print(f'  {v["bone"]} {where}: {_fmt_axes(v["angles"], v["axes_excess"])}', file=out)
    for b in rep.get('unknown', []):
        print(f'Aviso: {b} no está en la tabla de límites', file=out)


def _limits_for(args, default_glb=None):
    src = args.limits or default_glb
    if not src:
        raise LimitsError('falta --limits')
    return load_limits(src)


def _cmd_check(args):
    rep = check_glb(args.file, _limits_for(args, args.file), args.tolerance)
    if args.json:
        print(json.dumps(rep, indent=2))
    else:
        print_report(rep, args.all)
    return 1 if rep['violation_count'] else 0


def _cmd_fix(args):
    res = fix_glb(args.file, _limits_for(args, args.file), args.out)
    print(f'{_plural(res["keys"], "cuadro corregido", "cuadros corregidos")} en '
          f'{_plural(res["channels"], "canal", "canales")}; escrito {args.out}')
    return 0


def _cmd_pose(args):
    limits = _limits_for(args)
    pose = json.loads(Path(args.file).read_text(encoding='utf-8'))
    rest = None
    if args.rest:
        glb = read_glb(args.rest)
        rest = {name: glb.rest_rotation(i) for name, i in glb.node_names().items()}
    rep = check_pose(pose, limits, rest)
    if args.json:
        print(json.dumps(rep, indent=2))
    else:
        print_report(rep, args.all)
    return 1 if rep['violation_count'] else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description='Valida y corrige rotaciones con los límites articulares del GLB.')
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('check', help='revisa las animaciones de un GLB')
    p.add_argument('file')
    p.add_argument('--limits', help='GLB, -control.json o tabla JSON (por omisión, el propio archivo)')
    p.add_argument('--tolerance', type=float, default=0.5, help='grados de margen (0.5)')
    p.add_argument('--json', action='store_true', help='salida JSON')
    p.add_argument('--all', action='store_true', help='lista todas las violaciones')
    p.set_defaults(fn=_cmd_check)
    p = sub.add_parser('fix', help='recorta los cuadros clave y escribe un GLB nuevo')
    p.add_argument('file')
    p.add_argument('--limits', help='GLB, -control.json o tabla JSON (por omisión, el propio archivo)')
    p.add_argument('--out', required=True)
    p.set_defaults(fn=_cmd_fix)
    p = sub.add_parser('pose', help='revisa un JSON {hueso: [x, y, z, w]}')
    p.add_argument('file')
    p.add_argument('--limits', required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--rest', help='GLB del rig con las rotaciones de reposo')
    g.add_argument('--delta', action='store_true', help='los cuaterniones ya son deltas respecto del reposo')
    p.add_argument('--json', action='store_true', help='salida JSON')
    p.add_argument('--all', action='store_true', help='lista todas las violaciones')
    p.set_defaults(fn=_cmd_pose)
    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except (LimitsError, ValueError, OSError, KeyError) as e:
        print(f'Error: {e}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
