from pathlib import Path
from tempfile import TemporaryDirectory
from struct import pack, pack_into
import io
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from ts4 import Package, GEOM, RLE2, geometry, diffuse, index
from examples.demo_package import vest, weave, package
from PIL import Image


class PackageTests(unittest.TestCase):
    def read(self, data):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'sample.package'
            path.write_bytes(data)
            return Package(path)

    def test_wrapped(self):
        p = self.read(package([(GEOM,vest()),(RLE2,weave(0xffff,0)),(RLE2,weave(0xf800,0))]))
        self.assertEqual(p.describe()['meshes'][0]['triangles'],960)
        v,f,u = p.mesh(0)
        self.assertEqual(v.shape,(539,3))
        self.assertAlmostEqual(v[0,1],-.13)
        self.assertEqual(u[0,1],0)
        self.assertEqual(p.image(1).getpixel((50,60)),(255,0,0,255))
        self.assertNotEqual(p.image(0).tobytes(),p.image(1).tobytes())

    def test_raw_short_offset(self):
        g = vest()[44:]
        buf = bytearray(96)+g
        pack_into('<4sII',buf,0,b'DBPF',2,1)
        pack_into('<3I',buf,36,1,len(buf),32)
        p = self.read(buf+pack('<8I',1,GEOM,0,0,12,96,len(g),len(g)))
        self.assertEqual(len(p.mesh(0)[1]),960)

    def test_recolor(self):
        p = self.read(package([(RLE2,weave(1,2))]))
        with self.assertRaisesRegex(ValueError,'Sin GEOM'):
            p.mesh(0)
        with self.assertRaises(ValueError):
            p.image(-1)

    def test_invalid(self):
        data = package([(GEOM,vest())])
        for bad in (data[:40],data[:-3],b'xxxx'+data[4:]):
            with self.assertRaises(ValueError):
                list(index(bad))
        pack_into('<I',data,len(data)-8,4)
        with self.assertRaises(ValueError):
            self.read(data).mesh(0)
        with self.assertRaises(ValueError):
            geometry(vest()[:-5])
        with self.assertRaises(ValueError):
            diffuse(weave(0,0)[:-2])

    def test_alpha_and_dds(self):
        data = pack('<8s4H5I2H',b'DXT5RLE2',8,4,1,0,36,40,44,48,50,4,5)
        im = diffuse(data+bytes(8)+bytes([120])+bytes(7))
        self.assertEqual([im.getpixel((i,0))[3] for i in (0,4)],[0,120])
        buf = io.BytesIO()
        Image.new('RGBA',(4,4),'red').save(buf,format='DDS')
        self.assertEqual(diffuse(buf.getvalue()).getpixel((0,0)),(255,0,0,255))
