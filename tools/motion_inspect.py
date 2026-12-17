"""Inspect a motion capture take and, optionally, how it lands on a generator GLB.

    python tools/motion_inspect.py toma.bvh [--glb Dario-30000.glb --profile 100style]

Prints joints, frame rate, length and estimated height, the rest direction of the
main segments (to check axes: up must be +Y, the performer must face +Z with the
left side at +X) and, with --glb, the retargeted hips speed and foot contacts.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import mocap  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('take')
    ap.add_argument('--asf', help='ASF del sujeto (CMU)')
    ap.add_argument('--glb')
    ap.add_argument('--profile', default=None)
    a = ap.parse_args(argv)
    p = Path(a.take)
    if p.suffix.lower() == '.amc':
        asf = a.asf or str(p.with_name(p.name.split('_')[0] + '.asf'))
        src, prof = mocap.load_asf_amc(asf, p), a.profile or 'cmu'
    else:
        src, prof = mocap.load_bvh(p), a.profile or '100style'
    print(f'{p.name}: {src.frames} cuadros a {src.fps:.1f} fps ({src.frames / src.fps:.1f} s), '
          f'{len(src.names)} articulaciones')
    print('articulaciones:', ' '.join(src.names))
    ys = np.array([v[0, 1] for v in src.pos.values()])
    print(f'altura aprox. en el primer cuadro: {ys.max() - ys.min():.2f} m')
    for n in src.names:
        if any(k in n.lower() for k in ('hip', 'femur', 'knee', 'tibia', 'shoulder', 'humerus', 'foot', 'ankle', 'head')):
            print(f'  reposo {n:16s} dir {np.round(src.rest_dir[n], 2)}')
    if a.glb:
        import retarget as RT
        import locomotion as L
        tgt = RT.Target(a.glb)
        clip = L.resample(RT.retarget(src, tgt, prof), 60)
        h = clip['hips']
        v = np.linalg.norm(np.gradient(h[:, [0, 2]], axis=0), axis=1) * 60
        print(f'velocidad de cadera p25/p50/p75: {np.percentile(v, [25, 50, 75]).round(2)} m/s')
        con = L.detect_contacts(tgt, clip)
        print('apoyos L/R:', len(L.strikes(con['L']['any'])), len(L.strikes(con['R']['any'])))
        yaw = np.degrees(L.facing_yaw(clip))
        print(f'rumbo inicial/final: {yaw[0]:.0f}° / {yaw[-1]:.0f}° (0° = +Z)')


if __name__ == '__main__':
    main()
