"""Clean retargeted locomotion: resample, align heading, plant feet, loop, limit, validate, export.

A clip is a dict:
    q      {bone: (F,4)} GLB local rotations [x,y,z,w]
    hips   (F,3) Hips node translation in metres (Root is the origin)
    fps    frames per second
    contacts {'L': (F,) bool, 'R': (F,) bool}   (after plant_feet)
No Blender.
"""
import json
import math
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation as R, Slerp

import joint_limits as JL
from retarget import LEG, continuous, _frame_from, _hinge_local

SIDES = {'L': 'Left', 'R': 'Right'}


# --- time ---------------------------------------------------------------------------------

def resample(clip, fps=60.0, rate=1.0, start=0.0, end=None):
    """Resample to `fps`. rate > 1 plays the source faster (same stride, higher cadence)."""
    F = len(clip['hips'])
    src_t = np.arange(F) / clip['fps']
    end = src_t[-1] if end is None else min(end, src_t[-1])
    t = np.arange(start, end + 1e-9, rate / fps)
    t = t[t <= src_t[-1]]
    out = {'q': {}, 'fps': fps}
    for b, q in clip['q'].items():
        out['q'][b] = continuous(Slerp(src_t, R.from_quat(q))(t).as_quat())
    out['hips'] = np.stack([np.interp(t, src_t, clip['hips'][:, k]) for k in range(3)], 1)
    return out


def trim(clip, a, b):
    out = {k: v for k, v in clip.items() if k not in ('q', 'hips', 'contacts')}
    out['q'] = {k: v[a:b].copy() for k, v in clip['q'].items()}
    out['hips'] = clip['hips'][a:b].copy()
    if 'contacts' in clip:
        out['contacts'] = {k: v[a:b].copy() for k, v in clip['contacts'].items()}
    return out


def smooth_q(clip, bones, sigma):
    """Gaussian smoothing of rotations (sign-continuous quaternions, renormalised)."""
    for b in bones:
        if b in clip['q']:
            q = gaussian_filter1d(continuous(clip['q'][b]), sigma, axis=0, mode='wrap' if clip.get('loop') else 'nearest')
            clip['q'][b] = q / np.linalg.norm(q, axis=1)[:, None]
    return clip


def _cap(bone):
    return 1500 if bone.endswith(VISIBLE_FAST) else 500 if bone in SPINE else 900


def repair_glitches(clip, max_speed=None, window_s=0.2):
    """Replace mocap glitches (marker swaps, flipped feet) by slerp across the bad frames.

    A glitch is a jump faster than max_speed (deg/s) that comes back within window_s: the
    frames between the first and the last jump are rebuilt from their good neighbours.
    Returns {bone: frames repaired}.
    """
    fps = clip['fps']
    gap = int(round(window_s * fps))
    fixed = {}
    for b, q in clip['q'].items():
        T = (max_speed or _cap(b)) / fps
        q = continuous(q)
        step = np.degrees(2 * np.arccos(np.clip(np.abs(np.sum(q[1:] * q[:-1], 1)), 0, 1)))
        big = np.where(step > T)[0] + 1  # frame i jumped from i-1
        if not len(big):
            continue
        clusters, cur = [], [big[0]]
        for i in big[1:]:
            if i - cur[-1] <= gap:
                cur.append(i)
            else:
                clusters.append(cur)
                cur = [i]
        clusters.append(cur)
        n = 0
        for c in clusters:
            s0, e0 = c[0], c[-1]
            if e0 == s0 or s0 < 1 or e0 >= len(q):
                continue
            path = step[s0 - 1:e0].sum()
            net = np.degrees(2 * np.arccos(min(1.0, abs(float(np.dot(q[s0 - 1], q[e0]))))))
            if net > 0.5 * path:  # it did not come back: a real fast move, keep it
                continue
            key = R.from_quat([q[s0 - 1], q[e0]])
            t = (np.arange(s0, e0) - (s0 - 1)) / (e0 - (s0 - 1))
            q[s0:e0] = Slerp([0, 1], key)(t).as_quat()
            n += int(e0 - s0)
        if n:
            clip['q'][b] = continuous(q)
            fixed[b] = n
    return fixed


