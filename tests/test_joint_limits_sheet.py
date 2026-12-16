"""Extreme poses file and the contact sheet tool: angles to quaternions, file validation, axis conversion."""
from pathlib import Path
from unittest import TestCase, skipUnless
import copy
import json
import shutil
import subprocess
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
sys.path.insert(0, str(ROOT/'tools'))
import joint_limits as J
import joints
import joint_limits_sheet as S
import test_joints as TJ

POSES = S.DEFAULT_POSES


def table():
    return joints.table(TJ.solved(), 1.0)


class PosesFile(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = table()
        cls.data = S.load_poses(POSES, cls.table)

    def test_loads_with_about_eight_poses(self):
        self.assertGreaterEqual(len(self.data['poses']), 8)

    def test_every_bone_is_in_the_joint_table(self):
        for p in self.data['poses']:
            for bone in p['bones']:
                self.assertIn(bone, self.table['joints'], f'{p["name"]}/{bone}')

    def test_every_pose_exceeds_a_limit(self):
        for p in self.data['poses']:
            excess, bone, _ = S.worst_excess(S.resolve_pose(self.table, p))
            self.assertGreater(excess, 20, p['name'])
            self.assertIn(bone, p['bones'])

    def test_known_excess(self):
        pose = {'bones': {'RightLowerArm': {'twist': 200}, 'RightLowerLeg': {'flex': -60}}}
        r = S.resolve_pose(self.table, pose)
        self.assertAlmostEqual(r['RightLowerArm']['axes_excess']['twist'], 200-80*1.0, places=6)
        self.assertAlmostEqual(r['RightLowerLeg']['axes_excess']['flex'], 60, places=6)
        # unlisted axes stay at the neutral angle
        self.assertEqual(r['RightLowerArm']['raw']['flex'], 0.)


class Resolve(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = table()

    def test_clamped_is_inside_and_raw_is_not(self):
        pose = {'bones': {'RightUpperArm': {'flex': -150, 'abd': -60}, 'Head': {'twist': 170}}}
        for bone, r in S.resolve_pose(self.table, pose).items():
            entry = self.table['joints'][bone]
            self.assertGreater(r['excess'], 0)
            self.assertEqual(r['clamped_excess'], 0)
            _, info = J.clamp(entry, r['clamped_delta'])
            self.assertEqual(info['excess'], 0)
            _, raw_info = J.clamp(entry, r['raw_delta'])
            self.assertGreater(raw_info['excess'], 0)
            self.assertAlmostEqual(float(np.linalg.norm(r['raw_delta'])), 1., places=9)

    def test_in_range_pose_is_untouched(self):
        pose = {'bones': {'RightLowerArm': {'flex': 60, 'twist': 20}}}
        r = S.resolve_pose(self.table, pose)['RightLowerArm']
        self.assertEqual(r['excess'], 0)
        self.assertLess(J.qangle_deg(r['raw_delta'], r['clamped_delta']), 1e-6)

    def test_angles_round_trip_through_the_quaternion(self):
        pose = {'bones': {'RightUpperArm': {'flex': 70, 'abd': 20, 'twist': -30}}}
        r = S.resolve_pose(self.table, pose)['RightUpperArm']
        f, a, t = J.decompose(self.table['joints']['RightUpperArm'], r['raw_delta'])
        self.assertAlmostEqual(f, 70, places=4)
        self.assertAlmostEqual(a, 20, places=4)
        self.assertAlmostEqual(t, -30, places=4)

    def test_does_not_wrap_a_large_twist(self):
        r = S.resolve_pose(self.table, {'bones': {'RightLowerArm': {'twist': 200}}})['RightLowerArm']
        self.assertAlmostEqual(r['axes_excess']['twist'], 120, places=6)


class Validation(TestCase):
    def write(self, mutate):
        data = copy.deepcopy(json.loads(POSES.read_text(encoding='utf-8')))
        mutate(data)
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        p = Path(d)/'poses.json'
        p.write_text(json.dumps(data), encoding='utf-8')
        return p

    def test_rejects_bad_files(self):
        t = table()
        cases = [lambda d: d.update(schema='otro'), lambda d: d.update(version=2),
                 lambda d: d['poses'][0]['bones'].update(NoExiste={'flex': 1}),
                 lambda d: d['poses'][0]['bones'].update(Head={'roll': 1}),
                 lambda d: d['poses'][0]['bones'].update(Hips={'flex': 1}),
                 lambda d: d['poses'].append(dict(d['poses'][0])),
                 lambda d: d['poses'][0].update(camera={'zoom': 2})]
        for mutate in cases:
            with self.assertRaises(S.PoseError):
                S.load_poses(self.write(mutate), t)


@skipUnless(shutil.which('blender'), 'requiere Blender en PATH')
class WithBlender(TestCase):
    """Generates a small character, checks the Blender/GLB axis conversion and renders a tiny sheet."""

    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp())
        subprocess.run([sys.executable, '-B', str(ROOT/'scripts'/'create.py'), '--out', str(cls.dir), '--preset', 'ana',
                        '--triangles', '20000'], check=True, capture_output=True)
        cls.blend = next(cls.dir.glob('*.blend'))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, ignore_errors=True)

    def test_blender_pose_matches_glb_forward_kinematics(self):
        out = self.dir/'v'
        run = subprocess.run(['blender', '-b', str(self.blend), '--python-exit-code', '1', '-P',
                              str(ROOT/'tools'/'joint_limits_sheet.py'), '--', str(out), '--verify-axes'],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout[-800:] + run.stderr[-800:])
        res = json.loads((out/'verificacion_ejes.json').read_text())
        self.assertGreaterEqual(len(res), 16)
        for key, v in res.items():
            self.assertLess(v['error_mm'], 0.01, key)   # sub-micrometre in practice
            if not key.startswith('cabeza'):  # a head twist moves no joint position without face bones
                self.assertGreater(v['moved_mm'], 10, key)  # the pose really moved the rig

    def test_sheet_script_writes_cells_and_sheet(self):
        out = self.dir/'sheet'
        run = subprocess.run(['bash', str(ROOT/'tools'/'joint_limits_sheet.sh'), str(self.dir), str(out),
                              '--only', 'rodilla_hacia_adelante,cabeza_girada', '--size', '96', '--samples', '1'],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout[-800:] + run.stderr[-800:])
        for name in ('rodilla_hacia_adelante', 'cabeza_girada'):
            for kind in ('pedido', 'limites'):
                self.assertTrue((out/f'{name}_{kind}.png').exists())
        self.assertTrue((out/'lamina_limites.png').exists())
        cells = json.loads((out/'informe.json').read_text(encoding='utf-8'))['cells']
        self.assertEqual([c['variant'] for c in cells], ['pedido', 'con límites']*2)
        self.assertEqual([c['excess'] for c in cells if c['variant'] == 'con límites'], [0, 0])
