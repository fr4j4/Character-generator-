"""Retarget a motion capture `Source` (mocap.py) onto a generated character GLB. No Blender.

Method: world-space rotation transfer with rest alignment. For each mapped bone
b with source segment s,

    W_b(t) = G_s(t) · A_b · W_b(rest)

where G_s is the source world rotation (identity at the source rest pose) and
A_b the shortest rotation taking the target rest direction of b onto the source
rest direction of s. The target keeps its own bone lengths; only the hips
translation comes from the source, scaled by the leg length ratio. Bones
without a source segment (fingers, face) keep their rest local rotation.

Output local rotations are the GLB node rotations (what three.js keeps in
bone.quaternion), quaternions [x, y, z, w].
"""
import numpy as np
from scipy.spatial.transform import Rotation as R

import joint_limits as JL

PROFILES = {
    'cmu': {
        'Hips': 'root', 'Spine': 'lowerback', 'Chest': 'upperback', 'UpperChest': 'thorax',
        'Neck': 'upperneck', 'Head': 'head',
        **{f'{S}{b}': f'{s}{c}' for S, s in (('Left', 'l'), ('Right', 'r')) for b, c in (
            ('Shoulder', 'clavicle'), ('UpperArm', 'humerus'), ('LowerArm', 'radius'), ('Hand', 'hand'),
            ('UpperLeg', 'femur'), ('LowerLeg', 'tibia'), ('Foot', 'foot'), ('Toes', 'toes'))},
        '_legs': {'Left': ('lfemur', 'ltibia', 'lfoot'), 'Right': ('rfemur', 'rtibia', 'rfoot')},
        # limb chains solved from joint positions: target bones <- source segments whose START is the joint
        '_limbs': {f'{S}{k}': (tuple(f'{S}{b}' for b in bones), tuple(f'{s}{x}' for x in segs))
                   for S, s in (('Left', 'l'), ('Right', 'r')) for k, bones, segs in (
                       ('Arm', ('UpperArm', 'LowerArm', 'Hand'), ('humerus', 'radius', 'wrist')),
                       ('Leg', ('UpperLeg', 'LowerLeg', 'Foot'), ('femur', 'tibia', 'foot')))},
    },
    # 100STYLE (Xsens export, 28 joints)
    '100style': {
        'Hips': 'Hips', 'Spine': 'Chest', 'Chest': 'Chest3', 'UpperChest': 'Chest4',
        'Neck': 'Neck', 'Head': 'Head',
        **{f'{S}{b}': f'{S}{c}' for S in ('Left', 'Right') for b, c in (
            ('Shoulder', 'Collar'), ('UpperArm', 'Shoulder'), ('LowerArm', 'Elbow'), ('Hand', 'Wrist'),
            ('UpperLeg', 'Hip'), ('LowerLeg', 'Knee'), ('Foot', 'Ankle'), ('Toes', 'Toe'))},
        '_legs': {'Left': ('LeftHip', 'LeftKnee', 'LeftAnkle'), 'Right': ('RightHip', 'RightKnee', 'RightAnkle')},
        '_limbs': {f'{S}{k}': (tuple(f'{S}{b}' for b in bones), tuple(f'{S}{x}' for x in segs))
                   for S in ('Left', 'Right') for k, bones, segs in (
                       ('Arm', ('UpperArm', 'LowerArm', 'Hand'), ('Shoulder', 'Elbow', 'Wrist')),
                       ('Leg', ('UpperLeg', 'LowerLeg', 'Foot'), ('Hip', 'Knee', 'Ankle')))},
    },
    # Quaternius Universal Animation Library 2 (Unreal-style names)
    'ual2': {
        'Hips': 'pelvis', 'Spine': 'spine_01', 'Chest': 'spine_02', 'UpperChest': 'spine_03',
        'Neck': 'neck_01', 'Head': 'Head',
        **{f'{S}{b}': f'{c}_{s}' for S, s in (('Left', 'l'), ('Right', 'r')) for b, c in (
            ('Shoulder', 'clavicle'), ('UpperArm', 'upperarm'), ('LowerArm', 'lowerarm'), ('Hand', 'hand'),
            ('UpperLeg', 'thigh'), ('LowerLeg', 'calf'), ('Foot', 'foot'), ('Toes', 'ball'))},
        '_legs': {'Left': ('thigh_l', 'calf_l', 'foot_l'), 'Right': ('thigh_r', 'calf_r', 'foot_r')},
        '_limbs': {f'{S}{k}': (tuple(f'{S}{b}' for b in bones), tuple(f'{x}_{s}' for x in segs))
                   for S, s in (('Left', 'l'), ('Right', 'r')) for k, bones, segs in (
                       ('Arm', ('UpperArm', 'LowerArm', 'Hand'), ('upperarm', 'lowerarm', 'hand')),
                       ('Leg', ('UpperLeg', 'LowerLeg', 'Foot'), ('thigh', 'calf', 'foot')))},
    },
    # Quaternius Universal Animation Library 1 (Rigify DEF- names)
    'ual1': {
        'Hips': 'DEF-hips', 'Spine': 'DEF-spine.001', 'Chest': 'DEF-spine.002', 'UpperChest': 'DEF-spine.003',
        'Neck': 'DEF-neck', 'Head': 'DEF-head',
        **{f'{S}{b}': f'DEF-{c}.{s}' for S, s in (('Left', 'L'), ('Right', 'R')) for b, c in (
            ('Shoulder', 'shoulder'), ('UpperArm', 'upper_arm'), ('LowerArm', 'forearm'), ('Hand', 'hand'),
            ('UpperLeg', 'thigh'), ('LowerLeg', 'shin'), ('Foot', 'foot'), ('Toes', 'toe'))},
        '_legs': {'Left': ('DEF-thigh.L', 'DEF-shin.L', 'DEF-foot.L'), 'Right': ('DEF-thigh.R', 'DEF-shin.R', 'DEF-foot.R')},
        '_limbs': {f'{S}{k}': (tuple(f'{S}{b}' for b in bones), tuple(f'DEF-{x}.{s}' for x in segs))
                   for S, s in (('Left', 'L'), ('Right', 'R')) for k, bones, segs in (
                       ('Arm', ('UpperArm', 'LowerArm', 'Hand'), ('upper_arm', 'forearm', 'hand')),
                       ('Leg', ('UpperLeg', 'LowerLeg', 'Foot'), ('thigh', 'shin', 'foot')))},
    },
}

