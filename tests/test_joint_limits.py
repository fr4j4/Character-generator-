"""Joint limits resolver: math, GLB check/fix, CLI and parity with the JS port."""
from pathlib import Path
from unittest import TestCase, skipUnless
import json
import math
import shutil
import struct
import subprocess
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import joint_limits as J

CLI = [sys.executable, '-B', str(ROOT/'scripts'/'joint_limits.py')]
MJS = ROOT/'tools'/'joint_limits.mjs'

ELBOW = {'axes': {'flex': [1, 0, 0], 'abd': [0, 0, 1], 'twist': [0, 1, 0]}, 'neutral': [0, 0, 0, 1],
         'rest': {'flex': 0, 'abd': 0, 'twist': 0},
         'range': {'flex': [0, 145], 'abd': [0, 0], 'twist': [-85, 80]}}


def _shoulder():
    """Non-identity neutral and a rotated, non axis-aligned frame."""
    r = J.qnorm(J.qmul(J.qaxis_angle([1, 2, 3], 0.9), J.qaxis_angle([0, 0, 1], -0.4)))

    def rot(v):
        q = J.qmul(J.qmul(r, [*v, 0.]), J.qconj(r))
        return [float(x) for x in q[:3]]
    return {'axes': {'flex': rot([1, 0, 0]), 'abd': rot([0, 0, 1]), 'twist': rot([0, 1, 0])},
            'neutral': [float(x) for x in J.qnorm(J.qaxis_angle([0.3, -1, 0.5], 0.7))],
            'rest': {'flex': 0, 'abd': 0, 'twist': 0},
            'range': {'flex': [-50, 170], 'abd': [-30, 170], 'twist': [-90, 70]}}


SHOULDER = _shoulder()
ENTRIES = {'elbow': ELBOW, 'shoulder': SHOULDER}


def table(**joints):
    return {'schema': 'character-joint-limits', 'version': 1, 'laxity': 1.0, 'units': 'deg',
            'rotation': 'local_delta', 'joints': joints}


def ellipse_r(entry, f, a):
    rg = entry['range']
    sf = rg['flex'][1] if f >= 0 else -rg['flex'][0]
    sa = rg['abd'][1] if a >= 0 else -rg['abd'][0]
    return (f/sf)**2 + (a/sa)**2


def random_inside(entry, rng):
    """Random in-range angles, strictly inside the ellipse."""
    rg = entry['range']
    while True:
        f = rng.uniform(*rg['flex'])
        a = rng.uniform(*rg['abd'])
        sf = rg['flex'][1] if f >= 0 else -rg['flex'][0]
        sa = rg['abd'][1] if a >= 0 else -rg['abd'][0]
        if sf == 0 or sa == 0:
            f, a = (0. if sf == 0 else f), (0. if sa == 0 else a)
            return f, a, rng.uniform(*rg['twist'])
        if ellipse_r(entry, f, a) < 0.95:
            return f, a, rng.uniform(*rg['twist'])


def random_wild(entry, rng):
    return rng.uniform(-170, 170), rng.uniform(-170, 170), rng.uniform(-180, 180)


