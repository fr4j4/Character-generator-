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
