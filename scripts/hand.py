"""Anatomical hand model: joints, limits, couplings and pose layers.

Pure Python and NumPy, so poses can be resolved, tested and reused without Blender.
Angles are in degrees. Flexion is positive toward the palm. Abduction is positive
toward the thumb side. A resolved pose is a flat dict of joint keys, always in
JOINTS order and rounded to 0.01 degrees, so the same input gives the same bytes.

Layers, coarse to fine: synergies (grip, spread), one value per digit
(curl, spread or opposition), joint angles (overrides). Sources are applied in
order (preset chain, then the instance). Within each source the coarse layers go
first, and a later or finer value replaces what it covers.
"""
import json
import math
import re
from pathlib import Path

import numpy as np

FINGERS = ('index', 'middle', 'ring', 'little')
DIGITS = ('thumb',) + FINGERS
BONES = {
    'thumb': ('ThumbMetacarpal', 'ThumbProximal', 'ThumbDistal'),
    'index': ('IndexProximal', 'IndexIntermediate', 'IndexDistal'),
    'middle': ('MiddleProximal', 'MiddleIntermediate', 'MiddleDistal'),
    'ring': ('RingProximal', 'RingIntermediate', 'RingDistal'),
    'little': ('LittleProximal', 'LittleIntermediate', 'LittleDistal'),
}
# key -> (bone without side, axis, low, high). Typical active adult ranges.
JOINTS = {
    'wrist_flex': ('Hand', 'flex', -70., 80.),
    'wrist_dev': ('Hand', 'dev', -20., 30.),
    'thumb_cmc_flex': ('ThumbMetacarpal', 'flex', -15., 50.),
    'thumb_cmc_abd': ('ThumbMetacarpal', 'abd', 0., 60.),
    'thumb_mcp_flex': ('ThumbProximal', 'flex', 0., 60.),
    'thumb_ip_flex': ('ThumbDistal', 'flex', -10., 80.),
}
ABDUCTION = {'index': 20., 'middle': 10., 'ring': 15., 'little': 25.}
for _f in FINGERS:
    _p, _i, _d = BONES[_f]
    JOINTS[_f+'_mcp_flex'] = (_p, 'flex', -20., 95. if _f == 'little' else 90.)
    JOINTS[_f+'_mcp_abd'] = (_p, 'abd', -ABDUCTION[_f], ABDUCTION[_f])
    JOINTS[_f+'_pip_flex'] = (_i, 'flex', 0., 105.)
    JOINTS[_f+'_dip_flex'] = (_d, 'flex', -5., 80.)

DIP_RATIO = .67          # Deep flexor tendon: the distal joint follows the middle one.
DIP_TOLERANCE = 15.
RING_TOLERANCE = 45.     # Tendon junctions tie the ring finger to its neighbours.
THUMB_ACROSS = 15.       # The thumb crosses the palm only once it leaves the palm plane.
# Fingers converge toward the scaphoid as they flex. Radial tilt at full MCP flexion.
CONVERGENCE = {'index': 0., 'middle': 2., 'ring': 5., 'little': 9.}
# Normalised curl -> MCP and PIP flexion.
CURL = {'index': (85., 100.), 'middle': (88., 102.), 'ring': (90., 104.), 'little': (92., 105.)}
SPREAD = {'index': 1., 'middle': .3, 'ring': -.6, 'little': -1.}
LAYER_KEYS = {'preset', 'grip', 'spread', 'wrist', 'overrides', *DIGITS}
NAME = re.compile(r'[a-z0-9_]{1,40}')
PRESET_FILE = Path(__file__).resolve().parents[1]/'presets'/'hand_poses.json'


class PoseError(ValueError):
    pass


def limits(laxity=1.):
    return {k: (lo*laxity, hi*laxity) for k, (_, _, lo, hi) in JOINTS.items()}


def load_presets(*extra):
    """Built-in presets, then project files. A later file replaces a preset of the same name."""
    presets = {}
    for path in (PRESET_FILE, *extra):
        data = json.loads(Path(path).read_text())
        if not isinstance(data, dict):
            raise PoseError(f'{path}: se esperaba un objeto con presets por nombre')
        for name, pose in data.items():
            if not NAME.fullmatch(name):
                raise PoseError(f'{path}: nombre de preset inválido {name!r} (a-z, 0-9, _)')
            check(pose, f'{path}:{name}')
            presets[name] = pose
    return presets


def _number(value, low, high, where):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise PoseError(f'{where} requiere un número de {low} a {high}; recibí {value!r}')