# --- space --------------------------------------------------------------------------------

def rotate_yaw(clip, yaw, origin=None):
    """Rotate the whole motion about +Y by yaw radians around `origin` (x,z)."""
    Ry = R.from_rotvec([0, yaw, 0])
    o = np.zeros(3) if origin is None else np.array([origin[0], 0, origin[1]])
    clip['hips'] = Ry.apply(clip['hips'] - o) + o
    clip['q']['Hips'] = continuous((Ry * R.from_quat(clip['q']['Hips'])).as_quat())
    return clip


def align_heading(clip, a=0, b=None):
    """Turn so that the hips travel toward +Z between frames a and b, starting at x=z=0."""
    h = clip['hips']
    b = len(h) - 1 if b is None else b
    d = h[b] - h[a]
    yaw = math.atan2(d[0], d[2])
    rotate_yaw(clip, -yaw)
    clip['hips'][:, [0, 2]] -= clip['hips'][0, [0, 2]]
    return clip


def damp_bones(clip, bones, keep):
    """Pull bones toward their average pose, keeping `keep` (0..1) of the swing.

    For an arm that carries something (a low-held weapon swings less than a free arm).
    """
    for b in bones:
        if b not in clip['q']:
            continue
        q = continuous(clip['q'][b])
        m = q.mean(0)
        m /= np.linalg.norm(m)
        M = R.from_quat(m)
        d = (M.inv() * R.from_quat(q)).as_rotvec() * keep
        clip['q'][b] = continuous((M * R.from_rotvec(d)).as_quat())
    return clip


def facing_yaw(clip):
    """Yaw of the hips forward axis (+Z of the Hips frame) per frame, radians."""
    f = R.from_quat(clip['q']['Hips']).apply([0, 0, 1])
    return np.unwrap(np.arctan2(f[:, 0], f[:, 2]))


# --- feet ---------------------------------------------------------------------------------

def foot_points(P, side):
    up, low, foot, toes = LEG[side]
    return P[foot], P[toes]


def detect_contacts(tgt, clip, speed_tol=None, height_tol=0.045):
    """Per side, frames where the ankle or the ball of the foot is planted.

    Returns ({'L','R'} -> dict(ankle=bool[F], ball=bool[F], any=bool[F]), ground_offset).
    Planted = slow horizontal and vertical speed and close to its lowest height.
    """
    W, P = tgt.fk(clip['q'], clip['hips'])
    fps = clip['fps']
    if speed_tol is None:  # faster gaits leave more noise on the planted foot
        hv = np.linalg.norm(np.gradient(clip['hips'][:, [0, 2]], axis=0), axis=1) * fps
        if clip.get('loop') or clip.get('cyclic'):
            speed_tol = max(0.35, 0.15 * float(np.median(hv)))
        else:  # starts, stops, turns: the tolerance follows the local speed of the gait
            hv = gaussian_filter1d(hv, 0.25 * fps, mode='nearest')
            speed_tol = np.maximum(0.35, 0.2 * hv)
    res = {}
    for k, side in SIDES.items():
        pts = foot_points(P, side)
        flags = []
        for p in pts:
            v = np.linalg.norm(np.gradient(p, axis=0), axis=1) * fps
            v = gaussian_filter1d(v, 1.0)
            low = np.percentile(p[:, 1], 5)
            flags.append((v < speed_tol) & (p[:, 1] < low + height_tol))
        ankle, ball = (_clean(f, int(round(fps * 0.05))) for f in flags)
        res[k] = dict(ankle=ankle, ball=ball, any=ankle | ball)
    return res


def _clean(flag, min_len):
    """Fill gaps and drop runs shorter than min_len frames."""
    f = flag.copy()
    for val in (False, True):  # fill short gaps, then drop short runs
        runs = _runs(f == val)
        for a, b in runs:
            if b - a < min_len and a > 0 and b < len(f):
                f[a:b] = not val
    return f


def _runs(flag):
    out, a = [], None
    for i, x in enumerate(flag):
        if x and a is None:
            a = i
        elif not x and a is not None:
            out.append((a, i))
            a = None
    if a is not None:
        out.append((a, len(flag)))
    return out


