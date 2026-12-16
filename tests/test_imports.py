"""Exercise the CLI staging boundary without requiring Blender."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import assets
import create
from examples.demo_package import package, vest, weave
from ts4 import GEOM, RLE2


class ImportTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.file = self.root/'vest.package'
        self.file.write_bytes(package([(GEOM,vest()),(GEOM,vest()),(RLE2,weave(0,1)),
                                       (RLE2,weave(0xf800,1))]))
        self.base = dict(file=self.file.name,slot='vest')

    def test_manifest_roundtrip(self):
        manifest = self.root/'items.json'
        manifest.write_text(json.dumps([dict(self.base,swatch=1,commercial=False)]))
        out = self.root/'out'
        out.mkdir()
        args = argparse.Namespace(preset='ana',base=None,assets=manifest,accessories=None,
                                  sex=None,beard=None)
        c = create.recipe(args)
        self.assertEqual(c['outer'],'none')
        saved = assets.portable(c,out)
        self.assertFalse(Path(saved['assets'][0]['file']).is_absolute())
        args.assets = None
        args.base = out/'recipe.json'
        args.base.write_text(json.dumps(saved))
        self.assertEqual(c,create.recipe(args))
        self.file.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'Cambió'):
            create.recipe(args)

    def test_split_mesh(self):
        items = assets.resolve([dict(self.base,swatch=1,mesh=[1,0])],self.root)
        assets.stage(items,self.root)
        job = json.loads((self.root/'jobs.json').read_text())[0]
        self.assertEqual(len(job['geometry']),2)
        with Image.open(self.root/job['map']) as im:
            self.assertEqual(im.getpixel((41,61)),(255,0,0,255))
        self.assertIsNone(job['commercial'])

    def test_recolor(self):
        (self.root/'base.simgeom').write_bytes(vest())
        items = assets.resolve([dict(file='base.simgeom',slot='vest',texture=self.file.name,
                                     swatch=0)],self.root)
        assets.stage(items,self.root)
        self.assertTrue((self.root/'color-0.png').exists())
        self.assertIn('texture_sha256',items[0])

    def test_invalid_input(self):
        for override in [dict(swatch=-1),dict(mesh=[0,0]),dict(scale=[1,0,1]),
                         dict(scale=[1,float('nan'),1]),dict(color='123456',swatch=0),
                         dict(slot='unknown'),dict(commercial='yes'),dict(texure='missing')]:
            with self.subTest(override=override), self.assertRaises(ValueError):
                assets.resolve([{**self.base,**override}],self.root)
        with self.assertRaises(ValueError):
            assets.resolve([self.base,self.base],self.root)
        with self.assertRaises(ValueError):
            assets.resolve([self.base,dict(self.base,slot='coat')],self.root)
