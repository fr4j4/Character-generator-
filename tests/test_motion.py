"""Motion capture pipeline: readers, retarget helpers, loops, IK and glitch repair.

The integration test bakes the example spec when a generated GLB and the CMU takes are
available: set MOTION_GLB and MOTION_MOCAP (folder with 16.asf, 16_47.amc, ...).
"""
from pathlib import Path
from unittest import TestCase, skipUnless
import json
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from scipy.spatial.transform import Rotation as R

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'tools'))
import mocap  # noqa: E402
import locomotion as L  # noqa: E402

ASF = """:version 1.10
:name test
:units
  mass 1.0
  length 0.45
  angle deg
:root
   order TX TY TZ RX RY RZ
   axis XYZ
   position 0 0 0
   orientation 0 0 0
:bonedata
  begin
     id 1
     name upper
     direction 0 -1 0
     length 10
     axis 0 0 0 XYZ
    dof rx ry rz
  end
  begin
     id 2
     name lower
     direction 0 -1 0
     length 5
     axis 0 0 90 XYZ
    dof rx
  end
:hierarchy
  begin
    root upper
    upper lower
  end
"""

AMC = """:FULLY-SPECIFIED
:DEGREES
1
root 0 40 0 0 0 0
upper 0 0 0
lower 0
2
root 0 40 0 0 90 0
upper 90 0 0
lower 90
"""


def _clip(F=40, bones=('A', 'B'), seed=0):
    rng = np.random.default_rng(seed)
    q = {}
    for b in bones:
        rv = np.cumsum(rng.normal(0, .03, (F, 3)), 0)
        q[b] = R.from_rotvec(rv).as_quat()
    q['Hips'] = R.from_rotvec(np.zeros((F, 3))).as_quat()
    hips = np.stack([np.zeros(F), np.full(F, .9), np.linspace(0, 2, F)], 1)
    return {'q': q, 'hips': hips, 'fps': 60.0}


class AsfAmc(TestCase):
    def test_conventions(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 't.asf').write_text(ASF)
            (Path(d) / 't.amc').write_text(AMC)
            src = mocap.load_asf_amc(Path(d) / 't.asf', Path(d) / 't.amc')
        s = 0.0254 / 0.45
        self.assertEqual(src.frames, 2)
        # frame 1: straight down from the root
        np.testing.assert_allclose(src.pos['upper'][0], [0, 40 * s, 0], atol=1e-9)
        np.testing.assert_allclose(src.pos['lower'][0], [0, 30 * s, 0], atol=1e-9)
        # frame 2: +90 about X turns 'down' into -Z, then the root yaw of +90 turns it into -X
        np.testing.assert_allclose(src.pos['lower'][1] - src.pos['upper'][1], [-10 * s, 0, 0], atol=1e-6)
        # lower: axis rotates its local X onto world Y; root yaw 90 turns everything
        self.assertTrue(np.allclose(np.linalg.det(src.rot['lower']), 1))


BVH = """HIERARCHY
ROOT Hips
{
  OFFSET 0 0 0
  CHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation
  JOINT Knee
  {
    OFFSET 0 -50 0
    CHANNELS 3 Zrotation Xrotation Yrotation
    End Site
    {
      OFFSET 0 -40 0
    }
  }
}
MOTION
Frames: 2
Frame Time: 0.0166667
0 100 0 0 0 0 0 0 0
0 100 0 90 0 0 0 90 0
"""


class Bvh(TestCase):
    def test_positions_and_order(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 't.bvh').write_text(BVH)
            src = mocap.load_bvh(Path(d) / 't.bvh', unit=0.01)
        self.assertAlmostEqual(src.fps, 60, places=1)
        np.testing.assert_allclose(src.pos['Knee'][0], [0, .5, 0], atol=1e-9)
        # root Z +90: the knee offset (0,-0.5,0) swings to +X
        np.testing.assert_allclose(src.pos['Knee'][1], [.5, 1, 0], atol=1e-9)
        np.testing.assert_allclose(src.rest_dir['Knee'], [0, -1, 0], atol=1e-9)


class MirrorReverse(TestCase):
    def test_mirror_twice_and_reverse(self):
        names = ['root', 'lfemur', 'rfemur']
        par = {'root': None, 'lfemur': 'root', 'rfemur': 'root'}
        F = 5
        rot = {n: R.from_rotvec(np.random.default_rng(i).normal(size=(F, 3))).as_matrix() for i, n in enumerate(names)}
        pos = {n: np.random.default_rng(9 + i).normal(size=(F, 3)) for i, n in enumerate(names)}
        rd = {'root': np.array([0., 1, 0]), 'lfemur': np.array([0.1, -1, 0]), 'rfemur': np.array([-0.1, -1, 0])}
        ro = {n: np.zeros(3) for n in names}
        s = mocap.Source(names, par, rd, ro, rot, pos, 120.0, {})
        m = s.mirrored()
        self.assertAlmostEqual(m.pos['lfemur'][0, 0], -s.pos['rfemur'][0, 0])
        self.assertTrue(np.allclose(np.linalg.det(m.rot['lfemur']), 1.0))
        mm = m.mirrored()
        for n in names:
            self.assertTrue(np.allclose(mm.rot[n], s.rot[n]))
            self.assertTrue(np.allclose(mm.pos[n], s.pos[n]))
        r = s.reversed()
        self.assertTrue(np.allclose(r.pos['root'][0], s.pos['root'][-1]))


