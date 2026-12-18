import bpy,sys,math,os,gzip,json,numpy as np
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import rig
import portrait,groom
import face as fc
from anatomy import design_height
from options import compact_pleats
from mathutils import Vector
args=sys.argv[sys.argv.index('--')+1:];fn=args[0]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES';sc.cycles.samples=int(os.getenv('SAMPLES','5'));sc.cycles.use_denoising=False;sc.cycles.max_bounces=4;sc.cycles.diffuse_bounces=2;sc.cycles.glossy_bounces=2
sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG';sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast';sc.view_settings.exposure=-.16
world=bpy.data.worlds.new('Luz ambiental');sc.world=world;world.use_nodes=True;world.node_tree.nodes.get('Background').inputs[0].default_value=(.40,.52,.65,1);world.node_tree.nodes.get('Background').inputs[1].default_value=.26
def color(hex):return [((int(hex[i:i+2],16)/255+.055)/1.055)**2.4 for i in [0,2,4]]+[1]
def make(k,c,r,met,bump):
 m=bpy.data.materials.new(k);m.diffuse_color=color(c);m.use_nodes=True;nodes=m.node_tree.nodes;link=m.node_tree.links.new;bs=nodes.get('Principled BSDF')
 bs.inputs['Base Color'].default_value=color(c);bs.inputs['Roughness'].default_value=r;bs.inputs['Metallic'].default_value=met
 if k=="Piel":bs.inputs["Subsurface Weight"].default_value=.08;bs.inputs["Subsurface Scale"].default_value=.003
 if k=="Boca":bs.inputs['Emission Color'].default_value=color('5a1f1d');bs.inputs['Emission Strength'].default_value=.25
 # Inside the mouth the teeth get little direct light; a faint glow of their own colour keeps them readable
 # (as subsurface light does in real teeth) without lighting the cavity.
 if k in ("Dientes","Dientes inferiores"):bs.inputs['Emission Color'].default_value=color(c);bs.inputs['Emission Strength'].default_value=.22 if k=='Dientes inferiores' else .08
 if k=="Reflejo":bs.inputs['Emission Color'].default_value=color(c);bs.inputs['Emission Strength'].default_value=1.6
 if bump:
  tex=nodes.new('ShaderNodeTexNoise');tex.location=(-600,-200);tex.inputs['Scale'].default_value=185 if k in ('Piel','Pómulo') else (1450 if bump<.2 else 950);tex.inputs['Detail'].default_value=3
  uv=nodes.new('ShaderNodeTexCoord');uv.location=(-850,-200);link(uv.outputs['Generated'] if k in ('Piel','Pómulo') else uv.outputs['Object'],tex.inputs[0])
  b=nodes.new('ShaderNodeBump');b.location=(-240,-230);b.inputs['Distance'].default_value=.00028;b.inputs['Strength'].default_value=bump;link(tex.outputs['Fac'],b.inputs['Height']);link(b.outputs[0],bs.inputs['Normal'])
 return m

cap=int(args[1]);demo=bool(int(args[2]));sc.cycles.samples=int(args[3])
with gzip.open('data.gz','rt') as file:recipe,mats,objs,hand,uv,face=json.load(file)
natural=recipe.get('finish')=='natural'
sc['acabado_natural']=natural
mt={k:make(k,*v) for k,v in mats.items()}
if natural:
 for key in ('Pupila','Menisco'):
  bs=mt[key].node_tree.nodes.get('Principled BSDF')
  bs.inputs['Coat Weight'].default_value=.66
  bs.inputs['Coat Roughness'].default_value=.067
  bs.inputs['Roughness'].default_value=.16
  bs.inputs['Coat IOR'].default_value=1.38
cards=groom.bind(mt)
if uv:
 atlas=bpy.data.images.load(os.path.abspath('atlas.png'));atlas.pack()
 material=make('Atlas','ffffff',.66,0,0);mt['Atlas']=material
 nodes=material.node_tree.nodes;link=material.node_tree.links.new
 tex=nodes.new('ShaderNodeTexImage');tex.image=atlas;tex.location=(-410,25)
 bs=nodes.get('Principled BSDF')
 link(tex.outputs['Color'],bs.inputs['Base Color'])
 link(tex.outputs['Alpha'],bs.inputs['Alpha'])
 material.use_backface_culling=False
 material.surface_render_method='DITHERED'