def ground(tgt, clip, contacts):
    """Shift the hips so planted feet rest on y=0 as in the rest pose."""
    W, P = tgt.fk(clip['q'], clip['hips'])
    errs = []
    for k, side in SIDES.items():
        a, b = foot_points(P, side)
        ra, rb = tgt.rest_P[LEG[side][2]][1], tgt.rest_P[LEG[side][3]][1]
        c = contacts[k]
        errs += list(a[c['ankle'], 1] - ra) + list(b[c['ball'], 1] - rb)
    dy = float(np.median(errs)) if errs else 0.0
    clip['hips'][:, 1] -= dy
    return dy


def _two_bone(H, hinge, T, l1, l2):
    """New knee and ankle for hip H reaching T; the knee bends about `hinge` (world, (F,3))."""
    d = T - H
    dist = np.linalg.norm(d, axis=1)
    reach = np.clip(dist, abs(l1 - l2) + 1e-4, (l1 + l2) * 0.9995)
    dn = d / dist[:, None]
    T2 = H + dn * reach[:, None]
    pole = np.cross(dn, hinge)
    pole = pole / np.maximum(np.linalg.norm(pole, axis=1), 1e-9)[:, None]
    cos_a = (l1 ** 2 + reach ** 2 - l2 ** 2) / (2 * l1 * reach)
    a = np.arccos(np.clip(cos_a, -1, 1))
    K2 = H + l1 * (np.cos(a)[:, None] * dn + np.sin(a)[:, None] * pole)
    return K2, T2, dist - reach


def _swing_m(a, b):
    """Batch shortest rotation taking a[i] to b[i]."""
    a = a / np.linalg.norm(a, axis=1)[:, None]
    b = b / np.linalg.norm(b, axis=1)[:, None]
    v = np.cross(a, b)
    s = np.linalg.norm(v, axis=1)
    c = np.sum(a * b, 1)
    ang = np.arctan2(s, c)
    axis = v / np.maximum(s, 1e-12)[:, None]
    return R.from_rotvec(axis * ang[:, None]).as_matrix()


