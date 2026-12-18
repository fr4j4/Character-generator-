import sys
import unittest
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import dermis
from create import DEFAULT
from geometry import surfaces


class Skin(unittest.TestCase):
    def test_maps_in_tangent_space(self):
        size = 384
        normal, surface = dermis.maps(22, size)
        self.assertEqual(normal.shape, (size,size,3))
        self.assertEqual(normal.dtype, np.uint8)
        length = np.linalg.norm(normal.astype(float)/127.5-1, axis=2)
        np.testing.assert_allclose(length, 1., atol=.008)
        self.assertGreater(normal[:, :, 0].std(), 5)
        self.assertGreater(normal[-13:, :, 0].std(), 4)
        self.assertFalse(surface[:,:,2].any())
        def mean(x,z,channel):
            u,v = int((.5+x/6.8)*size),int((.5-z/8.4)*size)
            return surface[v-6:v+6,u-6:u+6,channel].mean()
        self.assertGreater(mean(1.2,-.96,1),mean(0,-.6,1)+25)
        self.assertGreater(mean(2.5,-.28,0),mean(0,1.,0)+25)
        np.testing.assert_array_equal(normal,dermis.maps(22,size)[0])

    def test_neck_and_lids(self):
        def parts(finish):
            return {k if s.startswith('01') else s:v for s,k,v,_ in
                    surfaces(dict(DEFAULT, finish=finish, face_rig='basic'),30000)}
        a,b = parts('classic'),parts('natural')
        self.assertIn('Menisco', b)
        self.assertNotIn('Menisco', a)
        delta = b['04 Cuello']-a['04 Cuello']
        self.assertGreater(abs(delta).max(), .20)
        self.assertLess(abs(delta).max(), .65)
        self.assertEqual(abs(delta[:,2]).max(), 0.)
        dz = b['Labio'][:,2]-a['Labio'][:,2]
        self.assertGreater(dz.max(),.02)
        self.assertLess(dz.min(),-.02)
        self.assertLess(abs(dz).max(),.1)
