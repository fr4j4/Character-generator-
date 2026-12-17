import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / 'tools' / 'mocap_library.py'
sys.path.insert(0, str(ROOT / 'tools'))


def run(*args):
    return subprocess.run([sys.executable, '-B', str(TOOL), *map(str, args)], capture_output=True, text=True)


class MocapLibrary(unittest.TestCase):
    def test_registry_is_complete(self):
        reg = json.loads((ROOT / 'presets' / 'mocap_sources.json').read_text(encoding='utf-8'))
        for sid, s in reg['sources'].items():
            for k in ('name', 'page', 'license', 'use', 'format'):
                self.assertIn(k, s, f'{sid} sin {k}')
            self.assertIn(s['use'], ('motor', 'proyecto', 'no'))
            self.assertTrue(s.get('downloads') or s.get('manual') or s.get('per_take'), f'{sid}: sin forma de bajarla')

    def test_adopt_check_and_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib = Path(tmp) / 'lib'
            src = Path(tmp) / 'old'
            (src / 'sub').mkdir(parents=True)
            (src / '02.asf').write_text('asf')
            (src / 'sub' / '02_01.amc').write_text('amc')
            (src / 'notas.xyz').write_text('no es dato')
            self.assertEqual(run('init', lib).returncode, 0)
            r = run('adopt', lib, 'cmu', src)
            self.assertEqual(r.returncode, 0, r.stderr)
            d = lib / 'fuentes' / 'cmu'
            self.assertTrue((d / 'FUENTE.md').exists() and (d / 'datos' / 'sub' / '02_01.amc').exists())
            self.assertFalse((d / 'datos' / 'notas.xyz').exists())
            self.assertIn('cmu', (lib / 'README.md').read_text(encoding='utf-8'))
            self.assertEqual(run('check', lib).returncode, 0)
            # an edited data file is caught, and adopt refuses to bless it
            (d / 'datos' / '02.asf').write_text('editado')
            self.assertNotEqual(run('check', lib).returncode, 0)
            self.assertNotEqual(run('adopt', lib, 'cmu', src).returncode, 0)
            (d / 'datos' / '02.asf').write_text('asf')
            # stray files and unknown sources are reported
            (d / 'apuntes.txt').write_text('x')
            (lib / 'fuentes' / 'desconocida').mkdir()
            out = run('check', lib).stdout
            self.assertIn('sobra apuntes.txt', out)
            self.assertIn('desconocida', out)

    def test_bake_resolves_takes_in_library(self):
        import motion_bake as MB
        with tempfile.TemporaryDirectory() as tmp:
            lib = Path(tmp)
            (lib / 'fuentes.json').write_text('{}')
            f = lib / 'fuentes' / 'cmu' / 'datos' / 'all' / '35' / '35_22.amc'
            f.parent.mkdir(parents=True)
            f.write_text('')
            MB._INDEX.clear()
            self.assertEqual(MB.resolve_file({'source': 'cmu', 'file': '35_22.amc'}, lib), f)
            with self.assertRaises(FileNotFoundError):
                MB.resolve_file({'source': 'cmu', 'file': '99_99.amc'}, lib)
            # a plain folder keeps the old behaviour
            self.assertEqual(MB.resolve_file({'file': 'x/1.amc'}, Path(tmp) / 'plain'), Path(tmp) / 'plain' / 'x/1.amc')


if __name__ == '__main__':
    unittest.main()