def plant_feet(tgt, clip, contacts=None, blend_s=0.10, smooth=1.2, anchor_at=0.8):
    """Lock planted ankles/balls of the feet with two-bone IK. Returns diagnostics.

    Offsets: during ankle contact the ankle goes to its interval anchor; during
    ball-only contact the ball stays where it was. Outside contacts the offset eases
    to zero over blend_s seconds.
    """
    contacts = contacts or detect_contacts(tgt, clip)
    fps = clip['fps']
    W, P = tgt.fk(clip['q'], clip['hips'])
    F = len(clip['hips'])
    nb = max(2, int(round(blend_s * fps)))
    diag, targets = {}, {}
    for k, side in SIDES.items():
        up, low, foot, toes = LEG[side]
        A, B = P[foot], P[toes]
        c = contacts[k]
        off = np.full((F, 3), np.nan)
        # ankle intervals: anchor = mean position
        for a, b in _runs(c['ankle']):
            # anchor late in the stance: the leg is most extended there, so keep it close to the mocap
            anchor = A[a + int(anchor_at * (b - 1 - a))]
            off[a:b] = anchor - A[a:b]
        # ball-only frames: the ball stays put and the foot pivots on it; the ankle takes the
        # point of that pivot circle closest to the mocap ankle (keeps hip and knee near the capture)
        ball_only = c['ball'] & ~c['ankle']
        rot = np.zeros((F, 3))
        for a, b in _runs(ball_only):
            if a > 0 and not np.isnan(off[a - 1, 0]):
                anchor = B[a - 1] + off[a - 1]
            else:
                anchor = B[a:b].mean(0)
            v = A[a:b] - B[a:b]
            r = np.linalg.norm(v, axis=1)[:, None]
            u = A[a:b] - anchor
            u = u / np.linalg.norm(u, axis=1)[:, None]
            off[a:b] = anchor + r * u - A[a:b]
            rot[a:b] = R.from_matrix(_swing_m(v, u)).as_rotvec()
        known = ~np.isnan(off[:, 0])
        idx = np.arange(F)
        full = np.zeros((F, 3))
        if known.any():
            for j in range(3):
                full[:, j] = np.interp(idx, idx[known], off[known, j])
            # fade to zero away from contacts
            dist = np.full(F, np.inf)
            last = -np.inf
            for i in range(F):
                last = i if known[i] else last
                dist[i] = i - last
            last = np.inf
            for i in range(F - 1, -1, -1):
                last = i if known[i] else last
                dist[i] = min(dist[i], last - i)
            w = np.clip(1 - dist / nb, 0, 1)
            w = w * w * (3 - 2 * w)
            full *= w[:, None]
            full = gaussian_filter1d(full, smooth, axis=0, mode='nearest')
            # planted frames stay exact; the first/last frames of a plant keep the eased value
            from scipy.ndimage import binary_erosion
            inner = binary_erosion(known, iterations=2, border_value=1)
            full[inner] = off[inner]
            rot = gaussian_filter1d(rot, smooth, axis=0, mode='nearest')
        targets[k] = (A + full, rot, full)
    # lower the hips where a planted leg cannot reach (standing tall, long strides)
    drop = np.zeros(F)
    for k, side in SIDES.items():
        up, low, foot, toes = LEG[side]
        T = targets[k][0]
        reach = (np.linalg.norm(tgt.rest_t[low]) + np.linalg.norm(tgt.rest_t[foot])) * 0.998
        d = T - P[up]
        horiz = np.linalg.norm(d[:, [0, 2]], axis=1)
        need_y = np.sqrt(np.maximum(reach ** 2 - horiz ** 2, 0))
        drop = np.maximum(drop, np.maximum(0, -d[:, 1] - need_y))
    if drop.any():
        w = max(1, int(round(0.08 * fps)))
        from scipy.ndimage import maximum_filter1d
        drop = gaussian_filter1d(maximum_filter1d(drop, 2 * w + 1), w / 2, mode='nearest')
        clip['hips'][:, 1] -= drop
        W, P = tgt.fk(clip['q'], clip['hips'])
    for k, side in SIDES.items():
        up, low, foot, toes = LEG[side]
        c = contacts[k]
        T, rot, full = targets[k]
        A = P[foot]
        H = P[up]
        l1 = np.linalg.norm(tgt.rest_t[low])
        l2 = np.linalg.norm(tgt.rest_t[foot])
        h_u = _hinge_local(tgt, low)
        n = np.einsum('fij,j->fi', W[up], h_u)
        K2, A2, short = _two_bone(H, n, T, l1, l2)
        # rebuild thigh and shin as frames around the knee hinge (keeps the shin a pure hinge)
        y = np.array([0., 1., 0.])
        h_l = R.from_quat(tgt.limits[low]['neutral']).apply(tgt.limits[low]['axes']['flex'])
        Wu = _frame_from(y, h_u, K2 - H, n)
        Wl = _frame_from(y, h_l, A2 - K2, n)
        parent = W[tgt.parent[up]]
        clip['q'][up] = continuous(R.from_matrix(np.transpose(parent, (0, 2, 1)) @ Wu).as_quat())
        clip['q'][low] = continuous(R.from_matrix(np.transpose(Wu, (0, 2, 1)) @ Wl).as_quat())
        Wf = R.from_rotvec(rot).as_matrix() @ W[foot]
        clip['q'][foot] = continuous(R.from_matrix(np.transpose(Wl, (0, 2, 1)) @ Wf).as_quat())
        clip['q'][toes] = _toes(tgt, toes, Wl @ R.from_quat(clip['q'][foot]).as_matrix(), c['ball'], fps)
        diag[k] = dict(max_offset_m=float(np.abs(full).max()), unreachable_m=float(short.max()),
                       hips_drop_m=float(drop.max()))
    clip['contacts'] = {k: contacts[k]['any'] for k in SIDES}
    clip['contact_detail'] = contacts
    return diag


