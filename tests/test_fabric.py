"""Recipe validation does not depend on Blender or a NeDO installation."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import create
import fabric


def recipe(**kw):
    options = dict(preset='ana', base=None, sex=None, beard=None, accessories=None, outfit='knit')
    options.update(kw)
    return create.recipe(argparse.Namespace(**options))


class FabricTests(unittest.TestCase):
    def test_optional(self):
        self.assertNotIn('nedo', recipe())
        self.assertEqual(recipe(nedo='skirt')['nedo'],dict(slot='skirt',fabric='cotton',frames=16))
        self.assertEqual(recipe(nedo='coat',outfit='winter')['nedo']['fabric'],'canvas')

    def test_invalid(self):
        for values in [dict(nedo='coat'),dict(nedo='top'),dict(nedo='vest'),dict(nedo='hair'),
                       dict(fabric='silk'),dict(nedo='skirt',settle=0),dict(nedo='skirt',settle=121),
                       dict(nedo='skirt',fabric='unknown'),dict(nedo='off',settle=10)]:
            with self.subTest(values=values),self.assertRaises(ValueError):
                recipe(**values)

    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)/'base.json'
            cfg = recipe(nedo='skirt',fabric='silk',settle=9)
            base.write_text(json.dumps(cfg))
            self.assertEqual(cfg,recipe(base=base))
            self.assertNotIn('nedo',recipe(base=base,nedo='off'))
            self.assertEqual(recipe(base=base,fabric='denim')['nedo']['frames'],9)
            cfg['nedo']['root'] = '/untrusted'
            base.write_text(json.dumps(cfg))
            with self.assertRaises(ValueError):
                recipe(base=base)

    def test_local_source(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{},clear=True):
            with self.assertRaises(ValueError):
                fabric.addon_root(None)
            with self.assertRaises(ValueError):
                fabric.addon_root(tmp)
            package = Path(tmp)/'nedo_sim'
            (package/'bridge').mkdir(parents=True)
            (package/'__init__.py').touch()
            (package/'bridge/session.py').touch()
            os.environ['NEDO_ROOT'] = str(package)
            self.assertEqual(fabric.addon_root(None),str(Path(tmp).resolve()))

    def test_dress_is_not_a_skirt(self):
        with self.assertRaises(ValueError):
            fabric.configure(dict(assets=[dict(slot='dress')],bottom='skirt',outer='none',top='tee'),
                             argparse.Namespace(nedo='skirt'))
