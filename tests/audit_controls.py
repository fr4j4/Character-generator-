"""Generate both extremes of every control; measure deformations in millimetres."""
import argparse
import csv
import hashlib
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from anatomy import design_height
from controls import CONTROLS
from create import DEFAULT, PRESETS
from geometry import surfaces


def sample(recipe, budget):
    scale = 10*recipe['height']/design_height(recipe)
    return {(s,k):v.round(5)*scale for s,k,v,_ in surfaces(recipe,budget)}


def measure(preset, budget):
    recipe = {**DEFAULT, **PRESETS[preset]}
    base = sample(recipe, budget)
    seen = set()
    for name, control in CONTROLS.items():
        if not control.affects_mesh:
            continue
        # Compare end points, and also ensure that each end moves the mesh.
        results = []
        for value in (control.low, control.high):
            mesh = sample(dict(recipe, **{name:value}), budget)
            assert mesh.keys() == base.keys(), name
            delta = {k:mesh[k]-base[k] for k in mesh}
            assert all(np.isfinite(v).all() for v in delta.values()), name
            results.append(delta)
        peaks = [max(np.max(np.abs(d)) for d in result.values()) for result in results]
        assert min(peaks)>1e-5, (name, peaks)
        offsets = {k:results[1][k]-results[0][k] for k in base}
        sizes = {k:np.linalg.norm(v,axis=1) for k,v in offsets.items()}
        moved = sum(np.count_nonzero(a>.001) for a in sizes.values())
        maximum = max(float(a.max()) for a in sizes.values())
        assert moved>0, name
        digest = hashlib.sha256()
        for v in offsets.values():
            digest.update(np.rint(v*1e4).astype('<i4').tobytes())
        assert digest.digest() not in seen, ('duplicated effect',name)
        seen.add(digest.digest())
        yield (preset,name,control.label,control.low,control.high,moved,round(maximum,4))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('preset',choices=PRESETS)
    parser.add_argument('--budget',type=int,default=80000)
    args=parser.parse_args()
    writer=csv.writer(sys.stdout)
    writer.writerow(['Plantilla','Clave','Control','Mínimo','Máximo','Vértices desplazados','Máximo mm'])
    for row in measure(args.preset,args.budget):
        writer.writerow(row)
        sys.stdout.flush()
