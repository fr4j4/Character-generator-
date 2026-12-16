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
MOUTH_INNER = ('Boca', 'Dientes', 'Dientes inferiores', 'Encía', 'Lengua')
MORPHS = ('eyeBlinkLeft', 'eyeBlinkRight', 'eyeWideLeft', 'eyeWideRight', 'browInnerUp', 'browDownLeft', 'browDownRight',
          'browOuterUpLeft', 'browOuterUpRight', 'mouthSmileLeft', 'mouthSmileRight',
          'mouthFrownLeft', 'mouthFrownRight', 'mouthPucker',
          'eyeSquintLeft', 'eyeSquintRight', 'cheekSquintLeft', 'cheekSquintRight',
          'noseSneerLeft', 'noseSneerRight', 'mouthUpperUpLeft', 'mouthUpperUpRight',
          'mouthLowerDownLeft', 'mouthLowerDownRight', 'mouthStretchLeft', 'mouthStretchRight',
          'mouthPressLeft', 'mouthPressRight', 'mouthFunnel', 'mouthShrugLower', 'mouthRollLower')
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
    return front & (abs(t) < .8) & (((u >= 0) & (u < .6*up)) | ((u < 0) & (-u < .6*low)))


def lids(e):
    """Contornos superior e inferior del párpado según la posición relativa e."""
    e = clip(e, -1.49, 1.49)
    st = sqrt(1-(e/1.49)**2)
    base = .083*e-.035*e*e+.026
    return (.494+.071*st)*st+base, -(.494-.071*st)*st+base


# ---------------------------------------------------------------- párpados (solo con rig básico)
LID_EDGE = .17  # arista anterior del borde libre, delante del globo (cm)


def lid_extent(t):
    """Ancho del anillo de párpado desde el contorno: 1,25 arriba, 1 abajo, ,65 lateral, ,45 medial."""
    c, sn = cos(t), sin(t)
    return np.where(sn > 0, 1.25, 1.)*sn*sn+np.where(c > 0, .65, .45)*c*c


def _crease(t, crease):
    return np.maximum(.48+1.65*(crease-1), .2)*np.maximum(sin(t), 0)


def _lid_y(s, t, d, xx, zz, front, crease):
    """Profundidad del anillo a la distancia d (cm) del borde, por sector."""
    E = lid_extent(t)
    f = d/E
    S = smooth(f)
    up = smooth(sin(t)*4)
    low = smooth(-sin(t)*4)
    # Pretarsal sobre el globo (+.17 a +.13 arriba, +.17 a +.08 abajo) que se funde con la cara.
    on_globe = eY(s, xx, zz)+LID_EDGE-up*.04*smooth(d/.42)-low*.09*smooth(d/.35)
    fr = front(xx, zz)
    y = (1-S)*on_globe+S*fr
    dc = _crease(t, crease)
    y = y-.11*up*g((d-dc)/.09)+.10*(1+.4*cos(t))*up*g((d-dc-.24)/.2)
    y = y-.06*(1-.5*cos(t))*low*g((d-.6)/.15)
    # Nunca por debajo de la piel de la cara (máximo suave): el anillo baja hasta ella y la toca en
    # tangente, sin canto, y su borde exterior queda apenas debajo.
    a, b, k = y-fr, .006, .03
    lift = (a+b+sqrt((a-b)**2+k*k))/2
    return fr+lift*(1-smooth((f-.7)/.3))-.012*smooth((f-.85)/.15)


def lid_ring(s, t, front, crease=1.):
    """Superficie del párpado: borde libre con grosor y anillo hasta la cara. t: (1, n) ángulos."""
    x0, z0 = eye(s, t)
    E = lid_extent(t)
    rows = []
    for y_off in (.06, .15):  # cara interna del borde (sobre el globo) y canto redondeado
        rows.append((x0, eY(s, x0, z0)+y_off, z0))
    for d in np.concatenate(([.025], np.linspace(.06, 1, 18)))[:, None]*E:
        f = d/E
        xx, zz = x0+s*d*cos(t), z0+d*sin(t)
        rows.append((xx, _lid_y(s, t, d, xx, zz, front, crease), zz))
    return tuple(np.concatenate([np.broadcast_to(r[i], x0.shape) for r in rows]) for i in range(3))


def lid_crease_line(s, t, front, crease=1.):
    """Fondo del surco palpebral superior (línea de sombra)."""
    x0, z0 = eye(s, t)
    d = _crease(t, crease)
    xx, zz = x0+s*d*cos(t), z0+d*sin(t)
    return xx, _lid_y(s, t, d, xx, zz, front, crease), zz


