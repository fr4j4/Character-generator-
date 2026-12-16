"""Rig facial básico: geometría compartida, campos de morfos, pesos de mandíbula y expresiones.

Todo se evalúa sobre coordenadas locales de origen del rostro (las de human.py, sin el
desplazamiento D), antes de cualquier control o escala. Así los morfos y los pesos siguen
a cada control del rostro. Uso en terminal: python scripts/face.py smile
"""
import argparse, json, sys
from pathlib import Path
import numpy as np
from numpy import pi, sin, cos, sqrt, exp, abs, clip

ROOT = Path(__file__).resolve().parents[1]
D = np.array([-1., 3.7, 167.])
EYEBALL = ('Esclerótica', 'Avellana', 'Limbo', 'Miel', 'Pupila', 'Reflejo')
MOUTH_INNER = ('Boca', 'Dientes')
MORPHS = ('eyeBlinkLeft', 'eyeBlinkRight', 'browInnerUp', 'browDownLeft', 'browDownRight',
          'browOuterUpLeft', 'browOuterUpRight', 'mouthSmileLeft', 'mouthSmileRight',
          'mouthFrownLeft', 'mouthFrownRight', 'mouthPucker')
BONES = ('Jaw', 'LeftEye', 'RightEye')
# Rango de cada valor de expresión.
RANGES = {**{n: (0., 1.) for n in MORPHS}, 'jaw_open': (0., 25.), 'eye_yaw': (-12., 12.), 'eye_pitch': (-10., 10.)}


def g(x):
    return exp(-x*x)


def smooth(x):
    x = clip(x, 0, 1)
    return x*x*(3-2*x)


# Contornos que comparten human.py y los campos (misma aritmética: el reposo no cambia).
def eye(s, t, f=1):
    dx = 1.49*cos(t)*f
    dz = (.494+.071*sin(t))*sin(t)*f+.083*dx-.035*dx*dx+.026
    return s*(3.12+dx), dz


def eY(s, x, z):
    return 8.39-.342*(s*x-3.12)**2-.29*z*z-.17*(s*x-3.12)


def seam(t):
    return -6.72+.25*t**2+.079*g(t/.19)-.06*g((abs(t)-.45)/.33)+.08*t


def lip_cover(t):
    """Cobertura vertical de cada labio sobre la piel (arriba, abajo)."""
    return (1-t**2)*(.52+.21*g((abs(t)-.23)/.17)), (1-t**2)*.78


def mouth_hole(x, z, front):
    """Vértices de piel bien dentro de la banda cubierta por los labios (se recortan)."""
    t = x/2.57
    u = z-seam(t)
    up, low = lip_cover(t)
    return front & (abs(t) < .78) & (((u >= 0) & (u < .6*up)) | ((u < 0) & (-u < .6*low)))


def lids(e):
    """Contornos superior e inferior del párpado según la posición relativa e."""
    e = clip(e, -1.49, 1.49)
    st = sqrt(1-(e/1.49)**2)
    base = .083*e-.035*e*e+.026
    return (.494+.071*st)*st+base, -(.494-.071*st)*st+base


# ---------------------------------------------------------------- campos de morfos
def _side(s, x):
    return smooth((s*x+.4)/.8)


def _blink(s, p):
    x, y, z = p.T
    e = s*x-3.12
    zu, zl = lids(e)
    zm = zl+.3*(zu-zl)
    wx = smooth((2.4-abs(e))/.9)
    up = (zm-zu)*(1-smooth((z-zu)/1.))
    low = (zm-zl)*(1-smooth((zl-z)/.6))
    dz = np.where(z >= zm, up, low)*wx
    # Fracción recorrida: el párpado sigue la curvatura del globo y queda por delante de él.
    frac = np.where(z >= zm, 1-smooth((z-zu)/1.), 1-smooth((zl-z)/.6))*wx*clip((zu-zl)/.5, 0, 1)
    dy = (eY(s, x, z+dz)-eY(s, x, clip(z, zl, zu)))*frac+.15*frac
    return np.column_stack((np.zeros_like(z), dy, dz))


