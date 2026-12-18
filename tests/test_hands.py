"""Hand poses: presets, layers, anatomical limits, couplings and clip files."""
from pathlib import Path
from unittest import TestCase, skipUnless
import json
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import hand as H

# Skin overlap added by a pose over the rest pose, in mm. Finger pads and the
# palm compress a little on contact; bone against bone never.
OVERLAP_MM = {'finger': 3., 'thumb': 6., 'palm': 4.}  # a fist presses the thumb pad onto the fingers


def overlap_kind(pair):
    a, b = pair.split('-')
    return 'palm' if b == 'palm' else 'thumb' if a == 'thumb' else 'finger'


class Poses(TestCase):
    def test_presets_are_anatomical(self):
        presets = H.load_presets()
        self.assertTrue({'relaxed', 'open', 'flat', 'fist', 'point', 'pinch', 'ok', 'thumbs_up', 'peace', 'claw'} <= set(presets))
        for name in presets:
            r = H.resolve(name, strict=True)
            self.assertEqual(list(r['angles']), list(H.JOINTS), name)
            for key, (lo, hi) in H.limits().items():
                self.assertTrue(lo <= r['angles'][key] <= hi, (name, key))

    def test_deterministic_bytes(self):
        pose = {'preset': 'fist', 'index': {'curl': .1}, 'overrides': {'middle_pip_flex': 70}}
        a = json.dumps(H.resolve(pose), sort_keys=True)
        b = json.dumps(H.resolve(json.loads(json.dumps(pose))), sort_keys=True)
        self.assertEqual(a, b)

    def test_layers(self):
        fist = H.resolve('fist')['angles']
        point = H.resolve({'preset': 'fist', 'index': {'curl': 0}})['angles']
        self.assertEqual(point['middle_pip_flex'], fist['middle_pip_flex'])
        self.assertLess(point['index_pip_flex'], 1)
        # A joint override beats the digit layer; a later coarse layer resets it.
        a = H.resolve({'overrides': {'index_pip_flex': 40}, 'index': {'curl': 1}})['angles']
        self.assertEqual(a['index_pip_flex'], 40)
        b = H.resolve({'preset': 'claw', 'grip': .5})['angles']
        self.assertAlmostEqual(b['index_pip_flex'], 50, 2)
        # Partial poses start from the relaxed hand.
        c = H.resolve({'wrist': {'flex': 30}})['angles']
        self.assertEqual({k: v for k, v in c.items() if k != 'wrist_flex'},
                         {k: v for k, v in H.resolve('relaxed')['angles'].items() if k != 'wrist_flex'})

    def test_limits_and_couplings(self):
        r = H.resolve({'overrides': {'index_pip_flex': 150}})
        self.assertEqual(r['angles']['index_pip_flex'], 105)
        self.assertEqual([w['code'] for w in r['warnings']], ['POSE_LIMIT'])
        with self.assertRaises(H.PoseError):
            H.resolve({'overrides': {'index_pip_flex': 150}}, strict=True)
        lax = H.resolve({'overrides': {'index_pip_flex': 150}}, laxity=1.1)['angles']
        self.assertAlmostEqual(lax['index_pip_flex'], 115.5, 2)
        # The distal joint cannot move alone.
        r = H.resolve({'overrides': {'index_pip_flex': 0, 'index_dip_flex': 60}})
        self.assertEqual(r['angles']['index_dip_flex'], 15)
        self.assertEqual(r['warnings'][0]['code'], 'POSE_COUPLING')
        # Ring finger tied to its neighbours.
        r = H.resolve({'preset': 'fist', 'ring': {'curl': 0}})['angles']
        mean = (r['middle_mcp_flex']+r['little_mcp_flex'])/2
        self.assertLessEqual(abs(r['ring_mcp_flex']-mean), H.RING_TOLERANCE+.01)
        # No sideways spread with the knuckles bent; the fingers converge instead.
        r = H.resolve({'grip': 1, 'spread': 1})['angles']
        self.assertLessEqual(r['index_mcp_abd'], H.ABDUCTION['index']*.1+H.CONVERGENCE['index']+.01)
        # The thumb crosses the palm only out of the palm plane.
        r = H.resolve({'overrides': {'thumb_cmc_flex': 50, 'thumb_cmc_abd': 0}})['angles']
        self.assertEqual(r['thumb_cmc_flex'], H.THUMB_ACROSS)

    def test_validation(self):
        for bad in [{'grip': 2}, {'index': {'bend': 1}}, {'overrides': {'index_twist': 3}}, {'preset': 'nope'},
                    {'thumb': {'spread': .2}}, {'wrist': {'twist': 10}}, 7]:
            with self.assertRaises(H.PoseError, msg=bad):
                H.resolve(bad)
        cyclic = {'a': {'preset': 'b'}, 'b': {'preset': 'a'}, 'relaxed': {}}
        with self.assertRaises(H.PoseError):
            H.resolve('a', presets=cyclic)

    def test_clip_file(self):
        spec = {'presets': {'half': {'grip': .5}},
                'clips': {'grab': {'fps': 30, 'keys': [{'frame': 1, 'right': 'open'},
                                                       {'frame': 10, 'right': 'half', 'left': 'rest'}]},
                          'both_hands': {'keys': [{'frame': 1, 'both': {'preset': 'fist'}}]}}}
        clips = H.clips(spec)
        self.assertEqual(clips['grab']['keys'][1]['left'], None)
        self.assertEqual(clips['both_hands']['keys'][0]['left'], clips['both_hands']['keys'][0]['right'])
        for bad in [{'clips': {'Mal nombre': {'keys': [{'frame': 1}]}}},
                    {'clips': {'x': {'keys': [{'frame': 2, 'left': 'fist'}, {'frame': 2, 'left': 'fist'}]}}},
                    {'clips': {'x': {'keys': [{'frame': 1, 'both': 'fist', 'left': 'open'}]}}},
                    {'clips': {'x': {'keys': []}}}]:
            with self.assertRaises(H.PoseError):
                H.clips(bad)