# ---------------------------------------------------------------- interior de la boca
# Dientes por lado, del incisivo central al primer molar: ancho, alto y espesor (cm, adulto medio).
UPPER_TEETH = ((.86, 1.05, .62), (.66, .9, .55), (.76, 1., .7), (.7, .82, .75), (.68, .78, .75), (1., .7, .9))
LOWER_TEETH = ((.54, .9, .5), (.6, .92, .52), (.68, 1., .65), (.7, .8, .72), (.72, .78, .72), (1.1, .7, .9))
# Perfil de encía (desplazamiento según la normal del arco, altura sobre el plano oclusal) desde el vestíbulo
# hasta el paladar (arriba) o el piso de la boca (abajo).
UPPER_TIP, LOWER_TIP = .3, .1
GUM = ((.55, 1.45), (.42, 1.15), (.28, .95), (-.3, .95), (-.9, 1.6), (-1.9, 1.95))


def _arch(front, side):
    """Arco dental: (y de la cara labial en x=0, curvatura). Inferior: más atrás (resalte)."""
    return front(0., seam(0.))-(1. if side > 0 else 1.6), (.28 if side > 0 else .3)


def _xyz(x, y, z):
    return np.stack(np.broadcast_arrays(x, y, z), -1)


def arches(front, count=6):
    """Arcos superior e inferior: puntos de lámina interna de labio, perfil de encía y dientes."""
    out = []
    z0 = seam(0.)
    for side, table in ((1, UPPER_TEETH), (-1, LOWER_TEETH)):
        y0, k = _arch(front, side)
        t = np.linspace(-1, 1, 47)[None, :]
        x = 2.57*t
        nx, ny = 2*k*x, np.ones_like(x)
        n = sqrt(nx*nx+ny*ny)
        rows = []
        for off, dz in GUM:
            rows.append(_xyz(x+off*nx/n, y0-k*x*x+off*ny/n, z0+side*dz+0*x)[0])
        rows = np.array(rows)
        # Perfil suave con más filas.
        from scipy.interpolate import CubicSpline
        profile = CubicSpline(np.linspace(0, 1, len(rows)), rows)(np.linspace(0, 1, 11))
        # Dientes repartidos por longitud de arco desde la línea media.
        xs = np.linspace(0, 3.4, 400)
        arc = np.concatenate(([0], np.cumsum(sqrt(1+(2*k*(xs[1:]+xs[:-1])/2)**2)*np.diff(xs))))
        teeth = []
        for s in (1, -1):
            pos = 0.
            for w, h, th in table[:count]:
                xc = s*np.interp(pos+w/2, arc, xs)
                pos += w+.03
                tx, ty = 1., -2*k*xc
                m = sqrt(tx*tx+ty*ty)
                nxx, nyy = 2*k*xc/m, 1/m
                # Sobremordida: los incisivos superiores bajan .25 cm del cierre labial y tapan .35 cm a los inferiores.
                c = np.array([xc-nxx*th/2, y0-k*xc*xc-nyy*th/2, z0-UPPER_TIP+h/2 if side > 0 else z0+LOWER_TIP-h/2])
                teeth.append((c, (w/2, th/2, h/2), float(np.degrees(np.arctan2(ty, tx)))))
        out.append(dict(side=side, t=t, lip_x=x, profile=profile, teeth=teeth))
    return out


def tooth(c, r, ang, side, q=.6):
    """Diente como superelipsoide: borde incisal más delgado, cuello algo más angosto."""
    t = np.arange(10)*2*pi/10
    a = np.linspace(-pi/2+1e-4, pi/2-1e-4, 7)[:, None]
    pw = lambda v: np.sign(v)*abs(v)**q
    lx, ly, lz = pw(cos(t)*cos(a)), pw(sin(t)*cos(a)), pw(sin(a)+0*t)
    occ = (1-side*lz)/2
    lx = lx*(.86+.14*occ)
    ly = ly*(1-.5*smooth(occ*1.3-.3))
    p = _xyz(lx*r[0], ly*r[1], lz*r[2])
    ca, sa = cos(np.radians(ang)), sin(np.radians(ang))
    return _xyz(ca*p[..., 0]-sa*p[..., 1]+c[0], sa*p[..., 0]+ca*p[..., 1]+c[1], p[..., 2]+c[2])