class Phase(TestCase):
    def test_loop_and_stop(self):
        F = 40
        Lc = np.zeros(F, int); Rc = np.zeros(F, int)
        Lc[0:8] = 1; Rc[20:28] = 1
        loop = {'hips': np.zeros((F, 3)), 'loop': True, 'contacts': {'L': Lc, 'R': Rc}}
        ph = L.gait_phase(loop)
        self.assertAlmostEqual(ph[0], 0.0)
        self.assertAlmostEqual(ph[20], 0.5)
        self.assertAlmostEqual(ph[10], 0.25)
        # a stop: strikes, then both feet stand and the phase freezes
        Lc = np.zeros(F, int); Rc = np.zeros(F, int)
        Lc[5:10] = 1; Rc[15:20] = 1; Lc[25:] = 1; Rc[30:] = 1
        stop = {'hips': np.zeros((F, 3)), 'contacts': {'L': Lc, 'R': Rc}}
        ph = L.gait_phase(stop)
        self.assertAlmostEqual(ph[0], 0.0)
        self.assertAlmostEqual(ph[25], 0.0)
        self.assertEqual(len(set(np.round(ph[30:], 6))), 1)


class Loops(TestCase):
    def test_seam_closes(self):
        c = _clip()
        lp = L.make_loop(c, 5, 35)
        self.assertEqual(len(lp['hips']), 30)
        t = L.tile(lp, 2)
        for b, q in t['q'].items():
            d = abs(np.dot(q[29], q[30]))
            step = abs(np.dot(q[28], q[29]))
            self.assertGreater(d, step - 2e-3, b)  # crossing the seam is no bigger than a normal step
        self.assertAlmostEqual(lp['advance'], c['hips'][35, 2] - c['hips'][5, 2])

    def test_in_place(self):
        lp = L.make_loop(_clip(), 5, 35)
        sitio = L.in_place(lp)
        self.assertLess(abs(sitio['hips'][:, 2].mean()), 1e-9)
        self.assertLess(np.ptp(sitio['hips'][:, 2]), 0.05)


class Repair(TestCase):
    def test_glitch_is_rebuilt_and_fast_moves_kept(self):
        c = _clip(F=60, bones=('LeftFoot',))
        good = c['q']['LeftFoot'].copy()
        bad = good.copy()
        bad[20:26] = (R.from_quat(good[20:26]) * R.from_rotvec([0, 0, 2.5])).as_quat()  # flipped foot
        c['q']['LeftFoot'] = bad
        fixed = L.repair_glitches(c)
        self.assertEqual(fixed.get('LeftFoot'), 6)
        err = np.degrees(2 * np.arccos(np.clip(np.abs(np.sum(c['q']['LeftFoot'] * good, 1)), 0, 1)))
        self.assertLess(err.max(), 5)
        # a fast turn that does not come back is not a glitch
        c2 = _clip(F=60, bones=('LeftFoot',))
        q = c2['q']['LeftFoot']
        q[30:] = (R.from_quat(q[30:]) * R.from_rotvec([0, 0, 1.0])).as_quat()
        self.assertEqual(L.repair_glitches(c2), {})


class TwoBone(TestCase):
    def test_reach_and_hinge_plane(self):
        H = np.array([[0, 1, 0.]] * 3)
        hinge = np.array([[1, 0, 0.]] * 3)
        T = np.array([[0, .3, .2], [0, .2, -.1], [0, -2, 0]])
        K, A, short = L._two_bone(H, hinge, T, .45, .42)
        np.testing.assert_allclose(np.linalg.norm(K - H, axis=1), .45, atol=1e-9)
        np.testing.assert_allclose(np.linalg.norm(A - K, axis=1), .42, atol=1e-9)
        np.testing.assert_allclose(A[:2], T[:2], atol=1e-9)
        self.assertGreater(short[2], 1)  # out of reach is reported
        # the knee bends forward (+Z) for a hinge along +X, never backwards
        self.assertTrue(np.all(K[:2, 2] >= np.minimum(H[:2, 2], A[:2, 2]) - 1e-9))


@skipUnless(os.environ.get('MOTION_GLB') and os.environ.get('MOTION_MOCAP'), 'MOTION_GLB/MOTION_MOCAP')
class Bake(TestCase):
    def test_example_spec(self):
        import motion_bake as MB
        with tempfile.TemporaryDirectory() as d:
            MB.main(['--glb', os.environ['MOTION_GLB'], '--spec', str(ROOT / 'examples/Movimiento/locomocion.json'),
                     '--mocap', os.environ['MOTION_MOCAP'], '--out', d, '--only', 'caminar', 'correr'])
            rep = json.loads((Path(d) / 'informe.json').read_text())
            clip = json.loads((Path(d) / 'caminar.json').read_text())
        self.assertTrue(clip['loop'])
        self.assertAlmostEqual(rep['caminar']['speed_mps'], 1.3, delta=.05)
        for cid in ('caminar', 'correr'):
            self.assertLess(max(rep[cid]['skate_mm'].values()), 8)


@skipUnless(shutil.which('node'), 'node no está disponible')
class Runtime(TestCase):
    """tools/motion_runtime.mjs (its tests live in tests/motion_runtime.test.mjs)."""

    def test_node_suite(self):
        res = subprocess.run(['node', '--test', str(ROOT / 'tests' / 'motion_runtime.test.mjs')],
                             capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(res.returncode, 0, res.stdout[-3000:] + res.stderr[-2000:])
