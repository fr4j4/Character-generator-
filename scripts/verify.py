"""Inspect exported GLB, including actual topology and bone influences."""
import json,struct,numpy as np
from face import MORPHS

def measure_rest(joints, stature, phone=False):
 """Read segment lengths from GLB bind joints (centimetres, Y up)."""
 def require(ok, message):
  if not ok:raise ValueError('Anatomía en reposo: '+message)
 def segment(a,b):
  return float(np.linalg.norm(joints['Left'+a]-joints['Left'+b]))
 for name in ('Hips','Spine','Chest','UpperChest','Neck','Head'):
  require(abs(joints[name][0])<.01,'eje desplazado en '+name)
 for name in ('UpperArm','LowerArm','Hand','UpperLeg','LowerLeg','Foot','Toes','MiddleDistal'):
  left,right=joints['Left'+name],joints['Right'+name]
  if phone and name=='MiddleDistal':
   # The left fingers wrap around the phone. Check reach from both wrists.
   for side in ('Left','Right'):
    reach=np.linalg.norm(joints[side+name]-joints[side+'Hand'])/stature
    require(.045<reach<.115,'alcance de la mano '+side)
   continue
  require(left[0]>0 and np.allclose(left, right*[-1,1,1],atol=.01),'asimetría en '+name)
 upper=segment('UpperArm','LowerArm')
 lower=segment('LowerArm','Hand')
 thigh=segment('UpperLeg','LowerLeg')
 shin=segment('LowerLeg','Foot')
 require(1.16<upper/lower<1.29 and .305<(upper+lower)/stature<.34,'longitud de brazos')
 require(1.02<thigh/shin<1.13 and .45<(thigh+shin)/stature<.48,'longitud de piernas')
 require(.49<joints['Hips'][1]/stature<.54,'altura de pelvis')
 require(.38<joints['RightMiddleDistal'][1]/stature<.45,'posición de los dedos')
 return {k:round(float(v),2) for k,v in dict(upper_arm=upper,forearm=lower,thigh=thigh,
         shin=shin,hip_height=joints['Hips'][1],wrist_height=joints['LeftHand'][1]).items()}

