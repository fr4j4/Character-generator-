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
HAIR = ('Cabello', 'Mechones', 'Castaño', 'Puntas', 'Barba', 'Vello fino')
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


# ---------------------------------------------------------------- globo ocular (solo con rig básico)
# Esfera ajustada a la superficie del ojo dentro de la abertura (error medio ,016 cm). El hueso del
# ojo gira en su centro, así que el globo gira sobre sí mismo: nunca se acerca ni se aleja de los
# párpados, y el iris y la pupila quedan redondos sobre él en cualquier dirección de la mirada.
GLOBE = (2.878, 6.584, .004, 1.814)  # centro x (lado izquierdo), y, z y radio, en cm
GLOBE_SPAN = .9  # fracción del radio donde la superficie sigue por su tangente (fuera de la abertura)


def globe(s):
    """Centro y radio del globo del lado s."""
    return np.array([s*GLOBE[0], GLOBE[1], GLOBE[2]]), GLOBE[3]


def gY(s, x, z):
    """Profundidad del globo bajo (x, z). Fuera de ,9 R sigue por la tangente, siempre por fuera de la esfera."""
    cx, cy, cz, R = s*GLOBE[0], GLOBE[1], GLOBE[2], GLOBE[3]
    rho = sqrt((x-cx)**2+(z-cz)**2)
    r0 = GLOBE_SPAN*R
    h0 = sqrt(R*R-r0*r0)
    inside = cy+sqrt(np.maximum(R*R-rho*rho, 0))
    return np.where(rho < r0, inside, cy+h0-(rho-r0)*r0/h0)


def gaze_frame(s):
    """Eje de la mirada en reposo (hacia el centro del iris) y dos ejes perpendiculares (lateral, arriba)."""
    c, R = globe(s)
    a = np.array([s*3.08, eY(s, s*3.08, .085), .085])-c
    a /= np.linalg.norm(a)
    u = np.cross(a, [0., 0., 1.])*s
    u /= np.linalg.norm(u)
    v = np.cross(u, a)*s
    return a, u, v


def on_globe(s, theta, phi, lift=0.):
    """Punto a `theta` rad del eje de la mirada y azimut `phi` (0 = lateral, pi/2 = arriba)."""
    c, R = globe(s)
    a, u, v = gaze_frame(s)
    theta, phi, lift = np.broadcast_arrays(theta, phi, lift)
    d = cos(theta)[..., None]*a+sin(theta)[..., None]*(cos(phi)[..., None]*u+sin(phi)[..., None]*v)
    return c+(R+lift)[..., None]*d


def globe_cap(s, phi, margin=.38):
    """Ángulo (rad) hasta donde llega la esclerótica en el azimut phi: el contorno de la abertura más
    `margin` cm, lo que cubre un giro de 12° sin dejar hueco y queda bajo el anillo del párpado."""
    c, R = globe(s)
    a, u, v = gaze_frame(s)
    t = np.linspace(0, 2*pi, 361)
    x, z = eye(s, t)
    p = np.stack([x, gY(s, x, z), z], -1)-c
    th = np.arccos(clip((p@a)/np.linalg.norm(p, axis=1), -1, 1))
    ph = np.arctan2(p@v, p@u) % (2*pi)
    o = np.argsort(ph)
    ph, th = np.concatenate([ph[o]-2*pi, ph[o], ph[o]+2*pi]), np.tile(th[o], 3)
    return np.interp(np.asarray(phi) % (2*pi), ph, th)+margin/R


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
    on_globe = gY(s, xx, zz)+LID_EDGE-up*.04*smooth(d/.42)-low*.09*smooth(d/.35)
    fr = front(xx, zz)
    y = (1-S)*on_globe+S*fr
    dc = _crease(t, crease)
    y = y-.13*up*g((d-dc)/.09)+.10*(1+.4*cos(t))*up*g((d-dc-.24)/.2)
    y = y-.06*(1-.5*cos(t))*low*g((d-.6)/.15)
    # Apoyado sobre el globo: hasta donde llega la esclerótica (,38 cm más un margen) el anillo no baja
    # de ,1 cm por delante de ella (máximo suave), así el globo nunca asoma bajo el párpado.
    floor = gY(s, xx, zz)+.1
    a = y-floor
    y = y+(1-smooth((d-.55)/.3))*((a+sqrt(a*a+.03**2))/2-a)
    # Nunca por debajo de la piel de la cara (máximo suave): el anillo baja hasta ella y la toca en
    # tangente, sin canto, y su borde exterior queda apenas debajo.
    a, b, k = y-fr, .006, .03
    lift = (a+b+sqrt((a-b)**2+k*k))/2
    return fr+lift*(1-smooth((f-.7)/.3))-.012*smooth((f-.85)/.15)


