"""Regression checks for recipes and the continuous face deformation."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from create import DEFAULT, PRESETS, recipe
from faces import PROFILES, sculpt
from shape import morph


def config(preset='mateo', base=None, **overrides):
    flags = dict.fromkeys(DEFAULT)
    flags.update(overrides)
    return recipe(argparse.Namespace(preset=preset, base=base, accessories=None, **flags))


class Faces(unittest.TestCase):
    def test_templates(self):
        for sex in ('female', 'male'):
            shapes = [config(n)['face_shape'] for n in PRESETS if config(n)['sex'] == sex]
            self.assertCountEqual(shapes, PROFILES)
            variants = []
            for shape in shapes:
                points = np.array([[6., 3., 162.], [5., 3., 159.], [2., 12., 167.],
                                   [1., 12., 160.3], [0., 12., 163.6]])
                cfg = config(sex=sex, face_shape=shape)
                moved = morph('01 Rostro', points, cfg)
                variants.append(tuple(moved.round(3).flatten()))
                for layer in ['02 Barba y bigote', '03 Cabello', 'ACC/cap/Head/crown', 'ACC/jewelry/Head/ear1']:
                    np.testing.assert_allclose(morph(layer, points, cfg), moved)
            self.assertEqual(len(set(variants)), len(PROFILES))

    def test_female_contour(self):
        for name in ('ana', 'sofia'):
            cfg = config(name)
            # Bilateral design landmarks prior to recentering on X=0.
            points = np.array([[5.3, 3., 162.5], [-7.3, 3., 162.5], [-1., 3., 178.65], [-1., 9., 155.2]])
            out = sculpt(points, cfg)
            gain = np.ptp(out[:2, 0])/np.ptp(points[:2, 0])
            self.assertTrue(1.05 < gain < 1.08, (name,gain))
            self.assertAlmostEqual(out[0,0]+out[1,0], -2)
            np.testing.assert_allclose(out[2:,2], points[2:,2], atol=1e-6)

    def test_identity_round_trip(self):
        origin = config('ines', eye_spacing=1.03, cheeks=.98, mouth=1.04)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'base.json'
            path.write_text(json.dumps(origin))
            updated = config(base=path, shirt='123456', triangles=[10000, 70000])
            self.assertEqual(updated, dict(origin, shirt='123456', triangles=[70000, 10000]))
            self.assertEqual(config(base=path,face_shape='heart'), dict(origin,face_shape='heart'))
            path.write_text(json.dumps({'name':'Vieja','sex':'female'}))
            self.assertEqual(config(base=path)['face_shape'], 'oval')
            path.write_text(json.dumps({'face_shape':'wrong'}))
            with self.assertRaises(ValueError):
                config(base=path)

    def test_knobs(self):
        probes = [('cheeks', 1.06, [5.7, 6., 162.6]), ('mouth', 1.1, [1., 12., 160.3]),
                  ('eye_spacing', 1.06, [2.1, 12., 167.])]
        for key, val, point in probes:
            with self.subTest(key=key):
                pts = np.array([point])
                self.assertGreater(sculpt(pts, config(**{key:val}))[0,0], pts[0,0])
                with self.assertRaises(ValueError):
                    config(**{key:val+.01})
