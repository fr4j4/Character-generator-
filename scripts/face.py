"""Basic face rig: shared geometry, morph fields, jaw weights and expressions.

Everything is evaluated in the face's local source coordinates (those of human.py, without
the D offset), before any control or scale, so morphs and weights follow every face
control. Command line: python scripts/face.py smile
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
# Range of each expression value.
RANGES = {**{n: (0., 1.) for n in MORPHS}, 'jaw_open': (0., 25.), 'eye_yaw': (-12., 12.), 'eye_pitch': (-10., 10.)}


def g(x):
    return exp(-x*x)


def smooth(x):
    x = clip(x, 0, 1)
    return x*x*(3-2*x)


# Contours shared by human.py and the fields (same arithmetic, so the rest pose does not change).
def eye(s, t, f=1):
    dx = 1.49*cos(t)*f
    dz = (.494+.071*sin(t))*sin(t)*f+.083*dx-.035*dx*dx+.026
    return s*(3.12+dx), dz


def eY(s, x, z):
    return 8.39-.342*(s*x-3.12)**2-.29*z*z-.17*(s*x-3.12)


# ---------------------------------------------------------------- eyeball (basic rig only)
# Sphere fitted to the eye surface inside the opening (mean error .016 cm). The eye bone pivots at
# its centre, so the globe spins in place: it never moves toward or away from the lids, and the
# iris and pupil stay round on it for any gaze direction.
GLOBE = (2.878, 6.584, .004, 1.814)  # centre x (left side), y, z and radius, in cm
GLOBE_SPAN = .9  # fraction of the radius where the surface continues along its tangent (outside the opening)


def globe(s):
    """Centre and radius of the globe on side s."""
    return np.array([s*GLOBE[0], GLOBE[1], GLOBE[2]]), GLOBE[3]


def gY(s, x, z):
    """Globe depth under (x, z). Beyond .9 R it follows the tangent, always outside the sphere."""
    cx, cy, cz, R = s*GLOBE[0], GLOBE[1], GLOBE[2], GLOBE[3]
    rho = sqrt((x-cx)**2+(z-cz)**2)
    r0 = GLOBE_SPAN*R
    h0 = sqrt(R*R-r0*r0)
    inside = cy+sqrt(np.maximum(R*R-rho*rho, 0))
    return np.where(rho < r0, inside, cy+h0-(rho-r0)*r0/h0)


def gaze_frame(s):
    """Rest gaze axis (toward the iris centre) and two perpendicular axes (lateral, up)."""
    c, R = globe(s)
    a = np.array([s*3.08, eY(s, s*3.08, .085), .085])-c
    a /= np.linalg.norm(a)
    u = np.cross(a, [0., 0., 1.])*s
    u /= np.linalg.norm(u)
    v = np.cross(u, a)*s
    return a, u, v


def on_globe(s, theta, phi, lift=0.):
    """Point `theta` rad from the gaze axis at azimuth `phi` (0 = lateral, pi/2 = up)."""
    c, R = globe(s)
    a, u, v = gaze_frame(s)
    theta, phi, lift = np.broadcast_arrays(theta, phi, lift)
    d = cos(theta)[..., None]*a+sin(theta)[..., None]*(cos(phi)[..., None]*u+sin(phi)[..., None]*v)
    return c+(R+lift)[..., None]*d


def globe_cap(s, phi, margin=.38):
    """Angle (rad) reached by the sclera at azimuth phi: the opening contour plus `margin` cm, which
    covers a 12° turn without a gap and stays under the eyelid ring."""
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
    """Vertical coverage of each lip over the skin (top, bottom)."""
    return (1-t**2)*(.52+.21*g((abs(t)-.23)/.17)), (1-t**2)*.78


def mouth_hole(x, z, front):
    """Skin vertices well inside the band covered by the lips (they are trimmed)."""
    t = x/2.57
    u = z-seam(t)
    up, low = lip_cover(t)
    return front & (abs(t) < .8) & (((u >= 0) & (u < .6*up)) | ((u < 0) & (-u < .6*low)))


def lids(e):
    """Upper and lower eyelid contours at relative position e."""
    e = clip(e, -1.49, 1.49)
    st = sqrt(1-(e/1.49)**2)
    base = .083*e-.035*e*e+.026
    return (.494+.071*st)*st+base, -(.494-.071*st)*st+base


# ---------------------------------------------------------------- eyelids (basic rig only)
LID_EDGE = .17  # front edge of the lid margin, in front of the globe (cm)


def lid_extent(t):
    """Eyelid ring width from the contour: 1.25 above, 1 below, .65 lateral, .45 medial."""
    c, sn = cos(t), sin(t)
    return np.where(sn > 0, 1.25, 1.)*sn*sn+np.where(c > 0, .65, .45)*c*c


def _crease(t, crease):
    return np.maximum(.48+1.65*(crease-1), .2)*np.maximum(sin(t), 0)


def _lid_y(s, t, d, xx, zz, front, crease):
    """Ring depth at distance d (cm) from the margin, per sector."""
    E = lid_extent(t)
    f = d/E
    S = smooth(f)
    up = smooth(sin(t)*4)
    low = smooth(-sin(t)*4)
    # Pretarsal band over the globe (+.17 to +.13 above, +.17 to +.08 below) blending into the face.
    on_globe = gY(s, xx, zz)+LID_EDGE-up*.04*smooth(d/.42)-low*.09*smooth(d/.35)
    fr = front(xx, zz)
    y = (1-S)*on_globe+S*fr
    dc = _crease(t, crease)
    y = y-.13*up*g((d-dc)/.09)+.10*(1+.4*cos(t))*up*g((d-dc-.24)/.2)
    y = y-.06*(1-.5*cos(t))*low*g((d-.6)/.15)
    # Resting on the globe: as far as the sclera reaches (.38 cm plus a margin) the ring stays at least
    # .1 cm in front of it (soft maximum), so the globe never shows under the lid.
    floor = gY(s, xx, zz)+.1
    a = y-floor
    y = y+(1-smooth((d-.55)/.3))*((a+sqrt(a*a+.03**2))/2-a)
    # Never below the face skin (soft maximum): the ring sinks down to it and meets it tangentially,
    # without an edge, and its outer border ends just below it.
    a, b, k = y-fr, .006, .03
    lift = (a+b+sqrt((a-b)**2+k*k))/2
    return fr+lift*(1-smooth((f-.7)/.3))-.012*smooth((f-.85)/.15)


def ring_coords(s, x, z):
    """Eyelid ring coordinates (t, d) through (x, z): the contour point eye(s, t) and the distance d
    along its ray. Inside the opening d < 0; far from the eye (no ray) d = 99."""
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
    """Sinking (cm) of the face skin under the eyelid ring: full up to 45 % of the ring and zero from
    85 %, where the ring already blends into it. The skin never shows in front of the lid."""
    t, d = ring_coords(s, x, z)
    f = np.maximum(d, 0)/lid_extent(t)
    return .3*(1-smooth((f-.45)/.4))


def lid_relief(t, d, crease=1.):
    """Upper lid relief at rest relative to a smooth shell (pretarsal band, crease and orbital fold)."""
    up = smooth(sin(t)*4)
    S = smooth(np.maximum(d, 0)/lid_extent(t))
    dc = _crease(t, crease)
    return up*(-(1-S)*.04*smooth(d/.42)-.13*g((d-dc)/.09)+.10*(1+.4*cos(t))*g((d-dc-.24)/.2))


def lid_ring(s, t, front, crease=1.):
    """Eyelid surface: a lid margin with thickness and a ring out to the face. t: (1, n) angles."""
    x0, z0 = eye(s, t)
    E = lid_extent(t)
    rows = []
    for y_off in (.06, .15):  # inner face of the margin (on the globe) and rounded edge
        rows.append((x0, gY(s, x0, z0)+y_off, z0))
    for d in np.concatenate(([.025], np.linspace(.06, 1, 18)))[:, None]*E:
        f = d/E
        xx, zz = x0+s*d*cos(t), z0+d*sin(t)
        rows.append((xx, _lid_y(s, t, d, xx, zz, front, crease), zz))
    return tuple(np.concatenate([np.broadcast_to(r[i], x0.shape) for r in rows]) for i in range(3))


# ---------------------------------------------------------------- mouth interior
# Teeth per side, central incisor to first molar: width, height and thickness (cm, average adult).
UPPER_TEETH = ((.86, 1.05, .62), (.66, .9, .55), (.76, 1., .7), (.7, .82, .75), (.68, .78, .75), (1., .7, .9))
LOWER_TEETH = ((.54, .9, .5), (.6, .92, .52), (.68, 1., .65), (.7, .8, .72), (.72, .78, .72), (1.1, .7, .9))
# Gum profile (offset along the arch normal, height over the occlusal plane) from the vestibule to the
# palate (upper) or the floor of the mouth (lower).
UPPER_TIP, LOWER_TIP = .3, .1
# Gum profile outside the arch: (forward offset, height from the lip seam). 'margin' = gingival margin,
# which follows each tooth neck (covering .12 cm of it, so teeth never float).
GUM = ((.55, 'margin+.75'), (.42, 'margin+.35'), (.24, 'margin'), (-.3, 'margin'), (-.9, 1.6), (-1.9, 1.95))
# Dental arches as half ellipses (half width a, depth b): narrow and deep like real ones. The canines
# fall under the mouth corners and the molars sit behind the cheek, not next to the corner.
ARCH = {1: (3.0, 3.0), -1: (2.8, 2.85)}


def _arch(front, side):
    """Dental arch: y of the labial face at x=0, half width and depth. The lower arch sits behind the upper."""
    return (front(0., seam(0.))-(.8 if side > 0 else 1.38),)+ARCH[side]


def _xyz(x, y, z):
    return np.stack(np.broadcast_arrays(x, y, z), -1)


def arch_point(y0, a, b, phi):
    """Point on the labial face of the arch and its outward normal, for angle phi (0 = midline)."""
    x, y = a*sin(phi), y0-b*(1-cos(phi))
    nx, ny = sin(phi)/a, cos(phi)/b
    n = sqrt(nx*nx+ny*ny)
    return x, y, nx/n, ny/n


def arches(front, count=6):
    """Upper and lower arches: inner lip sheet points, gum profile and teeth."""
    from scipy.interpolate import CubicSpline
    out = []
    z0 = seam(0.)
    for side, table in ((1, UPPER_TEETH), (-1, LOWER_TEETH)):
        y0, a, b = _arch(front, side)
        # Arc length from the midline, to place the teeth.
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
                # Overbite: the upper incisors reach .3 cm below the lip seam and cover the lower ones.
                c = np.array([s*(xc-nxx*th/2), yc-nyy*th/2, z0+tip+side*h/2])
                tx, ty = a*cos(phc), -b*sin(phc)  # tangent on side s, oriented toward +x
                teeth.append((c, (w/2, th/2, h/2), float(np.degrees(np.arctan2(s*ty, tx)))))
                necks.append((s*pos-s*(w+.03)/2, tip+side*(h-.12)))
        last = pos
        # The lip sheet and the gum run along the arch to the last tooth (and a little further).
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
    """Tooth as a superellipsoid: thinner incisal edge, slightly narrower neck."""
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
    """Tongue at rest behind the lower incisors, with a median groove."""
    y0 = _arch(front, -1)[0]
    c = np.array([0, y0-3., seam(0.)-.95])
    t = np.arange(24)*2*pi/24
    a = np.linspace(-pi/2+1e-4, pi/2-1e-4, 16)[:, None]
    x, y, z = cos(t)*cos(a), sin(t)*cos(a), sin(a)+0*t
    # Narrower, rounded tip; flattened back with a groove.
    x = x*(1-.35*smooth(y))
    z = np.where(z > 0, z*.75-.2*g(x/.25)*(1-smooth(-y)), z)
    return _xyz(x*1.85+c[0], y*2.4+c[1], z*.62+c[2])


def cavity(front):
    """Dark back of the mouth: a bowl open to the front (normals pointing inward)."""
    y0 = _arch(front, 1)[0]
    c = np.array([0, y0-3., seam(0.)-.2])
    b = np.arange(28)*2*pi/28
    a = np.radians(np.linspace(.01, 100, 12))[:, None]
    return _xyz(2.75*sin(a)*cos(b)+c[0], -3.1*cos(a)+c[1]+0*b, 1.95*sin(a)*sin(b)+c[2])


# ---------------------------------------------------------------- morph fields
def _side(s, x):
    return smooth((s*x+.4)/.8)


def _blink(s, p, material='Piel', crease=1.):
    """Eyelid closure: the tarsal plate drops rigidly to 12 % of the opening, the lower margin rises a
    little and moves medially. The closed lid is a smooth shell over the globe (the crease unfolds and
    disappears) and the lashes rotate as one piece about their root, down and forward."""
    if material == 'Pestañas':
        return _blink_lashes(s, p)
    if material in HAIR:
        return np.zeros((len(p), 3))  # brows do not move when blinking
    x, y, z = p.T
    e = s*x-3.12
    zu, zl = lids(e)
    zm = zl+.12*(zu-zl)
    wx = smooth((2.4-abs(e))/.9)
    # The upper margin drops .06 cm past the lower one and stays in front: the margins overlap and the
    # globe does not show between them, even on a decimated mesh.
    zmu = zm-.06*clip((zu-zl)/.3, 0, 1)
    d, dl = z-zu, zl-z
    upper = z >= zm
    w_up = 1-.65*smooth((d-.4)/.35)-.35*smooth((d-.65)/.4)
    w_low = 1-smooth(dl/.6)
    w = np.where(upper, w_up, w_low)*wx
    dz = np.where(upper, zmu-zu, zm-zl)*w
    # The lower margin moves medially at the centre; the corners stay fixed (no gap opens laterally).
    dx = np.where(upper, 0., -s*.08*w*(1-smooth((abs(e)-.8)/.5)))
    open_ = clip((zu-zl)/.5, 0, 1)
    frac = w*open_
    zn = z+dz
    extra = _closed_gap(s, x, zn, e)
    # Keep each point's distance to the globe while it drops.
    dy = (gY(s, x, zn)-gY(s, x, z)+extra)*frac
    # Closed upper lid: smooth over the globe. Subtract the ring's rest relief (crease groove, orbital
    # fold and the slight pretarsal hollow) with the same offset for every layer at that point, so the
    # face skin behind it stays behind (no patches showing through).
    tr, dr = ring_coords(s, x, z)
    relief = np.where(dr > 0, lid_relief(tr, dr, crease), 0.)
    k = np.where(upper, 1-smooth((d-.75)/.3), 0.)*open_*wx
    dy = dy-k*relief
    # Whatever ends up over the opening stays in front of the globe (at the corners the ring sat further back).
    zun, zln = lids(e)
    over = (zn > zln-.05) & (zn < zun+.05)
    floor = gY(s, x, zn)+.1+.07*g(sqrt((x-s*3.08)**2+(zn-.085)**2)/.55)
    dy = dy+np.maximum(0, floor-(y+dy))*smooth((frac-.3)/.4)*over
    return np.column_stack((dx, dy, dz))


def _closed_gap(s, x, z, e):
    """Extra clearance of the closed lid over the globe: the cornea bulges the centre and the corners."""
    r = sqrt((x-s*3.08)**2+(z-.085)**2)
    return .05+.07*g(r/.55)+.07*smooth((abs(e)-.8)/.6)


def _blink_lashes(s, p):
    """Lashes: each one follows its root on the lid margin and rotates as a rigid body (the upper ones
    about 80° down, the lower ones barely), so they form a continuous curved edge when closed."""
    x, y, z = p.T
    e = s*x-3.12
    ec = clip(e, -1.44, 1.44)  # the lateral tips follow the root at the end of the row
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
    # Full rotation along the whole row (neighbours do not cross); slightly less toward the corners.
    a = np.where(upper, -np.radians(70)*(.75+.25*smooth((1.45-abs(ec))/.6)), np.radians(10))
    ny = fy*cos(a)-fz*sin(a)
    nz = fy*sin(a)+fz*cos(a)
    dx = np.where(upper, 0., -s*.08*(1-smooth((abs(ec)-.8)/.5)))*near
    dy = (ynr+ny-y)*near
    dz = (znr+nz-z)*near
    return np.column_stack((dx, dy, dz))


def _wide(s, p, crease=1.):
    """Wide eyes: only the pretarsal band rises and hides under the crease; the lower lid drops a little."""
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
    """Brow: raise or lower it by `amount` cm; `pull` draws it toward the midline (corrugator)."""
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
    cheek = g(sqrt(((x-s*4.3)/1.9)**2+((z+4.6)/2.1)**2))*smooth((y-3)/3)*(1-smooth((z+1.6)/1.2))  # eyeBlink* closes the eye
    # The mouth corner rises, widens and sinks toward the cheek; the cheek rises and bulges.
    return np.column_stack((s*.75*w+s*.08*cheek, -.5*w+.3*cheek, .65*w+.5*cheek))


def _frown(s, p):
    w = _corner(s, p)
    return np.column_stack((s*.12*w, -.1*w, -.8*w))


def _pucker(p):
    x, y, z = p.T
    w = exp(-(abs(x)/3.6)**4)*g((z+6.7)/2.3)*smooth((y-3)/3)
    # Lips forward and toward the centre (orbicularis), slightly higher.
    return np.column_stack((-.3*x*w, .8*w, .25*(z+6.7)*w))


def _blob(x, z, cx, cz, r):
    return g(sqrt((x-cx)**2+(z-cz)**2)/r)


def _upper_side(material, z, zs):
    """Mouth side: lip materials decide; everything else goes by the lip seam."""
    if material == 'Labio':
        return np.ones(len(z), bool)
    if material == 'Bermellón':
        return np.zeros(len(z), bool)
    return z >= zs


def _eye_squint(s, p):
    """AU7: the lower lid tightens, rises and moves medially; the upper lid drops slightly."""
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
    """AU6: the cheek rises and bulges under the eye; crow's feet at the lateral corner."""
    x, y, z = p.T
    front = smooth((y-3)/3)
    w = _blob(x, z, s*4.2, -2.6, 1.8)*front
    crow = _blob(x, z, s*5.2, 0., .6)*front
    groove = _blob(x, z, s*3.4, -1.3, .7)*front
    return np.column_stack((s*.05*w, .22*w-.04*crow, .35*w+.15*groove))