def ring_coords(s, x, z):
    """Coordenadas (t, d) del anillo del párpado que pasan por (x, z): el punto del contorno eye(s, t) y la
    distancia d a lo largo de su rayo. Dentro de la abertura d < 0; lejos del ojo (sin rayo) d = 99."""
    e, z = np.broadcast_arrays(np.asarray(s*x-3.12, float), np.asarray(z, float))
    shape = e.shape
    e, z = e.ravel(), z.ravel()
    T = np.linspace(0, 2*pi, 721)[:-1]
    e0 = 1.49*cos(T)
    z0 = eye(1, T)[1]
    ct, st = cos(T), sin(T)
    tt, dd = np.empty(len(e)), np.empty(len(e))
    for i in range(0, len(e), 4000):
        de, dz = e[i:i+4000, None]-e0, z[i:i+4000, None]-z0
        cross = de*st-dz*ct
        d = de*ct+dz*st
        flip = (np.sign(cross) != np.sign(np.roll(cross, -1, 1))) & (d > -.3)
        cost = np.where(flip, abs(d), np.inf)
        k = np.argmin(cost, 1)
        c0, c1 = cross[np.arange(len(k)), k], cross[np.arange(len(k)), (k+1) % len(T)]
        u = np.where(np.isfinite(cost[np.arange(len(k)), k]), c0/np.where(c0 == c1, 1, c0-c1), 0)
        tk = T[k]+u*(T[1]-T[0])
        tt[i:i+4000] = tk
        x0, zc = 1.49*cos(tk), eye(1, tk)[1]
        dd[i:i+4000] = np.where(np.isfinite(cost[np.arange(len(k)), k]), (e[i:i+4000]-x0)*cos(tk)+(z[i:i+4000]-zc)*sin(tk), 99.)
    return tt.reshape(shape), dd.reshape(shape)


def lid_sink(s, x, z):
    """Hundimiento (cm) de la piel de la cara bajo el anillo del párpado: completo hasta el 45 % del anillo
    y nulo desde el 85 %, donde el anillo ya se funde con ella. Así nunca asoma por delante del párpado."""
    t, d = ring_coords(s, x, z)
    f = np.maximum(d, 0)/lid_extent(t)
    return .3*(1-smooth((f-.45)/.4))


def lid_relief(t, d, crease=1.):
    """Relieve del párpado superior en reposo respecto de una cáscara lisa (pretarsal, surco y rodete)."""
    up = smooth(sin(t)*4)
    S = smooth(np.maximum(d, 0)/lid_extent(t))
    dc = _crease(t, crease)
    return up*(-(1-S)*.04*smooth(d/.42)-.13*g((d-dc)/.09)+.10*(1+.4*cos(t))*g((d-dc-.24)/.2))


def lid_ring(s, t, front, crease=1.):
    """Superficie del párpado: borde libre con grosor y anillo hasta la cara. t: (1, n) ángulos."""
    x0, z0 = eye(s, t)
    E = lid_extent(t)
    rows = []
    for y_off in (.06, .15):  # cara interna del borde (sobre el globo) y canto redondeado
        rows.append((x0, gY(s, x0, z0)+y_off, z0))
    for d in np.concatenate(([.025], np.linspace(.06, 1, 18)))[:, None]*E:
        f = d/E
        xx, zz = x0+s*d*cos(t), z0+d*sin(t)
        rows.append((xx, _lid_y(s, t, d, xx, zz, front, crease), zz))
    return tuple(np.concatenate([np.broadcast_to(r[i], x0.shape) for r in rows]) for i in range(3))


# ---------------------------------------------------------------- interior de la boca
# Dientes por lado, del incisivo central al primer molar: ancho, alto y espesor (cm, adulto medio).
UPPER_TEETH = ((.86, 1.05, .62), (.66, .9, .55), (.76, 1., .7), (.7, .82, .75), (.68, .78, .75), (1., .7, .9))
LOWER_TEETH = ((.54, .9, .5), (.6, .92, .52), (.68, 1., .65), (.7, .8, .72), (.72, .78, .72), (1.1, .7, .9))
# Perfil de encía (desplazamiento según la normal del arco, altura sobre el plano oclusal) desde el vestíbulo
# hasta el paladar (arriba) o el piso de la boca (abajo).
UPPER_TIP, LOWER_TIP = .3, .1
# Perfil de la encía por fuera del arco: (desplazamiento hacia delante, altura desde el cierre). 'margin' =
# margen gingival, que sigue el cuello de cada diente (lo tapa ,12 cm: los dientes nunca flotan).
GUM = ((.55, 'margin+.75'), (.42, 'margin+.35'), (.24, 'margin'), (-.3, 'margin'), (-.9, 1.6), (-1.9, 1.95))
# Arcos dentales como semielipses (semiancho a, fondo b): estrechos y profundos como los reales; los
# caninos caen bajo las comisuras y los molares quedan detrás de la mejilla, no junto a la comisura.
ARCH = {1: (3.0, 3.0), -1: (2.8, 2.85)}


