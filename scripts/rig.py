"""Anatomical FK rig. All weights evaluated in the common source coordinate system."""
from anatomy import arms, legs, fit_arm, PALM, head_size, spine_offset
import bpy, numpy as np
from mathutils import Vector,Quaternion
A=np.array
deg=np.deg2rad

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
            path=fit_arm(digits[j],recipe)*mirror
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

def rig_scene(root,bones,scale):
    data=bpy.data.armatures.new('Humanoid')
    obj=bpy.data.objects.new('Rig',data);root.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
    for name,(h,t,parent) in bones.items():
        b=data.edit_bones.new(name)
        b.head=h*scale;b.tail=t*scale
        if parent:b.parent=data.edit_bones[parent]
        if parent and (b.parent.tail-b.head).length<.00001:b.use_connect=True
        if name in ('Jaw','LeftEye','RightEye'):
            # Local X follows the world X, so poses are symmetric and readable.
            direction=(b.tail-b.head).normalized()
            b.align_roll(Vector((1,0,0)).cross(direction))
    bpy.ops.object.mode_set(mode='OBJECT')
    obj.show_in_front=True;data.display_type='STICK';obj.select_set(False)
    return obj

def ramp(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)

def weights(section,points,bones):
    x,y,z=points.T
    prefix=section[:2];side='Left' if section.endswith(' L') else 'Right'
    one=np.ones(len(z));w={}
    if section.startswith('ACC/'):
        if section.startswith('ACC/purse/Chest/'):
            blend=ramp((z-99)/32)
            return {'Hips':1-blend,'Chest':blend}
        return {section.split('/')[2]:one}
    if prefix in ['01','02','03']:
        return {'Head':one}
    if prefix=='04':
        a=ramp((z-145)/6);b=ramp((z-152)/7)
        return {'UpperChest':1-a,'Neck':a-b,'Head':b}
    if section in ('07 Falda','06 Abrigo'):
        # A continuous panel follows each leg near its side. The centre blends
        # across the legs. Knee, hip and spine transitions never overlap.
        # A broader blend toward the hem avoids a sudden step at the centre.
        span=8+9*ramp((85-z)/32)
        left=ramp(.5+.5*x/span)
        legs=ramp((96-z)/16)
        knee=ramp((56-z)/12)
        a=ramp((z-97)/16)
        b=ramp((z-111)/14)
        c=ramp((z-125)/14)
        return {'Hips':1-legs-a,'Spine':a-b,'Chest':b-c,'UpperChest':c,
                'LeftUpperLeg':left*(legs-knee),'RightUpperLeg':(1-left)*(legs-knee),
                'LeftLowerLeg':left*knee,'RightLowerLeg':(1-left)*knee}
    if prefix in ['05','06']:
        a=ramp((z-97)/16);b=ramp((z-111)/14);c=ramp((z-125)/14)
        return {'Hips':1-a,'Spine':a-b,'Chest':b-c,'UpperChest':c}
    if prefix=='07':
        if 'Pierna' not in section:return {'Hips':one}
        a=ramp((95-z)/15);b=ramp((56-z)/12)
        return {'Hips':1-a,side+'UpperLeg':a-b,side+'LowerLeg':b}
    if prefix=='08':
        for name,mask in [('Left',x>0),('Right',x<=0)]:
            toe=ramp((y-bones[name+'Toes'][0][1]+2)/4)
            w[name+'Toes']=mask*toe;w[name+'Foot']=mask*(1-toe)
        return w
    upper,lower,hand=[side+j for j in ('UpperArm','LowerArm','Hand')]
    if prefix=='11' or 'Puño' in section:return {lower:one}
    def along(name):
        h,t,_=bones[name];d=t-h
        return (points-h)@(d/np.linalg.norm(d))
    if prefix=='09':
        a=ramp((along(upper)+4)/11);b=ramp((along(lower)+5)/10)
        return {side+'Shoulder':1-a,upper:a*(1-b),lower:a*b}
    if prefix!='10':raise ValueError(section)
    a=ramp((along(lower)+4)/8);b=ramp((along(hand)+2.8)/5.6)
    w={upper:1-a,lower:a-b,hand:b.copy()}
    # Use nearest phalanx chain per vertex and only blend within that chain.
    ids=np.flatnonzero(along(hand)>1.0)
    pts=points[ids];nearest=np.full(len(ids),np.inf);owner=np.zeros(len(ids),int)
    chains=[]
    for j,f in enumerate(['Index','Middle','Ring','Little','Thumb']):
        chain=[n for n in bones if n.startswith(side+f)]
        chains.append(chain)
        for n in chain:
            h,t,_=bones[n];d=t-h
            rel=pts-h
            err=rel-np.clip((rel@d)/(d@d),0,1)[:,None]*d
            distance=np.einsum('ij,ij->i',err,err)
            better=distance<nearest;nearest[better]=distance[better];owner[better]=j
    for j,chain in enumerate(chains):
        ii=ids[owner==j];prev=np.ones(len(ii))
        for m,n in enumerate(chain):
            h,t,_=bones[n];d=t-h
            transition=ramp((((points[ii]-h)@(d/np.linalg.norm(d)))+(1.3 if not m else .73))/(2.6 if not m else 1.46))
            active=np.minimum(prev,transition)
            if m==0:active*=b[ii]
            w[hand if not m else chain[m-1]][ii]-=active
            w[n]=np.zeros(len(x));w[n][ii]=active;prev=active
    return w

