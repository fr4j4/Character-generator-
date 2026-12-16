import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import lipsync


class Lipsync(unittest.TestCase):
    def test_phonemes(self):
        names = [n for n, _ in lipsync.phonemes('Noche')]
        self.assertEqual(names, ['viseme_tdnl', 'viseme_o', 'viseme_ch', 'viseme_e'])
        self.assertEqual([n for n, _ in lipsync.phonemes('volvió')][0], 'viseme_mbp')
        self.assertEqual([n for n, _ in lipsync.phonemes('hoy')], ['viseme_o', 'viseme_i'])

    def test_track(self):
        words = [{'text': '[susurra]', 'start': 0, 'end': .2}, {'text': 'mapa', 'start': .3, 'end': .8}]
        frames = lipsync.track(words, fps=24, duration=1.5)
        self.assertEqual(len(frames), 36)
        jaw = [f['jaw_open'] for f in frames]
        self.assertLess(max(jaw[:4]), .05)  # la indicación entre corchetes no mueve la boca
        self.assertGreater(max(jaw[8:20]), 5)  # la «a» abre la mandíbula
        press = [f['mouthPressLeft'] for f in frames]
        self.assertGreater(max(press[6:12]), .3)  # la «m» cierra los labios
        self.assertEqual(frames, lipsync.track(words, fps=24, duration=1.5))

    def test_bracket_tags_split_in_several_words(self):
        # Los servicios de voz parten "[en voz baja]" en varias entradas: ninguna se pronuncia.
        words = [{'text': '[en', 'start': 0, 'end': .05}, {'text': 'voz', 'start': .06, 'end': .1},
                 {'text': 'baja]', 'start': .11, 'end': .2}, {'text': 'mapa', 'start': .5, 'end': 1.},
                 {'text': '[sin', 'start': 1.1, 'end': 1.2}, {'text': 'cierre', 'start': 1.3, 'end': 1.6}]
        self.assertEqual([w['text'] for w in lipsync.spoken(words)], ['mapa', 'cierre'])
        frames = lipsync.track(words, fps=24, duration=2., amount=0.)
        self.assertLess(max(f['jaw_open'] for f in frames[:7]), .05)
        self.assertEqual(lipsync.acting_keys([{'word': 0, 'pose': 'sad'}], words, lipsync.fc.load_presets())[0][0], .5)


if __name__ == '__main__':
    unittest.main()


class Acting(unittest.TestCase):
    def test_acting_and_gestures(self):
        words = [{'text': 'Nadie', 'start': .1, 'end': .5}, {'text': 'volvió.', 'start': .6, 'end': 1.2},
                 {'text': 'Pasos', 'start': 2., 'end': 2.5}]
        acting = [{'word': 'pasos', 'pose': 'fear', 'blend': .4}]
        frames = lipsync.track(words, fps=24, duration=3., acting=acting)
        self.assertLess(frames[10]['eyeWideLeft'], .3)
        self.assertGreater(frames[60]['eyeWideLeft'], .8)  # el miedo llega con «pasos»
        self.assertTrue(any(abs(f['head_pitch']) > 1 for f in frames))
        self.assertTrue(len({round(f['eye_yaw'], 1) for f in frames}) > 3)  # la mirada se mueve
        still = lipsync.track(words, fps=24, duration=3., amount=0.)
        self.assertEqual({f['head_yaw'] for f in still}, {0.})
        with self.assertRaises(ValueError):
            lipsync.track(words, acting=[{'word': 'casa', 'pose': 'sad'}])
