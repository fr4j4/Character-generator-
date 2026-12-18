"""Rest proportions of the adult family, independent of Blender."""
import json
import sys
import unittest
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from anatomy import arms, legs, fit_arm, SHOULDER, ELBOW, WRIST, PALM, finger_radius, hand_scale
from create import DEFAULT, PRESETS
from options import selected, level
from shape import morph
from grip import phone_pose
from verify import verify


class Anatomy(unittest.TestCase):
    def test_joint_fit_and_symmetry(self):
        for name, preset in PRESETS.items():
            for build in (.85, 1., 1.17):
                cfg = {**DEFAULT, **preset, 'build': build}
                with self.subTest(name=name, build=build):
                    sh, el, wr = arms(cfg)
                    np.testing.assert_allclose(fit_arm([SHOULDER, ELBOW], cfg, True), [sh, el])
                    np.testing.assert_allclose(fit_arm([ELBOW, WRIST], cfg), [el, wr])
                    np.testing.assert_allclose(legs(cfg, 1), legs(cfg, -1)*[-1, 1, 1])
                    scale = .95 if cfg['sex']=='female' else .97
                    self.assertAlmostEqual(np.linalg.norm(fit_arm(PALM, cfg)-wr), 8.48*scale, delta=.05)
                    self.assertGreater(np.linalg.norm(sh-el), np.linalg.norm(el-wr))

    def test_hand_scale_and_prop_anchor(self):
        for sex, factor in [('female',.95),('male',.97)]:
            reference = dict(DEFAULT,sex=sex,hand_size=1/factor)
            wrist = arms(reference)[2]
            points = np.array([PALM, WRIST+[3.,2.,-11.], WRIST+[-1.,6.,-18.]])
            raw = fit_arm(points,reference)-wrist
            for size in (.92,1.,1.08):
                cfg = dict(reference,hand_size=size)
                np.testing.assert_allclose(arms(cfg),arms(reference))
                np.testing.assert_allclose(fit_arm(points,cfg)-wrist,raw*factor*size)
                self.assertAlmostEqual(finger_radius(1.,cfg)*hand_scale(cfg),.94*size)
                section='ACC/bag/RightHand/tote'
                shift = morph(section,points,cfg)-morph(section,points,reference)
                np.testing.assert_allclose(shift,np.tile(raw[0]*(factor*size-1),(3,1)))
                centre,axes=phone_pose(cfg)
                np.testing.assert_allclose(axes.T@axes,np.eye(3),atol=1e-8)
                self.assertAlmostEqual(np.linalg.det(axes),1.)
                self.assertLess(np.linalg.norm(centre-wrist*[-1,1,1]),12.)

    def test_grip_and_free_hand(self):
        import geometry
        for preset in ('ana','mateo'):
            cfg = {**DEFAULT,**PRESETS[preset]}
            def sample(phone):
                mesh = {s:v for s,k,v,_ in geometry.surfaces(dict(cfg,phone=phone),15000)
                        if s.startswith('10') and k=='Piel'}
                return mesh, np.array(geometry.digits)
            free,neutral=sample(False)
            held,grip=sample(True)
            np.testing.assert_array_equal(free['10 Antebrazos R'],held['10 Antebrazos R'])
            np.testing.assert_array_equal(grip[:5],neutral)
            self.assertEqual(grip.shape,(10,4,3))
            def lengths(points):
                return np.linalg.norm(np.diff(fit_arm(points,cfg),axis=1),axis=2).sum(axis=1)
            # The little finger wraps the case edge and follows the fixed grip route, which does not shorten without leaving the phone floating.
            np.testing.assert_allclose(lengths(grip[5:])[:3],lengths(neutral)[:3],rtol=.04)
            np.testing.assert_allclose(lengths(grip[5:])[3],lengths(neutral)[3],rtol=.25)

    def test_build_preserves_head_reach_and_props(self):
        for preset in PRESETS.values():
            values = []
            for build in (.85, 1.17):
                cfg = {**DEFAULT, **preset, 'build': build}
                sh, el, wr = arms(cfg)
                face = morph('01 Rostro', np.array([[4.,10.,164.]]), cfg)
                bag = morph('ACC/bag/RightHand/tote', np.array([[-49.,6.4,84.4]]), cfg)
                phone,_ = phone_pose(cfg)
                values.append(np.vstack((el-sh, wr-el, face, bag-wr, phone-wr*[-1,1,1])))
            np.testing.assert_allclose(*values)

    def test_exported_lods(self):
        for path, name in [('Mateo', 'Mateo-Rig'), ('Accesorios', 'Ana')]:
            folder = ROOT/'examples'/path
            cfg = {**DEFAULT, **json.loads((folder/f'{name}-receta.json').read_text())}
            reports = []
            for cap in cfg['triangles']:
                report = verify(folder/f'{name}-{cap}.glb', cap, True, selected(cfg), level(cfg,cap))
                reports.append(report['anatomy_cm'])
            self.assertTrue(all(r == reports[0] for r in reports))
            self.assertAlmostEqual(reports[0]['upper_arm']/reports[0]['forearm'], 1.22, delta=.01)