def _nose_sneer(s, p):
    """AU9: nostril wing and upper lip on that side go up; the head of the brow goes down."""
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
    """Lip border that rises (or drops) with its maximum `peak` cm from the midline and 0 at the corner."""
    x, y, z = p.T
    u = clip(s*x/2.57, 0, 1.15)
    # Bell centred on `peak` that does not vanish at the midline (no central notch) and fades at the corner.
    wx = g((abs(x)-peak)/1.4)*(1-smooth((u-.8)/.2))*(s*x > -.6)*smooth((s*x+.6)/.6)
    zs = seam(clip(x/2.57, -1, 1))
    side = _upper_side(material, z, zs) if upper else ~_upper_side(material, z, zs)
    dist = (z-zs) if upper else (zs-z)
    w = wx*side*(1-smooth(np.maximum(dist, 0)/reach))*smooth((y-3)/3)
    return np.column_stack((s*dx*w, dy*w, (lift if upper else -lift)*w))


def _stretch(s, p):
    """AU20: the mouth corner stretches back and outward; the lower cheek follows it."""
    x, y, z = p.T
    w = _corner(s, p)
    low = _blob(x, z, s*3.8, -8., 1.4)*smooth((y-3)/3)
    return np.column_stack((s*.55*w+s*.2*low, -.3*w, -.15*w))


