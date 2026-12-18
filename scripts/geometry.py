"""Parametric geometry. Author in centimetres, +Y forward. Export in metres."""
import gzip,json,math,groom
from shape import morph
from features import deform, ear_offset
from options import level, GARMENTS
import numpy as np
from scipy.interpolate import PchipInterpolator as PC,CubicSpline as CS
from scipy.spatial.transform import Rotation
from numpy import pi,sin,cos,sqrt,exp,abs,clip,stack,array as A,linspace as L
def rot(x=0,y=0,z=0):return Rotation.from_euler('xyz',[x,y,z],degrees=True).as_matrix()
I=np.eye(3);O=np.zeros(3)
def unit(v):return v/np.maximum(1e-10,np.linalg.norm(v,axis=-1,keepdims=True))
def xyz(x,y,z):return stack(np.broadcast_arrays(x,y,z),-1)
def powr(x,q):return np.sign(x)*abs(x)**q
def g(x):return exp(-x*x)
def smooth(x):x=clip(x,0,1);return x*x*(3-2*x)
def val(p,t):return PC(L(0,1,len(p)),p)(t) if np.ndim(p)>0 else p
def path(p,n):return CS(L(0,1,len(p)),p)(L(0,1,n))
def polar(n):return np.arange(n)*2*pi/n
meshes={}; mats={}; sec='';M=I;D=O
def part(name,d=O,m=I):
 global sec,D,M
 sec=name;D=A(d);M=m
def mat(k,c,r=.6,met=0,bump=0):mats[k]=(c,r,met,bump);return k
def grid(k,p,wrap=True,cap=False,flip=False,thin=True,drop=None,*,resample=True):
 a,b,_=p.shape;key=(sec,k)
 # Thin sampling first. Keep contour endpoints and preserve finger separation.
 if not thin:
  # Face rig: the grid keeps its full density (a mouth hole must exist at every LOD).
  # Remember how many triangles the thinned grid would have had, so export can keep the budget.
  rate=max(.26,min(1,(budget/530000)**.39)) if budget<1000000 else 1
  na,nb=(max(5,round(a*rate)),max(5,round(b*rate))) if budget<1000000 and (a>15 or b>13) else (a,b)
  FACE.setdefault('equivalent',{})[sec+'|'+k]=2*(na-1)*(nb if wrap else nb-1)
 elif resample and not sec.startswith('ACC/') and budget<1000000 and a>=7 and b>=6 and sec!='10 Antebrazos':
  rate=max(.26,min(1,(budget/530000)**.39))
  if a>15 or b>13:
   ia=np.linspace(0,a-1,max(5,round(a*rate))).round().astype(int)
   ib=np.linspace(0,b if wrap else b-1,max(5,round(b*rate)),endpoint=not wrap).round().astype(int)
   p=p[ia][:,ib];a,b,_=p.shape
 if np.linalg.det(M)<0:flip=not flip
 if key not in meshes:meshes[key]=[[],[],0]
 vs,fs,j=meshes[key];pts=p.reshape(-1,3)@M.T+D;vs.append(pts);meshes[key][2]+=len(pts)
 f=np.arange(j,j+a*b).reshape(a,b);q=np.roll(f,-1,1)
 ff=stack([f[:-1],q[:-1],q[1:],f[1:]],-1)
 if not wrap:ff=ff[:,:-1]
 if drop is not None:
  # Drop quads whose four corners are all flagged (used for the mouth opening).
  q2=np.roll(drop,-1,1);hole=drop[:-1]&q2[:-1]&q2[1:]&drop[1:]
  ff=ff[~(hole if wrap else hole[:,:-1])]
 ff=ff.reshape(-1,4)
 if cap:
  for row in [f[0,::-1],f[-1]]:
   fs.append(np.array([row if not flip else row[::-1]]))
 fs.append(ff if not flip else ff[:,::-1])
def ball(k,c,r,m=I,n=24,h=15,q=1):
 t=polar(n);a=L(-pi/2+.0001,pi/2-.0001,h)[:,None]
 grid(k,(xyz(powr(cos(t)*cos(a),q),powr(sin(t)*cos(a),q),powr(sin(a),q))*r)@m.T+c,True,True)
def tube(k,p,w,d=None,n=10,ref=None,cap=True,q=1):
 p=A(p);v=unit(np.gradient(p,axis=0));t=polar(n)
 if ref is None:
  ref=I[np.argmin(abs(v).max(0))]
 b=unit(np.cross(v,ref));a=np.cross(b,v)
 def dim(s):
  if np.ndim(s)==0:return s
  return (A(s) if len(s)==len(p) else val(s,L(0,1,len(p))))[:,None,None]
 grid(k,p[:,None,:]+a[:,None,:]*powr(cos(t),q)[None,:,None]*dim(w)+b[:,None,:]*powr(sin(t),q)[None,:,None]*dim(w if d is None else d),True,cap)
def line(k,p,w,d=None,n=10,h=18,**kw):tube(k,path(p,h),w,d,n,**kw)
def loft(k,P,n=64,h=48,q=1,deform=None,cap=True):
 P=A(P);z=L(P[0,0],P[-1,0],h)[:,None];x,y,w,d=PC(P[:,0],P[:,1:])(z).transpose(2,0,1);t=polar(n)[None,:]
 p=xyz(x+w*powr(sin(t),q),y+d*powr(cos(t),q),z)
 if deform:p=deform(p,t,z)
 grid(k,p,True,cap,True)