def tongue(front):
    """Lengua en reposo detrás de los incisivos inferiores, con surco medio."""
    y0, _ = _arch(front, -1)
    c = np.array([0, y0-3., seam(0.)-.95])
    t = np.arange(24)*2*pi/24
    a = np.linspace(-pi/2+1e-4, pi/2-1e-4, 16)[:, None]
    x, y, z = cos(t)*cos(a), sin(t)*cos(a), sin(a)+0*t
    # Punta más angosta y redondeada; dorso aplanado con surco.
    x = x*(1-.35*smooth(y))
    z = np.where(z > 0, z*.75-.2*g(x/.25)*(1-smooth(-y)), z)
    return _xyz(x*1.85+c[0], y*2.4+c[1], z*.62+c[2])


def cavity(front):
    """Fondo oscuro de la boca: cuenco abierto hacia delante (normales hacia dentro)."""
    y0, _ = _arch(front, 1)
    c = np.array([0, y0-3., seam(0.)-.2])
    b = np.arange(28)*2*pi/28
    a = np.radians(np.linspace(.5, 100, 12))[:, None]
    return _xyz(2.75*sin(a)*cos(b)+c[0], -3.1*cos(a)+c[1]+0*b, 1.95*sin(a)*sin(b)+c[2])


# ---------------------------------------------------------------- campos de morfos
def _side(s, x):
    return smooth((s*x+.4)/.8)


def _blink(s, p, material='Piel', crease=1.):
    """Cierre del párpado: la placa tarsal baja rígida hasta un 12 % de la apertura, la piel sobre el
    pliegue se despliega (no se estira), el borde inferior sube poco y va hacia medial, el párpado cerrado
    sigue la curvatura del globo y de la córnea, y las pestañas giran hacia abajo."""
    x, y, z = p.T
    e = s*x-3.12
    zu, zl = lids(e)
    zm = zl+.12*(zu-zl)
    # Las pestañas del canto lateral salen más allá del contorno: las sigue un peso más ancho.
    wx = smooth(((2.9 if material == 'Cabello' else 2.4)-abs(e))/(.6 if material == 'Cabello' else .9))
    d, dl = z-zu, zl-z
    upper = z >= zm
    w_up = 1-.65*smooth((d-.4)/.35)-.35*smooth((d-.65)/.4)
    w_low = 1-smooth(dl/.6)
    w = np.where(upper, w_up, w_low)*wx
    dz = np.where(upper, zm-zu, zm-zl)*w
    dx = np.where(upper, 0., -s*.08*w)
    frac = w*clip((zu-zl)/.5, 0, 1)
    zn = z+dz
    r = sqrt((x-s*3.08)**2+(zn-.085)**2)
    # Conserva la distancia de cada punto al globo mientras baja.
    dy = (eY(s, x, zn)-eY(s, x, z))*frac+(.05+.07*g(r/.55)+.07*smooth((abs(e)-.8)/.6))*frac
    # Lo que termina sobre la abertura queda delante del globo (en los cantos el anillo estaba más atrás).
    zun, zln = lids(e)
    over = (zn > zln-.05) & (zn < zun+.05)
    floor = eY(s, x, zn)+.1+.07*g(r/.55)
    dy = dy+np.maximum(0, floor-(y+dy))*smooth((frac-.3)/.4)*over
    # El pliegue se despliega: el surco se rellena y el rodete orbitario se desinfla.
    dc = max(.48+1.65*(crease-1), .2)*sqrt(clip(1-(e/1.49)**2, 0, 1))
    dy += np.where(upper, .09*g((d-dc)/.09)-.05*g((d-dc-.24)/.2), 0.)*wx*(1-smooth((d-.95)/.15))
    if material == 'Cabello':
        h = np.maximum(y-(eY(s, x, z)+LID_EDGE-.03), 0)
        near = wx*np.where(upper, (1-smooth((d-.6)/.2))*(d > -.1), (1-smooth((dl-.5)/.2))*(dl > -.1))
        dz += np.where(upper, -.75*h, .3*h)*near
        dy += np.where(upper, -.2*h, 0.)*near
    return np.column_stack((dx, dy, dz))