def _toes(tgt, toes, Wfoot, ball, fps, grid=np.arange(-60, 41, 1.0)):
    """Toes from contact: flat on the ground while the ball is planted, neutral in the air.

    Mocap toes are a single noisy channel; this keeps them believable and inside limits.
    """
    e = tgt.limits[toes]
    rest = R.from_quat(tgt.rest_q[toes])
    cand = [rest * R.from_quat(JL.compose(e, f, 0, 0)) for f in grid]
    dirs = np.stack([c.apply([0, 1., 0]) for c in cand])           # (G,3) in foot frame
    world_y = np.einsum('fij,gj->fgi', Wfoot, dirs)[..., 1]         # (F,G)
    want = (tgt.rest_W[toes] @ np.array([0, 1., 0]))[1]
    best = grid[np.argmin(np.abs(world_y - want), axis=1)]
    w = gaussian_filter1d(ball.astype(float), fps * 0.03)
    flex = gaussian_filter1d(best * w, fps * 0.02)
    return continuous(np.stack([JL.qmul(tgt.rest_q[toes], JL.compose(e, f, 0, 0)) for f in flex]))


HAND_POSES = {  # curl as a fraction of each joint's flex range (never below the rest curl)
    'relaxed': {'Index': .25, 'Middle': .3, 'Ring': .35, 'Little': .4, 'Thumb': .3},
    'loose_fist': {'Index': .5, 'Middle': .55, 'Ring': .6, 'Little': .65, 'Thumb': .45},
    'rest': None,
}


def hand_pose(tgt, clip, pose='relaxed'):
    """Static finger curl through the joint-limit axes (works on any generator GLB)."""
    curls = HAND_POSES[pose]
    if not curls:
        return clip
    F = len(clip['hips'])
    for side in ('Left', 'Right'):
        for digit, k in curls.items():
            segs = ('Metacarpal', 'Proximal', 'Distal') if digit == 'Thumb' else ('Proximal', 'Intermediate', 'Distal')
            for i, seg in enumerate(segs):
                b = f'{side}{digit}{seg}'
                e = tgt.limits.get(b)
                if not e or b not in tgt.rest_q:
                    continue
                if digit == 'Thumb' and i == 0:
                    flex, abd = max(e['rest']['flex'], 15 * k / .45), e['rest']['abd']
                else:
                    flex, abd = max(e['rest']['flex'], k * e['range']['flex'][1]), e['rest']['abd']
                q = JL.qmul(tgt.rest_q[b], JL.compose(e, flex, abd, 0))
                clip['q'][b] = np.tile(q, (F, 1))
    return clip


# --- joint limits ---------------------------------------------------------------------------

def apply_limits(tgt, clip):
    """Clamp every limited bone to its anatomical range. Returns {bone: max excess deg}."""
    report = {}
    for b, q in clip['q'].items():
        entry = tgt.limits.get(b)
        if not entry or JL.is_free(entry):
            continue
        rest = tgt.rest_q[b]
        rest_c = JL.qconj(rest)
        worst = 0.0
        out = np.empty_like(q)
        for i, qi in enumerate(q):
            delta = JL.qmul(rest_c, qi)
            cl, info = JL.clamp(entry, delta)
            worst = max(worst, info['excess'])
            out[i] = JL.qmul(rest, cl)
        clip['q'][b] = continuous(out)
        if worst > 0:
            report[b] = round(worst, 2)
    return report


# --- loops ---------------------------------------------------------------------------------

def strikes(contact):
    """Frames where a contact run starts."""
    return [a for a, b in _runs(contact) if a > 0]


def pick_cycle(tgt, clip, side=None, cycles=1):
    """Choose [a, b) between strikes of one foot whose end pose best matches its start."""
    det = detect_contacts(tgt, clip)
    best = None
    names = [b for b in clip['q'] if b != 'Hips']
    pairs = []
    for sd in ([side] if side else ['L', 'R']):
        s = strikes(det[sd]['any'])
        pairs += [(s[i], s[i + cycles]) for i in range(len(s) - cycles)]
    c = det['L']['any']
    for a, b in pairs:
        if a < 3 or b > len(c) - 3:
            continue
        err = 0.0
        for n in names:
            d = abs(np.sum(clip['q'][n][a] * clip['q'][n][b]))
            err += 2 * math.degrees(math.acos(min(1.0, d)))
        dy = abs(clip['hips'][a, 1] - clip['hips'][b, 1]) * 100
        score = err + dy
        if best is None or score < best[0]:
            best = (score, a, b)
    if best is None:
        raise ValueError('no hay ciclo completo en el clip')
    return best[1], best[2], best[0]


