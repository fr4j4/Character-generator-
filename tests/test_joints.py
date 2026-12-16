"""Joint limits: anatomical table, neutral postures, signs, GLB embedding."""
from pathlib import Path
from unittest import TestCase, skipUnless
import json
import math
import re
import shutil
import struct
import subprocess
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import geometry
import hand as H
import joints as J
from create import DEFAULT
from skeleton import export_scale, hand_frames, skeleton

FRONT, UP, LEFT = J.FRONT, J.UP, J.LEFT
AXES = ('flex', 'abd', 'twist')
_cache = {}


def character(face=False):
    """Bones, scale and hand frames of the default character, as export.py computes them (no Blender)."""
    if face not in _cache:
        cfg = {**DEFAULT, 'face_rig': 'basic' if face else 'none'}
        for _ in geometry.surfaces(cfg, 10000):
            pass
        recipe = geometry.recipe
        hand = dict(joints=list(geometry.digits), dorsal=list(geometry.dorsal), frame=dict(geometry.hand_frame))
        bones = skeleton(hand['joints'], recipe, geometry.FACE or None)
        scale = export_scale(recipe)
        _cache[face] = bones, scale, hand_frames(hand, recipe, bones, scale)
    return _cache[face]


def rest_rotations(bones, scale, seed=0):
    """World rest rotations as the GLB would give them: local +Y along the bone, any roll about it."""
    rng = np.random.default_rng(seed)
    out = {}
    for name, (h, t, _) in bones.items():
        y = J.unit(J.to_character(np.asarray(t)-np.asarray(h), scale))
        x = J.perp(rng.normal(size=3), y)
        out[name] = np.stack([x, y, np.cross(x, y)], axis=1)
    return out


def solved(face=False, laxity=1., seed=0):
    bones, scale, frames = character(face)
    return J.solve(bones, scale, frames, rest_rotations(bones, scale, seed), laxity)


class Skeleton:
    """Forward kinematics of the GLB hierarchy: local = rest * delta, positions from the node offsets."""

    def __init__(self, bones, scale, model):
        self.names = list(bones)
        self.bones, self.model = bones, model
        self.head = {n: J.to_character(np.asarray(h), scale) for n, (h, _, _) in bones.items()}
        self.length = {n: np.linalg.norm(J.to_character(np.asarray(t)-np.asarray(h), scale)) for n, (h, t, _) in bones.items()}
        self.F = {n: m['F'] if 'F' in m else None for n, m in model.items()}

    def pose(self, entries, deltas=None):
        """entries: the JSON table joints. deltas: name -> 3x3 applied after the neutral. Returns dict name -> (G, head, tail)."""
        deltas = deltas or {}
        out = {}
        for n in self.names:
            parent = self.bones[n][2]
            F = self.model[n]['F']
            Fp = self.model[parent]['F'] if parent else np.eye(3)
            Gp, hp = (out[parent][0], out[parent][1]) if parent else (np.eye(3), None)
            rest = Fp.T@F
            neutral = J.quat_to_mat(entries[n]['neutral']) if 'neutral' in entries[n] else np.eye(3)
            G = Gp@rest@neutral@deltas.get(n, np.eye(3)) if parent else F@neutral@deltas.get(n, np.eye(3))
            head = self.head[n] if not parent else hp+Gp@(Fp.T@(self.head[n]-self.head[parent]))
            tail = head+G@(F.T@J.unit(self.model[n]['direction']))*self.length[n]
            out[n] = (G, head, tail)
        return out


def table_of(model, laxity=1.):
    return J.table(model, laxity)['joints']


def delta(entry, **angles):
    """Local delta of an anatomical rotation of a joint entry (flex/abd/twist in degrees), as the doc composes it."""
    axes = {k: np.array(v) for k, v in entry['axes'].items()}
    return J.compose(axes, **angles)