def _arch(front, side):
    """Arco dental: y de la cara labial en x=0, semiancho y fondo. El inferior va detrás del superior."""
    return (front(0., seam(0.))-(.8 if side > 0 else 1.38),)+ARCH[side]


def _xyz(x, y, z):
    return np.stack(np.broadcast_arrays(x, y, z), -1)


def arch_point(y0, a, b, phi):
    """Punto de la cara labial del arco y su normal hacia fuera, para el ángulo phi (0 = línea media)."""
    x, y = a*sin(phi), y0-b*(1-cos(phi))
    nx, ny = sin(phi)/a, cos(phi)/b
    n = sqrt(nx*nx+ny*ny)
    return x, y, nx/n, ny/n


def arches(front, count=6):
    """Arcos superior e inferior: puntos de lámina interna de labio, perfil de encía y dientes."""
    from scipy.interpolate import CubicSpline
    out = []
    z0 = seam(0.)
    for side, table in ((1, UPPER_TEETH), (-1, LOWER_TEETH)):
        y0, a, b = _arch(front, side)
        # Longitud de arco desde la línea media, para repartir los dientes.
        ph = np.linspace(0, 1.45, 600)
        ds = sqrt((a*cos(ph))**2+(b*sin(ph))**2)
        arc = np.concatenate(([0], np.cumsum((ds[1:]+ds[:-1])/2*np.diff(ph))))
        teeth, necks = [], []
        tip = -UPPER_TIP if side > 0 else LOWER_TIP
        for s in (1, -1):
            pos = 0.
            for w, h, th in table[:count]:
                phc = np.interp(pos+w/2, arc, ph)
                pos += w+.03
                xc, yc, nxx, nyy = arch_point(y0, a, b, phc)
                # Sobremordida: los incisivos superiores bajan ,3 cm del cierre labial y tapan a los inferiores.
                c = np.array([s*(xc-nxx*th/2), yc-nyy*th/2, z0+tip+side*h/2])
                tx, ty = a*cos(phc), -b*sin(phc)  # tangente del lado s, orientada hacia +x
                teeth.append((c, (w/2, th/2, h/2), float(np.degrees(np.arctan2(s*ty, tx)))))
                necks.append((s*pos-s*(w+.03)/2, tip+side*(h-.12)))
        last = pos
        # La lámina del labio y la encía recorren el arco hasta el último diente (y un poco más).
        t = np.linspace(-1, 1, 47)[None, :]
        phi = np.interp(abs(t)*(last+.35), arc, ph)
        x, y, nx, ny = arch_point(y0, a, b, phi)
        x, nx = np.sign(t)*x, np.sign(t)*nx
        necks.sort()
        margin = np.interp(np.sign(t)*abs(t)*(last+.35), [p for p, _ in necks], [m for _, m in necks])
        rows = []
        for off, dz in GUM:
            h = eval(dz, {'margin': abs(margin)}) if isinstance(dz, str) else dz
            rows.append(_xyz(x+off*nx, y+off*ny, z0+side*h+0*x)[0])
        rows = np.array(rows)
        profile = CubicSpline(np.linspace(0, 1, len(rows)), rows)(np.linspace(0, 1, 11))
        out.append(dict(side=side, t=t, lip_x=2.57*t, profile=profile, teeth=teeth))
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
    y0 = _arch(front, -1)[0]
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
    y0 = _arch(front, 1)[0]
    c = np.array([0, y0-3., seam(0.)-.2])
    b = np.arange(28)*2*pi/28
    a = np.radians(np.linspace(.01, 100, 12))[:, None]
    return _xyz(2.75*sin(a)*cos(b)+c[0], -3.1*cos(a)+c[1]+0*b, 1.95*sin(a)*sin(b)+c[2])


# ---------------------------------------------------------------- campos de morfos
def _side(s, x):
    return smooth((s*x+.4)/.8)


