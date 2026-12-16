"""blender -b character.blend --python-exit-code 1 -P tests/check_face.py -- salida.json

Inspecciona un personaje con rig facial: huesos, morfos, pesos de mandíbula, apertura de la
boca, interior de la boca detrás de la piel y párpados cerrados sobre los globos oculares."""
import bpy, bmesh, json, sys
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector

EYEBALL = ('Esclerótica', 'Avellana', 'Limbo', 'Miel', 'Pupila', 'Reflejo')
out = {}
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
out['bones'] = len(rig.data.bones)
out['parents'] = {n: rig.data.bones[n].parent.name for n in ('Jaw', 'LeftEye', 'RightEye')}
meshes = {o.name: o for o in bpy.data.objects if o.type == 'MESH'}
skin = meshes['01 Rostro · Piel']
out['morphs'] = [k.name for k in skin.data.shape_keys.key_blocks][1:]
jaw = skin.vertex_groups['Jaw'].index
weights = [g.weight for v in skin.data.vertices for g in v.groups if g.group == jaw]
out['jaw_max'] = max(weights)
out['jaw_vertices'] = len(weights)
out['lip_groups'] = {k: sorted(g.name for g in meshes['01 Rostro · '+k].vertex_groups) for k in ('Labio', 'Bermellón')}
out['has_interior'] = all('01 Rostro · '+k in meshes for k in ('Boca', 'Dientes', 'Dientes inferiores', 'Encía', 'Lengua'))
lips = np.array([v.co[:] for k in ('Labio', 'Bermellón') for v in meshes['01 Rostro · '+k].data.vertices])
centre = (lips.min(0)+lips.max(0))/2
bm = bmesh.new(); bm.from_mesh(skin.data)
out['mouth_boundary_edges'] = sum(1 for e in bm.edges if e.is_boundary and all(abs(v.co.x-centre[0]) < .03 and abs(v.co.z-centre[2]) < .02 for v in e.verts))

def pose(jaw_open=0., blink=0.):
    for k in skin.data.shape_keys.key_blocks:
        if k.name.startswith('eyeBlink'):k.value = blink
    for b, a in (('Jaw', np.deg2rad(jaw_open)),):
        rig.pose.bones[b].rotation_mode = 'XYZ'; rig.pose.bones[b].rotation_euler = (a, 0, 0)
    bpy.context.view_layer.update()
    return bpy.context.evaluated_depsgraph_get()

def covered(graph, names, extra=()):
    """(fraction, poking) of the given meshes: covered by the skin in front of them (forward = -Y), and vertices in front of the skin."""
    verts, polys = [], []
    for name in ('01 Rostro · Piel', *extra):
        ev = meshes[name].evaluated_get(graph)
        base = len(verts)
        verts += [(ev.matrix_world @ v.co)[:] for v in ev.data.vertices]
        polys += [tuple(base+i for i in p.vertices) for p in ev.data.polygons]
    tree = BVHTree.FromPolygons(verts, polys)
    total = hidden = 0
    poking = []
    for name in names:
        ev = meshes[name].evaluated_get(graph)
        for v in ev.data.vertices:
            p = ev.matrix_world @ v.co
            total += 1
            # The lids meet along a line: a vertex on it counts as covered if the skin is 2 mm above or below.
            if any(tree.ray_cast(p+Vector((0, 0, dz)), Vector((0, -1, 0)))[0] is not None for dz in (0, .002, -.002)):hidden += 1
            else:poking.append(name)
    return hidden/total, poking

eyes = [n for n in meshes if n.startswith('01 Rostro') and n.split(' · ')[1] in EYEBALL]
inner = ['01 Rostro · '+k for k in ('Boca', 'Dientes', 'Dientes inferiores', 'Encía', 'Lengua')]
g = pose()
out['interior_covered'] = covered(g, inner, ('01 Rostro · Labio', '01 Rostro · Bermellón'))[0]
g = pose(jaw_open=18, blink=1)
out['eyes_covered_blink_jaw18'], out['eyes_poking'] = covered(g, eyes)
def centre_hit(graph):
    """First head mesh hit by a ray from in front of the mouth centre, going backwards (+Y)."""
    lips_now = np.array([(meshes['01 Rostro · '+k].evaluated_get(graph).matrix_world @ v.co)[:] for k in ('Labio', 'Bermellón')
                         for v in meshes['01 Rostro · '+k].evaluated_get(graph).data.vertices])
    origin = Vector((centre[0], lips_now[:, 1].min()-.05, centre[2]-.004))
    best = (None, 1e9)
    for name, ob in meshes.items():
        if not name.startswith('01 Rostro'):continue
        ev = ob.evaluated_get(graph)
        tree = BVHTree.FromPolygons([(ev.matrix_world @ v.co)[:] for v in ev.data.vertices], [tuple(p.vertices) for p in ev.data.polygons])
        hit = tree.ray_cast(origin, Vector((0, 1, 0)))
        if hit[0] is not None and hit[3] < best[1]:best = (name, hit[3])
    return best[0]
g = pose(jaw_open=16)
out['open_centre_hit'] = centre_hit(g)
g = pose(jaw_open=0, blink=0)
out['closed_centre_hit'] = centre_hit(g)
# Cada expresión con un ojo cerrado (eyeBlink >= ,9): ninguna parte del globo se ve desde 9 direcciones
# (frente, ±35° a los lados, ±20° arriba y abajo y sus combinaciones). Mismo cálculo que el render.
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts'))
import face as fc
presets = fc.load_presets()

def eye_hits(graph, side):
    verts, polys, labels = [], [], []
    for name, ob in meshes.items():
        if not name.startswith(('01', '02')):continue
        ev = ob.evaluated_get(graph)
        base = len(verts)
        verts += [(ev.matrix_world @ v.co)[:] for v in ev.data.vertices]
        for p in ev.data.polygons:
            polys.append(tuple(base+i for i in p.vertices));labels.append(name.split(' · ')[1])
    tree = BVHTree.FromPolygons(verts, polys)
    c = rig.matrix_world @ rig.data.bones[side+'Eye'].head_local
    r = (rig.matrix_world @ rig.data.bones[side+'Eye'].tail_local-c).length/1.6*1.814  # radio del globo
    hits = 0
    for yaw in (0, 35, -35):
        for pitch in (0, 20, -20):
            a, b = np.radians(yaw), np.radians(pitch)
            d = Vector((np.sin(a)*np.cos(b), -np.cos(a)*np.cos(b), np.sin(b)))  # hacia la cámara (-Y es delante)
            for u in np.linspace(-1.1, 1.1, 23):
                for w in np.linspace(-.7, .7, 15):
                    target = c+Vector((u*r, -.9*r, w*r))
                    h = tree.ray_cast(target+d*10*r, -d)
                    if h[0] is not None and labels[h[2]] in EYEBALL:hits += 1
    return hits

closed = {}
for name in presets:
    values = fc.resolve(name, presets)[0]
    for side in ('Left', 'Right'):
        if values['eyeBlink'+side] >= .9:
            fc.apply_pose(None, values);bpy.context.view_layer.update()
            closed[name+' '+side] = eye_hits(bpy.context.evaluated_depsgraph_get(), side)
out['eyes_visible_when_closed'] = {k: v for k, v in closed.items() if v}
out['closed_checked'] = len(closed)
print('FACECHECK ' + json.dumps(out))
