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


if __name__ == '__main__':
    unittest.main()
