"""Run in Blender with an exported .blend and its sibling *-receta.json."""
import json
from pathlib import Path
import sys

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from anatomy import design_height
from asset_fit import coords
from mobile_motion import device

scene = bpy.context.scene
source = Path(bpy.data.filepath)
name = source.stem.rsplit('-', 1)[0]
recipe = json.loads(source.with_name(name+'-receta.json').read_text())
arm = bpy.data.objects['Rig']
bones = arm.pose.bones
browse = recipe['phone_action'] == 'browse'
assert arm.animation_data.action.name == ('Usar_telefono' if browse else 'Leer_telefono')
assert (scene.frame_start,scene.frame_end,scene.render.fps) == (1,145,24)
parts = [(o,o.name,None) for o in scene.objects if o.type == 'MESH']
phones = [o for o,label,_ in parts if label.startswith('ACC/phone/')]
left,right = [next(o for o,label,_ in parts
                   if label.startswith('10 Antebrazos '+side) and 'Piel' in label)
              for side in ['L','R']]
unit = recipe['height']*.01/design_height(recipe)
scale = np.array([1,-1,1])*unit
origin,basis,front = device(parts,scale,recipe)
gaps = []
for frame in range(1,146):
    scene.frame_set(frame)
    graph = bpy.context.evaluated_depsgraph_get()
    lt,rt = [BVHTree.FromObject(o,graph) for o in (left,right)]
    assert not lt.overlap(rt), ('hands',frame)
    for obj in phones:
        tree = BVHTree.FromObject(obj,graph)
        assert not (lt.overlap(tree) or rt.overlap(tree)), (obj.name,frame)
    if frame in (1,145):
        assert all(np.allclose(b.matrix_basis,np.eye(4),atol=1e-5) for b in bones), frame
    assert np.allclose(bones['RightHand'].matrix,bones['RightHand'].bone.matrix_local,atol=1e-5)
    assert bones['LeftHand'].rotation_quaternion.angle < np.radians(25), ('wrist',frame)
    if 60 <= frame <= 100:
        assert bones['Head'].rotation_quaternion.angle > .25
        grip = bones['LeftHand']
        world = np.array(grip.matrix @ grip.bone.matrix_local.inverted())
        center = world[:3,:3]@(origin*scale)+world[:3,3]
        toward = np.asarray(bones['Head'].tail)-center
        normal = world[:3,:3]@(-basis[:,1]*scale)
        assert normal@toward > .86*unit*np.linalg.norm(toward), ('gaze',frame)
        skin = coords(left.evaluated_get(graph).data)
        local = (((skin-center)@world[:3,:3])/scale)@basis
        # No fingers across the upper half of the conversation.
        inside = (abs(local[:,0]) < 3.3) & (abs(local[:,2]) < 6)
        panel = local[inside & (local[:,1]<0)]
        assert len(panel) and panel[:,2].min()>-1.5, ('display',frame)
        closest = panel[panel[:,1].argmax()]
        gap = (front-closest[1])*unit*1000
        if not browse or frame==87:
            assert gap>2, ('hover',frame,gap)
        if not browse or not (65 <= frame <= 78 or 96 <= frame <= 98):
            continue
        assert 0 < gap < 1.5, (frame,gap)
        gaps.append(gap)
        if frame == 65:
            start = closest[2]
        if frame == 78:
            assert start-closest[2] > 1.5, ('swipe',start,closest)
print('OK', source.name, '145 frames', 'gap mm', np.round([min(gaps),max(gaps)],2) if gaps else 'read')
