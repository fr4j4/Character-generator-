"""Real headless integration. Set NEDO_ROOT to a trusted local checkout."""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def glb(path):
    raw = path.read_bytes()
    size, = struct.unpack_from('<I', raw, 12)
    doc = json.loads(raw[20:20+size])
    assert not any(n.get('name','').startswith('NeDO_') for n in doc['nodes'])
    assert not any('targets' in p for mesh in doc['meshes'] for p in mesh['primitives'])
    return raw


def run(out, *params):
    subprocess.run([sys.executable,'-B',ROOT/'scripts/create.py','--demo','--samples','2',
                    '--out',out,*params],check=True)
    return json.loads((out/'Ana-control.json').read_text())


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    low,high = '12000','30000'
    first,second = run(root/'on','--preset','ana','--outfit','knit','--nedo','skirt',
                       '--settle','8','--triangles',high,low)
    assert not first['nedo']['reused'] and second['nedo']['reused']
    assert first['nedo']['max_panel_mm']==second['nedo']['max_panel_mm']
    for report in (first,second):
        fabric = report['nedo']
        assert fabric['start_crossings']==fabric['end_crossings']==0
        assert 0 < fabric['max_mesh_mm'] < 250
        assert set(fabric['posed_contacts'])=={'1','13','25','37','49'}
        assert len(report['hierarchy'])==53 and report['triangles']<=report['limit']
        glb(root/'on'/report['file'])
    plain, = run(root/'off','--base',root/'on/Ana-receta.json','--nedo','off','--triangles',high)
    assert 'nedo' not in plain
    assert plain['anatomy_cm']==first['anatomy_cm'] and plain['hierarchy']==first['hierarchy']
    assert glb(root/'off'/plain['file'])!=glb(root/'on'/first['file'])
    subprocess.run([sys.executable,'-B',ROOT/'examples/demo_package.py',root/'vest.package'],check=True)
    items = root/'items.json'
    items.write_text(json.dumps([dict(slot='vest',file='vest.package',swatch=1)]))
    vest, = run(root/'import','--preset','ana','--outfit','casual','--nedo','vest',
                '--settle','4','--triangles',high,'--assets',items)
    assert vest['external']['vest']['textured'] and vest['nedo']['slot']=='vest'
    glb(root/'import'/vest['file'])

    coat, = run(root/'coat','--preset','ana','--outfit','winter','--nedo','coat',
                '--triangles','24000')
    checks = coat['nedo']
    assert checks['coat_crossings_after']==0
    assert len(checks['coat_motion_crossings'])==49
    assert max(checks['coat_motion_crossings'].values())==0
    glb(root/'coat'/coat['file'])