class QuatMath(TestCase):
    def test_round_trip_inside_ranges(self):
        rng = np.random.default_rng(1)
        for entry in ENTRIES.values():
            for _ in range(300):
                ang = random_inside(entry, rng)
                got = J.decompose(entry, J.compose(entry, *ang))
                np.testing.assert_allclose(got, ang, atol=1e-6)

    def test_sign_invariance(self):
        rng = np.random.default_rng(2)
        for entry in ENTRIES.values():
            for _ in range(100):
                q = J.compose(entry, *random_wild(entry, rng))
                a, ia = J.clamp(entry, q)
                b, ib = J.clamp(entry, -q)
                self.assertLess(J.qangle_deg(a, b), 1e-4)
                np.testing.assert_allclose(list(ia['angles'].values()), list(ib['angles'].values()), atol=1e-6)

    def test_identity_inside(self):
        rng = np.random.default_rng(3)
        for entry in ENTRIES.values():
            for _ in range(200):
                q = J.compose(entry, *random_inside(entry, rng))
                c, info = J.clamp(entry, q)
                self.assertEqual(info['excess'], 0.)
                np.testing.assert_allclose(c, q, atol=1e-12)

    def test_outside_lands_on_boundary_keeping_direction(self):
        rng = np.random.default_rng(4)
        for entry in ENTRIES.values():
            n = 0
            for _ in range(300):
                f, a, t = random_wild(entry, rng)
                sf = entry['range']['flex'][1] if f >= 0 else -entry['range']['flex'][0]
                sa = entry['range']['abd'][1] if a >= 0 else -entry['range']['abd'][0]
                if sf == 0 or sa == 0 or ellipse_r(entry, f, a) <= 1.05:
                    continue
                if max(abs(f), abs(a)) > 90:  # keep the swing angle unambiguous
                    continue
                n += 1
                _, info = J.clamp(entry, J.compose(entry, f, a, t))
                cf, ca = info['clamped']['flex'], info['clamped']['abd']
                self.assertAlmostEqual(ellipse_r(entry, cf, ca), 1., places=6)
                self.assertAlmostEqual(cf*a - ca*f, 0., places=6)  # same direction from the origin
                self.assertGreater(cf*f + ca*a, 0)
            if entry is SHOULDER:
                self.assertGreater(n, 10)

    def test_zero_semi_axis(self):
        # Elbow: abd range is [0, 0] and flex is [0, 145]: negative flex goes to 0
        q = J.compose(ELBOW, -30., 20., 10.)
        c, info = J.clamp(ELBOW, q)
        self.assertAlmostEqual(info['clamped']['flex'], 0., places=9)
        self.assertAlmostEqual(info['clamped']['abd'], 0., places=9)
        self.assertAlmostEqual(info['clamped']['twist'], 10., places=6)
        # other component clamps to its interval when only one semi-axis is zero
        e = json.loads(json.dumps(ELBOW))
        e['range']['abd'] = [-10, 10]
        e['range']['flex'] = [0, 0]
        _, info = J.clamp(e, J.compose(e, 40., 40., 0.))
        self.assertAlmostEqual(info['clamped']['flex'], 0., places=9)
        self.assertAlmostEqual(info['clamped']['abd'], 10., places=6)

    def test_twist_only_and_swing_only(self):
        _, info = J.clamp(ELBOW, J.compose(ELBOW, 0, 0, 120))
        self.assertAlmostEqual(info['clamped']['twist'], 80., places=6)
        self.assertAlmostEqual(info['axes_excess']['twist'], 40., places=6)
        self.assertAlmostEqual(info['excess'], 40., places=6)
        self.assertAlmostEqual(info['axes_excess']['flex'], 0., places=6)
        _, info = J.clamp(ELBOW, J.compose(ELBOW, 160, 0, 0))
        self.assertAlmostEqual(info['clamped']['flex'], 145., places=6)
        self.assertAlmostEqual(info['axes_excess']['twist'], 0., places=6)
        self.assertAlmostEqual(info['excess'], 15., places=6)

    def test_free_joint(self):
        q = J.qnorm([0.3, 0.5, -0.2, 0.8])
        c, info = J.clamp({'free': True}, q)
        self.assertTrue(info['free'])
        self.assertEqual(info['excess'], 0.)
        np.testing.assert_allclose(c, q)


# --- Synthetic GLB -------------------------------------------------------------------------

REST = [0.0, 0.0, 0.0, 1.0]


def build_glb(rest=None, extra_bin=b'\xab'*8, stride=False):
    """One node 'Elbow' with a 3-key rotation clip: inside, flex 200 deg (bad), twist 100 deg (bad)."""
    rest = J.qnorm(rest if rest is not None else REST)
    deltas = [J.compose(ELBOW, 30, 0, 10), J.compose(ELBOW, 170, 0, 0), J.compose(ELBOW, 20, 0, 100)]
    keys = np.array([J.qmul(rest, d) for d in deltas], dtype='<f4')
    times = np.array([0., 0.5, 1.], dtype='<f4')
    rot = keys.tobytes()
    view_rot = {'buffer': 0, 'byteOffset': len(extra_bin) + 12, 'byteLength': len(rot)}
    if stride:  # interleave 4 spare bytes after each quaternion
        rot = b''.join(keys[i].tobytes() + b'\0'*4 for i in range(3))
        view_rot.update(byteLength=len(rot), byteStride=20)
    blob = extra_bin + times.tobytes() + rot
    doc = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [0]}],
           'nodes': [{'name': 'Elbow', 'rotation': [float(x) for x in rest]}],
           'buffers': [{'byteLength': len(blob)}],
           'bufferViews': [{'buffer': 0, 'byteOffset': 0, 'byteLength': len(extra_bin)},
                           {'buffer': 0, 'byteOffset': len(extra_bin), 'byteLength': 12}, view_rot],
           'accessors': [{'bufferView': 1, 'componentType': 5126, 'count': 3, 'type': 'SCALAR',
                          'min': [0.], 'max': [1.]},
                         {'bufferView': 2, 'componentType': 5126, 'count': 3, 'type': 'VEC4'}],
           'animations': [{'name': 'bend', 'samplers': [{'input': 0, 'output': 1}],
                           'channels': [{'sampler': 0, 'target': {'node': 0, 'path': 'rotation'}}]}]}
    # accessor 0 is the time track, which sits at offset len(extra_bin): fix view order
    doc['bufferViews'] = [{'buffer': 0, 'byteOffset': 0, 'byteLength': len(extra_bin)},
                          {'buffer': 0, 'byteOffset': len(extra_bin), 'byteLength': 12},
                          view_rot]
    view_rot['byteOffset'] = len(extra_bin) + 12
    doc['accessors'][0]['bufferView'] = 1
    glb = J.Glb(doc, blob)
    return glb, extra_bin