def bind(obj,section,armature,bones,scale,override=None):
    mesh=obj.data;v=np.empty(3*len(mesh.vertices),np.float32)
    mesh.vertices.foreach_get('co',v)
    groups=override or weights(section,v.reshape(-1,3)/scale,bones)
    total=np.zeros(len(mesh.vertices),int)
    for name,values in groups.items():
        q=np.rint(np.clip(values,0,1)*1000).astype(int)
        if not q.any():continue
        total+=q
        vg=obj.vertex_groups.new(name=name)
        indices=np.flatnonzero(q);order=indices[np.argsort(q[indices])]
        for batch in np.split(order,np.flatnonzero(np.diff(q[order]))+1):
            vg.add(batch.tolist(),float(q[batch[0]])/1000,'REPLACE')
    if np.max(abs(total-1000))>2:raise ValueError('Pesos incoherentes '+obj.name)
    bpy.context.view_layer.objects.active=obj;obj.select_set(True)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    obj.select_set(False)
    obj.parent=armature
    mod=obj.modifiers.new('Skin','ARMATURE');mod.object=armature

def movement(arm,include):
    # Rest, unilateral elbow/knee flexion with head and fingers, rest.
    sc=bpy.context.scene;sc.frame_start=1;sc.frame_end=49;sc.render.fps=24
    changes={'LeftLowerArm':((1,0,0),57),'LeftHand':((0,1,0),-11),'LeftUpperArm':((0,1,0),-13),
             'Head':((0,0,1),-22),'Chest':((0,0,1),5),'RightUpperLeg':((1,0,0),24),
             'RightLowerLeg':((1,0,0),-39),'RightFoot':((1,0,0),9)}
    for n in arm.pose.bones.keys():
        if n.startswith(('LeftIndex','LeftMiddle','LeftRing','LeftLittle')):changes[n]=((0,1,0),18)
    for frame,amount in [(1,0),(25,1),(49,0)]:
        for name,(axis,angle) in changes.items():
            p=arm.pose.bones[name];p.rotation_mode='QUATERNION'
            q=p.bone.matrix_local.to_quaternion()
            p.rotation_quaternion=q.inverted()@Quaternion(axis,deg(angle*amount))@q
            if include:p.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=name)
    if include:arm.animation_data.action.name='Prueba_movimiento'
    sc.frame_set(1)


def seat_phone(parts, scale):
    """Place rigid phone against the hand after remeshing and LOD reduction.

    Measure in design centimetres for consistent clearance at different heights.
    For textured LODs the whole support is tested, including transparent margins.
    """
    from mathutils.bvhtree import BVHTree
    phones = [o for o,s,_ in parts if s.startswith('ACC/phone/')]
    if not phones:
        return
    skin = next(o for o,s,k in parts if s=='10 Antebrazos L' and k=='Piel')
    def surface(obj):
        mesh = obj.data
        xyz = np.empty(3*len(mesh.vertices), dtype=np.float32)
        mesh.vertices.foreach_get('co', xyz)
        return xyz.reshape(-1,3)/scale, [p.vertices[:] for p in mesh.polygons]
    hand = BVHTree.FromPolygons(*surface(skin))
    cases = [surface(o) for o in phones]
    normal = np.array([-.53,.85,0.])
    def overlaps(distance):
        return any(hand.overlap(BVHTree.FromPolygons(v+distance*normal, f))
                   for v,f in cases)
    if not overlaps(0):
        return
    # Bracket the first clear position, then converge to within 0.1 mm.
    low, high = 0., .5
    while overlaps(high):
        low,high = high,high+.5
        if high>7.:
            raise ValueError('Revisar el contacto entre teléfono y mano')
    for _ in range(6):
        mid = (low+high)/2
        if overlaps(mid):
            low=mid
        else:
            high=mid
    shift = Vector((high+.025)*normal*scale)
    for obj in phones:
        for vertex in obj.data.vertices:
            vertex.co += shift
        obj.data.update()