def verify(path,cap,demo,items=None,level=None,clips=(),phone_action=None):
 raw=path.read_bytes()
 magic,ver,size,n,kind=struct.unpack_from('<4s4I',raw)
 if (magic,ver,size,kind)!=(b'glTF',2,len(raw),0x4E4F534A):raise ValueError('Cabecera GLB')
 doc=json.loads(raw[20:20+n]);nodes=doc['nodes']
 def acc(i):
  a=doc['accessors'][i];b=doc['bufferViews'][a['bufferView']]
  dt=np.dtype({5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']])
  width={'VEC2':2,'SCALAR':1,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
  return np.ndarray((a['count'],width),dt,buffer=raw,offset=28+n+a.get('byteOffset',0)+b.get('byteOffset',0),strides=(b.get('byteStride',width*dt.itemsize),dt.itemsize))
 def check(ok,msg):
  if not ok:raise ValueError(path.name+' '+msg)
 check(not any('uri' in r for field in ['buffers','images'] for r in doc.get(field,[])),'recurso externo')
 parents={j:i for i,node in enumerate(nodes) for j in node.get('children',[])}
 external={};atlas_sources=set();groom_sources=set();skin_sources=set()
 accessories={};anchors={};stature=0;soles=[]
 total=0;hierarchy={};influenced=set();maxerr=0;vertices=0;morphs={}
 for node in nodes:
  if 'mesh' not in node:continue
  check('skin' in node,'malla sin vínculo '+node['name'])
  skin=doc['skins'][node['skin']];joints=skin['joints']
  rest=acc(skin['inverseBindMatrices'])
  check(len(rest)==len(joints) and np.isfinite(rest).all() and (np.abs(np.linalg.det(rest.reshape(-1,4,4)))>1e-9).all(),'matrices de reposo inválidas')
  if not anchors:
   xyz=np.linalg.inv(rest.reshape(-1,4,4).transpose(0,2,1))[:,:3,3]*100
   anchors={nodes[j]['name']:pt for j,pt in zip(joints,xyz)}
  for j in joints:
   hierarchy[nodes[j]['name']]=nodes[parents[j]]['name'] if parents.get(j) in joints else None
  names=doc['meshes'][node['mesh']].get('extras',{}).get('targetNames')
  if names:morphs[node['name']]=names
  for p in doc['meshes'][node['mesh']]['primitives']:
   at=p['attributes'];ix=acc(p['indices']);v=acc(at['POSITION'])
   check(p.get('mode',4)==4 and len(ix)%3==0 and ix.max()<len(v) and np.isfinite(v).all() and np.isfinite(acc(at['NORMAL'])).all(),'geometría')
   check('WEIGHTS_0' in at and 'JOINTS_0' in at and 'WEIGHTS_1' not in at,'influencias')
   w=acc(at['WEIGHTS_0']);j=acc(at['JOINTS_0'])
   err=np.max(np.abs(w.sum(axis=1)-1))
   check(j.max()<len(joints) and err<.0001 and w.min()>=0 and len(w)==len(j)==len(v),'pesos')
   influenced.update(nodes[joints[k]]['name'] for k in np.unique(j[w>0]))
   if node['name'].startswith('EXT/'):
    slot=node['name'].split('/')[1]
    stats=external.setdefault(slot,dict(triangles=0,textured=False))
    stats['triangles']+=len(ix)//3
    if 'material' in p and 'baseColorTexture' in doc['materials'][p['material']].get('pbrMetallicRoughness',{}):
     check('TEXCOORD_0' in at and np.isfinite(acc(at['TEXCOORD_0'])).all(),'UV externas inválidas')
     stats['textured']=True
   elif not node['name'].startswith('ACC/'):
    stature=max(stature,float(v[:,1].max())*100)
   if node['name'].startswith(('08 ','EXT/shoes/')):soles.append(v)
   if node['name'] in ('01 Rostro · Piel','01 Rostro · Labio','01 Rostro · Bermellón'):
    mat=doc['materials'][p['material']]
    if 'normalTexture' in mat:
     check('TEXCOORD_0' in at and np.isfinite(acc(at['TEXCOORD_0'])).all(),'UV de piel')
     for tex in (mat['normalTexture'],mat['pbrMetallicRoughness']['metallicRoughnessTexture']):
      skin_sources.add(doc['textures'][tex['index']]['source'])
   if node['name'] in ('01 Rostro · Cejas','02 Barba y bigote · Vello de barba','03 Cabello · Hebras'):
    hair=doc['materials'][p['material']]
    texture=hair['pbrMetallicRoughness'].get('baseColorTexture')
    check(texture is not None and hair.get('alphaMode') in ('BLEND','MASK') and hair.get('doubleSided'),'material de vello')
    groom_sources.add(doc['textures'][texture['index']]['source'])
    coords=acc(at['TEXCOORD_0'])
    check(len(coords)==len(v) and np.isfinite(coords).all() and coords.min()>=0 and coords.max()<=1,'UV de vello')
   if node['name'].startswith('ACC/'):
    _,item,bone,area=node['name'].split('/',3)
    used={nodes[joints[k]]['name'] for k in np.unique(j[w>0])}
    check(used==({bone,"Hips"} if item=="purse" and bone=="Chest" else {bone}),'hueso de accesorio '+item)
    amount=accessories.setdefault(item,dict(triangles=0,mode='mesh' if level=='high' else 'texture'))
    amount['triangles']+=len(ix)//3
    mat=doc['materials'][p['material']]
    tex=mat['pbrMetallicRoughness'].get('baseColorTexture')
    if level!='high':
     check(tex is not None and 'TEXCOORD_0' in at,'falta textura '+item)
     uv=acc(at['TEXCOORD_0'])
     check(len(uv)==len(v) and np.isfinite(uv).all() and uv.min()>=0 and uv.max()<=1 and np.ptp(uv,axis=0).min()>0,'UV inválidas')
     atlas_sources.add(doc['textures'][tex['index']]['source'])
     img=doc['images'][doc['textures'][tex['index']]['source']]
     check('bufferView' in img and mat.get('alphaMode') in ('BLEND','MASK'),'textura incompleta')
    else:check(tex is None,'geometría de alta esperada')
   maxerr=max(maxerr,float(err));total+=len(ix)//3;vertices+=len(v)
 check(len(groom_sources)<=1 and not groom_sources.intersection(atlas_sources),'atlas de vello')
 check(0<total<=cap,'presupuesto excedido '+str(total))
 face_bones=('Jaw','LeftEye','RightEye');rigged=any(b in hierarchy for b in face_bones)
 check(len(hierarchy)==(56 if rigged else 53) and hierarchy.get('Hips')=='Root' and hierarchy.get('Head')=='Neck','jerarquía')
 if rigged:
  check(all(hierarchy.get(b)=='Head' for b in face_bones),'huesos faciales bajo Head')
  skin=morphs.get('01 Rostro · Piel',[])
  check(set(MORPHS)<=set(skin),'morfos faciales incompletos en la piel del rostro')
 else:check(not morphs,'morfos inesperados sin rig facial')
 check(not (set(hierarchy)-influenced-{'Root'}),'sin influencias '+str(set(hierarchy)-influenced-{'Root'}))
 check(soles,'sin calzado')
 feet=np.concatenate(soles)
 for sign in [-1,1]:
  foot=feet[sign*feet[:,0]>0]
  check(len(foot) and abs(foot[:,1].min())<.003,'pie fuera del suelo')
 anatomy=measure_rest(anchors,stature,'phone' in accessories)
 moving=set()
 names={a.get('name') for a in doc.get('animations',[])}
 expected={'pose_'+c for c in clips}|({'Prueba_movimiento'} if demo else set())
 mobile={'read':'Leer_telefono','browse':'Usar_telefono'}.get(phone_action)
 if mobile:expected.add(mobile)
 check(names==expected,'clips distintos de lo pedido '+str(sorted(names)))
 for animation in doc.get('animations',[]):
  # The phone action has its own channel and duration checks in mobile_motion.
  if mobile and animation.get('name')==mobile:continue
  if animation.get('name')!='Prueba_movimiento':
   targets={nodes[ch['target']['node']]['name'] for ch in animation['channels']}
   check({'LeftIndexProximal','RightIndexProximal','LeftHand','RightThumbDistal'}<=targets,'clip de mano incompleto '+animation['name'])
   continue
  for ch in animation['channels']:
   values=acc(animation['samplers'][ch['sampler']]['output'])
   if np.ptp(values,axis=0).max()>.01:moving.add(nodes[ch['target']['node']]['name'])
 if demo:
  indices={'LeftIndexProximal','RightIndexProximal'} if 'phone' in accessories else {'LeftIndexProximal'}
  check({'Head','LeftLowerArm','RightLowerLeg'}<=moving and indices & moving,'clip sin movimiento')
 if items is not None:
  check(set(items)==set(accessories),'accesorios distintos de la receta')
  if items and level!='high':
   check(len(atlas_sources)==1 and (external or len(doc.get('images',[]))==1+len(groom_sources)+len(skin_sources)),'debe haber un solo atlas')
   view=doc['bufferViews'][doc['images'][next(iter(atlas_sources))]['bufferView']]
   start=28+n+view.get('byteOffset',0)
   image=raw[start:start+view['byteLength']]
   check(image[:8]==b'\x89PNG\r\n\x1a\n','atlas no integrado')
   width,height=struct.unpack_from('>II',image,16)
   groups=sum(dict(cap=1,watch=1,phone=1,backpack=5,bag=1,purse=3,jewelry=3)[item] for item in items)
   expected=(512 if level=='medium' else 256)*(4 if groups>3 else 2)
   check(width==height==expected,'resolución de atlas incorrecta')
  for name,info in accessories.items():
   check(info['triangles']>20 if level=='high' else info['triangles']<=80,'geometría de accesorio '+name)
 return dict(external=external,anatomy_cm=anatomy,file=path.name,detail=level,accessories=accessories,limit=cap,triangles=total,vertices=vertices,max_error=maxerr,hierarchy=hierarchy,moving=sorted(moving),morphs=morphs)