root=bpy.data.collections.new('Personaje');sc.collection.children.link(root)
height=recipe['height']*.01
max_z=design_height(recipe)
scale=np.array([1,-1,1])*height/max_z
parts=[];source={}
def tri(ob):
 return sum(len(p.vertices)-2 for p in ob.data.polygons)
def select(ob):
 bpy.context.view_layer.objects.active=ob
 ob.select_set(True)
def reduce_mesh(ob,ratio):
 select(ob)
 mod=ob.modifiers.new('Presupuesto','DECIMATE')
 mod.ratio=ratio;mod.use_collapse_triangulate=True
 if 'protect' in ob.vertex_groups:mod.vertex_group='protect';mod.invert_vertex_group=True
 bpy.ops.object.modifier_apply(modifier=mod.name)
 ob.select_set(False)
for s,k,v,f in objs:
 if not s.startswith('ACC/') and cap<24000 and s!='06 Bomber' and (k in ('Hilo','Costura de sarga','Pespunte','Pliegues','Miel','Vista','Interior del puño','Sombra','Cuero vivo') or (s[:2]=='08' and k in ('Ribete','Acero'))):continue
 if cap<50000 and k in ('Borde ungueal','Nudillos','Hilo','Interior del puño'):continue
 if not s.startswith('ACC/') and cap<22000 and (s[:2]=='11' and k not in ('Cuero','Acero','Esfera') or k in ('Pespunte','Cuero vivo','Costura de sarga','Pliegues')):continue
 coll=bpy.data.collections.get(s)
 if not coll:coll=bpy.data.collections.new(s);root.children.link(coll)
 mesh=bpy.data.meshes.new(s+' · '+k)
 mesh.from_pydata((np.array(v)*scale).tolist(),[],f);mesh.flip_normals();mesh.update()
 mesh.materials.append(mt[k]);ob=bpy.data.objects.new(mesh.name,mesh);coll.objects.link(ob)
 if k in cards:
  layer=mesh.uv_layers.new(name='UVMap')
  for loop in mesh.loops:layer.data[loop.index].uv=cards[k][loop.vertex_index]
 if s in uv:
  layer=mesh.uv_layers.new(name='UVMap')
  for loop in mesh.loops:layer.data[loop.index].uv=uv[s][loop.vertex_index]
 if face and s=='01 Rostro' and k=='Piel':
  # Decimation would close the mouth opening: keep the vertices around its edge.
  lips=np.concatenate([np.array(o[2]) for o in objs if o[0]=='01 Rostro' and o[1] in ('Labio','Bermellón')])
  low,high=lips.min(0)-.5,lips.max(0)+.5;vv=np.array(v);edges={}
  for poly in f:
   for i,a in enumerate(poly):
    e=(min(a,poly[i-1]),max(a,poly[i-1]));edges[e]=edges.get(e,0)+1
  edge=np.unique([i for e,c in edges.items() if c==1 for i in e]);edge=edge[((vv[edge]>=low)&(vv[edge]<=high))[:,[0,2]].all(1)]
  edge=set(edge.tolist());ring=edge|{i for poly in f if edge.intersection(poly) for i in poly}
  # The eyelids too: their morphs fold and unfold small reliefs that a coarse mesh would turn into bumps.
  # (Only with room to spare: at small budgets the rest of the skin would collapse into long slivers.)
  bx,lo,hi=2.6,-1.6,2.2
  for n in (('LeftEye','RightEye') if cap>=80000 else ()):
   d=vv-np.array(face['bones'][n][0]);ring|=set(np.flatnonzero((abs(d[:,0])<bx)&(d[:,2]>lo)&(d[:,2]<hi)&(d[:,1]>-2)).tolist())
  ring.update(face.get('lid_edges',()))
  ob.vertex_groups.new(name='protect').add(sorted(ring),1.,'REPLACE')
 if s.startswith('10') and k=='Piel':
  select(ob)
  mesh.remesh_voxel_size=np.clip(.0017*(90000/cap)**.37,.00059,.0023)*height/1.81
  bpy.ops.object.voxel_remesh()
  m=ob.modifiers.new('Pulido','SMOOTH');m.factor=.62;m.iterations=4
  bpy.ops.object.modifier_apply(modifier=m.name)
  ob.select_set(False)
 parts.append((ob,s,k))
 if face and s[:2] in ('01','02') and (s+'|'+k in face['jaw'] or k in fc.EYEBALL):source[ob.name]=(np.array(v)*scale,f)