def _press(s, p, material):
    """AU24: the lips press together; the visible vermilion shrinks by 40 %."""
    x, y, z = p.T
    t = clip(x/2.57, -1, 1)
    zs = seam(t)
    lips = material in ('Labio', 'Bermellón')
    near = np.ones(len(z)) if lips else g((z-zs)/.9)*(abs(x) < 3.2)
    w = near*_side(s, x)*smooth((y-3)/3)
    c = _corner(s, p)
    return np.column_stack((s*.05*c, -.12*w-.05*c, -.4*(z-zs)*w))


def _funnel(p, material):
    """AU22: lips forward and open in a funnel."""
    x, y, z = p.T
    w = exp(-(abs(x)/3.6)**4)*g((z+6.7)/1.6)*smooth((y-3)/3)
    up = _upper_side(material, z, seam(clip(x/2.57, -1, 1)))
    return np.column_stack((-.14*x*w, .55*w, np.where(up, .18, -.22)*w))


def _shrug_lower(p, material):
    """AU17: the chin rises and pushes the lower lip up and out."""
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
    """The lower lip tucks under the incisors: it rises and moves back."""
    x, y, z = p.T
    t = clip(x/2.57, -1, 1)
    zs = seam(t)
    up = _upper_side(material, z, zs)
    cover = lip_cover(t)[1]+1e-6
    inside = (~up)*(1-smooth(((zs-z)-cover)/.4))*(1-t**2)*smooth((y-3)/3)
    frac = clip((zs-z)/cover, 0, 1)
    return np.column_stack((np.zeros_like(z), -.35*inside*(1-.5*frac), (.25+.7*(zs-z))*inside))


