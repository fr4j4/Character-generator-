"""End-to-end Blender smoke test. Run from the repository root with Python."""
from pathlib import Path
import io
import json
import struct
import subprocess
import sys
import tempfile

from PIL import Image, ImageChops

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
from ts4 import Package


def check():
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        file = out/'vest.package'
        subprocess.run([sys.executable,root/'examples/demo_package.py',file],check=True)
        assets = out/'assets.json'
        assets.write_text(json.dumps([dict(file=file.name,slot='vest',swatch=1)]))
        subprocess.run([sys.executable,root/'scripts/create.py','--preset','ana','--assets',assets,
                        '--accessories','watch','--demo','--samples','2','--triangles','32000','12000',
                        '--out',out],check=True)
        expected = Package(file).image(1)
        reports = json.loads((out/'Ana-control.json').read_text())
        assert len(reports)==2
        for report in reports:
            info = report['external']['vest']
            assert set(info['contacts'])=={'1','13','25','37','49'}
            assert info['textured'] and 0 < info['triangles'] < report['triangles'] <= report['limit']
            raw = (out/report['file']).read_bytes()
            n, = struct.unpack_from('<I',raw,12)
            doc = json.loads(raw[20:20+n])
            node = next(v for v in doc['nodes'] if v.get('name','').startswith('EXT/vest/'))
            primitive = doc['meshes'][node['mesh']]['primitives'][0]
            pbr = doc['materials'][primitive['material']]['pbrMetallicRoughness']
            source = doc['textures'][pbr['baseColorTexture']['index']]['source']
            view = doc['bufferViews'][doc['images'][source]['bufferView']]
            start = 28+n+view.get('byteOffset',0)
            with Image.open(io.BytesIO(raw[start:start+view['byteLength']])) as img:
                assert expected.size==img.size
                assert ImageChops.difference(expected.convert('RGB'),img.convert('RGB')).getbbox() is None


if __name__=='__main__':
    check()