def _brow(p, centre, spread, amount, s=None):
    x, y, z = p.T
    zf = smooth((z-.55)/.7)*(1-smooth((z-2.2)/3.5))*smooth((y-3)/3)
    w = g((abs(x)-centre)/spread)*zf*(1 if s is None else _side(s, x))
    return np.column_stack((np.zeros_like(z), .08*np.sign(amount)*w, amount*w))


def _corner(s, p):
    x, y, z = p.T
    cz = seam(float(s))
    return g(sqrt((x-s*2.57)**2+(z-cz)**2)/1.5)*smooth((y-3)/3)


def _smile(s, p):
    x, y, z = p.T
    w = _corner(s, p)
    cheek = g(sqrt(((x-s*4.3)/1.7)**2+((z+5.)/1.9)**2))*smooth((y-3)/3)
    return np.column_stack((s*.28*w+s*.05*cheek, -.18*w+.1*cheek, .42*w+.22*cheek))


def _frown(s, p):
    w = _corner(s, p)
    return np.column_stack((s*.06*w, -.06*w, -.38*w))


def _pucker(p):
    x, y, z = p.T
    w = exp(-(abs(x)/3.6)**4)*g((z+6.7)/2.3)*smooth((y-3)/3)
    return np.column_stack((-.32*x*w, .32*w, np.zeros_like(z)))


def field(name, p, material):
    """Desplazamiento (N,3) del morfo `name` en puntos locales de origen del material dado."""
    if material in EYEBALL:
        return np.zeros((len(p), 3))
    mouth = name.startswith('mouth')
    if mouth and material in MOUTH_INNER:
        return np.zeros((len(p), 3))
    s = 1 if name.endswith('Left') else -1
    if name.startswith('eyeBlink'):
        return _blink(s, p)
    if name == 'browInnerUp':
        return _brow(p, 1.7, 1.5, .38)
    if name.startswith('browDown'):
        return _brow(p, 3., 2.6, -.32, s)
    if name.startswith('browOuterUp'):
        return _brow(p, 4.3, 1.6, .34, s)
    if name.startswith('mouthSmile'):
        return _smile(s, p)
    if name.startswith('mouthFrown'):
        return _frown(s, p)
    if name == 'mouthPucker':
        return _pucker(p)
    raise KeyError(name)


# ---------------------------------------------------------------- pesos de mandíbula
def jaw_weights(material, p):
    """Peso hacia el hueso Jaw por vértice (el resto va a Head)."""
    x, y, z = p.T
    t = clip(x/2.57, -1, 1)
    zs = seam(t)
    if material == 'Labio':
        return np.zeros(len(z))
    if material == 'Bermellón':
        return np.ones(len(z))
    if material == 'Comisuras':
        return (z < zs).astype(float)
    if material == 'Dientes':
        return (z < zs-.375).astype(float)
    if material == 'Boca':
        return smooth((zs+.3-z)/1.4)
    u = abs(x)
    cz = seam(np.where(x < 0, -1., 1.))
    zb = np.where(u <= 2.57, zs, cz-.18*(u-2.57)**2)
    h = .35+.3*np.maximum(u-2.57, 0)
    return smooth((zb+h-z)/(2*h))*smooth((y+1.5)/2.5)


def attach(face, section, material, source, neutral, recipe, chain):
    """Registra pesos y deltas dispersos de un material de cabeza (se guardan en data.gz)."""
    key = section+'|'+material
    p = source-D
    face['jaw'][key] = jaw_weights(material, p).round(3).tolist()
    found = {}
    for name in MORPHS:
        d = field(name, p, material)
        idx = np.flatnonzero(abs(d).max(1) > 1e-6)
        if not len(idx):
            continue
        e = chain(section, source[idx]+d[idx], recipe)-neutral[idx]
        keep = abs(e).max(1) > 1e-4
        if keep.any():
            found[name] = dict(i=idx[keep].tolist(), d=e[keep].round(4).tolist())
    if found:
        face['morphs'][key] = found


# ---------------------------------------------------------------- expresiones
def load_presets(*extra):
    """Presets incluidos y, encima, los de cada archivo adicional (el último gana por nombre)."""
    out = {}
    for path in (ROOT/'presets'/'face_expressions.json', *map(Path, extra)):
        data = json.loads(Path(path).read_text())
        if not isinstance(data, dict):
            raise ValueError('Los presets de expresión son un objeto JSON {nombre: valores}')
        out.update(data)
    return out