LEG = {S: (f'{S}UpperLeg', f'{S}LowerLeg', f'{S}Foot', f'{S}Toes') for S in ('Left', 'Right')}


def _q(m):
    return R.from_matrix(m).as_quat()


class Target:
    """Skeleton of a generator GLB: hierarchy, rest pose and joint limits."""

    def __init__(self, glb_path):
        glb = JL.read_glb(glb_path)
        self.path = str(glb_path)
        nodes = glb.json['nodes']
        joints = glb.json['skins'][0]['joints']
        self.names = [nodes[j]['name'] for j in joints]
        parent = {}
        for i, n in enumerate(nodes):
            for c in n.get('children', []):
                parent[c] = i
        idx = {nodes[j]['name']: j for j in joints}
        self.parent = {}
        for name, j in idx.items():
            p = parent.get(j)
            self.parent[name] = nodes[p]['name'] if p is not None and nodes[p]['name'] in idx else None
        self.rest_t = {n: np.array(nodes[idx[n]].get('translation', [0, 0, 0]), float) for n in self.names}
        self.rest_q = {n: np.array(nodes[idx[n]].get('rotation', [0, 0, 0, 1]), float) for n in self.names}
        # topological order
        order, seen = [], set()

        def visit(n):
            if n in seen:
                return
            if self.parent[n]:
                visit(self.parent[n])
            seen.add(n)
            order.append(n)
        for n in self.names:
            visit(n)
        self.order = order
        self.children = {n: [c for c in order if self.parent[c] == n] for n in order}
        W, P = {}, {}
        for n in order:
            p = self.parent[n]
            lq = R.from_quat(self.rest_q[n]).as_matrix()
            if p is None:
                W[n], P[n] = lq, self.rest_t[n].copy()
            else:
                W[n] = W[p] @ lq
                P[n] = P[p] + W[p] @ self.rest_t[n]
        self.rest_W, self.rest_P = W, P
        ext = glb.json['scenes'][0].get('extras', {})
        self.limits = ext.get('joint_limits', {}).get('joints', {})
        self.leg_len = {S: float(np.linalg.norm(self.rest_t[LEG[S][1]]) + np.linalg.norm(self.rest_t[LEG[S][2]]))
                        for S in ('Left', 'Right')}
        self.foot_len = float(np.linalg.norm(self.rest_t[LEG['Left'][3]]))
        self.glb = glb

    def bone_dir(self, n):
        return self.rest_W[n] @ np.array([0., 1., 0.])

    def fk(self, local_q, hips_t):
        """local_q: name -> (F,4); hips_t: (F,3). Returns world rotations (F,3,3) and joint positions (F,3)."""
        F = len(hips_t)
        W, P = {}, {}
        for n in self.order:
            q = local_q.get(n)
            lm = R.from_quat(q).as_matrix() if q is not None else np.broadcast_to(
                R.from_quat(self.rest_q[n]).as_matrix(), (F, 3, 3))
            p = self.parent[n]
            t = hips_t if n == 'Hips' else self.rest_t[n]
            if p is None:
                W[n] = lm
                P[n] = np.broadcast_to(t, (F, 3)).astype(float)
            else:
                W[n] = W[p] @ lm
                P[n] = P[p] + (np.einsum('fij,fj->fi', W[p], t) if np.ndim(t) == 2 else W[p] @ t)
        return W, P