def make_loop(clip, a, b):
    """Cut [a, b) and spread the seam error so frame b would equal frame a.

    Returns a clip with `loop` True and `advance` (metres along +Z per cycle).
    """
    out = trim(clip, a, b + 1)
    N = b - a
    w = np.arange(N + 1) / N
    for n, q in out['q'].items():
        r = R.from_quat(q[0]) * R.from_quat(q[N]).inv()
        rv = r.as_rotvec()
        corr = R.from_rotvec(np.outer(w, rv))
        out['q'][n] = continuous((corr * R.from_quat(q)).as_quat())
    h = out['hips']
    res = h[N] - h[0]
    adv = float(res[2])
    for j in (0, 1):
        h[:, j] -= w * res[j]
    out = trim(out, 0, N)
    out['loop'] = True
    out['advance'] = adv
    return out


def tile(clip, n=3):
    """Repeat a loop n times with its advance (for cyclic processing)."""
    out = {k: v for k, v in clip.items() if k not in ('q', 'hips', 'contacts', 'contact_detail')}
    out['q'] = {k: continuous(np.concatenate([v] * n)) for k, v in clip['q'].items()}
    N = len(clip['hips'])
    out['hips'] = np.concatenate([clip['hips'] + [0, 0, clip['advance'] * i] for i in range(n)])
    return out


def settle(tgt, clip, contacts, limits=True, iterations=4):
    """Alternate IK and limits; finish on IK so planted feet stay put (limits within ~1°)."""
    after = {}
    for _ in range(iterations):
        diag = plant_feet(tgt, clip, contacts)
        if not limits:
            break
        after = apply_limits(tgt, clip)
        if not after:
            break
    if after:
        diag = plant_feet(tgt, clip, contacts)
    return diag, after


def clean_loop(tgt, loop, limits=True, iterations=4):
    """Plant feet and clamp limits on a loop without breaking the seam (works on 3 tiles)."""
    N = len(loop['hips'])
    t = tile(loop, 3)
    lim = apply_limits(tgt, t) if limits else {}
    contacts = detect_contacts(tgt, t)
    diag, after = settle(tgt, t, contacts, limits, iterations)
    diag['limits_after_ik'] = after
    mid = trim(t, N, 2 * N)
    mid['hips'][:, 2] -= loop['advance']
    for k in ('loop', 'advance'):
        mid[k] = loop[k]
    mid['contact_detail'] = {k: {kk: vv[N:2 * N] for kk, vv in v.items()} for k, v in t['contact_detail'].items()}
    return mid, diag, lim


def in_place(clip):
    """Remove the forward advance (and lateral drift) so the hips stay over the origin on average."""
    out = trim(clip, 0, len(clip['hips']))
    for k in ('loop', 'advance'):
        if k in clip:
            out[k] = clip[k]
    N = len(out['hips'])
    out['hips'][:, 2] -= clip.get('advance', 0.0) * np.arange(N) / N
    out['hips'][:, 2] -= out['hips'][:, 2].mean()
    out['hips'][:, 0] -= out['hips'][:, 0].mean()
    out['in_place'] = True
    return out


# --- validation ---------------------------------------------------------------------------

VISIBLE_FAST = ('Hand', 'LowerArm')
VISIBLE_MID = ('UpperArm', 'UpperLeg', 'LowerLeg', 'Foot', 'Shoulder')
SPINE = ('Hips', 'Spine', 'Chest', 'UpperChest', 'Neck', 'Head')


