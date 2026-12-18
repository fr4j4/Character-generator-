"""Basic face rig: the rest pose without the rig does not change, morph fields, presets and a real character."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import face
import face_clip
import lipsync
import geometry
from create import DEFAULT, PRESETS
from verify import verify


def digest(items):
    h = hashlib.sha256()
    for s, k, v, fs in items:
        h.update((s+'|'+k).encode())
        h.update(np.round(v, 4).astype('<f8').tobytes())
        for f in fs:
            h.update(np.ascontiguousarray(f, dtype='<i8').tobytes())
    return h.hexdigest()[:16]


def surfaces(preset='mateo', limit=30000, **changes):
    return list(geometry.surfaces({**DEFAULT, **PRESETS[preset], **changes}, limit))


class Neutral(unittest.TestCase):
    def test_none_is_unchanged(self):
        # Resúmenes calculados con el código de manos sin rig facial (misma geometría, mismas caras); cambian si cambia la forma de la mano (p. ej. el meñique).
        expected = {('mateo', 30000): '6ce03e1bad619b22', ('ana', 30000): '6bf980a83b16bcc4',
                    ('tomas', 80000): '2c31f7b1c5baaf6b'}
        for (preset, limit), value in expected.items():
            self.assertEqual(digest(surfaces(preset, limit, finish='classic')), value, preset)
        self.assertEqual(DEFAULT['face_rig'], 'none')
        self.assertEqual(geometry.FACE, {})

    def test_missing_key_equals_none(self):
        config = {**DEFAULT, **PRESETS['ana']}
        config.pop('face_rig')
        a = list(geometry.surfaces(config, 30000))
        b = surfaces('ana', 30000, face_rig='none')
        for (s, k, v, fs), (s2, k2, v2, fs2) in zip(a, b):
            self.assertEqual((s, k), (s2, k2))
            self.assertEqual(np.abs(v-v2).max() if v.size else 0, 0)

    def test_basic_only_touches_the_face(self):
        none, basic = surfaces('mateo'), surfaces('mateo', face_rig='basic')
        # The neck ends under the jaw (it does not show inside the open mouth); everything else is unchanged.
        rest = lambda items: [(s, k, v) for s, k, v, _ in items if not s.startswith(('01', '04'))]
        for (s, k, v), (s2, k2, v2) in zip(rest(none), rest(basic)):
            self.assertEqual((s, k), (s2, k2))
            np.testing.assert_array_equal(v, v2)
        neck = lambda items: next(v for s, k, v, _ in items if s.startswith('04'))
        self.assertLess(neck(basic)[:, 2].max(), 159)
        names = {(s, k) for s, k, _, _ in basic}-{(s, k) for s, k, _, _ in none}
        self.assertEqual(names, {('01 Rostro', k) for k in face.MOUTH_INNER})


class Basic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = surfaces('mateo', face_rig='basic')
        cls.face = json.loads(json.dumps(geometry.FACE))
        cls.none = surfaces('mateo')

    def test_bones_and_data(self):
        self.assertEqual(set(self.face['bones']), set(face.BONES))
        jaw, left, right = (np.array(self.face['bones'][n]) for n in ('Jaw', 'LeftEye', 'RightEye'))
        self.assertGreater(left[0, 0], 0)  # the character's left side is +x
        np.testing.assert_allclose(left[:, 0], -right[:, 0], atol=1e-6)
        self.assertGreater(left[1, 1], left[0, 1])  # the tail points forward
        self.assertLess(jaw[1, 2], jaw[0, 2])  # the chin sits below the joint
        skin = '01 Rostro|Piel'
        self.assertEqual(set(self.face['morphs'][skin]), set(face.MORPHS))
        self.assertTrue(all(m.split('|')[1] not in face.EYEBALL for m in self.face['morphs']))

    def test_mouth_hole_and_interior(self):
        faces = lambda items: sum(len(f) for s, k, v, fs in items if (s, k) == ('01 Rostro', 'Piel') for f in fs)
        # The full skin keeps its density and loses the faces under the lips.
        self.assertGreater(faces(self.items), 40000)
        self.assertGreater(faces(self.none)+60000, faces(self.items))
        # Nothing inside shows in front of the surface (y < front-.15).
        self.assertGreaterEqual(self.face['interior_margin'], .15)
        self.assertIn('01 Rostro|Boca', self.face['jaw'])
        self.assertIn('01 Rostro|Dientes', self.face['jaw'])
        self.assertTrue(self.face['equivalent']['01 Rostro|Piel'] < 20000)

    def test_jaw_weights(self):
        upper, lower = (np.array(self.face['jaw']['01 Rostro|'+k]) for k in ('Labio', 'Bermellón'))
        self.assertLessEqual(upper.max(), .5)
        self.assertGreaterEqual(lower.min(), .5)
        seam = face.seam(0.)
        # Lip centre: 0 above, almost 1 below (the lip drops slightly less than the teeth).
        mid = lambda k, dz: face.jaw_weights(k, np.array([[0., 9., seam+dz]]))[0]
        self.assertEqual(mid('Labio', .01), 0)
        self.assertGreater(mid('Bermellón', -.01), .85)
        # The mouth corners do not separate: same weight above and below, and the weight varies continuously.
        for s in (-1, 1):
            corner = np.array([[s*2.57, 8.5, face.seam(float(s))]])
            self.assertAlmostEqual(face.jaw_weights('Labio', corner)[0], face.jaw_weights('Bermellón', corner)[0], 6)
        ts = np.linspace(.78, 1, 30)
        for k in ('Labio', 'Bermellón'):
            w = face.jaw_weights(k, np.array([[2.57*t, 8.5, face.seam(t)] for t in ts]))
            self.assertLess(np.abs(np.diff(w)).max(), .05)
        self.assertEqual(face.split(.8), 0)
        # Upper edge of the opening: 0. Lower edge: 1. Back of the head: 0.
        # (a vertex of the full mesh can lie one cell, .11 cm, outside the trimmed band)
        edge = lambda t, sign: [2.57*t, 8., face.seam(t)+sign*(.6*face.lip_cover(t)[int(sign < 0)]+.11)]
        up = face.jaw_weights('Piel', np.array([edge(t, 1) for t in (-.5, 0., .3, .5)]))
        low = face.jaw_weights('Piel', np.array([edge(t, -1) for t in (-.5, 0., .3)]+[[0., 8., seam-3]]))
        self.assertLess(up.max(), .01)
        self.assertGreater(low.min(), .9)
        self.assertEqual(face.jaw_weights('Piel', np.array([[0., -6., seam-3]]))[0], 0)
        p = np.array([[0., 7., seam+.5], [0., 7., seam-.9]])
        np.testing.assert_array_equal(face.jaw_weights('Dientes', p), [0, 0])
        np.testing.assert_array_equal(face.jaw_weights('Dientes inferiores', p), [1, 1])
        np.testing.assert_array_equal(face.jaw_weights('Lengua', p), [1, 1])
        # The skin weight falls toward the jaw angle and grows from top to bottom.
        sides = face.jaw_weights('Piel', np.array([[4., 6., z] for z in (-4, -7, -9, -11)]))
        self.assertTrue(np.all(np.diff(sides) >= 0) and sides[0] == 0 and sides[-1] == 1)

    def test_fields_vanish_away_from_their_region(self):
        far = np.array([[0., 7., 8.], [6.5, 1., 3.], [0., 7., -14.], [-6., 4., 5.]])  # forehead, temple, chin
        mouth = np.array([[2.4, 8., -6.4], [0., 8.5, -6.7]])
        eyes = np.array([[3.1, 9., .1], [-3.1, 9., .1]])
        brow = np.array([[1.7, 8., 1.5], [4.3, 7., 1.5], [-1.7, 8., 1.5]])
        for name in face.MORPHS:
            if not name.startswith('brow'):self.assertLess(np.abs(face.field(name, far, 'Piel')).max(), 1e-3, name)
            else:self.assertLess(np.abs(face.field(name, far[[2]], 'Piel')).max(), 1e-3, name)
            self.assertEqual(np.abs(face.field(name, np.vstack((mouth, eyes, brow)), 'Esclerótica')).max(), 0)
            if name.startswith('mouth'):
                self.assertEqual(np.abs(face.field(name, mouth, 'Dientes')).max(), 0)
                self.assertEqual(np.abs(face.field(name, mouth, 'Boca')).max(), 0)
                lip = 'Bermellón' if any(k in name for k in ('LowerDown', 'ShrugLower', 'RollLower')) else 'Labio'
                self.assertGreater(np.abs(face.field(name, mouth, lip)).max(), 0, name)
                self.assertLess(np.abs(face.field(name, eyes, 'Piel')).max(), 1e-3)
            if name.startswith('eyeBlink'):
                self.assertEqual(np.abs(face.field(name, mouth, 'Piel')).max(), 0)
                self.assertLess(np.abs(face.field(name, brow, 'Piel')).max(), 1e-6)
        # A low brow (tail .9 cm above the eye centre) does not move when blinking.
        tail = np.array([[5.3, 7.9, .9], [4.6, 8.3, 1.]])
        self.assertEqual(np.abs(face.field('eyeBlinkLeft', tail, 'Cabello')).max(), 0)
        # Each side acts on its own eye and its own mouth corner (left = +x).
        blink = face.field('eyeBlinkLeft', np.array([[3.12, 8.3, .6], [-3.12, 8.3, .6]]), 'Piel')
        self.assertLess(blink[0, 2], -.3)
        self.assertEqual(blink[1, 2], 0)
        corner = face.field('mouthSmileLeft', np.array([[2.57, 8., face.seam(1.)], [-2.57, 8., face.seam(-1.)]]), 'Labio')
        self.assertGreater(corner[0, 2], .3)
        self.assertGreater(corner[0, 0], .2)
        self.assertLess(abs(corner[1, 2]), .02)
        self.assertLess(face.field('mouthFrownRight', np.array([[-2.57, 8., face.seam(-1.)]]), 'Labio')[0, 2], -.3)
        self.assertLess(face.field('mouthPucker', mouth, 'Labio')[0, 0], 0)
        self.assertGreater(face.field('browInnerUp', brow, 'Cabello')[0, 2], .3)
        self.assertLess(face.field('browDownRight', brow, 'Cabello')[2, 2], -.2)

    def test_blink_closes_between_the_contours(self):
        for e in (-1., 0., 1.):
            zu, zl = face.lids(np.array(e))
            p = np.array([[3.12+e, 8.3, float(zu)], [3.12+e, 8.3, float(zl)]])
            moved = p[:, 2]+face.field('eyeBlinkLeft', p, 'Piel')[:, 2]
            zm = zl+.12*(zu-zl)  # the upper margin drops .06 further and overlaps the lower one
            np.testing.assert_allclose(moved, [zm-.06, zm], atol=1e-9)


class Expressions(unittest.TestCase):
    def test_bundled_presets(self):
        presets = face.load_presets()
        self.assertEqual(list(presets)[:1], ['neutral'])
        self.assertTrue({'neutral', 'smile', 'sad', 'angry', 'surprised', 'blink', 'wink_left',
                         'wink_right', 'pucker', 'talk_a', 'talk_o'} <= set(presets))
        for name in presets:
            values, warnings = face.resolve(name, presets)
            self.assertEqual(warnings, [], name)
            self.assertEqual(list(values), list(face.RANGES))
        zero = face.resolve('neutral')[0]
        self.assertFalse(any(zero.values()))
        self.assertGreater(face.resolve('smile')[0]['mouthSmileLeft'], .5)
        self.assertEqual(face.resolve('wink_left')[0]['eyeBlinkRight'], 0)
        self.assertEqual(face.resolve('wink_left')[0]['eyeBlinkLeft'], 1)

    def test_gaze_moves_the_upper_lid(self):
        down, up = face.resolve({'eye_pitch': -8})[0], face.resolve({'eye_pitch': 8})[0]
        self.assertAlmostEqual(down['eyeBlinkLeft'], .2)
        self.assertAlmostEqual(up['eyeWideRight'], .16)
        self.assertEqual(face.resolve('neutral')[0]['eyeBlinkLeft'], 0)

    def test_face_skill_documents_every_morph_and_preset(self):
        doc = (ROOT/'skills/face/references/expresiones.md').read_text()
        for name in face.MORPHS:
            base = name[:-4] if name.endswith('Left') else name[:-5] if name.endswith('Right') else name
            self.assertIn(base, doc, name)
        for name in face.load_presets():
            self.assertIn('`'+name+'`', doc, name)
        skill = (ROOT/'skills/face/SKILL.md').read_text()
        self.assertTrue(skill.startswith('---\nname: character-face\n'))
        self.assertLess(len(skill.splitlines()), 150)

    def test_resolve_rules(self):
        presets = {'a': {'mouthSmileLeft': .8, 'jaw_open': 10}, 'b': {'base': 'a', 'jaw_open': 20},
                   'loop': {'base': 'loop'}}
        self.assertEqual(face.resolve({'base': 'b', 'strength': .5}, presets)[0]['jaw_open'], 10.)
        self.assertEqual(face.resolve({'base': 'b', 'strength': .5}, presets)[0]['mouthSmileLeft'], .4)
        values, warnings = face.resolve({'base': 'a', 'eye_yaw': 30, 'mouthPucker': -1, 'nope': 1, 'strength': 2}, presets)
        self.assertEqual((values['eye_yaw'], values['mouthPucker']), (12., 0.))
        self.assertEqual(len(warnings), 4, warnings)
        self.assertEqual(face.resolve('missing', presets)[1], ['Preset desconocido: missing'])
        self.assertTrue(face.resolve('loop', presets)[1])
        self.assertEqual(face.resolve({'base': 'a', 'mouthSmileLeft': 1/3}, presets), face.resolve({'base': 'a', 'mouthSmileLeft': 1/3}, presets))
        self.assertEqual(face.resolve({'mouthSmileLeft': 1/3}, presets)[0]['mouthSmileLeft'], .3333)

    def test_presets_can_be_overridden(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'mios.json'
            path.write_text(json.dumps({'smile': {'mouthSmileLeft': .1}, 'mio': {'base': 'smile', 'jaw_open': 5}}))
            presets = face.load_presets(path)
            self.assertEqual(face.resolve('smile', presets)[0]['mouthSmileLeft'], .1)
            self.assertEqual(face.resolve('mio', presets)[0]['jaw_open'], 5.)
            out = subprocess.check_output([sys.executable, '-B', str(ROOT/'scripts/face.py'), 'mio', '--presets', str(path)], text=True)
            self.assertEqual(json.loads(out)['values'], {'mouthSmileLeft': .1, 'jaw_open': 5.})
        out = subprocess.check_output([sys.executable, '-B', str(ROOT/'scripts/face.py'), 'smile', '--strength', '.5'], text=True)
        self.assertEqual(json.loads(out)['values']['mouthSmileLeft'], .35)


@unittest.skipUnless(shutil.which('bash'), 'requiere bash')
class Outputs(unittest.TestCase):
    def test_protect_existing_renders(self):
        for script, path in [('face_talk', 'modelo'), ('face_review', 'video')]:
            with self.subTest(script=script), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)/path
                folder.mkdir()
                original = folder/'anterior.txt'
                original.write_text('conservar')
                result = subprocess.run(['bash', str(ROOT/'tools'/f'{script}.sh'), tmp, 'voz', 'palabras'],
                                        capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('Ya existe', result.stderr)
                self.assertEqual(original.read_text(), 'conservar')


@unittest.skipUnless(shutil.which('blender'), 'requiere Blender en PATH')
class Character(unittest.TestCase):
    def check_godot(self, glb, bones, shapes, *args):
        if not shutil.which('godot'):
            return
        (glb.parent/'project.godot').write_text('config_version=5\n')
        result = subprocess.run(['godot', '--headless', '--path', str(glb.parent), '--script',
                                 str(ROOT/'scripts/check_godot.gd'), '--', str(glb), '--portrait', *args],
                                check=True, capture_output=True, text=True, timeout=60)
        self.assertIn(f'{bones} bones, {shapes} facial shapes', result.stdout)

    def inspect_face(self, blend):
        out = subprocess.run(['blender', '-b', str(blend), '--disable-autoexec', '--python-exit-code', '1',
                              '-P', str(ROOT/'tests/check_face.py')], check=True, capture_output=True, text=True)
        return json.loads(out.stdout.split('FACECHECK ')[1].splitlines()[0])

    def test_low_detail_blink_with_phone_and_hand_clip(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, '-B', str(ROOT/'scripts/create.py'), '--out', tmp, '--preset', 'tomas',
                            '--triangles', '18000', '--samples', '2', '--face-rig', 'basic', '--smartphone', 'pro',
                            '--phone-action', 'browse', '--poses', str(ROOT/'examples/Manos/showcase.json')],
                           check=True, capture_output=True)
            info = self.inspect_face(next(Path(tmp).glob('*.blend')))
            original = next(Path(tmp).glob('*.glb'))
            self.check_godot(original, 56, 31)
            track = dict(fps=48, frames=lipsync.track([dict(text='Mapa.', start=.1, end=.6)], fps=48))
            animated = Path(tmp)/'animado.glb'
            data = face_clip.bake(original.read_bytes(), track)
            animated.write_bytes(data)
            self.check_godot(animated, 56, 31, '--speech', '--demo')
            with self.assertRaisesRegex(ValueError, 'ya tiene'):
                face_clip.bake(data, track)
            with self.assertRaises(ValueError):
                face_clip.bake(original.read_bytes(), dict(fps=0, frames=[]))
        self.assertGreaterEqual(info['closed_checked'], 4)
        self.assertEqual(info['eyes_visible_when_closed'], {})
        self.assertEqual(info['eyes_poking'], [])

    def test_basic_character(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, '-B', str(ROOT/'scripts/create.py'), '--out', tmp, '--triangles', '30000',
                            '--face-rig', 'basic', '--samples', '2'], check=True, capture_output=True)
            report = json.loads(next(Path(tmp).glob('*-control.json')).read_text())[0]
            self.assertEqual(len(report['hierarchy']), 56)
            self.assertEqual(report['face']['bones'], list(face.BONES))
            self.assertEqual(report['face']['morphs'], list(face.MORPHS))
            glb = next(Path(tmp).glob('*.glb'))
            self.assertEqual(len(verify(glb, 30000, False, None, 'medium')['hierarchy']), 56)
            self.check_godot(glb, 56, 31)
            blend = next(Path(tmp).glob('*.blend'))
            info = self.inspect_face(blend)
        self.assertEqual(info['bones'], 56)
        self.assertEqual(info['parents'], dict.fromkeys(face.BONES, 'Head'))
        self.assertEqual(info['morphs'], list(face.MORPHS))
        self.assertGreater(info['jaw_vertices'], 100)
        self.assertEqual(info['jaw_max'], 1.)
        self.assertEqual(info['lip_groups'], {'Labio': ['Head', 'Jaw'], 'Bermellón': ['Head', 'Jaw']})
        self.assertIn(info['open_centre_hit'].split(' · ')[1], face.MOUTH_INNER)  # open mouth: the interior shows
        self.assertIn(info['closed_centre_hit'].split(' · ')[1], ('Labio', 'Bermellón'))  # closed: lips
        self.assertTrue(info['has_interior'])
        self.assertGreater(info['mouth_boundary_edges'], 10)  # the mouth is open in the skin
        self.assertEqual(info['interior_covered'], 1.)  # closed: nothing inside shows
        self.assertEqual((info['eyes_covered_blink_jaw18'], info['eyes_poking']), (1., []))
        # Every expression with a closed eye covers it fully, seen from the front, the side, above and below.
        self.assertGreaterEqual(info['closed_checked'], 4)
        self.assertEqual(info['eyes_visible_when_closed'], {})

    def test_default_character_keeps_53_bones(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, '-B', str(ROOT/'scripts/create.py'), '--out', tmp, '--triangles', '10000', '--samples', '2'],
                           check=True, capture_output=True)
            report = json.loads(next(Path(tmp).glob('*-control.json')).read_text())[0]
            glb = next(Path(tmp).glob('*.glb'))
            self.check_godot(glb, 53, 0)
            with self.assertRaisesRegex(ValueError, 'face-rig'):
                face_clip.bake(glb.read_bytes(), dict(fps=24, frames=lipsync.track([], duration=.1)))
        self.assertEqual(len(report['hierarchy']), 53)
        self.assertEqual(report['face'], {'rig': 'none', 'bones': [], 'morphs': []})


if __name__ == '__main__':
    unittest.main()