def check(pose, where='pose'):
    """Validate the shape of a pose. Anatomical limits are enforced later, by resolve."""
    if isinstance(pose, str):
        return
    if not isinstance(pose, dict):
        raise PoseError(f'{where}: va un nombre de preset o un objeto')
    unknown = set(pose)-LAYER_KEYS
    if unknown:
        raise PoseError(f'{where}: claves desconocidas {sorted(unknown)}. Valen: {sorted(LAYER_KEYS)}')
    if 'preset' in pose and (not isinstance(pose['preset'], str) or not NAME.fullmatch(pose['preset'])):
        raise PoseError(f'{where}.preset debe ser un nombre')
    if 'grip' in pose:
        _number(pose['grip'], 0, 1, where+'.grip')
    if 'spread' in pose:
        _number(pose['spread'], -1, 1, where+'.spread')
    for digit in DIGITS:
        value = pose.get(digit, {})
        if not isinstance(value, dict):
            raise PoseError(f'{where}.{digit} debe ser un objeto')
        allowed = {'curl', 'opposition'} if digit == 'thumb' else {'curl', 'spread'}
        if set(value)-allowed:
            raise PoseError(f'{where}.{digit}: valen {sorted(allowed)}')
        for k, v in value.items():
            _number(v, -1 if k == 'spread' else 0, 1, f'{where}.{digit}.{k}')
    wrist = pose.get('wrist', {})
    if not isinstance(wrist, dict) or set(wrist)-{'flex', 'dev'}:
        raise PoseError(f'{where}.wrist admite flex y dev, en grados')
    for k, v in wrist.items():
        _number(v, -180, 180, f'{where}.wrist.{k}')
    overrides = pose.get('overrides', {})
    if not isinstance(overrides, dict) or set(overrides)-set(JOINTS):
        raise PoseError(f'{where}.overrides: claves válidas {list(JOINTS)}')
    for k, v in overrides.items():
        _number(v, -180, 180, f'{where}.overrides.{k}')


def _chain(pose, presets, seen=()):
    """Sources from the deepest preset to the pose itself."""
    if isinstance(pose, str):
        pose = {'preset': pose}
    check(pose)
    name = pose.get('preset')
    if name is None:
        return [pose]
    if name in seen:
        raise PoseError('Presets en ciclo: '+' -> '.join((*seen, name)))
    if name not in presets:
        raise PoseError(f'Preset de mano desconocido {name!r}. Hay: {", ".join(sorted(presets))}')
    return _chain(presets[name], presets, (*seen, name))+[pose]


def _flex_keys(digit):
    if digit == 'thumb':
        return ['thumb_cmc_flex', 'thumb_mcp_flex', 'thumb_ip_flex']
    return [digit+'_mcp_flex', digit+'_pip_flex', digit+'_dip_flex']