def validate(tgt, clip, skate_mm=5.0):
    """Metrics of the short's method (60 fps). Returns dict with values and failures."""
    fps = clip['fps']
    q = clip['q']
    loop = clip.get('loop', False)
    fails = []
    out = {'jumps': {}, 'ang_speed': {}, 'limits': {}, 'skate_mm': {}}
    for b, v in q.items():
        vv = np.concatenate([v, v[:1]]) if loop else v
        d = np.abs(np.sum(vv[1:] * vv[:-1], 1))
        ang = np.degrees(2 * np.arccos(np.clip(d, 0, 1)))
        mx = float(ang.max())
        out['jumps'][b] = round(mx, 2)
        speed = mx * fps
        cap = 1500 if b.endswith(VISIBLE_FAST) else 500 if b in SPINE else 900
        out['ang_speed'][b] = round(speed)
        if speed > cap:
            fails.append(f'{b}: {speed:.0f}°/s > {cap}')
        # isolated spikes
        med = np.array([np.median(ang[max(0, i - 3):i + 4]) for i in range(len(ang))])
        spikes = np.where((ang > 4 * med) & (ang > 3))[0]
        if len(spikes):
            fails.append(f'{b}: {len(spikes)} picos aislados')
        n = np.linalg.norm(v, axis=1)
        if np.any(~np.isfinite(v)) or np.abs(n - 1).max() > 1e-3:
            fails.append(f'{b}: cuaternión no unitario')
    for b in q:
        entry = tgt.limits.get(b)
        if not entry or JL.is_free(entry):
            continue
        rc = JL.qconj(tgt.rest_q[b])
        ex = [JL.clamp(entry, JL.qmul(rc, x))[1]['excess'] for x in q[b]]
        m = max(ex)
        out['limits'][b] = round(m, 2)
        if m > 1:
            fails.append(f'{b}: fuera de límite {m:.1f}°')
    h = clip['hips']
    dy = np.abs(np.diff(h[:, 1]))
    out['hips_dy_cm'] = round(float(dy.max() * 100), 2)
    ddy = np.abs(np.diff(h[:, 1], 2))
    if dy.max() > 0.02 and ddy.max() > 0.01:  # a jump, not the bounce of a stride
        fails.append('salto vertical de cadera')
    W, P = tgt.fk(q, h)
    if 'contacts' in clip:
        detail = clip.get('contact_detail')
        for k, side in SIDES.items():
            A, B = foot_points(P, side)
            worst = 0.0
            if detail:
                runs = [(A, _runs(detail[k]['ankle'])), (B, _runs(detail[k]['ball'] & ~detail[k]['ankle']))]
            else:
                runs = [(A, _runs(clip['contacts'][k]))]
            for pts, rr in runs:
                for a, b in rr:
                    seg = pts[a:b]
                    worst = max(worst, float(np.linalg.norm(seg - seg[0], axis=1).max()))
            out['skate_mm'][k] = round(worst * 1000, 1)
            if worst * 1000 > skate_mm:
                fails.append(f'pie {k}: patina {worst * 1000:.1f} mm')
    out['fails'] = fails
    return out


# --- export --------------------------------------------------------------------------------

def gait_phase(clip):
    """Phase 0..1 per frame: 0 at each left-foot strike, 0.5 at each right-foot strike.

    Lets a player cross-fade between clips at the same point of the stride. Loops wrap.
    One-shots hold the phase of the first strike before it (standing) and extrapolate with
    the median half-stride after the last one. Returns None when no foot strikes.
    """
    if 'contacts' not in clip:
        return None
    F = len(clip['hips'])
    loop = bool(clip.get('loop', False))
    ev = []
    for side, val in (('L', 0.0), ('R', 0.5)):
        c = np.asarray(clip['contacts'][side], int)
        ev += [(i, val) for i in range(F) if c[i] and (i > 0 or loop) and not c[i - 1]]
    ev.sort()
    # drop repeated strikes of the same foot (keep the first)
    ev = [e for k, e in enumerate(ev) if k == 0 or e[1] != ev[k - 1][1]]
    if not ev:
        return None
    if loop:
        if ev[-1][1] == ev[0][1] and len(ev) > 1:
            ev.pop()
        ext = ev + [(ev[0][0] + F, ev[0][1])]
    else:
        ext = ev
    # unwrap: each event adds half a stride
    t = [ext[0][1]]
    for k in range(1, len(ext)):
        t.append(t[-1] + 0.5)
    fr = [e[0] for e in ext]
    ph = np.zeros(F)
    if loop:
        for i in range(fr[0], fr[0] + F):
            ph[i % F] = np.interp(i, fr, t) % 1.0
        return ph
    half = float(np.median(np.diff(fr))) if len(fr) > 1 else None
    both = np.asarray(clip['contacts']['L'], bool) & np.asarray(clip['contacts']['R'], bool)
    cur = t[-1]
    for i in range(F):
        if i <= fr[0]:
            ph[i] = t[0]
        elif i <= fr[-1]:
            ph[i] = np.interp(i, fr, t) % 1.0
        else:  # after the last strike: keep stepping, freeze once both feet stand
            if half and not both[i]:
                cur += 0.5 / half
            ph[i] = cur % 1.0
    return ph


