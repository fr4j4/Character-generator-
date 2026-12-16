"""Run with python -m unittest discover -s tests from the project root."""
import argparse
import json
from pathlib import Path
import sys
import unittest
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import create
from options import ITEMS, level, selected
from verify import verify

def params(**changes):
    defaults = dict(base=None, preset='mateo', accessories=None)
    defaults.update({key: None for key in create.DEFAULT})
    defaults.update(changes)
    return create.recipe(argparse.Namespace(**defaults))

class Recipes(unittest.TestCase):
    def test_legacy(self):
        base = ROOT / 'examples/Mateo/Mateo-Rig-receta.json'
        cfg = params(base=base)
        self.assertEqual(cfg['sex'], 'male')
        self.assertEqual(selected(cfg), ['watch'])
        self.assertEqual(cfg['detail'], 'auto')

    def test_explicit_selection_and_edits(self):
        cfg = params(sex='female', accessories=['phone', 'bag', 'cap'])
        self.assertFalse(cfg['beard'])
        self.assertEqual(selected(cfg), ['cap', 'bag', 'phone'])
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)/'character.json'
            base.write_text(json.dumps(cfg))
            updated = params(base=base, bag=False, jewelry=True)
            self.assertEqual(updated, dict(cfg, bag=False, jewelry=True))
            self.assertEqual(selected(params(base=base, accessories=['none'])), [])

    def test_presets_and_levels(self):
        for preset in ('mateo','leo','tomas','ana','sofia'):
            cfg=params(preset=preset, accessories=list(ITEMS))
            self.assertEqual(selected(cfg),list(ITEMS))
            self.assertEqual([level(cfg,c) for c in (10000,29999,30000,99999,100000)],
                             ['low','low','medium','medium','high'])
        self.assertEqual(level(params(detail='high'),30000),'high')
        self.assertEqual(level(params(detail='low'),180000),'low')

    def test_watch_wrap(self):
        import numpy as np
        import geometry
        from atlas import watch_patch
        for sex in ['male','female']:
            for hand_size,medium in [(.92,False),(1.08,True)]:
                cfg=params(sex=sex,hand_size=hand_size,watch=True)
                parts=[(k,v,[p for f in faces for p in f])
                       for section,k,v,faces in geometry.surfaces(cfg,15000)
                       if section.startswith('ACC/watch/')]
                image,verts,faces,uv=watch_patch(parts,geometry.mats,cfg,medium,512)
                n=len(faces)
                self.assertLessEqual(2*n,80)
                np.testing.assert_allclose(np.array(verts)[[0,n+1]],np.array(verts)[[n,-1]])
                np.testing.assert_allclose(uv[[0,n]],[[0,0],[1,0]])
                self.assertEqual(np.asarray(image)[256,:,3].min(),255)

    def test_sample_glbs(self):
        folder = ROOT/'examples/Accesorios'
        cfg = params(base=folder/'Ana-receta.json')
        hierarchy=None
        for limit in cfg['triangles']:
            report=verify(folder/f'Ana-{limit}.glb',limit,True,selected(cfg),level(cfg,limit))
            if hierarchy is not None:self.assertEqual(hierarchy,report['hierarchy'])
            hierarchy=report['hierarchy']
            self.assertEqual(len(hierarchy),53)
            self.assertEqual(len(report['accessories']),7)

if __name__=='__main__':
    unittest.main()