@skipUnless(shutil.which('blender'), 'Requiere Blender')
class BakedPoses(TestCase):
    def test_every_preset_baked_without_overlap(self):
        names = list(H.load_presets())
        spec = {'clips': {'presets': {'fps': 1, 'keys': [{'frame': i+1, 'both': n} for i, n in enumerate(names)]}}}
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder/'poses.json').write_text(json.dumps(spec))
            subprocess.run([sys.executable, '-B', str(ROOT/'scripts/create.py'), '--out', str(folder/'out'),
                            '--preset', 'ana', '--triangles', '45000', '--samples', '2',
                            '--poses', str(folder/'poses.json'), '--strict'], check=True, stdout=subprocess.DEVNULL)
            report = json.loads((folder/'out'/'Ana-control.json').read_text())[0]
        self.assertEqual(len(report['hands']['contacts']), len(names))
        for key, sides in report['hands']['contacts'].items():
            for side, pairs in sides.items():
                for pair, mm in pairs.items():
                    self.assertLessEqual(mm, OVERLAP_MM[overlap_kind(pair)], (names[int(key.split('@')[1])-1], side, pair))
        axes = report['hands']['axes']
        for name in axes:
            if name.startswith('Left'):
                other = axes['Right'+name[4:]]
                self.assertAlmostEqual(axes[name]['rest_flex'], other['rest_flex'], 1, name)
                self.assertAlmostEqual(axes[name]['rest_abd'], other['rest_abd'], 1, name)


@skipUnless(shutil.which('blender'), 'Requiere Blender')
class PhoneWithGestures(TestCase):
    def test_free_hand_and_phone_actions(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            poses = folder/'gesto.json'
            out = folder/'out'
            command = [sys.executable, '-B', str(ROOT/'scripts/create.py'), '--out', str(out),
                       '--preset', 'ana', '--triangles', '25000', '--samples', '2',
                       '--smartphone', 'standard', '--phone-action', 'browse',
                       '--poses', str(poses), '--strict']
            poses.write_text(json.dumps({'clips': {'gesto': {'keys': [
                {'frame': 1, 'both': 'fist'}]}}}))
            bad = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn('mano izquierda', bad.stderr)
            poses.write_text(json.dumps({'clips': {'gesto': {'keys': [
                {'frame': 1, 'right': 'open', 'left': 'rest'},
                {'frame': 14, 'right': 'point'}]}}}))
            subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
            report = json.loads((out/'Ana-control.json').read_text())[0]
            self.assertEqual(set(report['clips']), {'pose_gesto', 'Usar_telefono', 'Prueba_movimiento'})
            self.assertEqual(len(report['hierarchy']), 53)
            self.assertEqual(set(report['hands']['contacts']['gesto@14']), {'right'})
            subprocess.run(['blender', '-b', str(out/'Ana-25000.blend'), '--disable-autoexec',
                            '-t', '3', '--python-exit-code', '1',
                            '-P', str(ROOT/'tests/check_phone_action.py')], check=True,
                           stdout=subprocess.DEVNULL)


@skipUnless(shutil.which('bash'), 'Requiere bash')
class OutputSafety(TestCase):
    def test_preserve_existing_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in ['modelo', 'frames', 'catalog']:
                (folder/name).mkdir()
                (folder/name/'keep').write_text('ok')
            for script,args in [('hand_scenes',['catalog']),('hand_scenes',['otro']),('hand_video',[])]:
                result = subprocess.run(['bash', str(ROOT/'tools'/(script+'.sh')), *args, tmp],
                                        capture_output=True, timeout=5)
                self.assertNotEqual(result.returncode, 0)
                for name in ['modelo', 'frames', 'catalog']:
                    self.assertEqual((folder/name/'keep').read_text(),'ok')
