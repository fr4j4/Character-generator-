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
                for section,mirror in [('ACC/bag/RightHand/tote',[1,1,1]),
                                       ('ACC/phone/LeftHand/mobile',[-1,1,1])]:
                    shift = morph(section,points,cfg)-morph(section,points,reference)
                    np.testing.assert_allclose(shift,np.tile(raw[0]*(factor*size-1)*mirror,(3,1)))

    def test_build_preserves_head_reach_and_props(self):
        for preset in PRESETS.values():
            values = []
            for build in (.85, 1.17):
                cfg = {**DEFAULT, **preset, 'build': build}
                sh, el, wr = arms(cfg)
                face = morph('01 Rostro', np.array([[4.,10.,164.]]), cfg)
                bag = morph('ACC/bag/RightHand/tote', np.array([[-49.,6.4,84.4]]), cfg)
                phone = morph('ACC/phone/LeftHand/mobile', np.array([[46.94,7.5,80.63]]), cfg)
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