def fixed_output(glb):
    anim = glb.json['animations'][0]
    return anim['samplers'][anim['channels'][0]['sampler']]['output']


class GlbCheckFix(TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def write(self, glb, name='a.glb'):
        p = self.tmp/name
        J.write_glb(glb, p)
        return p

    def test_glb_round_trip_and_lengths(self):
        glb, _ = build_glb()
        p = self.write(glb)
        blob = p.read_bytes()
        self.assertEqual(struct.unpack_from('<I', blob, 8)[0], len(blob))
        self.assertEqual(len(blob) % 4, 0)
        back = J.read_glb(p)
        self.assertEqual(back.json, glb.json)
        self.assertEqual(back.bin, glb.bin)

    def test_check_finds_violations(self):
        for rest in (REST, [0.2, 0.4, -0.3, 0.8]):
            glb, _ = build_glb(rest)
            rep = J.check_glb(glb, table(Elbow=ELBOW), 0.5)
            self.assertEqual(rep['violation_count'], 2)
            self.assertEqual(rep['bone_count'], 1)
            first, second = rep['violations']
            self.assertEqual((first['clip'], first['bone'], first['frame']), ('bend', 'Elbow', 1))
            self.assertAlmostEqual(first['time'], 0.5)
            self.assertAlmostEqual(first['excess'], 25., places=3)
            self.assertEqual(second['frame'], 2)
            self.assertAlmostEqual(second['axes_excess']['twist'], 20., places=3)
            self.assertEqual(J.check_glb(glb, table(Elbow=ELBOW), 30.)['violation_count'], 0)

    def test_check_other_bone_names_ignored_and_stride(self):
        glb, _ = build_glb(stride=True)
        self.assertEqual(J.check_glb(glb, table(Other=ELBOW))['violation_count'], 0)
        self.assertEqual(J.check_glb(glb, table(Elbow=ELBOW))['violation_count'], 2)

    def test_fix(self):
        glb, extra = build_glb([0.2, 0.4, -0.3, 0.8])
        src = self.write(glb)
        orig = src.read_bytes()
        out = self.tmp/'fixed.glb'
        res = J.fix_glb(src, table(Elbow=ELBOW), out)
        self.assertEqual(res, {'channels': 1, 'keys': 2})
        self.assertEqual(src.read_bytes(), orig)
        blob = out.read_bytes()
        self.assertEqual(struct.unpack_from('<I', blob, 8)[0], len(blob))
        fixed = J.read_glb(out)
        self.assertTrue(fixed.bin.startswith(glb.bin))  # original BIN bytes untouched
        self.assertEqual(fixed.json['buffers'][0]['byteLength'], len(fixed.bin))
        self.assertEqual(J.check_glb(out, table(Elbow=ELBOW), 0.5)['violation_count'], 0)
        self.assertEqual(J.check_glb(out, table(Elbow=ELBOW), 0.001)['violation_count'], 0)
        # key 0 was inside: unchanged; keys are unit and sign continuous
        keys = fixed.read_accessor(fixed_output(fixed))
        np.testing.assert_allclose(np.linalg.norm(keys, axis=1), 1., atol=1e-6)
        self.assertTrue(all(np.dot(keys[i], keys[i + 1]) >= 0 for i in range(2)))
        np.testing.assert_allclose(keys[0], glb.read_accessor(1)[0], atol=1e-6)
        # clamped key 1 sits on flex = 145
        rest = fixed.rest_rotation(0)
        _, info = J.clamp(ELBOW, J.qmul(J.qconj(rest), keys[1]))
        self.assertAlmostEqual(info['angles']['flex'], 145., places=3)

    def test_fix_sign_flip(self):
        glb, _ = build_glb()
        raw = glb.read_accessor(1)
        raw[1] = -raw[1]  # same rotation, opposite sign: slerp would take the long way round
        glb.bin = glb.bin[:-48] + np.asarray(raw, dtype='<f4').tobytes()
        out = self.tmp/'f.glb'
        J.fix_glb(glb, table(Elbow=ELBOW), out)
        fixed = J.read_glb(out)
        keys = fixed.read_accessor(fixed_output(fixed))
        self.assertGreaterEqual(np.dot(keys[0], keys[1]), 0)
        self.assertGreaterEqual(np.dot(keys[1], keys[2]), 0)

    def test_load_limits_variants(self):
        glb, _ = build_glb()
        tab = table(Elbow=ELBOW)
        glb.json['scenes'][0]['extras'] = {'joint_limits': tab}
        g = self.write(glb)
        self.assertEqual(J.load_limits(g), tab)
        c = self.tmp/'x-control.json'
        c.write_text(json.dumps([{'lod': 0}, {'lod': 1, 'joint_limits': tab}]))
        self.assertEqual(J.load_limits(c), tab)
        b = self.tmp/'bare.json'
        b.write_text(json.dumps(tab))
        self.assertEqual(J.load_limits(b), tab)
        bad = self.tmp/'bad.json'
        bad.write_text(json.dumps(dict(tab, version=2)))
        with self.assertRaisesRegex(J.LimitsError, 'versión'):
            J.load_limits(bad)
        bad.write_text(json.dumps(dict(tab, schema='otra')))
        with self.assertRaisesRegex(J.LimitsError, 'esquema'):
            J.load_limits(bad)

    def test_check_pose(self):
        tab = table(Elbow=ELBOW, Hips={'free': True})
        pose = {'Elbow': [float(x) for x in J.compose(ELBOW, 170, 0, 0)], 'Hips': [0.5, 0.5, 0.5, 0.5],
                'Nope': [0, 0, 0, 1]}
        rep = J.check_pose(pose, tab)
        self.assertEqual(rep['violation_count'], 1)
        self.assertEqual(rep['unknown'], ['Nope'])
        rest = [0.2, 0.4, -0.3, 0.8]
        local = J.qmul(J.qnorm(rest), J.compose(ELBOW, 100, 0, 0))
        rep = J.check_pose({'Elbow': [float(x) for x in local]}, tab, {'Elbow': rest})
        self.assertEqual(rep['violation_count'], 0)


class Cli(TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        glb, _ = build_glb()
        self.tab = table(Elbow=ELBOW)
        glb.json['scenes'][0]['extras'] = {'joint_limits': self.tab}
        self.glb = self.tmp/'rig.glb'
        J.write_glb(glb, self.glb)
        self.limits = self.tmp/'limits.json'
        self.limits.write_text(json.dumps(self.tab))

    def run_cli(self, *args):
        return subprocess.run(CLI + [str(a) for a in args], capture_output=True, text=True)

    def test_check(self):
        r = self.run_cli('check', self.glb)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn('2 violaciones en 1 hueso', r.stdout)
        self.assertIn('Elbow', r.stdout)
        r = self.run_cli('check', self.glb, '--limits', self.limits, '--json', '--tolerance', '0.1')
        self.assertEqual(r.returncode, 1)
        self.assertEqual(json.loads(r.stdout)['violation_count'], 2)
        self.assertEqual(self.run_cli('check', self.glb, '--tolerance', 40).returncode, 0)

    def test_fix_then_check(self):
        out = self.tmp/'o.glb'
        r = self.run_cli('fix', self.glb, '--limits', self.limits, '--out', out)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.run_cli('check', out, '--limits', self.limits).returncode, 0)

    def test_pose(self):
        pose = self.tmp/'pose.json'
        pose.write_text(json.dumps({'Elbow': [float(x) for x in J.compose(ELBOW, 170, 0, 0)]}))
        r = self.run_cli('pose', pose, '--limits', self.limits, '--delta')
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn('1 violación en 1 hueso', r.stdout)
        r = self.run_cli('pose', pose, '--limits', self.glb, '--rest', self.glb, '--json')
        self.assertEqual(r.returncode, 1)
        pose.write_text(json.dumps({'Elbow': [0, 0, 0, 1]}))
        self.assertEqual(self.run_cli('pose', pose, '--limits', self.limits, '--delta').returncode, 0)

    def test_errors(self):
        r = self.run_cli('check', self.glb, '--limits', self.tmp/'missing.json')
        self.assertEqual(r.returncode, 2)
        self.assertIn('Error', r.stderr)


@skipUnless(shutil.which('node'), 'node no está disponible')
class JsParity(TestCase):
    def test_same_results_as_python(self):
        rng = np.random.default_rng(7)
        cases = []
        for name, entry in ENTRIES.items():
            for i in range(150):
                ang = random_inside(entry, rng) if i % 2 else random_wild(entry, rng)
                q = J.compose(entry, *ang)
                if i % 3 == 0:
                    q = -q
                cases.append({'entry': entry, 'q': [float(x) for x in q],
                              'angles': [float(x) for x in ang]})
        cases.append({'entry': {'free': True}, 'q': [0.5, 0.5, 0.5, 0.5], 'angles': [0., 0., 0.]})
        with tempfile.TemporaryDirectory() as d:
            cf = Path(d)/'cases.json'
            cf.write_text(json.dumps(cases))
            script = Path(d)/'run.mjs'
            script.write_text(
                f"import {{ decompose, compose, clamp }} from {json.dumps(MJS.as_uri())};\n"
                "import fs from 'node:fs';\n"
                f"const cases = JSON.parse(fs.readFileSync({json.dumps(str(cf))}, 'utf8'));\n"
                "const out = cases.map(c => {\n"
                "  const r = clamp(c.entry, c.q);\n"
                "  const free = !!c.entry.free;\n"
                "  return { dec: free ? null : decompose(c.entry, c.q),\n"
                "           com: free ? null : compose(c.entry, ...c.angles), delta: r.delta, info: r.info };\n"
                "});\n"
                "console.log(JSON.stringify(out));\n")
            res = subprocess.run(['node', str(script)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)
            got = json.loads(res.stdout)
        for c, g in zip(cases, got):
            q, free = np.array(c['q']), bool(c['entry'].get('free'))
            delta, info = J.clamp(c['entry'], q)
            self.assertLess(abs(abs(np.dot(delta, g['delta'])) - 1), 1e-9)
            np.testing.assert_allclose(delta*np.sign(np.dot(delta, g['delta'])), g['delta'], atol=1e-6)
            self.assertAlmostEqual(info['excess'], g['info']['excess'], delta=1e-6)
            for k in J.AXES:
                self.assertAlmostEqual(info['angles'][k], g['info']['angles'][k], delta=1e-6)
                self.assertAlmostEqual(info['axes_excess'][k], g['info']['axes_excess'][k], delta=1e-6)
            if not free:
                np.testing.assert_allclose(g['dec'], J.decompose(c['entry'], q), atol=1e-6)
                np.testing.assert_allclose(g['com'], J.compose(c['entry'], *c['angles']), atol=1e-6)

    def test_clamp_bone_duck_typing(self):
        with tempfile.TemporaryDirectory() as d:
            script = Path(d)/'bone.mjs'
            q = [float(x) for x in J.compose(ELBOW, 170, 0, 0)]
            script.write_text(
                f"import {{ clampBone, limitsFromGltf }} from {json.dumps(MJS.as_uri())};\n"
                f"const bone = {{ userData: {{ joint_limit: {json.dumps(ELBOW)} }},\n"
                f"  quaternion: {{ x: {q[0]}, y: {q[1]}, z: {q[2]}, w: {q[3]},\n"
                "    set(x, y, z, w) { this.x = x; this.y = y; this.z = z; this.w = w; } } };\n"
                "const info = clampBone(bone, [0, 0, 0, 1]);\n"
                "const t = { joints: {} };\n"
                "console.log(JSON.stringify({ q: [bone.quaternion.x, bone.quaternion.y, bone.quaternion.z,\n"
                "  bone.quaternion.w], excess: info.excess, t: limitsFromGltf({ scene: { userData: { joint_limits: t } } }) }));\n")
            res = subprocess.run(['node', str(script)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)
            got = json.loads(res.stdout)
        self.assertAlmostEqual(got['excess'], 25., places=4)
        np.testing.assert_allclose(got['q'], J.compose(ELBOW, 145, 0, 0), atol=1e-6)
        self.assertEqual(got['t'], {'joints': {}})