def _wide(s, p, crease=1.):
    """Ojos muy abiertos: sube solo el pretarsal y se esconde bajo el pliegue; el inferior baja algo."""
    x, y, z = p.T
    e = s*x-3.12
    zu, zl = lids(e)
    mid = (zu+zl)/2
    wx = smooth((2.4-abs(e))/.9)
    d, dl = z-zu, zl-z
    top = smooth((z-mid)/.25)
    frac = (1-smooth((d-.3)/.3))*top*wx
    dz = .28*frac-.04*(1-smooth(dl/.4))*(1-top)*wx
    dy = (eY(s, x, clip(z+dz, zl, zu+.3))-eY(s, x, clip(z, zl, zu+.3)))*frac
    dc = max(.48+1.65*(crease-1), .2)*sqrt(clip(1-(e/1.49)**2, 0, 1))
    dy += (-.05*g((d-dc)/.09)+.03*g((d-dc-.24)/.2))*top*wx
    return np.column_stack((np.zeros_like(z), dy, dz))


def _brow(p, centre, spread, amount, s=None, pull=0.):
    """Ceja: sube o baja `amount` cm; `pull` la lleva hacia la línea media (corrugador)."""
    x, y, z = p.T
    zf = smooth((z-.55)/.7)*(1-smooth((z-2.2)/3.5))*smooth((y-3)/3)
    w = g((abs(x)-centre)/spread)*zf*(1 if s is None else _side(s, x))
    return np.column_stack((-pull*np.sign(x)*w, .08*np.sign(amount)*w, amount*w))


def _corner(s, p):
    x, y, z = p.T
    cz = seam(float(s))
    return g(sqrt((x-s*2.57)**2+(z-cz)**2)/1.7)*smooth((y-3)/3)


def _smile(s, p):
    x, y, z = p.T
    w = _corner(s, p)
    cheek = g(sqrt(((x-s*4.3)/1.9)**2+((z+4.6)/2.1)**2))*smooth((y-3)/3)*(1-smooth((z+1.6)/1.2))  # el ojo lo cierran eyeBlink*
    # La comisura sube, se abre y se hunde hacia la mejilla; la mejilla sube y se abulta.
    return np.column_stack((s*.75*w+s*.08*cheek, -.5*w+.3*cheek, .65*w+.5*cheek))


def _frown(s, p):
    w = _corner(s, p)
    return np.column_stack((s*.12*w, -.1*w, -.8*w))


def _pucker(p):
    x, y, z = p.T
    w = exp(-(abs(x)/3.6)**4)*g((z+6.7)/2.3)*smooth((y-3)/3)
    # Labios hacia delante y hacia el centro (orbicular), algo más altos.
    return np.column_stack((-.3*x*w, .8*w, .25*(z+6.7)*w))


def _blob(x, z, cx, cz, r):
    return g(sqrt((x-cx)**2+(z-cz)**2)/r)


def _upper_side(material, z, zs):
    """Lado de la boca: los materiales de labio mandan; el resto, por la línea de cierre."""
    if material == 'Labio':
        return np.ones(len(z), bool)
    if material == 'Bermellón':
        return np.zeros(len(z), bool)
    return z >= zs


def _eye_squint(s, p):
    """AU7: párpado inferior tenso que sube y va hacia medial; el superior baja apenas."""
    x, y, z = p.T
    e = s*x-3.12
    zu, zl = lids(e)
    mid = (zu+zl)/2
    wx = smooth((2.4-abs(e))/.9)
    dl, d = zl-z, z-zu
    low = (z < mid)*(1-smooth(dl/.7))*wx
    up = (z >= mid)*(1-smooth(d/.5))*wx
    dz = .14*low*(.6+.4*g(e/1.))-.05*up+.04*smooth((e-1.1)/.4)*(low+up)
    dy = (eY(s, x, z+dz)-eY(s, x, z))*(low+up)+.04*g((dl-.2)/.15)*(z < mid)*wx
    return np.column_stack((-s*.05*low, dy, dz))


def _cheek_squint(s, p):
    """AU6: la mejilla sube y se abulta bajo el ojo; patas de gallo en el canto lateral."""
    x, y, z = p.T
    front = smooth((y-3)/3)
    w = _blob(x, z, s*4.2, -2.6, 1.8)*front
    crow = _blob(x, z, s*5.2, 0., .6)*front
    groove = _blob(x, z, s*3.4, -1.3, .7)*front
    return np.column_stack((s*.05*w, .22*w-.04*crow, .35*w+.15*groove))


