"""Resolve, validate and stage local assets before starting Blender."""
from pathlib import Path
import hashlib
import json
import os
import re
import numpy as np
from PIL import Image
from ts4 import Package, check

SLOTS = ('vest','top','skirt','pants','coat','dress','hair','hat','glasses','backpack','shoes')
SIM = ('.package','.simgeom')
FIELDS = {'file','slot','mesh','texture','swatch','color','scale','rotate','offset_cm',
          'author','source','license','commercial','sha256','texture_sha256'}


def digest(path):
    check(path.is_file() and path.stat().st_size <= 256 << 20, f'Archivo ausente o mayor de 256 MiB: {path}')
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1 << 20),b''):
            h.update(chunk)
    return h.hexdigest()


def resolve(items, base):
    check(isinstance(items,list) and len(items)<=12,'Usar una lista de hasta 12 recursos')
    result = []
    slots = set()
    for item in items:
        check(isinstance(item,dict) and not set(item)-FIELDS,'Campo de recurso desconocido')
        a = dict(item)
        slot = a.get('slot')
        check(slot in SLOTS and slot not in slots, 'slot repetido o inválido. Usar '+', '.join(SLOTS))
        slots.add(slot)
        for key in ('author','source','license'):
            check(isinstance(a.get(key,'unknown'),str), 'Revisar '+key)
            a.setdefault(key,'unknown')
        check(a.get('commercial') is None or type(a['commercial']) is bool,'commercial requiere true, false o null')
        a.setdefault('commercial',None)
        for key,signature in [('file','sha256'),('texture','texture_sha256')]:
            if key=='texture' and key not in a:
                check(signature not in a,'Falta texture')
                continue
            check(isinstance(a.get(key),str) and a[key].strip(),'Falta '+key)
            path = (base/a[key]).resolve()
            formats = ('.png','.jpg','.jpeg','.dds','.package') if key=='texture' else SIM+('.blend','.obj','.glb','.fbx')
            check(path.suffix.lower() in formats, 'Formato no admitido '+str(path))
            actual = digest(path)
            check(a.get(signature,actual)==actual, 'Cambió el archivo de la receta '+str(path))
            a[key],a[signature] = str(path),actual
        for k,limit in [('scale',10),('rotate',360),('offset_cm',200)]:
            if k not in a:
                continue
            v = a[k]
            check(isinstance(v,list) and len(v)==3 and all(type(x) in (float,int)
                  and abs(x)<=limit and (k!='scale' or x>0) for x in v), 'Revisar '+k)
        if 'color' in a:
            check(isinstance(a['color'],str) and re.fullmatch('[a-fA-F0-9]{6}',a['color'])
                  and not {'swatch','texture'} & set(a), 'color requiere RRGGBB sin textura ni swatch')
        if 'swatch' in a:
            check(type(a['swatch']) is int and a['swatch']>=0 and
                  a.get('texture',a['file']).lower().endswith('.package'),'swatch requiere .package e índice desde cero')
        if 'mesh' in a:
            mesh = a['mesh']
            if Path(a['file']).suffix.lower() in SIM:
                ids = mesh if isinstance(mesh,list) else [mesh]
                check(0<len(ids)<=16 and all(type(i) is int and i>=0 for i in ids)
                      and len(set(ids))==len(ids),'mesh requiere índices GEOM únicos')
            else:
                check(isinstance(mesh,str) and mesh,'mesh requiere el nombre del objeto')
        result.append(a)
    check(len(slots & {'top','vest','coat','dress'})<=1 and
          len(slots & {'skirt','pants','dress'})<=1, 'Prendas externas incompatibles')
    return result


def configure(c, manifest, base):
    if manifest:
        path = Path(manifest)
        items = json.loads(path.read_text(encoding='utf8'))
    elif 'assets' in c:
        path,items = Path(base),c['assets']
    else:
        return
    c['assets'] = resolve(items,path.resolve().parent)
    slots = {a['slot'] for a in c['assets']}
    if 'hair' in slots:
        c['cut']='bald'
    if 'hat' in slots:
        c['cap']=False
    if 'backpack' in slots:
        c['backpack']=False
    if slots & {'top','vest','coat','dress'}:
        c.update(top='tee',outer='coat' if 'coat' in slots else 'none')
    if slots & {'skirt','dress'}:
        c['bottom']='skirt'
    if 'pants' in slots:
        c['bottom']='jeans'


def portable(c, out):
    data = dict(c)
    if 'assets' in c:
        data['assets'] = [{k:os.path.relpath(v,out) if k in ('file','texture') else v
                           for k,v in a.items()} for a in c['assets']]
    return data


def stage(items, tmp):
    jobs = []
    for i,asset in enumerate(items):
        a = dict(asset)
        src = Path(a['file'])
        tex = a.get('texture')
        pkg = None
        if src.suffix.lower() in SIM:
            pkg = Package(src)
            if 'mesh' not in a:
                # A package often holds multiple LODs. Never stack them by default.
                valid = [m for m in pkg.describe()['meshes'] if 'triangles' in m]
                if not valid:
                    pkg.mesh(0)
                a['mesh'] = max(valid,key=lambda m:m['triangles'])['mesh']
            ids = a['mesh'] if isinstance(a['mesh'],list) else [a['mesh']]
            a['geometry'] = []
            a['keys'] = []
            total = 0
            for j in ids:
                v,f,u = pkg.mesh(j)
                total += len(v)+len(f)
                check(total<=900000,'Demasiada geometría en la selección')
                file = f'geo-{i}-{j}.npz'
                np.savez(tmp/file,v=v,f=f,uv=u if u is not None else np.empty((0,2)))
                a['geometry'].append(file)
                a['keys'].append(pkg.meshes[j].key)
        image = None
        if tex and not tex.lower().endswith('.package'):
            with Image.open(tex,formats=['PNG','JPEG','DDS']) as im:
                check(im.width*im.height<=16777216,'Textura demasiado grande')
                image = im.convert('RGBA')
        elif 'color' not in a:
            if tex:
                pkg = Package(tex)
            if pkg and (tex or pkg.maps or 'swatch' in a):
                n = a.setdefault('swatch',0)
                image = pkg.image(n)
                a['diffuse_key'] = pkg.maps[n].key
        if image is not None:
            a['map'] = f'color-{i}.png'
            a['alpha'] = image.getchannel('A').getextrema()[0]<255
            image.save(tmp/a['map'])
        jobs.append(a)
    (tmp/'jobs.json').write_text(json.dumps(jobs))