def resolve(pose=None, laxity=1., presets=None, strict=False):
    """Return {'angles': {...}, 'warnings': [...]} for one hand."""
    presets = load_presets() if presets is None else presets
    state = {d: dict(curl=0., spread=0.) for d in FINGERS}
    state['thumb'] = dict(curl=0., opposition=0.)
    explicit = {}
    wrist = dict(flex=0., dev=0.)
    # Every pose starts from the relaxed hand, so a partial pose is always complete.
    sources = [presets['relaxed']]+_chain('relaxed' if pose is None else pose, presets)
    for src in sources:
        if 'grip' in src:
            g = src['grip']
            for i, d in enumerate(FINGERS):
                state[d]['curl'] = min(1., g*(1+.06*i))
            state['thumb'].update(curl=.6*g, opposition=.3+.5*g)
            for d in DIGITS:
                for k in _flex_keys(d):
                    explicit.pop(k, None)
        if 'spread' in src:
            for d in FINGERS:
                state[d]['spread'] = src['spread']
                explicit.pop(d+'_mcp_abd', None)
        for d in DIGITS:
            for k, v in src.get(d, {}).items():
                state[d][k] = v
                if k == 'curl':
                    for key in _flex_keys(d):
                        explicit.pop(key, None)
                elif k == 'spread':
                    explicit.pop(d+'_mcp_abd', None)
                else:
                    explicit.pop('thumb_cmc_abd', None)
                    explicit.pop('thumb_cmc_flex', None)
        for k, v in src.get('wrist', {}).items():
            wrist[k] = v
            explicit.pop('wrist_'+k, None)
        explicit.update(src.get('overrides', {}))

    angles = {'wrist_flex': wrist['flex'], 'wrist_dev': wrist['dev']}
    t = state['thumb']
    angles.update(thumb_cmc_flex=35*t['opposition']+10*t['curl'], thumb_cmc_abd=55*t['opposition'],
                  thumb_mcp_flex=55*t['curl'], thumb_ip_flex=70*t['curl'])
    for d in FINGERS:
        mcp, pip = CURL[d]
        angles[d+'_mcp_flex'] = state[d]['curl']*mcp
        angles[d+'_mcp_abd'] = state[d]['spread']*SPREAD[d]*ABDUCTION[d]
        angles[d+'_pip_flex'] = state[d]['curl']*pip
        angles[d+'_dip_flex'] = DIP_RATIO*angles[d+'_pip_flex']
    angles.update(explicit)

    warnings = []
    def set_(key, value, code):
        if abs(value-angles[key]) > .005:
            warnings.append(dict(code=code, key=key, requested=round(angles[key], 2), applied=round(value, 2)))
        angles[key] = value
    lim = limits(laxity)
    def clamp_all():
        for key, (lo, hi) in lim.items():
            set_(key, min(hi, max(lo, angles[key])), 'POSE_LIMIT')
    # A derived distal angle follows its middle joint after that one is limited.
    for d in FINGERS:
        lo, hi = lim[d+'_pip_flex']
        set_(d+'_pip_flex', min(hi, max(lo, angles[d+'_pip_flex'])), 'POSE_LIMIT')
        if d+'_dip_flex' not in explicit:
            angles[d+'_dip_flex'] = DIP_RATIO*angles[d+'_pip_flex']
    clamp_all()
    for d in FINGERS:
        pip = angles[d+'_pip_flex']
        lo, hi = DIP_RATIO*pip-DIP_TOLERANCE, DIP_RATIO*pip+DIP_TOLERANCE
        set_(d+'_dip_flex', min(hi, max(lo, angles[d+'_dip_flex'])), 'POSE_COUPLING')
    mean = (angles['middle_mcp_flex']+angles['little_mcp_flex'])/2
    reach = RING_TOLERANCE*laxity
    set_('ring_mcp_flex', min(mean+reach, max(mean-reach, angles['ring_mcp_flex'])), 'POSE_COUPLING')
    for d in FINGERS:
        key = d+'_mcp_abd'
        flexed = min(1., max(0., angles[d+'_mcp_flex']/90))
        room = ABDUCTION[d]*laxity*max(.1, 1-flexed)
        set_(key, min(room, max(-room, angles[key])), 'POSE_COUPLING')
        if key not in explicit:
            angles[key] += CONVERGENCE[d]*flexed
    set_('thumb_cmc_flex', min(angles['thumb_cmc_flex'], angles['thumb_cmc_abd']+THUMB_ACROSS), 'POSE_COUPLING')
    clamp_all()
    if strict and warnings:
        raise PoseError('Pose fuera de anatomía: '+'; '.join(f"{w['code']} {w['key']} {w['requested']}→{w['applied']}" for w in warnings))
    return dict(angles={k: round(angles[k]+0., 2) for k in JOINTS}, warnings=warnings)


# ---------------------------------------------------------------- axes and rest angles

def _unit(v):
    v = np.asarray(v, float)
    return v/max(1e-12, np.linalg.norm(v))


def _ortho(v, *against):
    v = np.asarray(v, float)
    for a in against:
        a = _unit(a)
        v = v-(v@a)*a
    return _unit(v)


def _angle(child, parent, toward):
    """Signed angle of child away from parent, toward a direction, in degrees."""
    d = _unit(parent)
    p = _ortho(toward, d)
    return math.degrees(math.atan2(child@p, child@d))


def axes(bones, palmar, frame):
    """Rotation axes and rest angles per joint, in armature space.

    bones: name -> (head, tail, parent) in armature coordinates.
    palmar: bone name -> palmar direction (digits), armature coordinates.
    frame: side -> dict(palmar, radial) of each palm.
    A rotation about flex_axis moves the bone toward the palm; about abd_axis,
    toward the thumb (fingers), out of the palm plane (thumb CMC) or toward the
    little finger (wrist deviation).
    """
    out = {}
    for side in ('Left', 'Right'):
        h0, h1, _ = bones[side+'Hand']
        hand_y = _unit(np.asarray(h1)-h0)
        hand_p = _ortho(frame[side]['palmar'], hand_y)
        hand_r = _ortho(frame[side]['radial'], hand_y, hand_p)
        out[side+'Hand'] = dict(flex_axis=np.cross(hand_y, hand_p), abd_axis=np.cross(hand_y, -hand_r),
                                rest_flex=0., rest_abd=0.)
        for digit, names in BONES.items():
            for j, name in enumerate(names):
                head, tail, parent = bones[side+name]
                y = _unit(np.asarray(tail)-head)
                p = _ortho(palmar[side+name], y)
                if digit == 'thumb' and j == 0:
                    across = _ortho(-hand_r, y)
                    out[side+name] = dict(flex_axis=_unit(np.cross(y, across)),
                                          abd_axis=_unit(np.cross(y, _ortho(hand_p, y))),
                                          rest_flex=0., rest_abd=math.degrees(math.asin(np.clip(y@hand_p, -1, 1))))
                    continue
                if j == 0:
                    up = _unit(np.asarray(head)-h0)
                else:
                    ph, pt, _ = bones[parent]
                    up = _unit(np.asarray(pt)-ph)
                r = _ortho(hand_r, y, p)
                out[side+name] = dict(flex_axis=_unit(np.cross(y, p)), abd_axis=_unit(np.cross(y, r)),
                                      rest_flex=_angle(y, up, p),
                                      rest_abd=_angle(y, up, r) if j == 0 and digit != 'thumb' else 0.)
    return out