def to_json(clip, meta, bones=None, digits=5):
    """Format agreed with the short: {fps, loop, avance_m, frames:[{hips, q, contactos}]}."""
    bones = bones or list(clip['q'])
    F = len(clip['hips'])
    frames = []
    phase = gait_phase(clip)
    for i in range(F):
        fr = {'hips': [round(float(x), digits) for x in clip['hips'][i]],
              'q': {b: [round(float(x), digits) for x in clip['q'][b][i]] for b in bones}}
        if 'contacts' in clip:
            fr['contactos'] = {k: int(clip['contacts'][k][i]) for k in SIDES}
        if phase is not None:
            fr['fase'] = round(float(phase[i]), 4)
        frames.append(fr)
    return {'schema': 'character-motion-clip', 'version': 1, 'fps': clip['fps'],
            'loop': bool(clip.get('loop', False)), 'en_sitio': bool(clip.get('in_place', False)),
            'avance_m': round(float(clip.get('advance', clip['hips'][-1, 2] - clip['hips'][0, 2])), 4),
            'duracion_s': round(F / clip['fps'], 4), 'huesos': bones, 'meta': meta, 'frames': frames}


def bake_glb(tgt, clips, out_path):
    """Copy of the character GLB with each clip as a glTF animation (rotation + Hips translation)."""
    glb = JL.parse_glb(JL.glb_bytes(tgt.glb))
    js = glb.json
    idx = {n['name']: i for i, n in enumerate(js['nodes']) if 'name' in n}

    def add(data, typ, minmax=False):
        data = np.asarray(data, '<f4')
        raw = data.tobytes()
        glb.bin += b'\0' * ((-len(glb.bin)) % 4)
        js['bufferViews'].append({'buffer': 0, 'byteOffset': len(glb.bin), 'byteLength': len(raw)})
        glb.bin += raw
        js['buffers'][0]['byteLength'] = len(glb.bin)
        acc = {'bufferView': len(js['bufferViews']) - 1, 'componentType': 5126,
               'count': int(len(data)), 'type': typ}
        if minmax:
            acc['min'] = [float(data.min())]
            acc['max'] = [float(data.max())]
        js['accessors'].append(acc)
        return len(js['accessors']) - 1

    js.setdefault('animations', [])
    for name, clip in clips.items():
        F = len(clip['hips'])
        n = F + 1 if clip.get('loop') else F
        t = add(np.arange(n) / clip['fps'], 'SCALAR', True)
        samplers, channels = [], []
        for b, q in clip['q'].items():
            qq = np.concatenate([q, q[:1]]) if clip.get('loop') else q
            if clip.get('loop') and np.dot(qq[-1], qq[-2]) < 0:
                qq[-1] = -qq[-1]
            samplers.append({'input': t, 'output': add(qq, 'VEC4'), 'interpolation': 'LINEAR'})
            channels.append({'sampler': len(samplers) - 1, 'target': {'node': idx[b], 'path': 'rotation'}})
        h = clip['hips']
        if clip.get('loop'):
            h = np.concatenate([h, h[:1] + [0, 0, clip.get('advance', 0) if not clip.get('in_place') else 0]])
        samplers.append({'input': t, 'output': add(h, 'VEC3'), 'interpolation': 'LINEAR'})
        channels.append({'sampler': len(samplers) - 1, 'target': {'node': idx['Hips'], 'path': 'translation'}})
        js['animations'].append({'name': name, 'samplers': samplers, 'channels': channels})
    JL.write_glb(glb, out_path)
