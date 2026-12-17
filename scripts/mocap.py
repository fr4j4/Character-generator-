"""Motion capture readers: ASF/AMC (CMU) and BVH (100STYLE, others). No Blender.

Both return a `Source`: a skeleton of named segments with, per frame, the world
rotation (3x3) of each segment and the world position of its start joint, in
metres, Y up, the performer facing +Z at rest (left side +X), as the GLB of the
generator. The rest pose of every segment is the identity rotation in world
axes; `rest_dir` is the segment's direction at rest (start joint to child).
"""
import re
import numpy as np
from scipy.spatial.transform import Rotation as R

INCH = 0.0254


class Source:
    def __init__(self, names, parents, rest_dir, rest_offset, rot, pos, fps, meta):
        self.names = names              # segment names
        self.parents = parents          # parent name or None
        self.rest_dir = rest_dir        # name -> unit vector (world, rest)
        self.rest_offset = rest_offset  # name -> start joint offset from parent start, at rest (m)
        self.rot = rot                  # name -> (F,3,3) world rotation, rest = identity
        self.pos = pos                  # name -> (F,3) world position of the segment start
        self.fps = fps
        self.meta = meta

    @property
    def frames(self):
        return len(next(iter(self.rot.values())))

    def _copy(self, rot, pos, end=None, rest_dir=None, rest_offset=None, lengths=None):
        out = Source(self.names, self.parents, rest_dir or self.rest_dir, rest_offset or self.rest_offset,
                     rot, pos, self.fps, self.meta)
        if hasattr(self, 'end'):
            out.end = end if end is not None else self.end
        if hasattr(self, 'lengths'):
            out.lengths = lengths if lengths is not None else self.lengths
        return out

    def slice(self, a, b, step=1):
        cut = lambda d: {k: v[a:b:step] for k, v in d.items()}  # noqa: E731
        return self._copy(cut(self.rot), cut(self.pos), cut(self.end) if hasattr(self, 'end') else None)

    def reversed(self):
        """Same take played backwards (a getting-up read backwards is a fall)."""
        return self.slice(None, None, -1)

    def mirrored(self):
        """Left/right mirror across the X = 0 plane (a right-handed throw becomes left-handed)."""
        M = np.diag([-1.0, 1.0, 1.0])
        sw = {n: _mirror_name(n, self.names) for n in self.names}
        rot = {n: M @ self.rot[sw[n]] @ M for n in self.names}
        pos = {n: self.pos[sw[n]] @ M for n in self.names}
        end = {n: self.end[sw[n]] @ M for n in self.names} if hasattr(self, 'end') else None
        rd = {n: M @ self.rest_dir[sw[n]] for n in self.names}
        ro = {n: M @ np.asarray(self.rest_offset[sw[n]], float).reshape(3) if np.size(self.rest_offset[sw[n]]) == 3
              else self.rest_offset[sw[n]] for n in self.names}
        ln = {n: self.lengths[sw[n]] for n in self.lengths} if hasattr(self, 'lengths') else None
        return self._copy(rot, pos, end, rd, ro, ln)


def _mirror_name(n, names):
    for a, b in (('Left', 'Right'), ('Right', 'Left'), ('l', 'r'), ('r', 'l')):
        if n.startswith(a) and b + n[len(a):] in names:
            return b + n[len(a):]
    for a, b in (('_l', '_r'), ('_r', '_l'), ('.L', '.R'), ('.R', '.L')):
        if n.endswith(a) and n[:-len(a)] + b in names:
            return n[:-len(a)] + b
    return n


def _euler(order, angles_deg):
    """Matrix of successive rotations about the axes in `order` (first applied first)."""
    m = np.eye(3)
    for ax, a in zip(order, angles_deg):
        m = R.from_euler(ax.lower(), float(a), degrees=True).as_matrix() @ m
    return m


