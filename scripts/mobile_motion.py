"""FK animation baked from two-link arm solves in the generator's design frame."""
import math
import numpy as np
from grip import phone_pose,unit

A=np.array
I=np.eye(3)
MIRROR=np.diag([1.,-1.,1.])
X,Y,Z=I
END=145


def smooth(frame,start,end):
    u=np.clip((frame-start)/(end-start),0.,1.)
    return u*u*(3-2*u)


def turn(axis,degrees):
    x,y,z=unit(axis)
    k=A([[0,-z,y],[z,0,-x],[-y,x,0]])
    a=math.radians(degrees)
    return I+math.sin(a)*k+(1-math.cos(a))*k@k


def frame_of(axis,hint):
    a=unit(axis)
    c=unit(np.cross(a,hint))
    return np.column_stack((a,np.cross(c,a),c))


def arm_pose(bones,side,goal,hand,pole):
    """Solve the wrist analytically, then roll the forearm toward the palm."""
    a,b,c=[side+k for k in ('UpperArm','LowerArm','Hand')]
    shoulder,elbow,wrist=[bones[k][0] for k in (a,b,c)]
    upper,lower=elbow-shoulder,wrist-elbow
    length=np.linalg.norm(goal-shoulder)
    along=unit(goal-shoulder)
    height=(upper@upper-lower@lower+length**2)/(2*length)
    radius=upper@upper-height**2
    if radius<=0:
        raise ValueError('Teléfono fuera de alcance de '+side)
    hinge=shoulder+height*along+math.sqrt(radius)*unit(pole-(pole@along)*along)
    up,low=hinge-shoulder,goal-hinge
    r1=frame_of(up,low)@frame_of(upper,lower).T
    r2=frame_of(low,up)@frame_of(lower,upper).T
    direction=unit(low)
    # Remove the twist component from the wrist delta (swing-twist decomposition).
    delta=hand@r2.T
    axis=A([delta[2,1]-delta[1,2],delta[0,2]-delta[2,0],delta[1,0]-delta[0,1]])
    twist=2*math.degrees(math.atan2(axis@direction,1+np.trace(delta)))
    r2=turn(direction,twist)@r2
    return {a:r1,b:r1.T@r2,c:r2.T@hand}


def right_hand(bones):
    wrist=bones['RightHand'][0]
    forward=unit(bones['RightMiddleProximal'][0]-wrist)
    across=bones['RightIndexProximal'][0]-bones['RightLittleProximal'][0]
    back=unit(np.cross(across,forward))
    flex=unit(np.cross(forward,back))
    d=A([.80,.53,-.12])
    rotation=turn(d,56)@frame_of(d,[0,-.54,.85])@frame_of(forward,back).T
    finger={}
    tip=bones['RightIndexProximal'][0]-wrist
    for name,angles in [('Index',(-16,-22,-8)),('Middle',(-23,-34,-17)),
                        ('Ring',(-26,-39,-15)),('Little',(-32,-43,-18))]:
        chain=I
        for joint,angle in zip(('Proximal','Intermediate','Distal'),angles):
            key='Right'+name+joint
            finger[key]=turn(flex,angle)
            if name=='Index':
                chain=chain@finger[key]
                h,t,_=bones[key]
                tip=tip+chain@(t-h)
    return rotation,rotation@tip,finger


def interaction(frame):
    # In screen coordinates, scroll upward, hover and tap a reply.
    s=smooth(frame,65,78)
    t=smooth(frame,81,93)
    hover=1-smooth(frame,53,64)+smooth(frame,78,84)-smooth(frame,90,96)+smooth(frame,98,104)
    # Approach around the curled left fingers before lowering the pad.
    arc=1-smooth(frame,47,63)+smooth(frame,99,114)
    return (7*arc-.39+.38*s-.56*t,1.84-3.25*s+3.68*t,1.84*hover+6*arc)