reports={}
if recipe.get('assets'):
 import asset_fit
 reports,refs=asset_fit.attach(parts,root,scale,make)
if 'nedo' in recipe:
 import drape
 drape_report=drape.run(parts,scale[2],recipe['nedo'],args[5])
# Allocate more faces to facial landmarks and articulated regions than to small trim.
counts=np.array([tri(ob) for ob,s,k in parts])
priorities=np.array([{'01':1.7,'02':.7,'03':.73,'04':.5,'05':.75,'06':1.04,'07':1.15,'08':.62,'09':1.1,'10':.44 if k=='Piel' else .36,'11':.38,'AC':1.12}[s[:2]] for ob,s,k in parts])
for i,(_,_,k) in enumerate(parts):
 if k=='Imported':priorities[i]=2.1
if cap<32000:
 for i,(ob,s,k) in enumerate(parts):
  if s.startswith('03') and k=='Cabello':priorities[i]=2.55
  if s.startswith('01') and k=='Piel':priorities[i]=1.15
  if s.startswith('10') and k=='Piel':priorities[i]=.21
  if s.startswith('06') and k=='Sarga verde petróleo':priorities[i]=2.1
  if s=='06 Bomber' and k=='Vista':priorities[i]=2.8
  if s=='07 Falda' and k=='Chino':priorities[i]=2.6
# Reserve the exact panel cost before allocating the remaining triangles.
fixed=np.array([k in cards or (recipe.get('finish')=='natural' and k=='Pestañas') or compact_pleats(recipe,cap) and s=='07 Falda' and k=='Chino'
                for _,s,k in parts])
for i,(ob,s,k) in enumerate(parts):
 if face and s=='01 Rostro' and k=='Piel' and face.get('lid_edges'):
  # Offset the cost of the fixed lid rings so the rest of the face can still deform.
  priorities[i]*=1+4000/cap
 # The unthinned face skin must not take budget from the rest of the character.
 if face and s+'|'+k in face.get('equivalent',{}):priorities[i]*=face['equivalent'][s+'|'+k]/counts[i]
if sum(counts)>cap:
 low,high=0,5
 for _ in range(32):
  mid=(low+high)/2
  estimate=np.minimum(counts,np.maximum(28,counts*priorities*mid))
  if np.where(fixed,counts,estimate).sum()>cap*.99:high=mid
  else:low=mid
 for (ob,_,_),count,p,keep in zip(parts,counts,priorities,fixed):
  if keep:continue
  ratio=max(28/count,p*low)
  if ratio<1 and ob.name.split(' · ')[0] not in uv:reduce_mesh(ob,ratio)
 for _ in range(4):
  number=sum(tri(ob) for ob,s,k in parts)
  if number<=cap:break
  for (ob,s,k),keep in zip(parts,fixed):
   if not keep and tri(ob)>100 and s not in uv:reduce_mesh(ob,cap/number*.95)
for ob,s,k in parts:
 if 'protect' in ob.vertex_groups:ob.vertex_groups.remove(ob.vertex_groups['protect'])
def face_setup(ob,s,k):
 """Transfer jaw weights and morph deltas from the full source mesh to the reduced one."""
 mesh=ob.data;n=len(mesh.vertices);co=np.empty(3*n,np.float32);mesh.vertices.foreach_get('co',co);co=co.reshape(-1,3)
 if k in fc.EYEBALL:
  left=(co[:,0]>0).astype(float);return {'LeftEye':left,'RightEye':1-left}
 key=s+'|'+k;sv,sf=source[ob.name]
 from mathutils.bvhtree import BVHTree
 from mathutils.interpolate import poly_3d_calc
 tree=BVHTree.FromPolygons(sv.tolist(),[tuple(p) for p in sf])
 jaw=np.array(face['jaw'][key]);morphs={}
 for name,m in face['morphs'].get(key,{}).items():
  dense=np.zeros((len(sv),3));dense[m['i']]=np.array(m['d'])*scale;morphs[name]=dense
 weight=np.zeros(n);delta={name:np.zeros((n,3)) for name in morphs}
 for i,p in enumerate(co):
  where,_,index,_=tree.find_nearest(Vector(p.tolist()));poly=sf[index]
  w=poly_3d_calc([Vector(sv[j].tolist()) for j in poly],where)
  weight[i]=sum(a*jaw[j] for a,j in zip(w,poly))
  for name,dense in morphs.items():delta[name][i]=sum(a*dense[j] for a,j in zip(w,poly))
 live={name:d for name,d in delta.items() if np.abs(d).max()>1e-7}
 if live:
  ob.shape_key_add(name='Basis',from_mix=False)
  for name in fc.MORPHS:
   if name in live:
    block=ob.shape_key_add(name=name,from_mix=False);block.data.foreach_set('co',(co+live[name]).astype(np.float32).ravel());block.value=0
 return {'Jaw':weight,'Head':1-weight}