def read_asf(path):
    with open(path) as fh:
        text = fh.read()
    units = dict(length=1.0, angle='deg')
    m = re.search(r':units(.*?):', text, re.S)
    for line in m.group(1).strip().splitlines():
        k, v = line.split()[:2]
        units[k] = float(v) if k != 'angle' else v
    scale = INCH / units['length']
    bones = {}
    for block in re.findall(r'begin(.*?)end', text.split(':bonedata')[1].split(':hierarchy')[0], re.S):
        b = {}
        for line in block.strip().splitlines():
            p = line.split()
            if not p:
                continue
            if p[0] == 'name':
                b['name'] = p[1]
            elif p[0] == 'direction':
                b['dir'] = np.array(list(map(float, p[1:4])))
            elif p[0] == 'length':
                b['len'] = float(p[1]) * scale
            elif p[0] == 'axis':
                b['axis'] = (np.array(list(map(float, p[1:4]))), p[4])
            elif p[0] == 'dof':
                b['dof'] = p[1:]
        b.setdefault('dof', [])
        bones[b['name']] = b
    parents = {'root': None}
    hier = text.split(':hierarchy')[1]
    for line in re.search(r'begin(.*?)end', hier, re.S).group(1).strip().splitlines():
        p = line.split()
        for c in p[1:]:
            parents[c] = p[0]
    root_order = re.search(r':root.*?order\s+([^\n]+)', text, re.S).group(1).split()
    return dict(bones=bones, parents=parents, scale=scale, root_order=root_order)


def read_amc(path, asf):
    frames = []
    cur = None
    with open(path) as fh:
        lines = fh.readlines()
    for line in lines:
        line = line.strip()
        if not line or line[0] in '#:':
            continue
        if line.isdigit():
            cur = {}
            frames.append(cur)
            continue
        p = line.split()
        cur[p[0]] = np.array(list(map(float, p[1:])))
    return frames


def load_asf_amc(asf_path, amc_path, fps=120.0):
    """CMU ASF/AMC. Global rotation of a bone: G = G_parent · C · M · C⁻¹ (C from `axis`)."""
    asf = read_asf(asf_path)
    frames = read_amc(amc_path, asf)
    F = len(frames)
    bones, parents, scale = asf['bones'], asf['parents'], asf['scale']
    order = [n for n in parents]  # parents dict keeps hierarchy order (parents first)
    rot, end, start = {}, {}, {}
    # root
    ro = asf['root_order']
    vals = np.array([f['root'] for f in frames])
    tr = np.zeros((F, 3))
    ang = []
    for i, ch in enumerate(ro):
        if ch.startswith('T'):
            tr[:, 'XYZ'.index(ch[1])] = vals[:, i] * scale
        else:
            ang.append((ch[1], vals[:, i]))
    g = np.broadcast_to(np.eye(3), (F, 3, 3)).copy()
    for ax, a in ang:  # first channel applied first
        g = R.from_euler(ax.lower(), np.asarray(a)[:, None], degrees=True).as_matrix() @ g
    rot['root'], start['root'], end['root'] = g, tr, tr
    rest_dir, rest_off = {'root': np.array([0., 1., 0.])}, {'root': np.zeros(3)}
    for name in order:
        if name == 'root':
            continue
        b, par = bones[name], parents[name]
        axis, ax_order = b['axis']
        C = _euler(ax_order, axis)
        M = np.broadcast_to(np.eye(3), (F, 3, 3)).copy()
        dof = b['dof']
        if dof:
            v = np.array([f.get(name, np.zeros(len(dof))) for f in frames])
            for i, ch in enumerate(dof):  # rx ry rz in file order, applied in that order
                if ch.startswith('r'):
                    M = R.from_euler(ch[1], v[:, i:i+1], degrees=True).as_matrix() @ M
        L = C @ M @ C.T
        rot[name] = rot[par] @ L
        start[name] = end[par]
        end[name] = start[name] + b['len'] * np.einsum('fij,j->fi', rot[name], b['dir'])
        rest_dir[name] = b['dir'] / np.linalg.norm(b['dir'])
        rest_off[name] = None
    names = order
    meta = dict(format='asf/amc', file=str(amc_path), fps=fps)
    src = Source(names, {n: parents[n] for n in names}, rest_dir, rest_off, rot, start, fps, meta)
    src.end = end
    src.lengths = {n: bones[n]['len'] for n in names if n != 'root'}
    return src


