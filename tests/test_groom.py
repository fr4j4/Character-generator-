import sys
import tempfile
import unittest
from pathlib import Path
from PIL import Image
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from create import DEFAULT, PRESETS
import geometry
import groom


class Hair(unittest.TestCase):
    def test_uvs_cost_and_expression(self):
        for cap in (10000, 30000, 105000):
            items = list(geometry.surfaces(dict(DEFAULT, face_rig='basic'), cap))
            self.assertEqual(set(groom.UV), {'Cejas', 'Vello de barba', 'Hebras'})
            cost = 0
            for s, k, v, batches in items:
                if k in groom.UV:
                    uv = np.array(groom.UV[k])
                    self.assertEqual(uv.shape, (len(v), 2))
                    self.assertTrue(((uv >= 0) & (uv <= 1)).all())
                    cost += sum(2*len(block) for block in batches)
            self.assertLess(cost, cap*.18)
            fields = geometry.FACE['morphs']
            self.assertIn('browInnerUp', fields['01 Rostro|Cejas'])
            self.assertIn('eyeBlinkRight', fields['01 Rostro|Pestañas'])

    def test_preset_and_no_stale_maps(self):
        cfg = dict(DEFAULT, **PRESETS['ana'])
        list(geometry.surfaces(cfg, 10000))
        self.assertNotIn('Vello de barba', groom.UV)
        list(geometry.surfaces(dict(cfg, cut='bald'), 10000))
        self.assertEqual(set(groom.UV), {'Cejas'})
        list(geometry.surfaces(dict(cfg, finish='classic'), 10000))
        self.assertFalse(groom.UV)

    def test_alpha_and_repeatability(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'vello.png'
            groom.paint(DEFAULT, 10000, path)
            with Image.open(path) as im:
                alpha = np.array(im)[:, :, 3]
            self.assertEqual(alpha.shape, (512,512))
            self.assertGreater(alpha[62:136,50:320].mean(), alpha[3:22,50:320].mean()*2)
            first = path.read_bytes()
            groom.paint(DEFAULT, 10000, path)
            self.assertEqual(first, path.read_bytes())