def _swing(a, b):
    """Shortest rotation matrix taking unit a onto unit b."""
    a = a / np.linalg.norm(a)
    b = b / np.linalg.norm(b)
    v = np.cross(a, b)
    c = float(np.dot(a, b))
    if np.linalg.norm(v) < 1e-9:
        if c > 0:
            return np.eye(3)
        axis = np.cross(a, [1, 0, 0]) if abs(a[0]) < .9 else np.cross(a, [0, 1, 0])
        return R.from_rotvec(np.pi * axis / np.linalg.norm(axis)).as_matrix()
    return R.from_rotvec(v / np.linalg.norm(v) * np.arctan2(np.linalg.norm(v), c)).as_matrix()


def source_hip_center(src, profile):
    legs = PROFILES[profile]['_legs']
    return (src.pos[legs['Left'][0]] + src.pos[legs['Right'][0]]) / 2


def source_leg_length(src, profile):
    legs = PROFILES[profile]['_legs']['Left']
    if getattr(src, 'lengths', None):
        return src.lengths[legs[0]] + src.lengths[legs[1]]
    a, b, c = (src.pos[j][0] for j in legs)
    return float(np.linalg.norm(b - a) + np.linalg.norm(c - b))


FLAT = ('LeftFoot', 'RightFoot', 'LeftToes', 'RightToes')


def _flat(v):
    v = np.array(v, float)
    v[1] = 0
    return v


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def _frame_from(y_local, h_local, y_world, h_world):
    """Rotations (F,3,3) taking local y and hinge axis onto world ones (h orthogonalised)."""
    def basis(y, h):
        y = _unit(y)
        h = _unit(h - y * np.sum(h * y, -1, keepdims=True))
        return np.stack([y, h, np.cross(y, h)], -1)
    Bl = basis(np.broadcast_to(y_local, y_world.shape), np.broadcast_to(h_local, h_world.shape))
    Bw = basis(y_world, h_world)
    return Bw @ np.transpose(Bl, (0, 2, 1))


def _hinge_local(tgt, lower):
    """Hinge (flex) axis of `lower`, in the local frame of its parent bone."""
    e = tgt.limits[lower]
    m = R.from_quat(tgt.rest_q[lower]) * R.from_quat(e['neutral'])
    return m.apply(e['axes']['flex'])