def load_bvh(path, axes=None, unit=None):
    """BVH with any channel order. `unit` metres per file unit (guessed from height if None).

    `axes` optional 3x3 matrix taking file axes to Y-up / +Z-forward world.
    """
    with open(path) as fh:
        lines = fh.read().split('\n')
    i = 0
    names, parents, offsets, channels, ends = [], {}, {}, {}, {}
    stack = []
    while not lines[i].strip().startswith('MOTION'):
        p = lines[i].split()
        if p and p[0] in ('ROOT', 'JOINT'):
            name = p[1]
            names.append(name)
            parents[name] = stack[-1] if stack else None
            cur = name
        elif p and p[0] == 'End':
            cur = None
        elif p and p[0] == '{':
            stack.append(cur if cur else stack[-1] + '#end')
        elif p and p[0] == '}':
            stack.pop()
        elif p and p[0] == 'OFFSET':
            off = np.array(list(map(float, p[1:4])))
            if cur:
                offsets[cur] = off
            else:
                ends[stack[-1].split('#')[0]] = off
        elif p and p[0] == 'CHANNELS':
            channels[cur] = p[2:]
        i += 1
    F = int(lines[i + 1].split()[1])
    dt = float(lines[i + 2].split()[2])
    data = np.array([list(map(float, l.split())) for l in lines[i + 3:i + 3 + F] if l.strip()])
    children = {n: [c for c in names if parents[c] == n] for n in names}
    # unit guess: rest height from root to lowest end
    if axes is None:
        axes = np.eye(3)
    rest = {}
    for n in names:
        rest[n] = offsets[n] + (rest[parents[n]] if parents[n] else 0)
    if unit is None:
        ys = np.array([(axes @ v)[1] for v in rest.values()])
        height = ys.max() - ys.min()
        unit = 1.7 / height if height > 10 else (0.01 if height > 3 else 1.0)
    col = 0
    rot, pos = {}, {}
    local = {}
    trans = np.zeros((F, 3))
    for n in names:
        ch = channels.get(n, [])
        m = np.broadcast_to(np.eye(3), (len(data), 3, 3)).copy()
        rots = [(c[0], data[:, col + k]) for k, c in enumerate(ch) if c.endswith('rotation')]
        for k, c in enumerate(ch):
            if c.endswith('position') and parents[n] is None:
                trans[:, 'XYZ'.index(c[0])] = data[:, col + k]
        # BVH: channels listed outer-first, so M = R1 · R2 · R3
        for ax, a in rots[::-1]:
            m = R.from_euler(ax.lower(), np.asarray(a)[:, None], degrees=True).as_matrix() @ m
        local[n] = m
        col += len(ch)
    # world in file axes, then convert so that the rest pose is identity in world axes
    for n in names:
        p = parents[n]
        if p is None:
            rot[n] = local[n]
            pos[n] = trans
        else:
            rot[n] = rot[p] @ local[n]
            pos[n] = pos[p] + np.einsum('fij,j->fi', rot[p], offsets[n])
    rest_dir = {}
    for n in names:
        tip = None
        if children[n]:
            tip = np.mean([offsets[c] for c in children[n]], axis=0) if len(children[n]) > 1 else offsets[children[n][0]]
        elif n in ends:
            tip = ends[n]
        d = axes @ tip if tip is not None else np.array([0, 1., 0])
        rest_dir[n] = d / (np.linalg.norm(d) or 1)
    # BVH rest pose: offsets with identity rotations -> world rest rotation is identity.
    rotw = {n: axes @ rot[n] @ axes.T for n in names}
    posw = {n: np.einsum('ij,fj->fi', axes, pos[n]) * unit for n in names}
    meta = dict(format='bvh', file=str(path), fps=1.0 / dt)
    src = Source(names, parents, rest_dir, {n: axes @ offsets[n] * unit for n in names}, rotw, posw, 1.0 / dt, meta)
    src.lengths = {}
    return src


def gltf_animations(path):
    """Names of the animations in a GLB/glTF binary."""
    import joint_limits as JL
    g = JL.parse_glb(open(path, 'rb').read())
    return [a.get('name', f'anim{i}') for i, a in enumerate(g.json.get('animations', []))]