def pose(bones,origin,basis,f,mode,pad):
    lift=smooth(f,6,38)*(1-smooth(f,112,145))
    focus=smooth(f,1,32)*(1-smooth(f,108,138))
    tap=smooth(f,39,95)*(1-smooth(f,96,108))
    sway=math.sin((f-19)*math.pi/43)
    center=A([1.8+.56*sway,35.4+.63*math.sin(f*.11),129.5+.73*sway-.22*tap])
    target=frame_of([-.98,.19,.14],[.05,.69,-.74])
    target=turn(Z,-2.5*sway)@turn(X,1.7*math.sin(f*.14))@target
    rotation=target@basis.T
    wrist=center+rotation@(bones['LeftHand'][0]-origin)
    left=arm_pose(bones,'Left',wrist,rotation,A([.62,-.1,-1.]))
    result={k:(v,lift) for k,v in left.items()}
    result.update(Neck=(turn(X,-13.5),focus),Head=(turn(X,-19.5-1.3*sway-tap)@turn(Z,-2.5),focus))
    if mode=='browse':
        reach=smooth(f,30,55)*(1-smooth(f,104,129))
        x,z,hover=interaction(f)
        aim=center+target@A([x,pad-hover,z])
        orient,tip,curl=right_hand(bones)
        right=arm_pose(bones,'Right',aim-tip,orient,A([-.56,-.03,-1.]))
        result.update({k:(v,reach) for k,v in right.items()})
        result.update({k:(v,smooth(f,27,53)*(1-smooth(f,106,132))) for k,v in curl.items()})
    return result


def device(parts,scale,recipe):
    """Account for the final hand contact correction applied after simplification."""
    from asset_fit import coords
    origin,basis=phone_pose(recipe)
    local=np.concatenate([(coords(ob.data)/scale-origin)@basis for ob,s,k in parts
                          if s.startswith('ACC/phone/')])
    shift=(local[:,0].min()+local[:,0].max())*.5
    return origin+basis[:,0]*shift,basis,float(local[:,1].min())


def animate(arm,bones,scale,parts,recipe,mode):
    import bpy
    from mathutils import Matrix,Quaternion
    scene=bpy.context.scene
    scene.frame_start=1
    scene.frame_end=END
    origin,basis,front=device(parts,scale,recipe)
    # Offset the distal bone by the thickness of its finger pad in design cm.
    pad=front-.50*recipe.get("hand_size",1.)
    if arm.animation_data and arm.animation_data.action:
        arm.animation_data.action.use_fake_user=True
        arm.animation_data.action=None
    for pb in arm.pose.bones:
        pb.matrix_basis=Matrix.Identity(4)
    prev={}
    for f in range(1,END+1):
        for name,(r,t) in pose(bones,origin,basis,f,mode,pad).items():
            pb=arm.pose.bones[name]
            pb.rotation_mode='QUATERNION'
            base=pb.bone.matrix_local.to_quaternion()
            q=base.inverted()@Matrix(MIRROR@r@MIRROR).to_quaternion()@base
            q=Quaternion((1,0,0,0)).slerp(q,float(t))
            if name in prev and prev[name].dot(q)<0:
                q.negate()
            prev[name]=q.copy()
            pb.rotation_quaternion=q
            pb.keyframe_insert(data_path='rotation_quaternion',frame=f,group=name)
    arm.animation_data.action.name='Usar_telefono' if mode=='browse' else 'Leer_telefono'
    scene.frame_set(1)
    return dict(clip=arm.animation_data.action.name,frames=END,fps=scene.render.fps,
                swipe=[65,78] if mode=="browse" else None,
                tap=[96,98] if mode=="browse" else None)


def check_export(path,motion):
    """Check the actual phone clip separately from the diagnostic action."""
    import json,struct
    with path.open('rb') as stream:
        stream.seek(12)
        size,kind=struct.unpack('<II',stream.read(8))
        doc=json.loads(stream.read(size))
    actions={a['name']:a for a in doc.get('animations',[])}
    clip=motion['clip']
    if not {clip,'Prueba_movimiento'}<=actions.keys():
        raise ValueError('Falta una de las animaciones de teléfono en el GLB')
    action=actions[clip]
    required={'LeftUpperArm','LeftLowerArm','LeftHand','Head','Neck'}
    if clip=='Usar_telefono':
        required.update(['RightLowerArm','RightHand','RightIndexDistal'])
    for channel in action['channels']:
        target=channel['target']
        if target['path']!='rotation':
            continue
        sampler=action['samplers'][channel['sampler']]
        times=doc['accessors'][sampler['input']]
        if math.isclose(times['max'][0]-times['min'][0],
                        (motion['frames']-1)/motion['fps'],abs_tol=.001):
            required.discard(doc['nodes'][target['node']]['name'])
    if required:
        raise ValueError('Animación incompleta en '+clip+': '+', '.join(sorted(required)))
    return sorted(actions)
