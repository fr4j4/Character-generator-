#!/usr/bin/env python3
"""GLB de revisión: el personaje con clips JSON como animaciones y sus objetos (katana, vaina).

    python3 tools/motion_props.py --glb personaje.glb --clips mezcla.json [otro.json ...] --out revision.glb

Cada clip es un JSON de motion_bake o de una mezcla ({fps, loop, frames: [{hips, q}]}). Si trae
"props": {nombre: {shape: katana|vaina|caja, frames: [{pos, q}]}}, se agrega una malla simple por
objeto, animada en la misma animación (pos y q en el espacio de la raíz del esqueleto). Es una
vista de revisión: los objetos son cajas, no modelos finales.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import joint_limits as JL  # noqa: E402
import locomotion as L  # noqa: E402
import retarget as RT  # noqa: E402


def box(x0, x1, y0, y1, z0, z1):
    v = np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float)
    f = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    return v, np.array(f)


def shape_parts(spec):
    """[(vertices, faces, rgba)] in the prop frame: +Y along the handle toward the blade, +Z the edge."""
    s = spec.get('shape', 'caja')
    if s == 'katana':
        blade = spec.get('blade', 0.72)
        return [box(-0.014, 0.014, -0.20, 0.04, -0.017, 0.017) + ([0.08, 0.06, 0.05, 1],),
                box(-0.04, 0.04, 0.04, 0.052, -0.035, 0.035) + ([0.25, 0.2, 0.1, 1],),
                box(-0.003, 0.003, 0.052, 0.052 + blade, -0.015, 0.015) + ([0.85, 0.88, 0.92, 1],)]
    if s == 'vaina':
        n = spec.get('length', 0.76)
        return [box(-0.016, 0.016, 0.0, n, -0.02, 0.02) + ([0.05, 0.05, 0.06, 1],)]
    return [box(-0.05, 0.05, -0.05, 0.05, -0.05, 0.05) + ([0.8, 0.3, 0.2, 1],)]


def load_clip(path):
    d = json.loads(Path(path).read_text(encoding='utf-8'))
    fr = d['frames']
    names = d.get('huesos') or list(fr[0]['q'].keys())
    q = {b: L.continuous(np.array([f['q'][b] for f in fr], float)) for b in names if b in fr[0]['q']}
    return d, {'fps': d['fps'], 'loop': d.get('loop', False), 'hips': np.array([f['hips'] for f in fr], float), 'q': q,
               'advance': d.get('avance_m', 0), 'in_place': d.get('en_sitio', False)}


def add_props(glb_path, clips_meta, out_path):
    glb = JL.parse_glb(open(glb_path, 'rb').read())
    js = glb.json

    def add(data, typ, target=None, minmax=False, ctype=5126):
        data = np.asarray(data, '<u4' if ctype == 5125 else '<f4')
        raw = data.tobytes()
        glb.bin += b'\0' * ((-len(glb.bin)) % 4)
        view = {'buffer': 0, 'byteOffset': len(glb.bin), 'byteLength': len(raw)}
        if target:
            view['target'] = target
        js['bufferViews'].append(view)
        glb.bin += raw
        js['buffers'][0]['byteLength'] = len(glb.bin)
        acc = {'bufferView': len(js['bufferViews']) - 1, 'componentType': ctype, 'count': int(len(data)), 'type': typ}
        if minmax:
            acc['min'] = data.min(0).tolist() if data.ndim > 1 else [float(data.min())]
            acc['max'] = data.max(0).tolist() if data.ndim > 1 else [float(data.max())]
        js['accessors'].append(acc)
        return len(js['accessors']) - 1

    scene = js['scenes'][js.get('scene', 0)]
    nodes_by_prop = {}
    for d in clips_meta:
        for name, spec in (d.get('props') or {}).items():
            if name in nodes_by_prop:
                continue
            prims = []
            for v, f, rgba in shape_parts(spec):
                js.setdefault('materials', []).append({'name': f'prop_{name}', 'pbrMetallicRoughness': {
                    'baseColorFactor': rgba, 'metallicFactor': 0.6 if rgba[0] > 0.5 else 0.0, 'roughnessFactor': 0.35}})
                pa = add(v, 'VEC3', 34962, True)
                ia = add(f.reshape(-1), 'SCALAR', 34963, ctype=5125)
                prims.append({'attributes': {'POSITION': pa}, 'indices': ia, 'material': len(js['materials']) - 1})
            js['meshes'].append({'name': f'prop_{name}', 'primitives': prims})
            js['nodes'].append({'name': f'prop_{name}', 'mesh': len(js['meshes']) - 1})
            nodes_by_prop[name] = len(js['nodes']) - 1
            scene['nodes'].append(nodes_by_prop[name])
    by_name = {a['name']: a for a in js.get('animations', [])}
    for d in clips_meta:
        a = by_name.get(d['meta']['id'])
        if a is None:
            continue
        for name, spec in (d.get('props') or {}).items():
            fr = spec['frames']
            t = add(np.arange(len(fr)) / d['fps'], 'SCALAR', minmax=True)
            node = nodes_by_prop[name]
            for path_, key, typ in (('translation', 'pos', 'VEC3'), ('rotation', 'q', 'VEC4')):
                vals = np.array([f[key] for f in fr], float)
                if key == 'q':
                    vals = L.continuous(vals)
                a['samplers'].append({'input': t, 'output': add(vals, typ), 'interpolation': 'LINEAR'})
                a['channels'].append({'sampler': len(a['samplers']) - 1, 'target': {'node': node, 'path': path_}})
    JL.write_glb(glb, out_path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--glb', required=True)
    ap.add_argument('--clips', nargs='+', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    tgt = RT.Target(a.glb)
    metas, clips = [], {}
    for p in a.clips:
        d, c = load_clip(p)
        d.setdefault('meta', {}).setdefault('id', Path(p).stem)
        metas.append(d)
        clips[d['meta']['id']] = c
    tmp = Path(a.out).with_suffix('.tmp.glb')
    L.bake_glb(tgt, clips, tmp)
    add_props(tmp, metas, a.out)
    tmp.unlink()
    print(f'{a.out}: {len(clips)} clips')


if __name__ == '__main__':
    main()