def load_gltf(path, animation, fps=60.0):
    """One animation of a skinned GLB (Quaternius and other keyframed libraries) as a Source.

    Keys are sampled at `fps` (linear for translation/scale, slerp for rotation). World
    rotations are taken relative to the file's rest pose, so the rest pose is identity in
    world axes as the other readers give; glTF is already Y up, +Z forward, metres.
    """
    import joint_limits as JL
    from scipy.spatial.transform import Slerp
    g = JL.parse_glb(open(path, 'rb').read())
    js = g.json
    nodes = js['nodes']
    anims = js.get('animations', [])
    anim = next((a for a in anims if a.get('name') == animation), None)
    if anim is None:
        raise ValueError(f'{path}: no hay animación {animation!r} (hay: {", ".join(a.get("name", "?") for a in anims)})')
    parent = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}
    joints = js['skins'][0]['joints']
    jset = set(joints)
    times = [g.read_accessor(anim['samplers'][c['sampler']]['input'])[:, 0] for c in anim['channels']]
    t_end = max(float(t[-1]) for t in times) if times else 0.0
    F = max(2, int(round(t_end * fps)) + 1)
    ts = np.linspace(0.0, t_end, F)

    def rest_trs(i):
        n = nodes[i]
        return (np.array(n.get('translation', [0, 0, 0]), float), np.array(n.get('rotation', [0, 0, 0, 1]), float),
                np.array(n.get('scale', [1, 1, 1]), float))

    T = {i: np.repeat(rest_trs(i)[0][None], F, 0) for i in range(len(nodes))}
    Rq = {i: np.repeat(rest_trs(i)[1][None], F, 0) for i in range(len(nodes))}
    S = {i: np.repeat(rest_trs(i)[2][None], F, 0) for i in range(len(nodes))}
    for c, tk in zip(anim['channels'], times):
        i = c['target'].get('node')
        path_ = c['target']['path']
        if i is None or path_ not in ('translation', 'rotation', 'scale'):
            continue
        vals = g.read_accessor(anim['samplers'][c['sampler']]['output'])
        if anim['samplers'][c['sampler']].get('interpolation') == 'CUBICSPLINE':
            vals = vals[1::3]
        tt = np.clip(ts, tk[0], tk[-1])
        if path_ == 'rotation':
            if len(tk) == 1:
                Rq[i] = np.repeat(vals[:1], F, 0)
            else:
                Rq[i] = Slerp(tk, R.from_quat(vals))(tt).as_quat()
        else:
            out = np.stack([np.interp(tt, tk, vals[:, k]) for k in range(3)], 1)
            (T if path_ == 'translation' else S)[i] = out

    def world(i, trs):
        """(F,3,3) linear part and (F,3) translation of node i (scale kept in the linear part)."""
        cache = {}

        def go(k):
            if k in cache:
                return cache[k]
            t, q, s = trs(k)
            Mk = q.as_matrix() * s[:, None, :] if q.as_matrix().ndim == 3 else q.as_matrix() * s[None, :]
            if k in parent:
                Pm, Pt = go(parent[k])
                out = (Pm @ Mk, Pt + np.einsum('...ij,...j->...i', Pm, t))
            else:
                out = (Mk, t)
            cache[k] = out
            return out
        return go(i)

    anim_trs = lambda k: (T[k], R.from_quat(Rq[k]), S[k])  # noqa: E731
    rest_one = lambda k: (rest_trs(k)[0], R.from_quat(rest_trs(k)[1]), rest_trs(k)[2])  # noqa: E731
    names = [nodes[j]['name'] for j in joints]
    idx = {nodes[j]['name']: j for j in joints}
    parents = {n: (nodes[parent[j]]['name'] if parent.get(j) in jset else None) for n, j in idx.items()}

    def pure_rot(M):
        U, _, Vt = np.linalg.svd(M)
        Rm = U @ Vt
        if np.ndim(Rm) == 3:
            Rm[np.linalg.det(Rm) < 0] *= -1
        elif np.linalg.det(Rm) < 0:
            Rm = -Rm
        return Rm

    rot, pos, rest_p, rest_r = {}, {}, {}, {}
    for n, j in idx.items():
        Mr, tr = world(j, rest_one)
        Ma, ta = world(j, anim_trs)
        rest_r[n] = pure_rot(Mr)
        rest_p[n] = tr
        rot[n] = pure_rot(Ma) @ rest_r[n].T
        pos[n] = ta
    children = {n: [c for c in names if parents[c] == n] for n in names}
    rest_dir, rest_offset = {}, {}
    for n in names:
        kids = children[n]
        main = [c for c in kids if not any(w in c.lower() for w in ('thumb', 'index', 'middle', 'ring', 'pinky', 'f_'))] or kids
        if main:
            d = np.mean([rest_p[c] - rest_p[n] for c in main], axis=0)
        else:
            d = rest_r[n] @ np.array([0, 1.0, 0])  # leaf: glTF bones point along their +Y
        rest_dir[n] = d / (np.linalg.norm(d) or 1)
        rest_offset[n] = rest_p[n] - (rest_p[parents[n]] if parents[n] else 0)
    meta = dict(format='gltf', file=str(path), animation=animation, fps=fps)
    src = Source(names, parents, rest_dir, rest_offset, rot, pos, fps, meta)
    src.lengths = {}
    return src