rig.seat_phone(parts,scale,recipe)
bones=rig.skeleton(hand['joints'],recipe,face)
arm=rig.rig_scene(root,bones,scale)
if 'nedo' in recipe:drape.clear_layers(parts,scale[2],drape_report)
extra_weights=asset_fit.transfer(parts,scale,bones,refs) if reports else {}
for ob,s,k in parts:
 ob.data.validate(verbose=False)
 if not len(ob.data.polygons):raise ValueError('Pieza vacía '+ob.name)
 ob.data.polygons.foreach_set('use_smooth',[True]*len(ob.data.polygons))
 rig.bind(ob,s,arm,bones,scale,face_setup(ob,s,k) if ob.name in source else extra_weights.get(ob))
rig.movement(arm,demo,recipe['phone'])
frames=rig.hand_frames(hand,recipe,bones,scale)
clips=json.loads(Path('poses.json').read_text()) if Path('poses.json').exists() else {}
report=dict(axes={k:dict(flex_axis=[round(float(x),5) for x in v['flex_axis']],abd_axis=[round(float(x),5) for x in v['abd_axis']],
                         rest_flex=round(v['rest_flex'],2),rest_abd=round(v['rest_abd'],2)) for k,v in frames.items()},contacts={})
# Overlap added by each pose over the rest pose, per hand, in mm.
skins={side:next(o for o,s,k in parts if s=='10 Antebrazos '+side[0].upper() and k=='Piel') for side in ('left','right')}
if clips:
 rig.pose_hands(arm,{},frames);bpy.context.view_layer.update()
 rest={side:rig.hand_contacts(arm,skins[side],side.capitalize()) for side in skins}
for clip,data in clips.items():
 for key in data['keys']:
  rig.pose_hands(arm,key,frames);bpy.context.view_layer.update()
  report['contacts'][f"{clip}@{key['frame']}"]={side:{k:round(max(0,v-rest[side][k]),2) for k,v in rig.hand_contacts(arm,skins[side],side.capitalize()).items()} for side in skins if key.get(side)}
rig.bake_clips(arm,clips,frames)
Path('hands.json').write_text(json.dumps(report))
skeleton=dict(scale=scale.tolist(),bones={n:[h.tolist(),t.tolist(),p] for n,(h,t,p) in bones.items()},
 frames={n:dict(flex_axis=v['flex_axis'].tolist(),abd_axis=v['abd_axis'].tolist(),rest_flex=float(v['rest_flex']),rest_abd=float(v['rest_abd'])) for n,v in frames.items()})
Path('skeleton.json').write_text(json.dumps(skeleton))
bpy.context.view_layer.update()
mobile=recipe.get('phone_action') in ('read','browse')
if mobile:
 import mobile_motion
 motion=mobile_motion.animate(arm,bones,scale,parts,recipe,recipe['phone_action'])
 Path('mobile.json').write_text(json.dumps(motion))