digits=[];dorsal=[];hand_frame={}
FACE={}  # face rig data: landmarks, jaw weights, morph deltas (empty without the rig)

def head_pre(s,v,recipe):
 """Face deformation shared by every head layer, before the final shape morph."""
 v=deform(v,recipe)
 chin=smooth((164-v[:,2])/7)
 v[:,0]=(v[:,0]+1)*recipe['face']*(1+chin*(recipe['jaw']-1))-1
 nose=g((v[:,0]+1)/2.1)*g((v[:,2]-164)/2.25)*smooth((v[:,1]-9)/3)
 v[:,1]+=(recipe['nose']-1)*nose*2.05
 if recipe.get('finish')=='natural' and s.startswith(('01','02')):
  # The whole lip seam and the neighbouring skin tilt together by less than a millimetre.
  asym=.063 if recipe['seed']%2 else -.063
  v[:,2]+=asym*np.tanh((v[:,0]+1)/1.7)*g((v[:,2]-161)/1.9)*smooth((v[:,1]-7)/2)
 if s.startswith('03') and recipe['cap']:
  # Keep the upper locks under the cap even at coarse LODs.
  v[:,2]-=.94*smooth((v[:,2]-172)/5)
 return v

def head_chain(s,v,recipe):
 """Complete source-to-export chain of a head point set (meshes and rig landmarks alike)."""
 return morph(s,head_pre(s,v,recipe),recipe)

def surfaces(config,limit):
 """Yield the exact rest surfaces before topology reduction and texture baking."""
 global rng,R,meshes,mats,recipe,budget
 meshes={};mats={};recipe={**{k:v[0] for k,v in GARMENTS.items()},**config};budget=limit
 groom.UV.clear();digits.clear();dorsal.clear();hand_frame.clear();FACE.clear()
 rng=np.random.default_rng(recipe['seed']);R=rng.uniform
 part('00')
 import runpy
 from pathlib import Path
 runpy.run_path(str(Path(__file__).with_name('human.py')))
 import wardrobe
 wardrobe.make(recipe)
 palette={'Piel':recipe['skin'],'Cabello':recipe['hair'],'Avellana':recipe['eyes'],
          'Algodón':recipe['tee'],'Sarga verde petróleo':recipe['shirt'],'Chino':recipe['pants']}
 for base,family in [('Piel',['Pómulo','Pliegues','Labio','Bermellón','Nudillos','Uñas','Borde ungueal']),
                     ('Cabello',['Mechones','Castaño','Puntas','Barba','Vello fino','Pestañas']),
                     ('Sarga verde petróleo',['Puños','Costura de sarga','Interior del puño','Vista']),
                     ('Chino',['Pespunte','Dobladillo','Sombra']),('Algodón',['Ribete'])]:
  rgb=lambda c:A(list(bytes.fromhex(c)),float)
  for key in family:
   v=rgb(palette[base])*(rgb(mats[key][0])/rgb(mats[base][0]))**.79
   palette[key]=bytes(clip(v,0,255).astype('uint8')).hex()
 if recipe['sex']=='female':
  for key,tint in [('Labio','963e44'),('Bermellón','bd5054')]:
   palette[key]=bytes(((rgb(palette[key])+rgb(tint))/2).astype('uint8')).hex()
 for key,c in palette.items():mats[key]=(c,*mats[key][1:])
 basic=recipe.get('face_rig','none')=='basic'
 if basic:
  import face as fc
  FACE['rig']='basic'
  FACE['bones']={n:[head_chain('01 Rostro',A([h]),recipe)[0].tolist(),head_chain('01 Rostro',A([t]),recipe)[0].tolist()] for n,(h,t) in FACE.pop('landmarks').items()}
  FACE['jaw']={};FACE['morphs']={}
 for (s,k),(vs,fs,l) in meshes.items():
  if s.startswith('02') and not recipe['beard']:continue
  if s.startswith('03') and recipe['cut']=='bald':continue
  if s.startswith('11') and not recipe['watch']:continue
  v=np.concatenate(vs)
  if s[:2] in ('01','02','03'):
   src=v;v=head_pre(s,v,recipe)
  if s.startswith('ACC/jewelry/Head/ear'):
   v+=ear_offset(int(s.split('ear')[-1]),recipe)
  v=morph(s,v,recipe)
  if basic and s[:2] in ('01','02') and k not in fc.EYEBALL:fc.attach(FACE,s,k,src,v,recipe,head_chain)
  if s.startswith('11'):s='ACC/watch/RightLowerArm/dial'
  if not np.isfinite(v).all():raise ValueError(s)
  yield s,k,v,fs

def build(config,limit,destination):
 from pathlib import Path
 data=[]
 for s,k,v,fs in surfaces(config,limit):
  f=[]
  for batch in fs:f.extend(batch.tolist())
  data.append([s,k,v.round(5).tolist(),f])
 mode=level(config,limit)
 uv={}
 if mode!='high' and any(d[0].startswith('ACC/') for d in data):
  from atlas import make_atlas
  data,uv=make_atlas(data,mats,mode,Path(destination).with_name('atlas.png'),config)
 groom.save(recipe,limit,Path(destination).parent)
 if recipe.get('finish')=='natural':
  import dermis
  dermis.bake(Path(destination).parent,recipe['seed'],limit)
 with gzip.open(destination,'wt',compresslevel=1) as file:json.dump([recipe,mats,data,dict(joints=digits,dorsal=dorsal,frame=hand_frame),uv,FACE],file,separators=(',',':'))
