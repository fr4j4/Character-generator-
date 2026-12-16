"""blender -b character.blend -t 4 --python-exit-code 1 -P tests/check_phone.py"""
import bpy
from mathutils.bvhtree import BVHTree

scene = bpy.context.scene
phones = [ob for ob in scene.objects if ob.name.startswith('ACC/phone/')]
assert phones, 'No hay teléfono en esta escena'
skin = next(o for o in scene.objects if o.name.startswith('10 Antebrazos L') and 'Piel' in o.name)
hits = {}
for frame in range(scene.frame_start, scene.frame_end+1):
    scene.frame_set(frame)
    graph = bpy.context.evaluated_depsgraph_get()
    # All meshes are bound to the same armature with the same object transform.
    hand = BVHTree.FromObject(skin, graph)
    for phone in phones:
        assert phone.matrix_world == skin.matrix_world
        pairs = hand.overlap(BVHTree.FromObject(phone, graph))
        if pairs:
            hits[frame] = hits.get(frame,0)+len(pairs)
assert not hits, hits
print('OK', bpy.data.filepath, scene.frame_end-scene.frame_start+1, 'frames')
