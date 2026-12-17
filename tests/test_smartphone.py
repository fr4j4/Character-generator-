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

    def test_actions(self):
        self.assertNotIn('phone_action',recipe(phone=True))
        self.assertNotIn('phone_action',recipe(demo=True))
        self.assertEqual(recipe(phone=True,demo=True)['phone_action'],'browse')
        self.assertEqual(recipe(phone_action='read')['smartphone'],'standard')
        self.assertEqual(recipe(phone_action='hold',demo=True)['phone_action'],'hold')
        self.assertEqual(recipe(phone=True,bag=True,demo=True)['phone_action'],'read')
        for bad in [dict(bag=True,phone_action='browse'),dict(phone=False,phone_action='read'),
                    dict(phone_action='other')]:
            with self.assertRaises(ValueError):
                recipe(**bad)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'base.json'
            cfg = recipe(phone_action='browse')
            path.write_text(json.dumps(cfg))
            self.assertEqual(recipe(base=path),cfg)
            self.assertEqual(recipe(base=path,bag=True)['phone_action'],'read')
            self.assertNotIn('phone_action',recipe(base=path,phone=False))

    def test_screen_path(self):
        from mobile_motion import interaction
        x,z,gap = np.array([interaction(f) for f in range(146)]).T
        self.assertTrue(np.all(np.diff(z[65:79]) < 0))
        self.assertAlmostEqual(z[65]-z[78],3.25)
        self.assertTrue(np.all(np.abs(x[65:99]) < 1))
        self.assertTrue(np.all(gap[65:79] == 0))
        self.assertTrue(np.all(gap[96:99] == 0))
        self.assertTrue(gap[88] > 1 and gap[104] > 1)

    def test_two_link_fk(self):
        from mobile_motion import arm_pose, turn, Z
        from anatomy import arms
        for sex in ('female','male'):
            sh,el,wr = arms(recipe(sex=sex))
            bones = {'Right'+key:(pt,None,None) for key,pt in zip(
                     ('UpperArm','LowerArm','Hand'),(sh,el,wr))}
            goal = np.array([-6.,22.,132.])
            hand = turn(Z,25)
            result = arm_pose(bones,'Right',goal,hand,np.array([-.56,-.03,-1.]))
            upper = result['RightUpperArm']
            lower = upper@result['RightLowerArm']
            np.testing.assert_allclose(sh+upper@(el-sh)+lower@(wr-el),goal)
            np.testing.assert_allclose(lower@result['RightHand'],hand,atol=1e-8)
