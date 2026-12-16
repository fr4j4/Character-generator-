"""Skeleton and hand frames of the FK rig, in the generator's source coordinates. No Blender.

rig.py re-exports both functions, so Blender and plain Python build the same bones.
"""
from anatomy import arms, legs, fit_arm, PALM, head_size, spine_offset, design_height
import numpy as np
A=np.array

def skeleton(digits,recipe,face=None):
    bones={}
    def bone(name,head,tail,parent):
        bones[name]=(A(head,float),A(tail,float),parent)
    bone('Root',[0,0,0],[0,0,12],None)
    names=['Hips','Spine','Chest','UpperChest','Neck','Head']
    spine=[[0,0,93],[0,0,105],[0,-.7,118],[0,-1.4,132],[0,0,148],[0,1.5,159],[0,2.55,178]]
    for joint in spine[1:5]:
        joint[1]+=spine_offset(joint[2],recipe)
    spine[-1]=head_size(np.array(spine[-1]),recipe)
    for j,n in enumerate(names):bone(n,spine[j],spine[j+1],names[j-1] if j else 'Root')
    # Optional face rig: design positions come through the same chain as the meshes.
    for name,(head,tail) in (face or {}).get('bones',{}).items():
        bone(name,head,tail,'Head')
    for side,s in [('Left',1),('Right',-1)]:
        mirror=A([-s,1,1])
        sh,el,wr=A(arms(recipe))*mirror
        palm=fit_arm(PALM,recipe)*mirror
        bone(side+'Shoulder',[s*3.3,spine_offset(145,recipe),145],sh,'UpperChest')
        bone(side+'UpperArm',sh,el,side+'Shoulder')
        bone(side+'LowerArm',el,wr,side+'UpperArm')
        bone(side+'Hand',wr,palm,side+'LowerArm')
        for j,name in enumerate(['Index','Middle','Ring','Little','Thumb']):
            offset=5 if recipe['phone'] and side=='Left' else 0
            path=fit_arm(digits[offset+j],recipe)*mirror
            suffix=['Proximal','Intermediate','Distal'] if j!=4 else ['Metacarpal','Proximal','Distal']
            parent=side+'Hand'
            for i,seg in enumerate(suffix):
                n=side+name+seg
                bone(n,path[i],path[i+1],parent)
                parent=n
        hip,knee,ankle,toe,tip=legs(recipe,s)
        bone(side+'UpperLeg',hip,knee,'Hips')
        bone(side+'LowerLeg',knee,ankle,side+'UpperLeg')
        bone(side+'Foot',ankle,toe,side+'LowerLeg')
        bone(side+'Toes',toe,tip,side+'Foot')
    return bones


def hand_frames(hand, recipe, bones, scale):
    """Anatomical axes and rest angles of both hands, in armature space (metres, Z up).

    The geometry stores the right hand: joints, the dorsal direction at each bone
    midpoint and the palm frame. Fit them like the skeleton, mirror for the left
    side and convert to armature axes. Directions use the sign of the scale only.
    """
    import hand as H
    sign = np.sign(scale)
    def fit_dir(point, direction, recipe):
        point = A(point, float)
        return fit_arm(point+.5*A(direction), recipe)-fit_arm(point, recipe)
    palmar, frame, scaled = {}, {}, {}
    for side, s in [('Left', 1), ('Right', -1)]:
        mirror = A([-s, 1, 1])
        for j, name in enumerate(['Index', 'Middle', 'Ring', 'Little', 'Thumb']):
            raw = A(hand['joints'][j])
            digit = 'thumb' if name == 'Thumb' else name.lower()
            for i, bone in enumerate(H.BONES[digit]):
                mid = (raw[i]+raw[i+1])/2
                palmar[side+bone] = -fit_dir(mid, hand['dorsal'][j][i], recipe)*mirror*sign
        f = hand['frame']
        frame[side] = dict(palmar=fit_dir(PALM, f['palmar'], recipe)*mirror*sign,
                           radial=fit_dir(PALM, f['radial'], recipe)*mirror*sign)
    for name, (h, t, parent) in bones.items():
        scaled[name] = (h*scale, t*scale, parent)
    return H.axes(scaled, palmar, frame)


def export_scale(recipe):
    """Source centimetres to Blender metres, as export.py scales the meshes (Y mirrored)."""
    return np.array([1,-1,1])*recipe['height']*.01/design_height(recipe)

