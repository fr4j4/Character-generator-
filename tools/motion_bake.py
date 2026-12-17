"""Bake a locomotion pack for a generated character from motion capture. No Blender.

    python tools/motion_bake.py --glb salida/Dario-30000.glb --spec examples/Movimiento/locomocion.json \
        --mocap ~/mocap --out salida/movimiento

The spec lists clips (source file, target speed, loop or one-shot, trim). Each clip is
retargeted onto the GLB skeleton, resampled to the target speed, aligned to +Z, cleaned
(planted feet with IK, seamless loop, joint limits) and validated. Writes, per clip,
<id>.json (with root motion) and <id>_sitio.json (in place, loops only), plus
<name>-movimiento.glb with every clip baked as an animation and informe.json.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import mocap  # noqa: E402
import retarget as RT  # noqa: E402
import locomotion as L  # noqa: E402


_INDEX = {}


def resolve_file(entry, root):
    """Path of a take. `root` is either a plain folder (paths relative to it) or a mocap library
    (tools/mocap_library.py: has fuentes.json), where the take is looked up by file name inside
    fuentes/<source>/datos/, whatever subfolders the source uses."""
    root = Path(root)
    if not (root / 'fuentes.json').exists():
        return root / entry['file']
    sid = entry.get('source', 'cmu')
    datos = root / 'fuentes' / sid / 'datos'
    if sid not in _INDEX:
        idx = {}
        for p in datos.rglob('*'):
            if p.is_file():
                idx.setdefault(p.name, p)
                idx.setdefault(str(p.relative_to(datos)), p)
        _INDEX[sid] = idx
    f = _INDEX[sid].get(entry['file']) or _INDEX[sid].get(Path(entry['file']).name)
    if f is None:
        raise FileNotFoundError(f"{entry['file']} no está en {datos} (bajar con tools/mocap_library.py add)")
    return f


def load_source(entry, root):
    fmt = entry.get('format', 'cmu')
    f = resolve_file(entry, root)
    if fmt == 'cmu':
        subject = f.name.split('_')[0]
        return mocap.load_asf_amc(f.with_name(subject + '.asf'), f, entry.get('fps', 120)), 'cmu'
    if fmt == 'bvh':
        return mocap.load_bvh(f), entry.get('profile', '100style')
    if fmt == 'glb':
        return mocap.load_gltf(f, entry['animation'], entry.get('fps', 60)), entry.get('profile', 'ual2')
    raise ValueError(f'formato desconocido: {fmt}')


def measure_speed(tgt, clip):
    a, b, _ = L.pick_cycle(tgt, clip)
    return (clip['hips'][b, 2] - clip['hips'][a, 2]) / ((b - a) / clip['fps'])


def bake_clip(tgt, entry, root, fps):
    src, profile = load_source(entry, root)
    if 'trim_s' in entry:
        a, b = (int(round(x * src.fps)) for x in entry['trim_s'])
        src = src.slice(a, b)
    if entry.get('reverse'):
        src = src.reversed()
    if entry.get('mirror'):
        src = src.mirrored()
    base = RT.retarget(src, tgt, profile)
    rate = entry.get('rate', 1.0)  # one-shots: >1 plays faster
    loop = entry.get('loop', True)
    for _ in range(2):  # measure, then resample at the speed asked
        c = L.resample(base, fps, rate=rate)
        c['cyclic'] = loop  # steady gait: one contact tolerance for the whole take
        repaired = L.repair_glitches(c)
        L.smooth_q(c, list(c['q']), entry.get('smooth_frames', 1.0))  # capture jitter (~16 ms)
        L.smooth_q(c, [b for b in c['q'] if b.endswith(('Hand', 'LowerArm'))], fps * 0.04)
        if 'quiet_arm' in entry:  # arm that carries something swings less
            qa = entry['quiet_arm']
            side = {'L': 'Left', 'R': 'Right'}[qa.get('side', 'R')]
            L.damp_bones(c, [side + b for b in ('Shoulder', 'UpperArm', 'LowerArm', 'Hand')], qa.get('keep', 0.35))
        hs = int(round(fps * entry.get('heading_s', 0.3)))
        mode = entry.get('heading', 'all')  # direction of travel from all | start | end; facing = chest at start
        if mode == 'facing':  # moves that do not travel forward: backing off, falls, kicks in place
            L.rotate_yaw(c, -float(np.mean(L.facing_yaw(c)[:max(1, hs)])))
            c['hips'][:, [0, 2]] -= c['hips'][0, [0, 2]]
        else:
            L.align_heading(c, *({'all': (0, None), 'start': (0, hs), 'end': (-hs - 1, -1)}[mode]))
        L.ground(tgt, c, L.detect_contacts(tgt, c))
        if not entry.get('speed') or not loop:
            break
        v = measure_speed(tgt, c)
        new = rate * entry['speed'] / v
        if abs(new - rate) < 0.01:
            break
        rate = new
    warn = []
    if entry.get('speed') and not 0.8 <= rate <= 1.25:
        warn.append(f'velocidad forzada x{rate:.2f}: elegir otra toma')
    if loop:
        a, b, score = L.pick_cycle(tgt, c, cycles=entry.get('cycles', 1))
        seam_max = max(2 * math.degrees(math.acos(min(1.0, abs(float(np.sum(c['q'][n][a] * c['q'][n][b]))))))
                       for n in c['q'] if n != 'Hips')
        lp = L.make_loop(c, a, b)
        clean, diag, lim = L.clean_loop(tgt, lp)
        seam = round(score, 1)
    else:
        lim = L.apply_limits(tgt, c)
        con = L.detect_contacts(tgt, c)
        diag, after = L.settle(tgt, c, con)
        diag['limits_after_ik'] = after
        clean, seam, seam_max = c, None, None
    L.hand_pose(tgt, clean, entry.get('hands', 'relaxed'))
    rep = L.validate(tgt, clean)
    speed = clean['advance'] / (len(clean['hips']) / fps) if loop else None
    info = dict(repaired_frames=repaired, rate=round(rate, 3), speed_mps=round(speed, 3) if speed else None,
                frames=len(clean['hips']), seam_sum_deg=seam,
                seam_max_deg=round(seam_max, 1) if seam_max is not None else None, clamped_deg=lim, warnings=warn + rep['fails'],
                skate_mm=rep['skate_mm'], hips_dy_cm=rep['hips_dy_cm'],
                max_ang_speed=dict(sorted(rep['ang_speed'].items(), key=lambda x: -x[1])[:5]))
    return clean, info


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--glb', required=True)
    ap.add_argument('--spec', required=True)
    ap.add_argument('--mocap', required=True, help='biblioteca de captura (tools/mocap_library.py) o carpeta con las tomas (rutas del spec relativas a ella)')
    ap.add_argument('--out', required=True)
    ap.add_argument('--only', nargs='*', help='ids de clips a hornear')
    ap.add_argument('--fps', type=float, default=60.0)
    args = ap.parse_args(argv)
    spec = json.loads(Path(args.spec).read_text())
    tgt = RT.Target(args.glb)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    report, baked = {}, {}
    for cid, entry in spec['clips'].items():
        if args.only and cid not in args.only:
            continue
        clip, info = bake_clip(tgt, entry, args.mocap, args.fps)
        src = spec['sources'][entry['source']]
        meta = dict(id=cid, personaje=Path(args.glb).stem, fuente=src['name'], licencia=src['license'],
                    atribucion=src.get('attribution', ''), toma=entry['file'], descripcion=entry.get('description', ''),
                    velocidad_mps=info['speed_mps'], metodo='mocap→retarget mundial con bisagras, pies por IK, '
                    'límites articulares', generador='tools/motion_bake.py')
        (out / f'{cid}.json').write_text(json.dumps(L.to_json(clip, meta), ensure_ascii=False, separators=(',', ':')))
        baked[cid] = clip
        if clip.get('loop'):
            sitio = L.in_place(clip)
            (out / f'{cid}_sitio.json').write_text(json.dumps(L.to_json(sitio, meta), ensure_ascii=False,
                                                               separators=(',', ':')))
        report[cid] = info
        flag = 'OK' if not info['warnings'] else f"{len(info['warnings'])} avisos"
        print(f"{cid}: {info['frames']} cuadros, v={info['speed_mps']} m/s, x{info['rate']}, "
              f"patinaje {info['skate_mm']} mm, {flag}")
        for w in info['warnings']:
            print('   ', w)
    L.bake_glb(tgt, baked, out / f'{Path(args.glb).stem}-movimiento.glb')
    (out / 'informe.json').write_text(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
