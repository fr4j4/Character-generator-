"""Contract for the controls used by presets, saved JSON and the CLI."""
from collections import Counter
from pathlib import Path
from unittest import TestCase
import argparse
import json
import subprocess
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from anatomy import arms, legs, fit_arm, PALM
from controls import CONTROLS, validate
from create import DEFAULT, PRESETS, recipe
from features import ear_points, ear_offset, deform


class Controls(TestCase):
    def test_registry(self):
        self.assertEqual(Counter(c.level for c in CONTROLS.values()),
                         {'Cuerpo':24, 'Rostro':36, 'Detalle':40, 'Mano':8})
        for preset in PRESETS.values():
            validate(dict(DEFAULT, **preset))
        lines = subprocess.check_output([sys.executable, '-B', str(ROOT/'scripts/create.py'),
                                         '--list-controls'], text=True).splitlines()
        self.assertEqual([line.split()[1] for line in lines],
                         ['--'+k.replace('_','-') for k in CONTROLS])

    def test_limits(self):
        for k,c in CONTROLS.items():
            for value in [c.low, c.high]:
                validate({**DEFAULT,k:value})
            for invalid in [c.low-1, c.high+1, True, None, float('nan'), '1.0']:
                with self.assertRaises(ValueError, msg=k):
                    validate({**DEFAULT,k:invalid})

    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'base.json'
            path.write_text(json.dumps({'name':'Pasajero','sex':'male','waist':1.06}))
            args = argparse.Namespace(preset='mateo',base=path,accessories=None,**dict.fromkeys(DEFAULT))
            cfg = recipe(args)
            self.assertEqual(cfg,dict(DEFAULT,name='Pasajero',waist=1.06))
            changed = {**cfg, **{k:c.high for k,c in CONTROLS.items()}}
            path.write_text(json.dumps(changed))
            args.tip_width = .99
            self.assertEqual(recipe(args),dict(changed,tip_width=.99))

    def test_joints_and_accessories(self):
        for preset in PRESETS.values():
            base = dict(DEFAULT, **preset)
            for attr in ['low','high']:
                config = {**base, **{k:getattr(c,attr) for k,c in CONTROLS.items()}}
                np.testing.assert_allclose(np.diff(arms(config),axis=0),np.diff(arms(base),axis=0))
                np.testing.assert_allclose(legs(config,1)*[-1,1,1],legs(config,-1))
                self.assertTrue(np.isfinite(fit_arm(PALM,config)).all())
                for side in [-1,1]:
                    p = np.array([[-1+side*7.53,3.72,163.91]])
                    expected = (ear_points(p,config)-p)[0]*[config['face'],1,1]
                    np.testing.assert_allclose(ear_offset(side,config),expected)

    def test_neutral_field_and_balanced_features(self):
        pts = np.array([[2.,12.,167.],[.3,12.,163.6],[3.,10.,160.],[-.9,11.,157.]])
        mirror = np.array([-1,1,1])
        other = pts*mirror- [2,0,0]
        np.testing.assert_array_equal(deform(pts,DEFAULT),pts)
        for attr in ['low','high']:
            config = {**DEFAULT, **{k:getattr(c,attr) for k,c in CONTROLS.items()}}
            # The source lip seam rises slightly on one side. Exclude controls
            # defined relative to it and the explicit asymmetric mouth tilt.
            config['upper_lip']=config['lower_lip']=1.
            config['mouth_tilt']=1.
            np.testing.assert_allclose(deform(pts,config)*mirror-[2,0,0],deform(other,config))
