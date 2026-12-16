"""blender -b character.blend -t 4 --python-exit-code 1 -P tests/check_skirt.py"""
import bpy
from mathutils.bvhtree import BVHTree

scene = bpy.context.scene
skirt = next(o for o in scene.objects if o.name.startswith('07 Falda · Chino'))
legs = [o for o in scene.objects if o.name.startswith('07 Pierna') and 'Piel' in o.name]
assert len(legs)==2, 'Se necesitan las dos piernas'
hits = {}
for frame in range(scene.frame_start, scene.frame_end+1):
    scene.frame_set(frame)
    graph = bpy.context.evaluated_depsgraph_get()
    cloth = BVHTree.FromObject(skirt, graph)
    for leg in legs:
        assert skirt.matrix_world == leg.matrix_world
        pairs = cloth.overlap(BVHTree.FromObject(leg, graph))
        if pairs:
            hits[frame,leg.name] = len(pairs)
assert not hits, hits
print('OK', bpy.data.filepath, scene.frame_end-scene.frame_start+1, 'frames')
