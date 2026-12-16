"""Inspect exported GLB, including actual topology and bone influences."""
import json,struct,numpy as np
def verify(path,cap,demo):
 raw=path.read_bytes()
 magic,ver,size,n,kind=struct.unpack_from('<4s4I',raw)
 if (magic,ver,size,kind)!=(b'glTF',2,len(raw),0x4E4F534A):raise ValueError('Cabecera GLB')
 doc=json.loads(raw[20:20+n]);nodes=doc['nodes']
 def acc(i):
  a=doc['accessors'][i];b=doc['bufferViews'][a['bufferView']]
  dt=np.dtype({5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']])
  width={'SCALAR':1,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
  return np.ndarray((a['count'],width),dt,buffer=raw,offset=28+n+a.get('byteOffset',0)+b.get('byteOffset',0),strides=(b.get('byteStride',width*dt.itemsize),dt.itemsize))
 def check(ok,msg):
  if not ok:raise ValueError(path.name+' '+msg)
 check(not any('uri' in r for field in ['buffers','images'] for r in doc.get(field,[])),'recurso externo')
 parents={j:i for i,node in enumerate(nodes) for j in node.get('children',[])}
 total=0;hierarchy={};influenced=set();maxerr=0;vertices=0
 for node in nodes:
  if 'mesh' not in node:continue
  check('skin' in node,'malla sin vínculo '+node['name'])
  skin=doc['skins'][node['skin']];joints=skin['joints']
  rest=acc(skin['inverseBindMatrices'])
  check(len(rest)==len(joints) and np.isfinite(rest).all() and (np.abs(np.linalg.det(rest.reshape(-1,4,4)))>1e-9).all(),'matrices de reposo inválidas')
  for j in joints:
   hierarchy[nodes[j]['name']]=nodes[parents[j]]['name'] if parents.get(j) in joints else None
  for p in doc['meshes'][node['mesh']]['primitives']:
   at=p['attributes'];ix=acc(p['indices']);v=acc(at['POSITION'])
   check(p.get('mode',4)==4 and len(ix)%3==0 and ix.max()<len(v) and np.isfinite(v).all() and np.isfinite(acc(at['NORMAL'])).all(),'geometría')
   check('WEIGHTS_0' in at and 'JOINTS_0' in at and 'WEIGHTS_1' not in at,'influencias')
   w=acc(at['WEIGHTS_0']);j=acc(at['JOINTS_0'])
   err=np.max(np.abs(w.sum(axis=1)-1))
   check(j.max()<len(joints) and err<.0001 and w.min()>=0 and len(w)==len(j)==len(v),'pesos')
   influenced.update(nodes[joints[k]]['name'] for k in np.unique(j[w>0]))
   maxerr=max(maxerr,float(err));total+=len(ix)//3;vertices+=len(v)
 check(0<total<=cap,'presupuesto excedido '+str(total))
 check(len(hierarchy)==53 and hierarchy.get('Hips')=='Root' and hierarchy.get('Head')=='Neck','jerarquía')
 check(not (set(hierarchy)-influenced-{'Root'}),'sin influencias '+str(set(hierarchy)-influenced-{'Root'}))
 moving=set()
 for animation in doc.get('animations',[]):
  for ch in animation['channels']:
   values=acc(animation['samplers'][ch['sampler']]['output'])
   if np.ptp(values,axis=0).max()>.01:moving.add(nodes[ch['target']['node']]['name'])
 if demo:check({'Head','LeftLowerArm','RightLowerLeg','LeftIndexProximal'}<=moving,'clip sin movimiento')
 else:check(not doc.get('animations'),'animación inesperada')
 return dict(file=path.name,limit=cap,triangles=total,vertices=vertices,max_error=maxerr,hierarchy=hierarchy,moving=sorted(moving))