def field(name, p, material, crease=1.):
    """Displacement (N,3) of morph `name` at local source points of the given material."""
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


# ---------------------------------------------------------------- jaw weights
def split(t):
    """1 where the lips separate fully when the mouth opens, 0 at the corners (which stretch)."""
    # Opening with rounded corners (not a pointed lens): rises quickly and closes at |t| = .8.
    return clip(1-(abs(t)/.8)**4, 0, 1)**.75


def jaw_weights(material, p):
    """Per-vertex weight toward the Jaw bone (the rest goes to Head).

    A smooth field spreads the weight around the mouth (.5 at the corner, falling toward the jaw
    angle). At the centre the lips separate fully: 0 above and almost 1 below. Between both ends
    the opening takes a lens shape and the corners stay joined."""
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
    # The lower lip drops a little less than the chin, so the lower incisors show.
    hard = np.where(low, 1-.14*g((zs-z)/.9), 0.)
    w = soft+split(t)*(hard-soft)
    return w if material in ('Labio', 'Bermellón', 'Comisuras') else w*smooth((y+5)/6)


def attach(face, section, material, source, neutral, recipe, chain):
    """Record weights and sparse deltas for a head material (stored in data.gz)."""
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


# ---------------------------------------------------------------- expressions
def load_presets(*extra):
    """Bundled presets, overlaid with those of each extra file (the last one wins by name)."""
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
    """Return (values, warnings). Values are clamped to their range and rounded, deterministically."""
    presets = load_presets() if presets is None else presets
    warnings = []
    raw = _expand(spec, presets, warnings, ())
    # The upper lid follows the gaze: it drops when looking down and rises when looking up.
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
    """Apply resolved values to a character open in Blender (shape keys and bones)."""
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
            # The bone's local X matches world X; local Z points down.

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