def _nose_sneer(s, p):
    """AU9: alas de la nariz y labio superior de ese lado arriba; cabeza de la ceja abajo."""
    x, y, z = p.T
    front = smooth((y-3)/3)
    ala = _blob(x, z, s*1.7, -3.6, .7)
    flank = _blob(x, z, s*1., -1.5, .6)
    brow = _blob(x, z, s*1.5, 1.4, .7)
    lip = _blob(x, z, s*1.2, seam(.47)+.3, .8)*(z >= seam(clip(x/2.57, -1, 1))-.05)
    infra = _blob(x, z, s*2.2, -1.6, .8)
    dz = .32*ala+.15*flank-.15*brow+.2*lip
    return np.column_stack((s*.08*ala, (.05*ala+.1*infra)*1., dz))*front[:, None]


def _lip_side(s, p, material, upper, peak, lift, dx, dy, reach):
    """Borde de un labio que sube (o baja) con máximo a `peak` cm de la línea media y 0 en la comisura."""
    x, y, z = p.T
    u = clip(s*x/2.57, 0, 1.15)
    # Campana centrada en `peak` que no se anula en la línea media (sin muesca central) y se apaga en la comisura.
    wx = g((abs(x)-peak)/1.4)*(1-smooth((u-.8)/.2))*(s*x > -.6)*smooth((s*x+.6)/.6)
    zs = seam(clip(x/2.57, -1, 1))
    side = _upper_side(material, z, zs) if upper else ~_upper_side(material, z, zs)
    dist = (z-zs) if upper else (zs-z)
    w = wx*side*(1-smooth(np.maximum(dist, 0)/reach))*smooth((y-3)/3)
    return np.column_stack((s*dx*w, dy*w, (lift if upper else -lift)*w))


def _stretch(s, p):
    """AU20: la comisura se estira hacia atrás y afuera; la mejilla baja la acompaña."""
    x, y, z = p.T
    w = _corner(s, p)
    low = _blob(x, z, s*3.8, -8., 1.4)*smooth((y-3)/3)
    return np.column_stack((s*.55*w+s*.2*low, -.3*w, -.15*w))


def _press(s, p, material):
    """AU24: los labios se aprietan; el bermellón visible pierde un 40 %."""
    x, y, z = p.T
    t = clip(x/2.57, -1, 1)
    zs = seam(t)
    lips = material in ('Labio', 'Bermellón')
    near = np.ones(len(z)) if lips else g((z-zs)/.9)*(abs(x) < 3.2)
    w = near*_side(s, x)*smooth((y-3)/3)
    c = _corner(s, p)
    return np.column_stack((s*.05*c, -.12*w-.05*c, -.4*(z-zs)*w))


def _funnel(p, material):
    """AU22: labios hacia delante y abiertos en embudo."""
    x, y, z = p.T
    w = exp(-(abs(x)/3.6)**4)*g((z+6.7)/1.6)*smooth((y-3)/3)
    up = _upper_side(material, z, seam(clip(x/2.57, -1, 1)))
    return np.column_stack((-.14*x*w, .55*w, np.where(up, .18, -.22)*w))


def _shrug_lower(p, material):
    """AU17: el mentón sube y empuja el labio inferior hacia arriba y afuera."""
    x, y, z = p.T
    front = smooth((y-3)/3)
    zs = seam(clip(x/2.57, -1, 1))
    up = _upper_side(material, z, zs)
    chin = _blob(x, z, 0, -9.2, 1.6)
    lower = _blob(x, z, 0, seam(0.)-.4, 1.)*~up
    upper = _blob(x, z, 0, seam(0.)+.3, 1.2)*up
    sulcus = _blob(x, z, 0, -8., .6)
    return np.column_stack((np.zeros_like(z), .2*chin+.25*lower-.08*sulcus, .45*chin+.3*lower+.08*upper))*front[:, None]


def _roll_lower(p, material):
    """El labio inferior se mete bajo los incisivos: sube y va hacia atrás."""
    x, y, z = p.T
    t = clip(x/2.57, -1, 1)
    zs = seam(t)
    up = _upper_side(material, z, zs)
    cover = lip_cover(t)[1]+1e-6
    inside = (~up)*(1-smooth(((zs-z)-cover)/.4))*(1-t**2)*smooth((y-3)/3)
    frac = clip((zs-z)/cover, 0, 1)
    return np.column_stack((np.zeros_like(z), -.35*inside*(1-.5*frac), (.25+.7*(zs-z))*inside))