def rotations(angles, side, frames):
    """Per bone: list of (axis, radians) in armature rest space, applied right to left."""
    out = {}
    for key, (bone, axis, _, _) in JOINTS.items():
        name = side+bone
        f = frames[name]
        entry = out.setdefault(name, {'flex': 0., 'abd': 0.})
        rest = f['rest_flex'] if axis == 'flex' else f['rest_abd']
        entry['flex' if axis == 'flex' else 'abd'] = math.radians(angles[key]-rest)
    return {name: [(frames[name]['abd_axis'], v['abd']), (frames[name]['flex_axis'], v['flex'])]
            for name, v in out.items()}


# ---------------------------------------------------------------- clips

def clips(spec, laxity=1., presets=None, strict=False):
    """Resolve a pose file: {"clips": {name: {"fps": 24, "keys": [{"frame": 1, "right": ..., "left": ...}]}}}.

    "both" applies one pose to each hand. A missing side stays in rest. "rest" is the bind pose.
    """
    if not isinstance(spec, dict) or set(spec)-{'clips', 'presets'} or not isinstance(spec.get('clips'), dict):
        raise PoseError('El archivo de poses lleva {"clips": {...}} y opcionalmente {"presets": {...}}')
    presets = dict(load_presets() if presets is None else presets)
    for name, pose in spec.get('presets', {}).items():
        if not NAME.fullmatch(name):
            raise PoseError(f'Nombre de preset inválido {name!r}')
        check(pose, 'presets.'+name)
        presets[name] = pose
    out = {}
    for name, clip in spec['clips'].items():
        if not NAME.fullmatch(name):
            raise PoseError(f'Nombre de clip inválido {name!r} (a-z, 0-9, _, hasta 40)')
        if not isinstance(clip, dict) or set(clip)-{'fps', 'keys'} or not isinstance(clip.get('keys'), list) or not clip['keys']:
            raise PoseError(f'clips.{name}: lleva "keys" (lista no vacía) y opcionalmente "fps"')
        fps = clip.get('fps', 24)
        if type(fps) is not int or not 1 <= fps <= 120:
            raise PoseError(f'clips.{name}.fps: entero de 1 a 120')
        keys, last = [], 0
        for i, key in enumerate(clip['keys']):
            where = f'clips.{name}.keys[{i}]'
            if not isinstance(key, dict) or set(key)-{'frame', 'left', 'right', 'both'} or 'frame' not in key:
                raise PoseError(where+': lleva "frame" y "left", "right" o "both"')
            if 'both' in key and ({'left', 'right'} & set(key)):
                raise PoseError(where+': usar "both" o "left"/"right", no ambos')
            frame = key['frame']
            if type(frame) is not int or frame <= last:
                raise PoseError(where+'.frame: enteros crecientes desde 1')
            last = frame
            resolved = {}
            for side in ('left', 'right'):
                pose = key.get('both', key.get(side, 'rest'))
                if pose == 'rest':
                    resolved[side] = None
                else:
                    r = resolve(pose, laxity, presets, strict)
                    resolved[side] = r['angles']
                    for w in r['warnings']:
                        w.update(clip=name, frame=frame, side=side)
                        resolved.setdefault('warnings', []).append(w)
            keys.append(dict(frame=frame, **resolved))
        out[name] = dict(fps=fps, keys=keys)
    return out


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description='Resolver una pose de mano a ángulos por articulación.')
    ap.add_argument('pose', help='Nombre de preset o JSON, p. ej. \'{"preset":"fist","index":{"curl":0}}\'')
    ap.add_argument('--laxity', type=float, default=1.)
    ap.add_argument('--presets', nargs='*', default=[], help='Archivos de presets propios')
    ap.add_argument('--strict', action='store_true')
    a = ap.parse_args()
    pose = a.pose if NAME.fullmatch(a.pose) else json.loads(a.pose)
    print(json.dumps(resolve(pose, a.laxity, load_presets(*a.presets), a.strict), indent=1, ensure_ascii=False))
