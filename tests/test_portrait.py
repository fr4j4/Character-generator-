"""Color stays on the mesh under animation, across seeds and across scales."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from portrait import pigment


class Complexion(unittest.TestCase):
    def test_local_tone(self):
        eye = np.array([.03, -.1, 1.55])
        xyz = eye + .03*np.array([[.27, .1, -.76], [-1., .1, 1.], [0., .1, .15]])
        for skin in ([.22, .075, .041], [.68, .32, .21]):
            colors = pigment('Piel', xyz, skin, eye, 1.49, 5)
            np.testing.assert_allclose(colors, pigment('Piel', xyz*.88, skin, eye*.88, 1.49*.88, 5))
            self.assertGreater(colors[0, 0]/colors[0, 1], colors[1, 0]/colors[1, 1])
            self.assertLess(colors[2].mean(), colors[1].mean())

    def test_stable_and_in_range(self):
        eye = np.array([.03, -.1, 1.55])
        xyz = np.tile(eye, (80, 1))
        for key in ('Piel', 'Cabello', 'Barba', 'Labio', 'Esclerótica', 'Avellana'):
            def sample():
                return pigment(key, xyz, [1., .42, .0], eye, 1.49, 22)
            c = sample()
            self.assertTrue(((0 <= c) & (c <= 1)).all())
            np.testing.assert_array_equal(c, sample())