if 'nedo' in recipe:drape.audit(parts,drape_report,demo,scale[2])
if reports:asset_fit.inspect_fit(parts,reports,demo)
portrait.paint(parts,recipe['seed'],natural)
bpy.ops.export_scene.gltf(filepath=os.path.abspath(fn+'.glb'),export_format='GLB',export_yup=True,export_materials='EXPORT',export_skins=True,export_morph=True,export_animations=demo or bool(clips),export_def_bones=False,export_animation_mode='ACTIONS')
import joints
arm['joint_limits']=json.dumps(joints.table(joints.from_glb(skeleton,fn+'.glb',recipe['joint_laxity']),recipe['joint_laxity']),separators=(',',':'))
portrait.fibers(parts)
studio=bpy.data.collections.new('Estudio');sc.collection.children.link(studio)
def aim(ob,t):ob.rotation_euler=(Vector(t)-ob.location).to_track_quat('-Z','Y').to_euler()
def light(name,loc,energy,sz,col):
 a=bpy.data.lights.new(name,'AREA');a.energy=energy;a.shape='DISK';a.size=sz;a.color=col;o=bpy.data.objects.new(name,a);studio.objects.link(o);o.location=loc;aim(o,(0,0,1.28))
if natural:
 # Broad key camera-left, gentle fill and a warm backlight grazing the hair.
 light('Ventana',(-2.48,-1.75,3.32),218,2.38,(1,.924,.875))
 light('Rebote',(1.44,-2.1,1.76),38,2.6,(.72,.84,1))
 light('Contorno',(1.26,1.46,2.67),174,1.55,(1,.83,.69))
 light('Reflejo ocular',(.36,-2.38,2.28),10,.48,(.9,.96,1))
else:
 light('Ventana',(-2.6,-2.1,3.35),252,2.55,(1,.91,.84));light('Rebote',(1.6,-2.35,2.0),46,2.6,(.70,.83,1));light('Contorno',(1.65,1.0,2.75),165,1.4,(1,.85,.72))
ca=bpy.data.cameras.new('Retrato');cam=bpy.data.objects.new('Cámara',ca);studio.objects.link(cam);sc.camera=cam;ca.type='ORTHO'
bpy.ops.mesh.primitive_plane_add(size=200);plane=bpy.context.object;plane.name='Fondo';plane.data.materials.append(make('Estudio','b4b6b3',.84,0,0));sc.collection.objects.unlink(plane);studio.objects.link(plane)
def shot(x,y,z,a,b,size,w,h):
 t=Vector((x/100,-y/100,z/100));a,b=math.radians(a),math.radians(b);cam.location=t+4*Vector((math.sin(a)*math.cos(b),-math.cos(a)*math.cos(b),math.sin(b)));aim(cam,t);ca.ortho_scale=size/100;sc.render.resolution_x=w;sc.render.resolution_y=h

def view(angle):
 shot(0,0,height*50,angle,4,height*116,800,1000)
if natural:
 # Keep full-body orthographic views for QA and an editable portrait camera in the studio.
 portrait_cam=cam.copy();portrait_cam.data=ca.copy();studio.objects.link(portrait_cam)
 portrait_cam.name='Retrato 78 mm'
 target=Vector((0,-.035,164*scale[2]))
 portrait.place_camera(portrait_cam,target,18,.435*height/1.8,.062)
view(-12)
for a in bpy.context.screen.areas:
 if a.type=='VIEW_3D':
  v=a.spaces.active;v.region_3d.view_distance=height*1.6;v.region_3d.view_location=(0,0,height/2);v.region_3d.view_rotation=cam.rotation_euler.to_quaternion();v.shading.color_type='MATERIAL';v.overlay.show_overlays=False
studio.hide_viewport=True
bpy.context.view_layer.objects.active=arm;arm.select_set(True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(fn+'.blend'),compress=True)
for suffix,angle,frame in [('frente',-12,1),('espalda',154,1)]+([('prueba',18,71 if mobile else 25)] if demo else []):
 sc.frame_set(frame);view(angle);sc.render.filepath=os.path.abspath(fn+'-'+suffix+'.png')
 bpy.ops.render.render(write_still=True)
if len(args)>4 and int(args[4]):
 # Use fixed design landmarks so portraits of different variants can be compared.
 sc.frame_set(1)
 for suffix,angle in [('rostro',0),('tres-cuartos',32)]:
  if natural:
   plane.visible_camera=False
   sc.camera=portrait_cam
   portrait.place_camera(portrait_cam,target,angle if angle else 12,.45*height/1.8,.062)
   sc.render.resolution_x=640;sc.render.resolution_y=720
  else:shot(0,0,165.5*scale[2]*100,angle,0,37*scale[2]*100,640,720)
  sc.render.filepath=os.path.abspath(fn+'-'+suffix+'.png')
  bpy.ops.render.render(write_still=True)