def field(name, p, material, crease=1.):
    """Desplazamiento (N,3) del morfo `name` en puntos locales de origen del material dado."""
    if material in EYEBALL:
        return np.zeros((len(p), 3))
    mouth = name.startswith('mouth')
    if mouth and material in MOUTH_INNER:
        return np.zeros((len(p), 3))
    s = 1 if name.endswith('Left') else -1
    if name.startswith('eyeBlink'):
        return _blink(s, p, material, crease)
    if name.startswith('eyeWide'):
        return _wide(s, p, crease)
    if name == 'browInnerUp':
        return _brow(p, 1.7, 1.5, .8, pull=.1)
    if name.startswith('browDown'):
        return _brow(p, 1.9, 1.8, -.62, s, pull=.35)
    if name.startswith('browOuterUp'):
        return _brow(p, 4.3, 1.6, .75, s)
    if name.startswith('mouthSmile'):
        return _smile(s, p)
    if name.startswith('mouthFrown'):
        return _frown(s, p)
    if name == 'mouthPucker':
        return _pucker(p)
    if name.startswith('eyeSquint'):
        return _eye_squint(s, p)
    if name.startswith('cheekSquint'):
        return _cheek_squint(s, p)
    if name.startswith('noseSneer'):
        return _nose_sneer(s, p)
    if name.startswith('mouthUpperUp'):
        return _lip_side(s, p, material, True, 1.2, .45, .02, .08, 2.4)
    if name.startswith('mouthLowerDown'):
        return _lip_side(s, p, material, False, 1.1, .5, .1, .1, 2.)
    if name.startswith('mouthStretch'):
        return _stretch(s, p)
    if name.startswith('mouthPress'):
        return _press(s, p, material)
    if name == 'mouthFunnel':
        return _funnel(p, material)
    if name == 'mouthShrugLower':
        return _shrug_lower(p, material)
    if name == 'mouthRollLower':
        return _roll_lower(p, material)
    raise KeyError(name)


# ---------------------------------------------------------------- pesos de mandíbula
def split(t):
    """1 donde los labios se separan del todo al abrir la boca, 0 en las comisuras (que se estiran)."""
    return clip(1-(t/.78)**2, 0, 1)**.6


def jaw_weights(material, p):
    """Peso hacia el hueso Jaw por vértice (el resto va a Head).

    Un campo suave reparte el peso alrededor de la boca (0,5 en la comisura, bajando hacia el ángulo
    mandibular). En el centro los labios se separan del todo: arriba 0 y abajo casi 1. Entre ambos
    extremos la abertura toma forma de lente y las comisuras quedan unidas."""
    x, y, z = p.T
    t = clip(x/2.57, -1, 1)
    zs = seam(t)
    if material == 'Dientes':
        return np.zeros(len(z))
    if material == 'Dientes inferiores':
        return np.ones(len(z))
    if material == 'Lengua':
        return np.ones(len(z))
    if material in ('Boca', 'Encía'):
        return smooth((seam(0.)+.3-z)/1.4) if material == 'Boca' else (z < seam(0.)).astype(float)
    u = abs(x)
    cz = seam(np.where(x < 0, -1., 1.))
    zb = np.where(u <= 2.57, zs, cz-.18*(u-2.57)**2)
    h = .35+.45*np.maximum(u-2.57, 0)
    soft = smooth((zb+h-z)/(2*h))
    if material == 'Labio':
        low = np.zeros(len(z), bool)
    elif material == 'Bermellón':
        low = np.ones(len(z), bool)
    else:
        low = z < zs
    # El labio inferior baja un poco menos que el mentón: asoman los incisivos inferiores.
    hard = np.where(low, 1-.14*g((zs-z)/.9), 0.)
    w = soft+split(t)*(hard-soft)
    return w if material in ('Labio', 'Bermellón', 'Comisuras') else w*smooth((y+1.5)/2.5)


def attach(face, section, material, source, neutral, recipe, chain):
    """Registra pesos y deltas dispersos de un material de cabeza (se guardan en data.gz)."""
    key = section+'|'+material
    p = source-D
    face['jaw'][key] = jaw_weights(material, p).round(3).tolist()
    found = {}
    for name in MORPHS:
        d = field(name, p, material, recipe.get('lid_crease', 1.))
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
    # El párpado superior acompaña la mirada: baja al mirar abajo y sube al mirar arriba.
    pitch = raw.get('eye_pitch', 0.)
    for side in ('Left', 'Right'):
        if pitch < 0:
            raw['eyeBlink'+side] = min(1., raw.get('eyeBlink'+side, 0.)+.025*-pitch)
        elif pitch > 0:
            raw['eyeWide'+side] = min(1., raw.get('eyeWide'+side, 0.)+.02*pitch)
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