class Table(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = solved(face=True)
        cls.joints = table_of(cls.model)

    def test_every_bone_is_covered(self):
        bones, _, _ = character(True)
        self.assertEqual(list(self.joints), list(bones))
        self.assertEqual({n for n, e in self.joints.items() if e.get('free')}, {'Root', 'Hips'})
        self.assertTrue({'Jaw', 'LeftEye', 'RightEye'} <= set(self.joints))
        self.assertNotIn('Jaw', table_of(solved(face=False)))

    def test_doc_ranges_at_unit_laxity(self):
        j = self.joints
        self.assertEqual(j['LeftUpperArm']['range'], {'flex': [-50, 170], 'abd': [-30, 170], 'twist': [-90, 70]})
        self.assertEqual(j['RightLowerLeg']['range'], {'flex': [0, 140], 'abd': [0, 0], 'twist': [-10, 10]})
        self.assertEqual(j['Neck']['range'], {'flex': [-30, 25], 'abd': [-25, 25], 'twist': [-40, 40]})
        self.assertEqual(j['LeftEye']['range'], {'flex': [-25, 25], 'abd': [-35, 35], 'twist': [0, 0]})
        self.assertEqual(j['Jaw']['range']['flex'], [0, 30])
        for name, e in j.items():
            if e.get('free'):
                self.assertEqual(e, {'free': True})
                continue
            for axis in AXES:
                lo, hi = e['range'][axis]
                self.assertTrue(lo <= 0 <= hi, (name, axis))

    def test_hand_uses_hand_py(self):
        frames = character(True)[2]
        limits = H.limits()
        for key, (bone, axis, _, _) in H.JOINTS.items():
            for side in ('Left', 'Right'):
                e = self.joints[side+bone]
                self.assertEqual(e['range']['abd' if axis in ('abd', 'dev') else 'flex' if axis == 'flex' else 'x'],
                                 [round(limits[key][0], 2), round(limits[key][1], 2)], (side+bone, key))
                self.assertEqual(e['range']['twist'], [0, 0])
        # The neutral of a digit is the extended one (angle 0), and the rest angles are those of hand.axes.
        for name, f in frames.items():
            self.assertAlmostEqual(self.joints[name]['rest']['flex'], f['rest_flex'], delta=.011, msg=name)
            self.assertAlmostEqual(self.joints[name]['rest']['abd'], f['rest_abd'], delta=.011, msg=name)
        self.assertEqual(self.joints['LeftHand']['neutral'], [0, 0, 0, 1])

    def test_laxity_scales_ranges_and_zero_stays_zero(self):
        loose = table_of(solved(face=True, laxity=1.15), 1.15)
        tight = table_of(solved(face=True, laxity=.85), .85)
        for name, e in self.joints.items():
            if e.get('free'):
                continue
            for axis in AXES:
                lo, hi = e['range'][axis]
                for other, k in ((loose, 1.15), (tight, .85)):
                    nl, nh = other[name]['range'][axis]
                    self.assertAlmostEqual(nl, lo*k, delta=.011, msg=(name, axis))
                    self.assertAlmostEqual(nh, hi*k, delta=.011, msg=(name, axis))
                    if lo == 0:
                        self.assertEqual(nl, 0)
                    if hi == 0:
                        self.assertEqual(nh, 0)
            # The laxity does not move axes, neutral or rest.
            self.assertEqual({k: e[k] for k in ('axes', 'neutral', 'rest')}, {k: loose[name][k] for k in ('axes', 'neutral', 'rest')})
        self.assertEqual(loose['LeftLowerArm']['range']['abd'], [0, 0])
        self.assertEqual(tight['LeftUpperArm']['range']['flex'], [-42.5, 144.5])

    def test_deterministic_bytes(self):
        a = json.dumps(J.table(solved(face=True), 1.), sort_keys=False)
        b = json.dumps(J.table(solved(face=True), 1.), sort_keys=False)
        self.assertEqual(a, b)
        self.assertIsNone(re.search(r'(?<![\d.])-0\.0\b', a))

    def test_axes_are_orthonormal(self):
        for name, e in self.joints.items():
            if e.get('free'):
                continue
            a = np.array([e['axes'][k] for k in ('flex', 'abd', 'twist')])
            np.testing.assert_allclose(a@a.T, np.eye(3), atol=2e-6, err_msg=name)
            self.assertAlmostEqual(np.linalg.norm(e['neutral']), 1, delta=2e-6, msg=name)

    def test_twist_is_the_bone_axis_up_to_sign(self):
        for name, m in self.model.items():
            if m.get('free'):
                continue
            np.testing.assert_allclose(np.abs(m['axes']['twist']), np.abs(m['F'].T@m['direction']), atol=1e-9, err_msg=name)
            # The twist axis is the bone axis (local +Y) at neutral, whatever the neutral.
            self.assertAlmostEqual(abs(m['axes']['twist'][1]), 1, places=9, msg=name)
        # Mirror twists run opposite so that the sign means the same movement on both sides.
        for bone in ('UpperArm', 'LowerArm', 'UpperLeg', 'LowerLeg', 'Foot', 'Shoulder'):
            self.assertEqual(self.joints['Left'+bone]['axes']['twist'][1]*self.joints['Right'+bone]['axes']['twist'][1], -1, bone)
        for bone in ('Spine', 'Head', 'LeftHand', 'RightIndexProximal'):
            self.assertEqual(self.joints[bone]['axes']['twist'][1], 1, bone)

    def test_rest_is_the_inverse_of_neutral(self):
        for name, e in self.joints.items():
            if e.get('free'):
                continue
            axes = {k: np.array(v) for k, v in e['axes'].items()}
            f, a, t = J.decompose(axes, J.quat_to_mat(e['neutral']).T)
            for got, want in zip((f, a, t), (e['rest']['flex'], e['rest']['abd'], e['rest']['twist'])):
                self.assertAlmostEqual(got, want, delta=.02, msg=name)
        # compose and decompose agree, twist first and swing after
        axes = {k: np.array(v) for k, v in self.joints['LeftUpperArm']['axes'].items()}
        np.testing.assert_allclose(J.decompose(axes, J.compose(axes, 30, -20, 40)), (30, -20, 40), atol=1e-3)

    def test_rest_pose_is_inside_the_ranges(self):
        for laxity in (.85, 1., 1.15):
            joints = table_of(solved(face=True, laxity=laxity), laxity)
            for name, e in joints.items():
                if e.get('free'):
                    continue
                for axis in AXES:
                    lo, hi = e['range'][axis]
                    self.assertTrue(lo-.011 <= e['rest'][axis] <= hi+.011, (laxity, name, axis, e['rest'][axis], lo, hi))


class Neutral(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bones, cls.scale, cls.frames = character(True)
        cls.model = solved(True)
        cls.joints = table_of(cls.model)
        cls.fk = Skeleton(cls.bones, cls.scale, cls.model)

    def pose(self, deltas=None, neutral=True):
        entries = self.joints if neutral else {n: {} for n in self.joints}
        return self.fk.pose(entries, deltas)

    def direction(self, pose, name):
        _, h, t = pose[name]
        return (t-h)/np.linalg.norm(t-h)

    def test_identity_delta_is_the_bind_pose(self):
        pose = self.pose(neutral=False)
        for name, (h, t, _) in self.bones.items():
            np.testing.assert_allclose(pose[name][1], J.to_character(h, self.scale), atol=1e-9, err_msg=name)
            np.testing.assert_allclose(pose[name][2], J.to_character(t, self.scale), atol=1e-9, err_msg=name)

    def test_neutral_pose(self):
        pose = self.pose()
        for side in ('Left', 'Right'):
            for bone in ('UpperArm', 'LowerArm', 'UpperLeg', 'LowerLeg'):
                d = self.direction(pose, side+bone)
                # Straight down. Only the sideways bend of the lower limbs is kept (it is not a movement of the joint).
                self.assertLess(np.degrees(np.arccos(-d[1])), 3.5 if 'Lower' in bone else 1e-3, (side, bone, d))
            # The forearm stays in line with the arm, bar its sideways bend: no flexion left.
            up, low = self.direction(pose, side+'UpperArm'), self.direction(pose, side+'LowerArm')
            self.assertAlmostEqual(low@FRONT, 0, delta=1e-4)
            self.assertAlmostEqual(up@FRONT, 0, delta=1e-4)
            leg, shin = self.direction(pose, side+'UpperLeg'), self.direction(pose, side+'LowerLeg')
            self.assertAlmostEqual(shin@FRONT, 0, delta=1e-4)
            self.assertAlmostEqual(leg@FRONT, 0, delta=1e-4)
            foot = self.direction(pose, side+'Foot')
            self.assertAlmostEqual(foot@LEFT, 0, delta=1e-4)       # points straight forward
            self.assertGreater(foot@FRONT, .8)
            # Thumb forward and palm toward the body when the arm hangs.
            f = self.frames[side+'Hand']
            y = self.direction(pose, side+'Hand')
            radial = np.cross(y, J.blender_to_character(f['abd_axis']))
            G, _, _ = pose[side+'Hand']
            F = self.model[side+'Hand']['F']
            r = G@F.T@radial
            palm = G@F.T@np.cross(J.blender_to_character(f['flex_axis']), y)
            forearm = self.direction(pose, side+'LowerArm')
            self.assertGreater((r-(r@forearm)*forearm)@FRONT, .9*np.linalg.norm(r-(r@forearm)*forearm), side)
            self.assertGreater(palm@(-LEFT*(1 if side == 'Left' else -1)), .8, side)
        # Everything else keeps its bind posture relative to its parent: the spine is the bind spine.
        for name in ('Hips', 'Spine', 'Chest', 'UpperChest', 'Neck', 'Head', 'LeftShoulder', 'Jaw', 'LeftEye'):
            self.assertEqual(self.joints[name].get('neutral', [0, 0, 0, 1]), [0, 0, 0, 1], name)

    def test_neutral_does_not_depend_on_the_bone_roll(self):
        a = self.pose()
        other = solved(True, seed=7)
        b = Skeleton(self.bones, self.scale, other).pose(table_of(other))
        for name in self.bones:
            np.testing.assert_allclose(a[name][2], b[name][2], atol=1e-5, err_msg=name)

    def test_neutral_is_relative_to_the_parent_pose(self):
        # With the arm raised 90 degrees, the elbow is still straight when its own neutral is applied.
        for side in ('Left', 'Right'):
            raised = {side+'UpperArm': delta(self.joints[side+'UpperArm'], abd=90)}
            pose = self.pose(raised)
            up, low = self.direction(pose, side+'UpperArm'), self.direction(pose, side+'LowerArm')
            self.assertLess(np.degrees(np.arccos(up@low)), 3.5)
            self.assertGreater(up@(LEFT if side == 'Left' else -LEFT), .99)

    def test_all_laxities_share_the_neutral(self):
        for laxity in (.85, 1.15):
            other = table_of(solved(True, laxity=laxity), laxity)
            for name, e in other.items():
                self.assertEqual(e.get('neutral'), self.joints[name].get('neutral'))


class Signs(TestCase):
    """+10 degrees about each axis at neutral moves the bone as the sign table of the doc says."""

    @classmethod
    def setUpClass(cls):
        cls.bones, cls.scale, cls.frames = character(True)
        cls.model = solved(True)
        cls.joints = table_of(cls.model)
        cls.fk = Skeleton(cls.bones, cls.scale, cls.model)
        cls.neutral = cls.fk.pose(cls.joints)

    def moved(self, name, **angle):
        pose = self.fk.pose(self.joints, {name: delta(self.joints[name], **angle)})
        return pose

    def tail_move(self, name, **angle):
        d = self.moved(name, **angle)[name][2]-self.neutral[name][2]
        return d/np.linalg.norm(d)

    def assertToward(self, vector, expected, msg, cos=.97, bone=None):
        # The tail moves perpendicular to the bone: compare with the expected direction in that plane.
        if bone:
            _, h, t = self.neutral[bone]
            axis = (t-h)/np.linalg.norm(t-h)
            expected = expected-(expected@axis)*axis
        self.assertGreater(vector@expected/np.linalg.norm(expected), cos, (msg, vector))

    def sides(self):
        return (('Left', 1), ('Right', -1))

    def test_trunk_flex_abd(self):
        for name in ('Spine', 'Chest', 'UpperChest', 'Neck', 'Head'):
            self.assertToward(self.tail_move(name, flex=10), FRONT, name+' flex', bone=name)
            self.assertToward(self.tail_move(name, abd=10), LEFT, name+' abd', bone=name)

    def test_shoulder(self):
        for side, s in self.sides():
            self.assertToward(self.tail_move(side+'Shoulder', flex=10), FRONT, side+' protraction', bone=side+'Shoulder')
            self.assertToward(self.tail_move(side+'Shoulder', abd=10), UP, side+' elevation', bone=side+'Shoulder')

    def test_upper_arm_and_leg(self):
        for side, s in self.sides():
            for bone in ('UpperArm', 'UpperLeg'):
                self.assertToward(self.tail_move(side+bone, flex=10), FRONT, side+bone+' flex', bone=side+bone)
                self.assertToward(self.tail_move(side+bone, abd=10), s*LEFT, side+bone+' abd', bone=side+bone)

    def test_lower_limbs(self):
        for side, s in self.sides():
            self.assertToward(self.tail_move(side+'LowerArm', flex=10), FRONT, side+' elbow flexion', bone=side+'LowerArm')
            self.assertToward(self.tail_move(side+'LowerLeg', flex=10), -FRONT, side+' knee flexion (ankle goes back)', bone=side+'LowerLeg')
            # Elbow flexion brings the wrist toward the shoulder.
            moved = self.moved(side+'LowerArm', flex=60)
            shoulder = self.neutral[side+'UpperArm'][1]
            self.assertLess(np.linalg.norm(moved[side+'Hand'][1]-shoulder), np.linalg.norm(self.neutral[side+'Hand'][1]-shoulder)-.05)
            # Knee flexion takes the heel back: the foot goes behind the knee.
            moved = self.moved(side+'LowerLeg', flex=60)
            self.assertLess(moved[side+'Foot'][1][2], self.neutral[side+'Foot'][1][2]-.1)

    def test_foot_and_toes(self):
        for side, s in self.sides():
            self.assertToward(self.tail_move(side+'Foot', flex=10), -UP, side+' plantar flexion', bone=side+'Foot')
            self.assertToward(self.tail_move(side+'Foot', abd=10), -s*LEFT, side+' adduction', bone=side+'Foot')
            self.assertToward(self.tail_move(side+'Toes', flex=10), -UP, side+' toes flexion', bone=side+'Toes')

    def test_face(self):
        self.assertGreater(self.tail_move('Jaw', flex=10)@(-UP), .5)
        self.assertToward(self.tail_move('Jaw', abd=10), LEFT, 'jaw lateral', bone='Jaw')
        for side in ('Left', 'Right'):
            self.assertToward(self.tail_move(side+'Eye', flex=10), -UP, side+' eye down', bone=side+'Eye')
            self.assertToward(self.tail_move(side+'Eye', abd=10), LEFT, side+' eye to the left', bone=side+'Eye')

    def carried(self, bone, vector):
        """A vector fixed to a bone (given in bind character space) in the neutral posture."""
        return self.neutral[bone][0]@self.model[bone]['F'].T@vector

    def test_hand_and_digits(self):
        for side, s in self.sides():
            f = self.frames[side+'Hand']
            y = J.unit(J.blender_to_character(self.bones[side+'Hand'][1]-self.bones[side+'Hand'][0]))
            palmar = self.carried(side+'Hand', np.cross(J.blender_to_character(f['flex_axis']), y))
            radial = self.carried(side+'Hand', np.cross(y, J.blender_to_character(f['abd_axis'])))
            self.assertToward(self.tail_move(side+'Hand', flex=10), palmar, side+' wrist flexion to the palm', bone=side+'Hand')
            self.assertToward(self.tail_move(side+'Hand', abd=10), -radial, side+' ulnar deviation', bone=side+'Hand')
            for digit in ('Index', 'Middle', 'Ring', 'Little'):
                bone = side+digit+'Proximal'
                fr = self.frames[bone]
                y = J.unit(J.blender_to_character(self.bones[bone][1]-self.bones[bone][0]))
                palm = self.carried(bone, np.cross(J.blender_to_character(fr['flex_axis']), y))
                self.assertToward(self.tail_move(bone, flex=10), palm, bone+' flexion', bone=bone)
                # abd: toward the thumb side of the hand.
                self.assertToward(self.tail_move(bone, abd=10), radial, bone+' abduction', cos=.9, bone=bone)
            for bone in (side+'ThumbMetacarpal', side+'ThumbProximal', side+'ThumbDistal'):
                fr = self.frames[bone]
                y = J.unit(J.blender_to_character(self.bones[bone][1]-self.bones[bone][0]))
                palm = self.carried(bone, np.cross(J.blender_to_character(fr['flex_axis']), y))
                self.assertToward(self.tail_move(bone, flex=10), palm, bone+' flexion', bone=bone)
        # Palm of the hand: with the arm hanging it faces the thigh (checked in Neutral.test_neutral_pose).

    def fk_direction(self, pose, name):
        _, h, t = pose[name]
        return (t-h)/np.linalg.norm(t-h)

    def twist_world(self, name, angle=10):
        """World rotation produced by +angle of twist at neutral."""
        pose = self.moved(name, twist=angle)
        return pose[name][0]@self.neutral[name][0].T

    def test_twist_signs(self):
        for side, s in self.sides():
            medial = -s*LEFT
            # Shoulder: the upper edge turns forward.
            self.assertGreater((self.twist_world(side+'Shoulder')@UP-UP)@FRONT, .05)
            # Hip: toes go inward, with the foot straight ahead.
            for bone in ('UpperLeg', 'LowerLeg'):
                moved = self.moved(side+bone, twist=10)
                tip = moved[side+'Toes'][2]-self.neutral[side+'Toes'][2]
                self.assertGreater(tip@medial, .005, side+bone)
            # Foot: inversion, the sole turns toward the midline.
            self.assertGreater((self.twist_world(side+'Foot')@-UP-(-UP))@medial, .05, side)
            # Upper arm: internal rotation, with the elbow at 90 degrees the hand goes toward the belly.
            elbow = {side+'LowerArm': delta(self.joints[side+'LowerArm'], flex=90)}
            before = self.fk.pose(self.joints, elbow)
            after = self.fk.pose(self.joints, {**elbow, side+'UpperArm': delta(self.joints[side+'UpperArm'], twist=10)})
            self.assertGreater((after[side+'Hand'][1]-before[side+'Hand'][1])@medial, .005, side)
            self.assertGreater(before[side+'Hand'][1]@FRONT-before[side+'UpperArm'][1]@FRONT, .1)  # forearm points forward
            # Forearm: pronation. With the elbow at 90 degrees the thumb is up and the palm turns down.
            f = self.frames[side+'Hand']
            y = self.fk.model[side+'Hand']['direction']
            palm_bind = np.cross(J.blender_to_character(f['flex_axis']), y)
            F = self.model[side+'Hand']['F']
            def palm(pose):
                return pose[side+'Hand'][0]@F.T@palm_bind
            self.assertGreater(palm(before)@(-UP), -.2)
            pron = self.fk.pose(self.joints, {**elbow, side+'LowerArm': delta(self.joints[side+'LowerArm'], flex=90, twist=10)})
            supi = self.fk.pose(self.joints, {**elbow, side+'LowerArm': delta(self.joints[side+'LowerArm'], flex=90, twist=-10)})
            self.assertGreater(palm(pron)@(-UP), palm(supi)@(-UP)+.1, side)
            # Thumb up at the start (radial vector of the hand, elbow flexed 90 degrees).
            radial = np.cross(y, J.blender_to_character(f['abd_axis']))
            thumb = before[side+'Hand'][0]@F.T@radial
            axis = self.fk_direction(before, side+'LowerArm')
            thumb -= (thumb@axis)*axis
            self.assertGreater(thumb@UP, .95*np.linalg.norm(thumb), side)
            self.assertGreater(palm(before)@medial, .8, side)
        for name in ('Spine', 'Chest', 'UpperChest', 'Neck', 'Head'):
            # The face (front) turns to the left of the character.
            self.assertGreater((self.twist_world(name)@FRONT-FRONT)@LEFT, .05, name)

    def test_ranges_are_asymmetric_in_the_documented_sense(self):
        # Hip flexion goes to 120 and extension only to 20; elbow only flexes.
        e = self.joints['LeftLowerArm']
        self.assertEqual(e['range']['flex'], [0, 145])
        # Maximum knee flexion is possible (the heel can reach the buttock) and extension is not.
        self.assertEqual(self.joints['RightLowerLeg']['range']['flex'][0], 0)


class Glb(TestCase):
    def synthetic(self, extras=None):
        doc = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'name': 'Scene', 'nodes': [0], **({'extras': extras} if extras else {})}],
               'nodes': [{'name': 'Rig', 'children': [1]}, {'name': 'Root', 'children': [2], 'extras': {'keep': 1}},
                         {'name': 'Hips', 'rotation': [0, 0, 0, 1], 'children': []}, {'name': 'Mesh · Piel', 'mesh': 0}],
               'buffers': [{'byteLength': 8}]}
        body = json.dumps(doc, separators=(',', ':'), ensure_ascii=False).encode()
        body += b' '*(-len(body) % 4)
        data = bytes(range(8))
        return doc, struct.pack('<4sII', b'glTF', 2, 12+8+len(body)+8+len(data))+struct.pack('<II', len(body), 0x4E4F534A)+body+struct.pack('<II', len(data), 0x004E4942)+data

    def test_patch_round_trip(self):
        _, raw = self.synthetic({'other': 'x'})
        tab = {'schema': J.SCHEMA, 'version': 1, 'laxity': 1.0, 'units': 'deg', 'rotation': 'local_delta',
               'joints': {'Root': {'free': True}, 'Hips': {'free': True}}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'a.glb'
            path.write_bytes(raw)
            before = J.read_glb(path)
            J.patch_glb(path, tab)
            out = path.read_bytes()
            magic, version, length = struct.unpack_from('<4sII', out)
            self.assertEqual((magic, version, length), (b'glTF', 2, len(out)))
            n, kind = struct.unpack_from('<II', out, 12)
            self.assertEqual(kind, 0x4E4F534A)
            self.assertEqual(n % 4, 0)
            doc = json.loads(out[20:20+n])
            self.assertEqual(doc['scenes'][0]['extras'], {'other': 'x', 'joint_limits': tab})
            self.assertEqual(doc['nodes'][1]['extras'], {'keep': 1, 'joint_limit': {'free': True}})
            self.assertEqual(doc['nodes'][2]['extras'], {'joint_limit': {'free': True}})
            self.assertNotIn('extras', doc['nodes'][3])
            # The binary chunk is untouched, byte for byte.
            size, kind = struct.unpack_from('<II', out, 20+n)
            self.assertEqual((size, kind, out[28+n:]), (8, 0x004E4942, bytes(range(8))))
            self.assertEqual(before[1], J.read_glb(path)[1])
            # Patching twice gives the same file.
            J.patch_glb(path, tab)
            self.assertEqual(path.read_bytes(), out)

    def test_missing_bone_is_an_error(self):
        _, raw = self.synthetic()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'a.glb'
            path.write_bytes(raw)
            with self.assertRaises(ValueError):
                J.patch_glb(path, {'joints': {'Nope': {'free': True}}})
            with self.assertRaises(ValueError):
                path.write_bytes(raw[:-3])
                J.read_glb(path)

    def test_node_rotations_compose_down_the_hierarchy(self):
        q = lambda deg: [math.sin(math.radians(deg)/2), 0, 0, math.cos(math.radians(deg)/2)]
        doc = {'nodes': [{'name': 'A', 'rotation': q(30), 'children': [1]}, {'name': 'B', 'rotation': q(40)}]}
        got = J.node_rotations(doc, ['A', 'B'])
        np.testing.assert_allclose(got['B'], J.axis_angle_to_mat([1, 0, 0], 70), atol=1e-12)


@skipUnless(shutil.which('blender'), 'Requiere Blender')
class Exported(TestCase):
    def test_glb_carries_the_limits_and_matches_the_geometry(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'out'
            subprocess.run([sys.executable, '-B', str(ROOT/'scripts/create.py'), '--out', str(out), '--triangles', '10000',
                            '--samples', '2', '--face-rig', 'basic', '--joint-laxity', '1.1'], check=True, stdout=subprocess.DEVNULL)
            control = json.loads(next(out.glob('*-control.json')).read_text())
            glb = next(out.glob('*.glb'))
            doc, _ = J.read_glb(glb)
            table = doc['scenes'][0]['extras']['joint_limits']
            self.assertEqual((table['schema'], table['version'], table['laxity'], table['units'], table['rotation']),
                             (J.SCHEMA, 1, 1.1, 'deg', 'local_delta'))
            self.assertEqual(control[0]['joint_limits'], table)
            nodes = {n['name']: n for n in doc['nodes'] if 'mesh' not in n}
            self.assertEqual(set(table['joints']), set(control[0]['hierarchy']))
            for name, entry in table['joints'].items():
                self.assertEqual(nodes[name]['extras']['joint_limit'], entry, name)
            self.assertTrue({'Jaw', 'LeftEye', 'RightEye'} <= set(table['joints']))
            self.assertEqual(table['joints']['LeftUpperArm']['range']['flex'], [-55, 187])
            # Frames derived from the actual GLB agree with the geometry.
            rot = J.node_rotations(doc, list(table['joints']))
            for name, e in table['joints'].items():
                if e.get('free'):
                    continue
                twist = np.array(e['axes']['twist'])
                # The bone points along local +Y in the exported node, and the twist axis is that axis, up to the sign.
                self.assertAlmostEqual(abs(twist[1]), 1, delta=1e-4, msg=name)
                np.testing.assert_allclose(abs(np.linalg.det(J.quat_to_mat(e['neutral']))), 1, atol=1e-6)
            # Bone directions of the GLB (rest rotations) equal the source skeleton, mirrored to character space.
            bones, scale, frames = character(True)
            model = J.solve(bones, scale, frames, rot, 1.1)
            for name, m in model.items():
                np.testing.assert_allclose(rot[name].T@m['direction'], [0, 1, 0], atol=1e-4, err_msg=name)
                if m.get('free'):
                    continue
                np.testing.assert_allclose(m['axes']['twist'], table['joints'][name]['axes']['twist'], atol=2e-6, err_msg=name)
                np.testing.assert_allclose(m['axes']['flex'], table['joints'][name]['axes']['flex'], atol=2e-5, err_msg=name)
            # The same neutral posture in the exported hierarchy: arms straight down.
            fk = Skeleton(bones, scale, model)
            pose = fk.pose(table['joints'])
            for side in ('Left', 'Right'):
                d = pose[side+'UpperArm'][2]-pose[side+'UpperArm'][1]
                np.testing.assert_allclose(d/np.linalg.norm(d), [0, -1, 0], atol=1e-4)
