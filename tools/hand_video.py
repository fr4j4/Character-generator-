"""Render a hand clip close-up: blender -b model.blend -P tools/hand_video.py -- out_dir start end [camera_offset]"""
import bpy,sys,math
from mathutils import Vector,Quaternion
a=sys.argv[sys.argv.index('--')+1:];out=a[0];start,end=int(a[1]),int(a[2])
cam_off=Vector(tuple(map(float,a[3].split(',')))) if len(a)>3 else Vector((.2,-.32,.06))
sc=bpy.context.scene
arm=next(o for o in sc.objects if o.type=='ARMATURE')
for t in arm.animation_data.nla_tracks:t.mute=True
arm.animation_data.action=bpy.data.actions['pose_showcase']
def turn(name,axis,deg):
 p=arm.pose.bones[name];p.rotation_mode='QUATERNION';q=p.bone.matrix_local.to_quaternion()
 p.rotation_quaternion=q.inverted()@Quaternion(axis,math.radians(deg))@q
turn('RightUpperArm',(1,0,0),-28);turn('RightLowerArm',(1,0,0),-95)
sc.render.resolution_x=540;sc.render.resolution_y=540
sc.cycles.samples=10
import os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import render_device;print('Render device:',render_device.setup(sc))
cam=sc.camera;cam.data.type='PERSP';cam.data.lens=85
sc.frame_set(start)
pb=arm.pose.bones['RightHand']
target=arm.matrix_world@(pb.head+(pb.tail-pb.head)*1.3)
cam.location=target+cam_off
cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
for f in range(start,end+1):
 sc.frame_set(f);sc.render.filepath=f'{out}/f{f:04d}.png';bpy.ops.render.render(write_still=True)