def _expand(spec, presets, warnings, trail):
    if isinstance(spec, str):
        spec = {'base': spec}
    if not isinstance(spec, dict):
        warnings.append('Expresión inválida: '+repr(spec))
        return {}
    values = {}
    base = spec.get('base')
    if base is not None:
        if base in trail:
            warnings.append('Ciclo de bases: '+' > '.join((*trail, base)))
        elif base not in presets:
            warnings.append('Preset desconocido: '+str(base))
        else:
            values = _expand(presets[base], presets, warnings, (*trail, base))
    for key, value in spec.items():
        if key in ('base', 'strength'):
            continue
        if key not in RANGES:
            warnings.append('Clave desconocida: '+key)
        elif isinstance(value, bool) or not isinstance(value, (int, float)):
            warnings.append('Valor no numérico en '+key)
        else:
            values[key] = float(value)
    strength = spec.get('strength', 1)
    if isinstance(strength, bool) or not isinstance(strength, (int, float)):
        warnings.append('strength no numérico')
        strength = 1
    if not 0 <= strength <= 1:
        warnings.append('strength fuera de 0..1, se limita')
    strength = min(1., max(0., float(strength)))
    return {k: v*strength for k, v in values.items()}


def resolve(spec, presets=None):
    """Devuelve (valores, avisos). Valores limitados a su rango y redondeados, de forma determinista."""
    presets = load_presets() if presets is None else presets
    warnings = []
    raw = _expand(spec, presets, warnings, ())
    values = {}
    for key, (low, high) in RANGES.items():
        v = raw.get(key, 0.)
        if not low <= v <= high:
            warnings.append(f'{key}={v:g} fuera de {low:g}..{high:g}, se limita')
        values[key] = round(float(min(high, max(low, v))), 4)
    return values, warnings


def apply_pose(root, values):
    """Aplica valores resueltos a un personaje abierto en Blender (shape keys y huesos)."""
    import bpy
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    for ob in bpy.data.objects:
        keys = getattr(ob.data, 'shape_keys', None) if ob.type == 'MESH' else None
        if keys:
            for block in keys.key_blocks:
                if block.name in values:
                    block.value = values[block.name]
    if 'Jaw' in rig.pose.bones:
        for name, angle in (('Jaw', (values['jaw_open'], 0)),
                            ('LeftEye', (-values['eye_pitch'], values['eye_yaw'])),
                            ('RightEye', (-values['eye_pitch'], values['eye_yaw']))):
            bone = rig.pose.bones[name]
            bone.rotation_mode = 'XYZ'
            # El eje X local del hueso coincide con el X del mundo; Z local apunta hacia abajo.
            bone.rotation_euler = (np.deg2rad(angle[0]), 0, np.deg2rad(angle[1]))


def main(argv=None):
    ap = argparse.ArgumentParser(description='Resolver expresiones faciales a valores de morfos y huesos.')
    ap.add_argument('names', nargs='*', help='Nombres de preset (si hay varios se muestran todos)')
    ap.add_argument('--presets', action='append', default=[], help='JSON adicional que reemplaza o añade presets')
    ap.add_argument('--strength', type=float, help='Intensidad 0..1')
    ap.add_argument('--set', action='append', default=[], metavar='CLAVE=VALOR', help='Sobrescribir un valor')
    ap.add_argument('--list', action='store_true', help='Listar presets')
    args = ap.parse_args(argv)
    presets = load_presets(*args.presets)
    if args.list or not args.names:
        print('\n'.join(presets))
        return 0
    status = 0
    for name in args.names:
        spec = {'base': name}
        for item in args.set:
            key, _, value = item.partition('=')
            spec[key] = float(value)
        if args.strength is not None:
            spec['strength'] = args.strength
        values, warnings = resolve(spec, presets)
        print(json.dumps({'preset': name, 'values': {k: v for k, v in values.items() if v}, 'warnings': warnings},
                         ensure_ascii=False, indent=1))
        status |= bool(warnings)
    return status


if __name__ == '__main__':
    sys.exit(main())
