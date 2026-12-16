"""Recipe and surface regression tests. No Blender process required."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from create import DEFAULT, recipe
from geometry import surfaces
from options import GARMENTS, OUTFITS, SKIRTS


def resolve(**values):
    args = dict.fromkeys(DEFAULT)
    args.update(preset='mateo', accessories=None, base=None)
    args.update(values)
    return recipe(argparse.Namespace(**args))


def signature(mesh, prefixes):
    digest = hashlib.sha256()
    for (name, _), points in mesh.items():
        if name.startswith(prefixes):
            digest.update(points.round(4).tobytes())
    return digest.digest()


class Clothing(unittest.TestCase):
    def test_compatibility(self):
        old = resolve(base=ROOT/'examples/Mateo/Mateo-Rig-receta.json')
        self.assertEqual(tuple(old[k] for k in GARMENTS), ('tee', 'chinos', 'overshirt'))
        self.assertEqual(resolve(top='shirt')['outer'], 'none')
        self.assertEqual(resolve(top='tee',outer='coat')['outer'], 'coat')

    def test_recipe(self):
        current = resolve(preset='ana',outfit='winter',bottom='pleated',shirt='203040')
        self.assertEqual((current['top'],current['bottom'],current['outer'],current['shirt']),
                         ('turtleneck','pleated','coat','203040'))
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder)/'base.json'
            file.write_text(json.dumps(current))
            self.assertEqual(resolve(base=file,top='tee'),dict(current,top='tee'))
            for key in GARMENTS:
                file.write_text(json.dumps({key:'invalid'}))
                with self.assertRaisesRegex(ValueError,key):
                    resolve(base=file)

    def test_pleated_hem_at_small_budgets(self):
        cfg = resolve(preset='elena', outfit='college')
        for limit in (10000,15000,30000):
            with self.subTest(limit=limit):
                v,faces = next((v,f) for s,k,v,f in surfaces(cfg,limit)
                               if s=='07 Falda' and k=='Chino')
                # The first patch is the cloth, followed by the belt loops.
                self.assertEqual(faces[0].shape,(64*8,4))
                hem = v[v[:,2]<58]
                self.assertEqual(len(hem),64)
                # The radii alternate between outward folds and valleys.
                radii = np.linalg.norm(hem[:,:2],axis=1)
                self.assertTrue(np.all(radii[::4]>radii[2::4]))
                self.assertTrue(np.all(radii[::4]>np.roll(radii[2::4],1)))

    def test_shapes_and_identity(self):
        silhouettes = set()
        faces = set()
        for outfit in OUTFITS:
            cfg = resolve(outfit=outfit)
            # Equal colours ensure changes to a palette cannot pass this test.
            cfg.update(tee='888888',shirt='888888',pants='888888')
            mesh = {(s,k):v for s,k,v,_ in surfaces(cfg,15000)}
            faces.add(signature(mesh,('01','02','03')))
            silhouettes.add(signature(mesh,('05','06','07','09')))
            self.assertEqual(('07 Falda','Chino') in mesh,cfg['bottom'] in SKIRTS)
            for side in 'LR':
                self.assertEqual(('07 Pierna '+side,'Piel') in mesh,
                                 cfg['bottom'] in (*SKIRTS,'shorts'))
                self.assertEqual(('09 Mangas '+side,'Piel') in mesh,
                                 cfg['top']=='tee' and cfg['outer']=='none')
        self.assertEqual(len(faces),1)
        self.assertEqual(len(silhouettes),len(OUTFITS))


def audit():
    """Check the complete rest-shape matrix separately from the short suite."""
    for preset in ['ana','mateo']:
        signatures = set()
        for values in itertools.product(*GARMENTS.values()):
            cfg = resolve(preset=preset,**dict(zip(GARMENTS,values)))
            mesh = {}
            for s,k,v,faces in surfaces(cfg,15000):
                if not s.startswith(('05','06','07','09')):
                    continue
                if not len(v) or not np.isfinite(v).all():
                    raise ValueError((preset,values,s,k))
                for f in faces:
                    if f.min()<0 or f.max()>=len(v):
                        raise ValueError((preset,values,s,k,'index'))
                mesh[s,k]=v
            key=signature(mesh,('05','06','07','09'))
            if key in signatures:
                raise ValueError((preset,values,'repeated geometry'))
            signatures.add(key)
        print(preset,len(signatures),'geometrías distintas',flush=True)


if __name__=='__main__':
    audit()