def _blink(s, p, material='Piel', crease=1.):
    """Cierre del párpado: la placa tarsal baja rígida hasta un 12 % de la apertura, el borde inferior
    sube poco y va hacia medial. El párpado cerrado es una cáscara lisa sobre el globo (el pliegue se
    despliega y desaparece) y las pestañas giran como una pieza sobre su raíz, hacia abajo y adelante."""
    if material == 'Pestañas':
        return _blink_lashes(s, p)
    if material in HAIR:
        return np.zeros((len(p), 3))  # las cejas no se mueven al parpadear
    x, y, z = p.T
    e = s*x-3.12
    zu, zl = lids(e)
    zm = zl+.12*(zu-zl)
    wx = smooth((2.4-abs(e))/.9)
    # El borde superior baja ,06 cm más que el inferior y queda delante: los bordes se solapan y el globo
    # no asoma entre ellos ni con una malla simplificada.
    zmu = zm-.06*clip((zu-zl)/.3, 0, 1)
    d, dl = z-zu, zl-z
    upper = z >= zm
    w_up = 1-.65*smooth((d-.4)/.35)-.35*smooth((d-.65)/.4)
    w_low = 1-smooth(dl/.6)
    w = np.where(upper, w_up, w_low)*wx
    dz = np.where(upper, zmu-zu, zm-zl)*w
    # El inferior va hacia medial en el centro; los cantos quedan fijos (sin abrir hueco en el lateral).
    dx = np.where(upper, 0., -s*.08*w*(1-smooth((abs(e)-.8)/.5)))
    open_ = clip((zu-zl)/.5, 0, 1)
    frac = w*open_
    zn = z+dz
    extra = _closed_gap(s, x, zn, e)
    # Conserva la distancia de cada punto al globo mientras baja.
    dy = (gY(s, x, zn)-gY(s, x, z)+extra)*frac
    # Párpado superior cerrado: liso sobre el globo. Se resta el relieve del anillo en reposo (surco del
    # pliegue, rodete orbitario y el leve hundimiento pretarsal) con un desplazamiento igual para todas las
    # capas en ese punto, así la piel de la cara que queda detrás sigue detrás (sin parches que asomen).
    tr, dr = ring_coords(s, x, z)
    relief = np.where(dr > 0, lid_relief(tr, dr, crease), 0.)
    k = np.where(upper, 1-smooth((d-.75)/.3), 0.)*open_*wx
    dy = dy-k*relief
    # Lo que termina sobre la abertura queda delante del globo (en los cantos el anillo estaba más atrás).
    zun, zln = lids(e)
    over = (zn > zln-.05) & (zn < zun+.05)
    floor = gY(s, x, zn)+.1+.07*g(sqrt((x-s*3.08)**2+(zn-.085)**2)/.55)
    dy = dy+np.maximum(0, floor-(y+dy))*smooth((frac-.3)/.4)*over
    return np.column_stack((dx, dy, dz))


def _closed_gap(s, x, z, e):
    """Separación extra del párpado cerrado sobre el globo: la córnea abomba el centro y los cantos."""
    r = sqrt((x-s*3.08)**2+(z-.085)**2)
    return .05+.07*g(r/.55)+.07*smooth((abs(e)-.8)/.6)


def _blink_lashes(s, p):
    """Pestañas: cada una sigue a su raíz sobre el borde libre y gira como un sólido (las superiores
    unos 80° hacia abajo, las inferiores apenas), así forman un borde curvo y continuo al cerrar."""
    x, y, z = p.T
    e = s*x-3.12
    ec = clip(e, -1.44, 1.44)  # las puntas laterales siguen a la raíz del extremo
    zu, zl = lids(ec)
    zm = zl+.12*(zu-zl)
    wx = smooth((2.9-abs(e))/.6)
    upper = z >= zm
    xr = s*(3.12+ec)
    zr = np.where(upper, zu, zl)
    yr = gY(s, xr, zr)+LID_EDGE-.02
    fy, fz = y-yr, z-zr
    near = wx
    znr = np.where(upper, zm-.06*clip((zu-zl)/.3, 0, 1), zm+.02)
    ynr = gY(s, xr, znr)+LID_EDGE-.02+_closed_gap(s, xr, znr, ec)
    # Giro completo en toda la fila (las vecinas no se cruzan); algo menor hacia los cantos.
    a = np.where(upper, -np.radians(70)*(.75+.25*smooth((1.45-abs(ec))/.6)), np.radians(10))
    ny = fy*cos(a)-fz*sin(a)
    nz = fy*sin(a)+fz*cos(a)
    dx = np.where(upper, 0., -s*.08*(1-smooth((abs(ec)-.8)/.5)))*near
    dy = (ynr+ny-y)*near
    dz = (znr+nz-z)*near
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
    dy = (gY(s, x, clip(z+dz, zl, zu+.3))-gY(s, x, clip(z, zl, zu+.3)))*frac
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
    dy = (gY(s, x, z+dz)-gY(s, x, z))*(low+up)+.04*g((dl-.2)/.15)*(z < mid)*wx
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
    # Abertura de esquinas redondeadas (no una lente en punta): sube rápido y se cierra en |t| = ,8.
    return clip(1-(abs(t)/.8)**4, 0, 1)**.75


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
    return w if material in ('Labio', 'Bermellón', 'Comisuras') else w*smooth((y+5)/6)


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
