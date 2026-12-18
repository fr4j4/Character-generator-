"""Curved hair cards in head space. A single generated RGBA atlas follows them through skinning."""
import json
from pathlib import Path
import numpy as np

# Regions in image coordinates (top left origin). Padding isolates neighbouring tiles.
TILES = {'beard': (0, 0, .72, .54), 'moustache': (.72, 0, 1, .27),
         'brow': (.72, .27, 1, .405), 'brow2': (.72, .405, 1, .54),
         'lock': (0, .54, .33, 1), 'wisp': (.33, .54, .66, 1), 'edge': (.66, .54, 1, 1)}
UV = {}


def card(name, points, tile, flip=False, mirror=False):
    import geometry as geo
    rows, cols = points.shape[:2]
    geo.grid(name, points, False, False, flip, resample=False)
    x0, y0, x1, y1 = TILES[tile]
    x = np.linspace(x0+.004, x1-.004, cols)
    y = np.linspace(1-y0-.004, 1-y1+.004, rows)
    uv = np.stack(np.meshgrid(x[::-1] if mirror else x, y), -1)
    UV.setdefault(name, []).extend(uv.reshape(-1, 2).round(6).tolist())


def paint(recipe, budget, path):
    from PIL import Image, ImageDraw
    side = 2048 if budget >= 80000 else 1024 if budget >= 24000 else 512
    base = np.frombuffer(bytes.fromhex(recipe['hair']), dtype=np.uint8).astype(float)
    atlas = Image.new('RGBA', (side, side), tuple(base.astype(int))+(0,))
    rng = np.random.default_rng(recipe['seed']+1281)
    rand = rng.uniform

    for tile, (x0, y0, x1, y1) in TILES.items():
        if not recipe['beard'] and tile in ('beard', 'moustache'):
            continue
        if recipe['cut']=='bald' and tile in ('edge', 'lock', 'wisp'):
            continue
        w, h = round((x1-x0)*side), round((y1-y0)*side)
        img = Image.new('RGBA', (2*w, 2*h), tuple(base.astype(int))+(0,))
        draw = ImageDraw.Draw(img)
        def strand(x, y, dx, dy, bend, bow, size, tone):
            rgb = tuple(np.clip(base*tone+max(0, tone-1)*12, 1, 251).astype(int))
            points = []
            for j in range(7):
                t = j/6
                arch = 4*t*(1-t)
                points.append((round(2*w*(x+dx*t+bend*arch)), round(2*h*(y+dy*t+bow*arch))))
            for j, factor in enumerate((.72, 1., 1., .86, .66, .36)):
                draw.line(points[j:j+2], rgb+(int(rand(195, 256)),),
                          width=max(1, round(size*factor*side/1024)))

        if tile.startswith('brow'):
            for _ in range(430):
                x = rand(.03, .94)
                # Near the nose, hairs climb steeply. At the tail they lie almost flat.
                y = rng.normal(.57, .125)
                rise = min(y-.095, rand(.17, .46)*(1-x)**1.3)
                strand(x, y, min(.98-x, rand(.06,.16)*(.36+x)), -rise+.09*x,
                       -.008, -.035, rand(1.6, 3.6), rand(.67, 1.54))
        elif tile == 'beard':
            for _ in range(28000):
                x, y = rand(.012, .988), rand(.015,.957)
                fade = min(1., (y/.24)**1.65, ((1-y)/.22)**1.7, (min(x,1-x)/.1)**1.5)
                if rand() > fade:
                    continue
                strand(x, y, (.5-x)*rand(.015,.05)+rand(-.009,.009), rand(.048,.153),
                       rand(-.008,.008), rand(-.009,.009), rand(1.25,3.35), rand(.68,1.89))
        elif tile == 'moustache':
            for _ in range(1600):
                x, y = rand(.015,.92), rng.normal(.37,.14)
                strand(x, y, min(.978-x, rand(.06,.27)), rand(.11,.4),
                       .012, -.035, rand(1.35,3.1), rand(.63,1.86))
        else:
            for _ in range({'lock': 460, 'wisp': 68, 'edge': 245}[tile]):
                x = rng.normal(.5, .17 if tile!='edge' else .28)
                y = rand(.014,.21)
                drift = rand(-.12,.12) if tile!='edge' else .065
                strand(x, y, drift, rand(.69,.99)-y, rand(-.058,.052), 0.,
                       rand(1.35,4.4), rand(.7,1.94))
        img = img.resize((w,h), Image.Resampling.LANCZOS)
        atlas.paste(img, (round(x0*side), round(y0*side)))
    atlas.save(path)


def save(recipe, budget, folder):
    if not UV:
        (folder/'vello.json').unlink(missing_ok=True)
        return
    paint(recipe, budget, folder/'vello.png')
    (folder/'vello.json').write_text(json.dumps(UV, separators=(',', ':')))


def bind(materials):
    """One two-sided material shared across all cards, including their alpha mask."""
    import bpy
    if not Path('vello.json').exists():
        return {}
    coords = json.loads(Path('vello.json').read_text())
    image = bpy.data.images.load(str(Path('vello.png').resolve()))
    image.pack()
    m = bpy.data.materials.new('Vello · fibras')
    m.use_nodes = True
    m.use_backface_culling = False
    m.surface_render_method = 'DITHERED'
    tree = m.node_tree
    bs = tree.nodes.get('Principled BSDF')
    tex = tree.nodes.new('ShaderNodeTexImage')
    tex.location = (-470, 250)
    tex.image = image
    tree.links.new(tex.outputs['Color'], bs.inputs['Base Color'])
    tree.links.new(tex.outputs['Alpha'], bs.inputs['Alpha'])
    bs.inputs['Roughness'].default_value = .52
    bs.inputs['Anisotropic'].default_value = .58
    for key in coords:
        materials[key] = m
    return coords
