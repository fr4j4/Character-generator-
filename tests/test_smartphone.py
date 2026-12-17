import argparse
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import create
from grip import phone_pose
from smartphone import MODELS, atlas_patch


def recipe(**options):
    args = dict(base=None, preset='ana', accessories=None, sex=None, beard=None, phone=None)
    return create.recipe(argparse.Namespace(**{**args, **options}))


class SmartphoneTests(unittest.TestCase):
    def test_models(self):
        self.assertNotIn('smartphone',recipe())
        self.assertEqual(recipe(phone=True)['smartphone'],'standard')
        for name in MODELS:
            self.assertTrue(recipe(smartphone=name)['phone'])
        for bad in [dict(smartphone='bad'),dict(case_color='zzzzzz'),dict(phone=False,smartphone='pro')]:
            with self.assertRaises(ValueError):
                recipe(**bad)

    def test_base(self):
        cfg=recipe(smartphone='compact',case_color='#abc123')
        self.assertEqual(cfg['case_color'],'abc123')
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'base.json'
            path.write_text(json.dumps(cfg))
            self.assertEqual(recipe(base=path),cfg)
            self.assertNotIn('case_color',recipe(base=path,phone=False))

    def test_distinct_sides(self):
        import geometry
        cfg=recipe(smartphone='pro')
        parts=[(k,v,[p for batch in fs for p in batch]) for s,k,v,fs in
               geometry.surfaces(cfg,15000) if s.startswith('ACC/phone/')]
        image,v,f,uv=atlas_patch(parts,geometry.mats,cfg,256)
        self.assertEqual(len(f)*2,12)
        self.assertTrue(uv[:4,0].max()<uv[4:8,0].min())
        self.assertFalse(np.array_equal(np.array(image)[:,:128],np.array(image)[:,128:]))
        center,axes=phone_pose(cfg)
        local=(np.asarray(v)-center)@axes
        np.testing.assert_allclose(local[:4,1],-.52)
        np.testing.assert_allclose(local[4:8,1],.52)