def solve_limb(tgt, src, W, bones, segs, F):
    """Upper/lower directions from source joints; elbow/knee as a hinge; wrist twist to the forearm."""
    up, low, end = bones
    J0, J1, J2 = (src.pos[s] for s in segs)
    d1, d2 = _unit(J1 - J0), _unit(J2 - J1)
    h_u = _hinge_local(tgt, low)                     # in upper's frame
    h_l = np.array(tgt.limits[low]['axes']['flex'])  # in lower's neutral frame
    h_l = R.from_quat(tgt.limits[low]['neutral']).apply(h_l)
    # fallback hinge from rotation transfer (stable when the limb is straight)
    fb = np.einsum('fij,j->fi', W[up], h_u)
    n = np.cross(d1, d2)
    s = np.linalg.norm(n, axis=1)
    n = n / np.maximum(s, 1e-12)[:, None]
    n = np.where((np.sum(n * fb, 1) < 0)[:, None], -n, n)  # no hyperextension
    w = np.clip(s / np.sin(np.radians(15)), 0, 1)[:, None]
    n = _unit(w * n + (1 - w) * fb)
    y = np.array([0., 1., 0.])
    Wu = _frame_from(y, h_u, d1, n)
    Wl = _frame_from(y, h_l, d2, n)
    # wrist: move the hand's twist to the forearm, keep flex/abd on the hand
    if end.endswith('Hand') and end in W:
        e = tgt.limits[end]
        rest_h = R.from_quat(tgt.rest_q[end])
        loc = R.from_matrix(np.transpose(Wl, (0, 2, 1)) @ W[end])
        delta = rest_h.inv() * loc
        tw_axis = R.from_quat(e['neutral']).apply(e['axes']['twist'])
        dq = delta.as_quat()
        p = dq[:, :3] @ tw_axis
        tau = 2 * np.arctan2(p, dq[:, 3])
        tau = (tau + np.pi) % (2 * np.pi) - np.pi
        Wl = Wl @ R.from_rotvec(np.outer(tau, y)).as_matrix()
    W[up], W[low] = Wu, Wl


def retarget(src, tgt, profile):
    """Returns dict(q={bone: (F,4)}, hips=(F,3), fps) with GLB local rotations."""
    prof = PROFILES[profile]
    mapping = {k: v for k, v in prof.items() if not k.startswith('_')}
    F = src.frames
    W = {}
    for b, s in mapping.items():
        if b == 'Hips':
            A = np.eye(3)
        elif b in FLAT:
            A = _swing(_flat(tgt.bone_dir(b)), _flat(src.rest_dir[s]))
        else:
            A = _swing(tgt.bone_dir(b), src.rest_dir[s])
        W[b] = src.rot[s] @ (A @ tgt.rest_W[b])
    for bones, segs in prof.get('_limbs', {}).values():
        solve_limb(tgt, src, W, bones, segs, F)
    q = {}
    for b in tgt.order:
        if b not in W:
            continue
        p = tgt.parent[b]
        Wp = W.get(p)
        if Wp is None:  # parent unmapped (Root): use its rest world rotation
            Wp = np.broadcast_to(tgt.rest_W[p] if p else np.eye(3), (F, 3, 3))
        q[b] = R.from_matrix(np.transpose(Wp, (0, 2, 1)) @ W[b]).as_quat()
    scale = tgt.leg_len['Left'] / source_leg_length(src, profile)
    hips = source_hip_center(src, profile) * scale
    hips = hips - (tgt.rest_P['Root'] if 'Root' in tgt.rest_P else 0)
    for b in q:
        q[b] = continuous(q[b])
    return dict(q=q, hips=hips, fps=src.fps, scale=scale)


def continuous(q):
    q = np.array(q, float)
    for i in range(1, len(q)):
        if np.dot(q[i], q[i - 1]) < 0:
            q[i] = -q[i]
    return q
