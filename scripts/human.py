"""Mateo family. Anatomical landmarks use the same coordinates as rig.py."""
from geometry import *
from features import ear_points
from anatomy import legs, TOE_OUT, leg_gain, fit_arm, fit_sleeve, WRIST, ELBOW, finger_radius
import geometry as geo
import clothes
import grip as phone_grip
import face as fc
feminine=recipe['sex']=='female'
natural=recipe.get('finish')=='natural'
fine=budget>=80000
medium_hair=budget>=24000
if natural:
 brow_hair=mat('Cejas',recipe['hair'])
 whiskers=mat('Vello de barba',recipe['hair'])
 strands=mat('Hebras',recipe['hair'])
basic=recipe.get('face_rig','none')=='basic'

skin=mat('Piel','c48260',.53,0,.09); blush=mat('Pómulo','ba7255',.56,0,.08); crease=mat('Pliegues','985138')
lip=mat('Labio','aa574a',.47);rose=mat('Bermellón','bc6759',.45)
ink=mat('Comisuras','4a211e');black=mat('Pupila','140f12',.25)
white=mat('Esclerótica','e3d4c2',.25);shine=mat('Reflejo','fff9eb',.12)
iris=mat('Avellana','6b492e',.28);dark=mat('Limbo','32201a',.27);honey=mat('Miel','a16c35',.37)
hair=mat('Cabello','251a19',.49,0,.14);lash=mat('Pestañas','251a19',.49,0,.14);lock=mat('Mechones','33231e',.49,0,.14);glint=mat('Castaño','463029',.51);tip=mat('Puntas','583e2f',.5)
beard=mat('Barba','36231f',.67,0,.25);stubble=mat('Sombra de barba','734533',.67,0,.25)
steel=mat('Acero','a5a4a0',.29,.82);brass=mat('Latón','c99053',.32,.73)

part('01 Rostro',[-1,3.7,167],rot(0,0,0))
prof=PC([-11.8,-11.55,-10.9,-9.5,-8.3,-6.4,-4,-2,0,1.6,3.6,5.8,7.5,9.1,10.35,11.2,11.65],
[[.15,6.6,.2],[2,5.8,2.1],[3.7,4.3,4],[5.5,2.2,6.1],[6.2,1,7.2],[6.55,0,8.4],[6.93,-.52,8.85],[7.31,-.75,9.07],[7.25,-.88,8.98],[7.24,-.84,9.33],[7.49,-.9,9.36],[7.25,-1,9.06],[6.81,-1,8.42],[5.85,-.97,7.17],[4.46,-.85,5.45],[2.72,-.8,3.43],[.07,-.65,.12]])
def detail(x,z):
 u=abs(x)
 y=.56*g((u-4.4)/2.1)*g((z+1.97)/1.71)-.84*g((u-3.09)/1.9)*g(z/1.15)+.65*g((u-2.85)/2.36)*g((z-1.39+.055*u)/.75)
 y+=.41*g((u-3.2)/2.65)*g((z-3)/3.2)-.36*g((u-5.4)/1.7)*g((z+5.4)/2)
 y+=.86*g(x/3.37)*g((z+6.26)/2.19)+.98*g(x/2.82)*g((z+10.04)/1.37)-.27*g(x/1.6)*g((z+8.38)/.48)
 y+=g(x/(.82+.22*g((z+3.3)/1.4)))*(1.84*g((z+1.63)/2.73)+1.27*g((z+3.39)/.94))*smooth((z+4.85)/1.12)
 y+=.97*g((u-1.21)/.62)*g((z+3.76)/.64)+.36*g(x/.34)*g((z+4.36)/.51)
 y+=.13*g((u-.39)/.22)*g((z+5.29)/.66)-.12*g((u-1.73+.51*(z+4.15))/.24)*g((z+5.15)/1.17)
 return y
def front(x,z):
 w,c,d=np.moveaxis(prof(z),-1,0);return c+d*sqrt(clip(1-abs(x/w)**2.55,0,1))+detail(x,z)
def skull(t,z):
 w,c,d=np.moveaxis(prof(z),-1,0);x=w*sin(t);y=c+d*np.where(cos(t)>0,sqrt(clip(1-abs(sin(t))**2.55,0,1)),cos(t))+detail(x,z)*smooth(cos(t)*4)
 return xyz(x,y,z)
if basic:
 # Full-density skin so the mouth opening exists at every LOD.
 T=polar(240)[None,:];P=skull(T,L(-11.8,11.65,215)[:,None])
 # The skin under each lid ring sinks out of the way: only the ring is seen there, in every pose.
 P[...,1]-=sum(fc.lid_sink(s,P[...,0],P[...,2]) for s in (1,-1))*(cos(T)>0)
 grid(skin,P,True,True,True,thin=False,drop=fc.mouth_hole(P[...,0],P[...,2],cos(T)>.3))
else:grid(skin,skull(polar(240)[None,:],L(-11.8,11.65,215)[:,None]),True,True,True)
def on(x,z,off=.02):return xyz(x,front(x,z)+off,z)
for s in [-1,1]:
 # nostrils, alar folds
 ball(ink,[s*.94,front(.94,-4.13)+.02,-4.13],[.395,.095,.145],rot(36,-s*14,-s*7))
 t=L(0,1,24);line(crease,on(s*(1.5+.32*sin(t*pi)), -3.39-1.07*t),[.004,.028,.006])
 # Keep ear vertices together for the same deformation as the earring anchor.
 ear_start={key:len(meshes[(geo.sec,key)][0]) if (geo.sec,key) in meshes else 0 for key in (skin,blush,crease)}
 # contoured ears
 center=A([s*7.23,-.95,-1.0]);B=rot(-9,0,-s*61)
 def ear(a,b,c):return xyz(a*s,b,c)@B.T+center
 ball(skin,center,[1.69,.77,3.08],B,40,32)
 ball(blush,ear(.14,.62,.3),[1.18,.18,2.17],B)
 ball(crease,ear(-.12,.795,-.24),[.58,.07,.94],B)
 t=L(-1.16,3.74,55);tube(skin,ear(1.41*cos(t)+.22*sin(t),.53+.14*sin(t),2.64*sin(t)),A([.05,.24,.26,.18,.08])*(1+2.7*(recipe["helix_width"]-1)),n=12)
 for p in [[(.17,-1.86),(.34,-1.05),(.67,.3),(.31,1.17),(-.13,1.44)],[(.58,.54),(.72,1.16),(.56,1.79)],[(-.95,-.71),(-.52,-.4),(-.68,.34)]]:
  pp=path(p,23);tube(skin,ear(pp[:,0],.82,pp[:,1]),[.045,.19,.17,.05])
 for key,first in ear_start.items():
  chunks=meshes[(geo.sec,key)][0]
  for j in range(first,len(chunks)):
   chunks[j]=ear_points(chunks[j],recipe)
 # eye surface and eyelids
 def eye(t,f=1):return fc.eye(s,t,f)
 def eY(x,z):return fc.eY(s,x,z)
 t=polar(88)[None,:]
 def iris_radius(r):
  # Preserve the shared pupil/iris boundary and vary only the outer iris rings.
  return r*(recipe['pupil_size'] if r<=.27 else recipe['iris_size'])
 rings=[(dark,.55,.63,.015),(iris,.26,.56,.023),(honey,.235,.345,.026),(black,.0001,.27,.04)]
 shines=[(-.21,.22,.061),(.12,-.16,.021)] if natural else [(-.19,.28,.081),(.16,-.17,.03)]
 def dome(r):
  return .018*g(r/.52) if natural else 0.
 if basic:
  # A real globe: a sphere turning on its own centre (the eye bone). The iris and pupil are concentric
  # discs on it, so they stay round in every gaze direction and the lids never cut into them; the sclera
  # runs far under the lids, so no gap opens when the eye turns.
  c,Rg=fc.globe(s)
  # The sclera reaches .38 cm past the opening in every direction and then curls back into the head.
  cap=fc.globe_cap(s,t);f=L(.001,1,30)[:,None]
  curl=np.concatenate([fc.on_globe(s,f*cap,t),fc.on_globe(s,cap+A([.05,.1])[:,None],t,-A([.15,.5])[:,None])])
  grid(white,curl,True,False,s==-1)
  for k,ri,ro,bias in rings:
   r=L(iris_radius(ri),iris_radius(ro),7)[:,None];grid(k,fc.on_globe(s,r/Rg,t,bias+.03*(1-r)+dome(r)),True,False,s==-1)
  for dx,dz,rr in shines:
   ball(shine,fc.on_globe(s,np.hypot(dx,dz-.025)/Rg,np.arctan2(dz-.025,s*dx),.09 if natural else .074),[rr,.031,rr],n=12,h=9)
 else:
  x,z=eye(t,L(.001,1,16)[:,None]);ball_y=eY(x,z)
  grid(white,xyz(x,ball_y,z),True,False,s==-1)
  for k,ri,ro,bias in rings:
   r=L(iris_radius(ri),iris_radius(ro),7)[:,None];x=s*3.08+r*cos(t);z=clip(.085+r*sin(t),-.416+.08*(x*s-3.12),.576+.08*(x*s-3.12));grid(k,xyz(x,eY(x,z)+bias+.03*(1-r)+dome(r),z),True,False,False)
  for dx,dz,rr in shines:
   x=s*3.08+dx;z=.06+dz;ball(shine,[x,eY(x,z)+(.09 if natural else .074),z],[rr,.031,rr],n=12,h=9)
 if basic:
  # Anatomical lids: a margin with thickness, pretarsal skin over the globe, a crease groove and the
  # orbital fold above it (upper lid only), a flat lower lid with a soft lid-cheek groove, flat corners.
  # The ring meets the face skin tangentially, so no edge shows where it ends.
  xx,yy,zz=fc.lid_ring(s,t,front,recipe['lid_crease'])
  if budget<80000:
   # Keep the two close rows at the eyelid margin even when the rest is sampled sparsely.
   nt=22 if budget<24000 else 24
   cols=np.rint(np.arange(nt)*xx.shape[1]/nt).astype(int)
   lid=xyz(xx,yy,zz)[[0,1,5,10,15,20]][:,cols]
   start=geo.meshes[geo.sec,skin][2]
   geo.FACE.setdefault('lid_edges',[]).extend(range(start,start+len(lid)*nt))
   grid(skin,lid,True,False,s==-1,resample=False)
  else:
   grid(skin,xyz(xx,yy,zz),True,False,s==-1)
  for a,b,k,w in [(0,pi,lash,[.01,.05,.045,.018]),(pi,2*pi,blush,[.012,.025,.014])]:
   x,z=eye(L(a,b,38));tube(k,xyz(x,fc.gY(s,x,z)+fc.LID_EDGE-.01,z),A(w)*(.36 if natural else 1.),n=8)
  # No drawn crease line: the groove in the ring (fc._lid_y) shades the real lid crease.
 else:
  x,z=eye(t);y=eY(x,z);f=L(0,1,15)[:,None];xx=x+s*.89*f*cos(t);zz=z+f*(.88*sin(t))
  yy=(1-smooth(f))*(y+.028)+smooth(f)*(front(xx,zz)-.055)+.13*sin(pi*f)+.067*g((f-.15)/.15)
  grid(skin,xyz(xx,yy,zz),True,False,s==-1)
  for a,b,k,w in [(0,pi,hair,[.012,.068,.057,.023]),(pi,2*pi,blush,[.019,.038,.021])]:
   x,z=eye(L(a,b,38));tube(k,xyz(x,eY(x,z)+.067,z),A(w)*(.4 if natural else 1.),n=8)
  t=L(.12,3.08,40);x,z=eye(t);x+=s*.46*cos(t);z+=(.48+1.65*(recipe["lid_crease"]-1))*sin(t);tube(crease,xyz(x,.43*eY(*eye(t))+.57*front(x,z)+.125,z),[.01,.036,.027,.007])
 if natural:
  wet=mat('Menisco','b68068',.14)
  t=L(3.24,6.17,49 if fine else 27)
  x,z=eye(t)
  depth=fc.gY(s,x,z)+fc.LID_EDGE+.002 if basic else eY(x,z)+.093
  tube(wet,xyz(x,depth,z-.019),[.004,.021,.018,.005],n=5,cap=False)
 # brows
 t=L(0,1,44)
 def brow(t):
  lateral=1.03+2.4*(recipe['brow_spacing']-1)+4.32*t*recipe['brow_span']
  peak=t+3.6*(1-recipe['brow_peak'])*t*(1-t)
  arch=(.57 if feminine else .44)+2.65*(recipe['brow_arch']-1)
  elevation=(1.42 if feminine else 1.22)+3.6*(recipe['brow_height']-1)
  tail=(3.1*(recipe['brow_tail']-1)-.33)*t**4
  return s*lateral,elevation+arch*sin(pi*peak*.94)+tail+.09*s
 brow_scale=1+3.2*(recipe['brow_thickness']-1)
 if natural:
  # A shallow curved strip over the brow bone, with a different grain on each side.
  t=L(0,1,24 if fine else 15 if medium_hair else 9)[None,:]
  x,z=brow(t)
  v=L(-1,1,6 if fine else 4 if medium_hair else 3)[:,None]
  half=val([.31,.47,.40,.29,.07],t)*brow_scale*(.9 if feminine else 1.12)
  z=z-v*half+s*.044*sin(4.2*t)
  groom.card(brow_hair,on(x,z,.053+.065*(1-v*v)), 'brow' if s==1 else 'brow2',s<0)
 else:
  x,z=brow(t);tube(hair,on(x,z,.074),A([.035,.13,.12,.085,.02])*brow_scale,A([.08,.235,.18,.11,.01] if feminine else [.12,.346,.27,.19,.01])*brow_scale,n=14,ref=[0,1,0])
  for i in range(min(94,budget//5500)):
   a=R(0,.98);u=L(a,min(a+.126,1.02),6);x,z=brow(u);z+=brow_scale*R(-.32,.14)*(1-a)+L(-.03,.24*(1-a),6);tube(rng.choice([lock,hair,glint]),on(x,z,.19-.09*a),[.017,.024,.002],n=4,cap=False)
# lips
t=L(-1,1,93)[None,:];f=L(0,1,14)[:,None];x=2.57*t
z=fc.seam(t)
for up in [1,-1]:
 dz=(1-t**2)*(.52+.21*g((abs(t)-.23)/.17) if up==1 else .78)
 zz=z+up*dz*f
 yy=front(x,zz)+(.27*(1-f)+.24*sin(pi*f))*(1-t**2)-.015
 grid(lip if up==1 else rose,xyz(x,yy,zz),False,False,up>0)
if basic:
 # Two thin lip edges instead of one tube across the seam: each follows its own lip when the jaw opens.
 for up in (1,-1):tube(ink,on(.94*x,fc.seam(.94*t)+up*.03,.2*(1-t*t))[0],[.01,.02,.022,.018,.006],n=6)
else:tube(ink,on(x,z,.288*(1-t*t))[0],[.014,.038,.046,.034,.01],n=8)
if basic:
 cavity=mat('Boca','2a1012',.7);teeth=mat('Dientes','e9e2cf',.3);lower=mat('Dientes inferiores','f2ebdc',.28);gum=mat('Encía','b4585a',.36);tongue=mat('Lengua','ae5257',.45)
 behind=[]
 def inside(p,first=0):
  # Everything in the mouth stays behind the skin surface: y < front-.2.
  fr=front(p[...,0],p[...,2]);p[...,1]=np.minimum(p[...,1],fr-.2);behind.append((fr-p[...,1])[first:].min());return p
 for ap in fc.arches(front,6 if budget>=50000 else 4):
  up=ap['side']>0
  # Inner lip (mucosa) from the lip edge back to the vestibule, then gum and palate (or floor).
  t=ap['t'];x=ap['lip_x'];zs=fc.seam(t);F=front(x,zs)
  edge=xyz(x,F+.27*(1-t**2)-.015,zs);end=ap['profile'][0]
  # The inner lip turns towards the vestibule right away, hugging the teeth: no shelf in front of them.
  f=L(0,1,7)[:,None];mid=edge+xyz(0*x,-.5+0*x,ap['side']*.45+0*x)
  sheet=(1-f)[...,None]**2*edge+2*(f*(1-f))[...,None]*mid+(f[...,None]**2)*end
  grid(lip if up else rose,inside(sheet,1),False,False,up)
  grid(gum,inside(ap['profile']),False,False,not up)
  for c,r,ang in ap['teeth']:
   grid(teeth if up else lower,inside(fc.tooth(c,r,ang,ap['side'])),True,True,up)
 tg=fc.tongue(front)
 grid(tongue,inside(tg),True,True)
 grid(cavity,inside(fc.cavity(front)),True,False,True,thin=False)
 geo.FACE['interior_margin']=float(min(behind))
 geo.FACE['landmarks']={'Jaw':(A([0,.65,-1.9])+geo.D,A([0,front(0,-10.4),-10.4])+geo.D)}
 for s,n in [(1,'Left'),(-1,'Right')]:geo.FACE['landmarks'][n+'Eye']=(fc.globe(s)[0]+geo.D,fc.globe(s)[0]+A([0,1.6,0])+geo.D)
for s in [-1,1]:
 if natural:
  lr=np.random.default_rng(recipe['seed']*7+(s>0))
  for upper,n in [(True,56 if fine else 29 if medium_hair else 13),(False,26 if fine else 13 if medium_hair else 6)]:
   for i in range(n):
    angle=.14+2.80*(i+lr.uniform(.16,.84))/n
    t=angle if upper else 2*pi-angle
    x,z=eye(t);u=L(0,1,4 if medium_hair else 3)[:,None]
    lat=(1+cos(angle))/2
    length=lr.uniform(.44,.66)*(.68+.58*lat)*(1+3.8*(recipe['lash_length']-1))*(1 if upper else .54)
    width=lr.uniform(.012,.021)*(1 if upper else .72)*(1-u**1.4)+.001
    y=fc.gY(s,x,z)+fc.LID_EDGE-.02 if basic else eY(x,z)+.075
    q=xyz(x+s*length*(.43*lat+lr.uniform(-.1,.1))*u+width*A([[-1,1]]),
          y+.78*length*u,z+(1 if upper else -1)*length*(.14*u+.48*u*u))
    grid(lash,q,False,False,False,resample=False)
 else:
  for i in range(min(53,budget//7000)):
   t=R(.18,2.91);x,z=eye(t);u=L(0,1,5);length=R(.18,.38)*(1-t/5)*(1+3.8*(recipe["lash_length"]-1))
   if not basic:tube(hair,xyz(x+s*length*.55*u,eY(x,z)+.055+u*length,z+.025+.42*length*u*u),[.018,.012,.003],n=4,cap=False)
  if basic:
   # Real lash lengths (upper .55-.85 cm, longest in the lateral third; lower .3-.45 cm), rooted on the
   # anterior lid edge. Own random stream: the rest of the character keeps its random draws.
   lr=np.random.default_rng(recipe['seed']*7+(s>0));scale=1+3.8*(recipe["lash_length"]-1)
   for i in range(min(96,budget//2500)):
    t=lr.uniform(.12,3.02);x,z=eye(t);u=L(0,1,6);lat=smooth((s*(x-s*3.12)+.4)/1.3)
    length=lr.uniform(.5,.62)*(.85+.4*lat)*scale;sp=lr.uniform(-.06,.06)
    tube(lash,xyz(x+s*length*(.25+.3*lat)*u+sp*u,fc.gY(s,x,z)+fc.LID_EDGE-.02+u*length*.8,z+.01+.55*length*u*u),[.014,.01,.003],n=4,cap=False)
   for i in range(min(40,budget//6000)):
    t=lr.uniform(3.4,6.0);x,z=eye(t);u=L(0,1,5);length=lr.uniform(.28,.42)*scale
    tube(lash,xyz(x+s*length*.2*u,fc.gY(s,x,z)+fc.LID_EDGE-.03+u*length*.75,z-.01-.4*length*u*u),[.01,.007,.002],n=4,cap=False)
from scipy.ndimage import gaussian_filter1d
part('02 Barba y bigote',geo.D,geo.M)
bt=PC([0,.15,.28,.37,.49,.64,.9,1.13,1.29,1.44,1.51,1.68],[-8,-8.18,-8.77,-8.4,-6.84,-6.03,-5.28,-4.28,-2.48,.32,-.07,-6.37])
def jaw(t,v):
 v=clip(v,.001,1.03);ztop=bt(abs(t));z=-11.77+(ztop+11.77)*v
 p=skull(t,z)
 p+=xyz(sin(t)*.33,cos(t)*.44,-.6*smooth((-z-8.55)/3))*(smooth((1-v)*5)*smooth((1.61-abs(t))*6))[...,None]
 return p
if natural and recipe['beard']:
 t=L(-1.609,1.609,66 if fine else 40 if medium_hair else 20)[None,:]
 v=L(1,.001,18 if fine else 12 if medium_hair else 7)[:,None]
 p=jaw(t,v)
 # Break the straight upper edge and lift the short bristles off the cheek.
 p+=xyz(.045*sin(t),.085*cos(t),(.31+.085*sin(30*t))*v**5)
 groom.card(whiskers,p,'beard')
 for side in (-1,1):
  t=L(0,1,20 if fine else 13 if medium_hair else 8)[None,:]
  v=L(0,1,8 if fine else 5 if medium_hair else 4)[:,None]
  x=side*(.02+3.24*t)
  z=-5.29-1.24*t**1.54+.12*sin(pi*t*1.5)+(.5-v)*val([1.22,1.49,1.18,.59],t)
  groom.card(whiskers,on(x,z,.092+.29*sin(pi*v)*sin(pi*(.17+.81*t))),'moustache',side<0)
elif not natural:
 t=L(-1.61,1.61,146)[None,:];v=L(0,1,55)[:,None]
 grid(beard,jaw(t,v),False,False,True)
 for i in range(min(3300,max(0,(budget-135000)//340))):
  t=R(-1.56,1.56);v=R(.05,1.027);a=L(0,1,5)
  p=jaw(t+(np.sign(t)*R(-.025,.072))*a,v-R(.064,.20)*a)
  p+=xyz(.07*sin(t),.064*cos(t),-.074)*(sin(pi*a)*1.45+.15)[:,None]
  tube(rng.choice([hair,lock,beard,glint,tip],p=[.31,.22,.19,.23,.05]),p,[.011,.035,.022,.003],n=4,cap=False)
 for s in [-1,1]:
  t=L(0,1,35)
  def moust(t):return s*(.065+3.13*t),-5.33-1.26*t**1.54+.12*sin(pi*t*1.5)
  x,z=moust(t);tube(beard,on(x,z,.139),[.04,.31,.33,.19,.03],[.08,.55,.49,.39,.02],n=16,ref=[0,1,0])
  for i in range(min(260,max(0,(budget-135000)//3600))):
   a=R(0,.92);u=L(0,1,8);x,z=moust(a+R(.083,.235)*u);z+=R(-.07,.57)-u*.62
   tube(rng.choice([hair,lock,glint,beard]),on(x,z,.132+.30*sin(pi*u)+.07*(1-u)),[.014,.035,.024,.004],n=4,cap=False)
part('03 Cabello',geo.D,geo.M)
hairline=PC([0,.31,.68,.81,.99,1.16,1.26,1.37,1.5,1.74,1.9,2.07,2.49,pi],[6.07,6.4,5.97,5.52,3.4,3.0,2.58,-1.48,-1.35,1.26,1.12,-3.57,-5.63,-6.04])
def cap(t,u):
 t=(t+pi)%(2*pi)-pi;z0=hairline(abs(t))+.105*sin(t*16)+.09*sin(8*t+.54)
 z=z0+(11.649-z0)*sin(clip(u,0,1)*pi/2)
 p=skull(t,z);a=cos(u*pi/2)
 # Add clearance to keep the scalp covered after simplification.
 p+=xyz(sin(t)*a,cos(t)*a,sin(u*pi/2))*max(0,.46-budget/74000)*smooth(u*10)[...,None]
 p+=xyz(.55*a*sin(t)-.8*u,.58*a*cos(t),1.22*u+.44*a*g(t/.8))*smooth((u+.012)*11)[...,None]
 return p
t=polar(192)[None,:];u=L(0,1,74)[:,None]
grid(hair,cap(t,u),True,False,True)
if natural and recipe['cut']!='bald' and not recipe['cap']:
 # The first row starts just below the sculpted hairline. The last joins the crown.
 count=48 if fine else 24 if medium_hair else 12
 for i in range(count):
  a=(i+.5)*2*pi/count-pi
  u=L(0,1,9 if fine else 6 if medium_hair else 4)[:,None]
  t=a+L(-1,1,4 if medium_hair else 3)[None,:]*pi*1.65/count+np.sign(a)*.19*u
  shell=cap(t,-.018+.6*u)
  shell[...,2]-=(.72+.17*sin(a*22))*(1-u)**8
  shell+=xyz(sin(t),cos(t),.36*u)*(.21+.31*sin(pi*u))[:,:,None]
  groom.card(strands,shell,'edge',True,i%2==1)
def strand(p,nrm,width,depth,k,amount):
 nrm=unit(nrm);tang=unit(np.gradient(p,axis=0));side=unit(np.cross(tang,nrm));nrm=unit(np.cross(side,tang))
 u=L(0,1,len(p));shape=(.015+sin(pi*u)**.65)*(1-.27*u)
 tube(k,p,width*shape,depth*shape,n=12,ref=side,cap=False)
 if natural and medium_hair and recipe['cut']!='bald' and not recipe['cap']:
  take=np.linspace(0,len(p)-1,10 if fine else 6).round().astype(int)
  f=L(-1.3,1.3,4)[None,:,None]
  rise=np.sqrt(clip(1-(f/1.44)**2,0,1))
  surface=p[:,None,:]+(side[:,None,:]*width*f+nrm[:,None,:]*(depth+.085)*rise)*shape[:,None,None]
  groom.card(strands,surface[take],'lock',mirror=p[0,0]<0)
 for j in range(amount if budget>750000 else min(amount,budget//175000)):
  f=R(-.98,.98);off=f+.08*sin(6*u+3*f);rise=sqrt(clip(1-off**2,0,1))
  P=p+(side*(width*off)[:,None]+nrm*(depth*rise+R(-.016,.048))[:,None])*shape[:,None]
  tube(rng.choice([hair,lock,glint,tip],p=[.28,.37,.29,.06]),P,R(.016,.046)*shape,n=4,cap=False)
for i in range(min(198,max(0,(budget-18000)//1400))):
 rng=np.random.default_rng(recipe["seed"]+563+i);R=rng.uniform
 t0=R(-pi,pi);u=L(0,1,19);s=np.sign(t0)
 tt=t0+s*(R(.14,.42)*sin(pi*u*.7)+.1*u)
 p=cap(tt,R(-.013,.043)+R(.58,1.03)*u)
 p=gaussian_filter1d(p,1.32,axis=0,mode="nearest");nrm=p-[0,-1,3.5];strand(p,unit(nrm),R(.23,.62),R(.12,.38),rng.choice([hair,hair,lock]),5)
# sweeping forelock
count=min(54,6+budget//2600) if recipe["cut"]=="swept" and not recipe["cap"] else 0
forelock=[]
for i in range(count):
 rng=np.random.default_rng(recipe["seed"]+733+round(i*54/count));R=rng.uniform
 a=(i+R(-.28,.28))/count;u=L(0,1,29);start=cap(.84-1.87*a,.007)
 h=R(-.3,.45)
 pts=[start,start+[-.48,.48,1.54], [3.84-10.28*a,7.24-1.78*a*a,10.37+h-3.15*a**3],[-.75-6.9*a,4.1-1.6*a,12.6+h-3.21*a**3],[-4.18-3.6*a,.57,11.92+h-4*a**2],[-5.8-1.36*a,-4.1,8.35+h-3*a*a],[-4.3,-7,5.7]]
 p=path(pts,29);p[:,0]+=.18*sin(8*u+4*a)
 if natural:
  p[:,2]+=.19*sin(pi*u)*sin(i*2.37+u*5)
  p[:,1]+=.11*sin(i*1.7)*sin(pi*u)
  forelock.append(p)
 strand(p,p-[0,-1,4.7],R(.43,.92),R(.28,.58),rng.choice([hair,lock,lock]),10)
if natural and forelock and medium_hair:
 # A continuous fine layer bridges adjacent roots. Directions follow the combed guides.
 rows=15 if fine else 8
 bands=10 if fine else 5
 guides=gaussian_filter1d(A(forelock),1.,axis=0,mode='nearest')
 u=L(0,1,rows)[:,None]
 for j in range(bands):
  cols=L(j-.34,j+1.34,6 if fine else 4)
  coords=clip(cols/bands,0,1)*(count-1)
  indices=np.minimum(coords.astype(int),count-2)
  f=(coords-indices)[:,None,None]
  layer=guides[indices]*(1-f)+guides[indices+1]*f
  layer=layer[:,np.linspace(0,18,rows).round().astype(int)].transpose(1,0,2)
  y=.23+.51*sin(pi*u)**.5
  layer+=xyz(.065*sin(6*u+cols),y*cos(2.05*u),.82*sin(2.6*u)-.22*(1-u)**6)
  groom.card(strands,layer,'lock',mirror=j%2==1)
if recipe['cut']=='ponytail':
 # Soft face-framing locks above the temples.
 for side in [-1,1]:
  guide=A([[.6,6.55,9.36],[2.3,8.1,7.03],[5.46,7.05,5.1],[6.66,5.26,2.7],[6.94,4.62,-1.54],[6.35,5.18,-4.4],[6.51,4.6,-6.52]])
  if feminine:guide[3:,0]+=[.09,.28,.44,.31]
  guide[:,0]*=side
  if side<0:guide[:3,0]+=1.14
  core=.75 if natural and not recipe['cap'] else 1.
  line(hair,guide,A([.64,1.61,1.34,.85,.49,.28,.017])*core,A([.65,1.26,.97,.67,.39,.22,.015])*core,n=16,h=33,ref=[1,0,0])
  if natural and not recipe['cap']:
   u=L(0,1,19 if fine else 11 if medium_hair else 6)[:,None]
   for i in range(3 if medium_hair else 1):
    p=path(guide,len(u))[:,None,:]
    f=L(-1,1,6 if medium_hair else 3)[None,:]
    spread=val([1.22,1.76,1.32,1.04,.64,.42,.045],u)
    lift=val([.7,1.29,1.,.71,.43,.27,.015],u)
    # Fan out along the normal of the projected guide instead of collapsing horizontally at the part.
    dx,_,dz=np.gradient(p[:,0],axis=0).T
    norm=np.maximum(1e-6,np.hypot(dx,dz))[:,None]
    width=(f+.28*(i-1))*spread
    p=p+xyz(-side*dz[:,None]/norm*width,lift*(1-.46*f*f)+.1*i,
            side*dx[:,None]/norm*width+.13*sin(8*u+f)-.33*u*i)
    groom.card(strands,p,'lock' if i==0 else 'wisp',side<0,i==2)
   if medium_hair:
    # Light individual flyaways, anchored on either side of the temple lock.
    wisps=np.random.default_rng(recipe['seed']+810+(side>0))
    for j in range(16 if fine else 6):
     u=L(0,1,11 if fine else 7)[:,None]
     drift=wisps.uniform(-1.1,1.1)*sin(pi*u)+wisps.uniform(-.44,.44)*u
     width=wisps.uniform(.009,.019)*(1-.88*u)
     p=path(guide,len(u))[:,None,:]+xyz(side*drift+width*A([[-1,1]]),
       val([.69,1.32,1.1,.88,.58,.28,0],u)+wisps.uniform(.08,.33)*sin(pi*u),
       -wisps.uniform(-.15,.86)*u+.15*sin(9*u+j))
     grid(lock if j%3 else glint,p,False,False,side<0,resample=False)
  for j in range(5):
   p=path(guide,35);u=L(0,1,35)
   p+=xyz(side*(j-2)*.46*(1-u),val([.7,1.16,.91,.57,.31,.15,0],u),.15*sin(7*u+j))
   tube(glint if j==2 else lock,p,[.08,.19,.103,.055,.004],n=6)
 # Gathered hair follows Head. The tail sits clear of the collar.
 ball(hair,[0,-8.5,2.3],[3.35,3.1,3.3],n=36,h=24)
 ball(lock,[0,-10.93,2.3],[2.27,1.43,2.39],n=32,h=20)
 flow=[[0,-10.2,2.3],[0,-13.37,2.55],[.37,-15.23,-.5],[1.3,-15.11,-5.4],[2.63,-14.1,-10.4],[3.5,-14.25,-15.1]]
 line(hair,flow,[1.95,3.02,3.4,2.74,1.96,.11],ref=[1,0,0],h=38,n=32)
 for phi in polar(min(42,9+budget//5200)):
  u=L(0,1,26)
  offset=val([1.72,2.76,3.15,2.48,1.75,.05],u)
  tail=path(flow,len(u))+xyz(offset*cos(phi+u),offset*sin(phi+u),-.8*u*u*cos(3*phi))
  tube(lock if cos(phi*5)<.48 else glint,tail,[.19,.41,.4,.26,.019],n=7)
tee=mat('Algodón','eddfc6',.83,0,.26);tee2=mat('Ribete','cfbfa9',.88,0,.25)
denim=mat('Sarga verde petróleo','245051',.78,0,.36);edge=mat('Costura de sarga','487372',.8,0,.25);shade=mat('Vista','18393b',.8,0,.25);facing=mat('Puños','34605e',.82,0,.27)
thread=mat('Hilo','b9af8f',.78);horn=mat('Corozo','39291e',.38)
tan=mat('Chino','966042',.8,0,.33);tanseam=mat('Pespunte','b78358',.82);tan2=mat('Dobladillo','ae7953',.82,0,.3);tan3=mat('Sombra','684330',.78)
leather=mat('Cuero','5c3121',.48,0,.14);leather2=mat('Cuero vivo','81452b',.47,0,.16)
strap=mat('Lona','302f30',.7,0,.28);webbing=mat('Cinta','444140',.69,0,.28)
def close(p):return np.concatenate([p,p[:1]])
def stitches(k,p,w=.023,step=.52):
 if budget<300000:return
 l=np.cumsum(np.r_[0,np.linalg.norm(np.diff(p,axis=0),axis=1)]);n=int(l[-1]/step)
 if n<=0:return
 u=L(0,l[-1],n*3+1);p=stack([np.interp(u,l,x) for x in p.T],-1)
 for i in range(n):tube(k,p[i*3:i*3+3],w,n=4,cap=False)
def btn(pos,r=.71,m=I):
 ball(horn,pos,[r,.195,r],m,n=24,h=12,q=.7)
 t=polar(29);tube(leather2,close(xyz(.78*r*cos(t),.184,.78*r*sin(t)))@m.T+pos,.046,n=6)
 for s in [-1,1]:tube(thread,xyz([-.14,.14],.21,[s*.14,-s*.14])@m.T+pos,.035,n=6)
part('04 Cuello')
neck=[(141,0,0,10,7),(147,0,0,8.2,6.9),(151,-.4,.6,6.29,6.15),(155,-.76,1.33,5.91,5.9),(160,-.94,2.4,6.01,6.3),(163,-1,2.7,5.47,6.24)]
# With the face rig the mouth opens: the neck ends under the jaw (inside the face skin), so it never shows
# inside the mouth or through the cheeks when the jaw drops.
if basic:neck=neck[:4]+[(157.6,-.9,1.4,5.7,5.3),(158.6,-.95,.9,4.6,4.0)]
def throat(p,t,z):
 # Paired sternocleidomastoids run from the sternum to just below the ears.
 theta=abs(np.arctan2(sin(t),cos(t)))
 u=clip((z-145.5)/12,0,1)
 band=.22+.91*u
 tendon=.31*g((theta-band)/.17)*sin(pi*u)**.65
 hollow=.13*g((theta-band-.26)/.21)*g((z-151)/4.1)
 cartilage=(.27 if feminine else .45)*g((theta-.047)/.22)*g((z-152.8)/1.2)
 clavicle=.26*g((z-146-1.98*sin(theta))/.68)*g((theta-1.)/.84)
 bulge=tendon-hollow+cartilage+clavicle
 return p+xyz(bulge*sin(t),bulge*cos(t),0)
loft(skin,neck,80,deform=throat if natural else None)
part('05 Polera')
tor=PC([88,92,98,103,110,119,126,134,140,144,147,149,151,152],[
[0,.1,18.2,12.44],[0,.2,17.9,12.1],[0,0,17.2,11.7],[0,.24,16.62,11.56],[0,.42,15.78,11.3],[0,.43,16.65,11.56],[0,0,18.07,12.2],[0,-.24,19.45,13.06],[0,-.49,20.2,11.99],[0,-.84,19.82,10.42],[0,-.61,17.84,8.82],[0,-.22,13.75,7.99],[0,0,8.5,7.53],[0,0,7.64,7.1]])
def folds(z,t):
 y=np.zeros_like(t+z)
 for a,b,c,d,f in [(94,.6,4,.95,.97),(99,-.5,-4,1.6,.57),(106,1.2,4,1.48,.78),(111,-1.6,-5,1.94,.46),(117,.92,-6,2.45,.56),(130,1.29,4,1.77,.51),(141,-1.1,4,2.1,.35)]:
  for s in [1,-1]:
   dist=np.arctan2(sin(t-s*b),cos(t-s*b))
   p=(z-a-s*c*dist-1.7*s)/d
   y+=f*g(dist/.76)*(g(p)-.76*g(p-1.39))
 if natural:
  # Smaller tension wrinkles radiate diagonally away from each shoulder.
  arc=np.arctan2(sin(t),cos(t))
  distance=z-144+4.5*(abs(arc)-.8)+.42*sin(4*arc)
  y=y*.76+.22*(g(distance/.72)-.55*g((distance-1.05)/.82))*g((abs(arc)-.84)/.52)
 return y
def body(t,z,out=0):
 x,y,w,d=np.moveaxis(tor(z),-1,0)
 off=.63*folds(z,t)+.22*sin(9*t+.23*z)*g((z-105)/21)+out
 return xyz(x+(w+off)*powr(sin(t),.91),y+(d+off)*powr(cos(t),.91),z+.046*w*sin(t))
if recipe['top']=='tee':
 t=polar(128)[None,:];f=L(0,1,114)[:,None]
 top=151.4-6.8*np.maximum(cos(t),0)**2.5
 z=(93+.7*sin(t*3)+.51*cos(4*t))*(1-f)+top*f
 p=body(t,z);grid(tee,p,True,False,True)
 def neckband(t,f):
  out=body(t,151.4-6.8*np.maximum(cos(t),0)**2.5)
  inside=xyz(-.39+7.58*sin(t),.41+7.62*cos(t),151.74-5.77*np.maximum(cos(t),0)**2.5)
  return out+(inside-out)*f[...,None]+xyz(0,0,.14*sin(f*pi))
 grid(tee,neckband(t,L(0,1,20)[:,None]),True,False,True)
 v=neckband(t[0],np.ones(128))
 if natural:
  tube(tee,close(v),.145,n=8)
  for f in (.28,.41):
   seam=neckband(t[0],np.full(128,f))
   tube(tee2,close(seam+[0,0,.041]),.026,n=5)
 else:
  tube(tee,close(v),.62,n=12);tube(tee2,close(v+xyz(.62*sin(t[0]),.62*cos(t[0]),.06)),.072)
 tube(tee,close(p[0]),.24);tube(tee2,close(p[0]+[0,.04,.85]),.06)
else:clothes.top(recipe,body,btn)
if recipe['outer']=='overshirt':
 part('06 Sobrecamisa')
 opening=PC([88,100,112,123,135,141,146,149,152],[.39,.29,.23,.185,.221,.26,.41,.67,1.16])
 def jacket(t,z,off=0):
  x,y,w,d=np.moveaxis(tor(z),-1,0)
  wave=.39*sin(11*t+.8*sin(.23*z)+.054*z)+.19*sin(18*t+.15*z)
  scallop=1.41+.69*g((z-96)/15)+.49*folds(z,t)+wave*(.51+.6*g((z-94)/21))+off
  return body(t,z,scallop)+xyz(.54*g((z-91)/11)*sin(t),.41*cos(t)*g((z-100)/14),0)
 def panel(s,u,z,bias=0):
  t=s*(opening(z)+(pi-opening(z))*u)
  return jacket(t,z,bias)
 for s in [-1,1]:
  u=L(0,1,94)[None,:];f=L(0,1,121)[:,None];z=(89+3.72*g((u-.43)/.18)-1.61*u+1.24*sin(5*u+s))*(1-f)+151.7*f
  p=panel(s,u,z);grid(denim,p,False,False,s==1)
  tube(denim,p[0],.21);tube(edge,p[0]+[0,.08,.69],.067)
  tube(denim,p[:,0],.22)
  u=L(0,1,11)[None,:];zz=z[:,:1]
  tt=s*(opening(zz)+u*2.9/tor(zz)[...,2]);pp=jacket(tt,zz,.125)
  grid(denim if s>0 else facing,pp,False,False,s==1)
  for j in [1,-2]:
   tube(edge,pp[:,j],.048,n=6);stitches(edge,pp[:,j]+[0,.067,0])
  for z1 in np.arange(95,144,9.35):
   t1=s*(opening(z1)+1.46/tor(z1)[2]);pos=jacket(t1,z1,.28)
   if s<0:btn(pos,.68,rot(0,0,-math.degrees(t1)*.6))
   else:line(shade,[pos-[0,0,.78],pos,pos+[0,0,.78]],.075,n=8)
  # patch pockets
  def pocket(u,v,out):
   z=120.3+1.84*abs(2*u-1)+v*(14.45-1.84*abs(2*u-1))
   return jacket(s*(.388+.674*u),z,out+.33*sin(pi*u)*sin(pi*v))
  u=L(0,1,36)[None,:];v=L(0,1,31)[:,None];p=pocket(u,v,.29)
  grid(denim,p,False,False,s==1)
  for a in [p[:,0],p[:,-1],p[0],p[-1]]:tube(edge,a,.083,n=7);stitches(edge,a+[0,.07,0])
  p=jacket(s*(.38+.686*u),131.2+.95*abs(2*u-1)+v*(4.3-.95*abs(2*u-1)),.72+.1*sin(v*pi))
  grid(facing,p,False,False,s==1);tube(edge,p[0],.12);tube(shade,p[-1],.079)
  btn(jacket(s*.71,132.88,.99),.65,rot(0,0,-s*31))
  # collar tips
  u=L(0,1,33)[None,:];v=L(0,1,26)[:,None]
  a=path([[4.6*s,10.65,144],[5.7*s,7.73,149.51],[6.64*s,4.48,153.04],[7.56*s,0,153.6],[5.39*s,-5.78,153.71],[0,-7.75,153.75]],33)
  b=path([[9.67*s,12.33,138.08+s*.44],[11.21*s,10.72,144.72],[11.25*s,7.31,149],[11.82*s,0,150.89],[8.13*s,-7.61,150.15],[0,-9.36,149.13]],33)
  p=a[None,:,:]*(1-v[...,None])+b[None,:,:]*v[...,None]+xyz(0,.83*sin(pi*v)*cos(pi*u),.53*sin(pi*v))
  grid(facing,p,False,False,s<0)
  if natural:
   tube(edge,p[-2]+xyz(0,.034*cos(pi*u[0]),.029),.024,n=5)
  for a in [p[:,0],p[0],p[-1]]:tube(facing,a,.082 if natural else .21);stitches(edge,a+xyz(0,.15,.12))
elif recipe['outer']!='none':clothes.outer(recipe,body,btn)
sole=mat('Goma','d9c7aa',.66,0,.19);rubber=mat('Caucho','433730',.72,0,.14);suede=mat('Gamuza','9f6344',.88,0,.33);canvas=mat('Lona cruda','ece1c7',.74,0,.31)
bottom=recipe['bottom']
tailored=bottom=='chinos' and recipe['top']=='shirt'
classic=(recipe['top'],bottom,recipe['outer'])==('tee','chinos','overshirt')
if bottom in clothes.SKIRTS:clothes.skirt(recipe,budget)
else:
 part('07 Pantalón')
 if not tailored:loft(tan,[(80,0,-.7,3.7,3.7),(84,0,-.8,11.8,8.67),(88,0,-.82,16.25,10.89),(92,0,-.61,17.6,11.3),(98,0,-.24,16.4,10.52),(103,0,0,15.5,9.8)],92,41,.86)
 if clothes.tucked(recipe):
  # A narrow fly covers the centre join.
  u=L(0,1,13)[None,:];v=L(85,100,30)[:,None]
  panel_fly=xyz(-.88+2.28*u,11.54+.65*smooth((v-85)/15)+.17*sin(pi*u),v)
  grid(tan,panel_fly,False,False,True)
  tube(tanseam,panel_fly[:,0],.052,n=6)
  clothes.belt()
for s in [-1,1]:
 part('07 Pierna'+(' L' if s==1 else ' R'))
 hip,knee,ankle,_,_=legs(recipe,s)
 foot=ankle*[1,1,0];angle=-s*TOE_OUT
 if bottom in clothes.SKIRTS or bottom=='shorts':
  clothes.bare_leg(recipe,s,82 if bottom in clothes.SKIRTS else 68)
 if bottom not in clothes.SKIRTS:
  # Knee, calf, lower thigh and seat share the leg's centre line.
  heights=[9,12,15,19,25,34,41,46,50,53,58,67,76,83,89,95,101]
  center=np.interp(heights,[10,50,93],[ankle[0],knee[0],hip[0]])
  centers_y=[0,0,0,-.46,-.59,-.7,-.14,.92,knee[1],1.77,1.27,.89,.04,-.65,-.8,-.56,-.33]
  width=A([5.25,5.6,5.51,5.57,5.84,6.34,6.12,5.86,6.18,6.45,7.08,8.22,9.03,9.46,9.21,8.94,8.4])
  depth=A([6.1,6.25,6.49,6.56,6.94,7.85,7.48,7.14,7.3,7.76,8.32,9.7,10.57,11.31,11.56,11.1,10.3])
  width*=1+.62*(recipe['build']-1)+(.085*smooth((A(heights)-53)/29) if feminine else 0)
  # Taper into the hip and calf. Keep the knee and hem stable.
  gain=leg_gain(A(heights),recipe)
  if bottom in ('jeans','cargo','shorts'):
   flare={'jeans':1.52,'cargo':2.18,'shorts':1.43}[bottom]
   ease=flare*(1-smooth((A(heights)-59)/24))
   width+=ease
   depth+=ease*.85
  if not classic:
   # Ease both trouser legs into the single hip panel under the top.
   taper=smooth((A(heights)-86)/10)
   width*=1-.22*taper
   depth*=1-.18*taper
   center*=1-.09*taper
  width*=gain
  depth*=gain
  profile=PC(heights,stack([center,centers_y,width,depth*(1+.42*(recipe['build']-1))],-1))
  def pant(t,z,o=0):
   x,y,w,d=np.moveaxis(profile(z),-1,0)
   f=.23*sin(7*t+.13*z)+.11*sin(11*t-.08*z)
   for a,b,c,r,l in [(15,1,1.6,1.2,.78),(19,-1.7,2,1.5,.91),(23,.21,-2,1.6,.55),(43,2.86,2.7,1.54,.61),(46,1.49,-2.8,1.19,.64),(49,-2.55,1.66,1.5,1.1),(54,.59,-2.51,1.66,.57),(77,-1.1,3.22,1.73,.58),(82,-.6,-2.6,1.29,.66),(88,.77,3,1.23,.51)]:
    q=t-b*s-.26*s;u=(z-a-c*sin(q)-1.5*s)/r;f+=l*(g(u)-.68*g(u-1.3))*exp(1.9*(cos(q)-1))
   panel_pants=xyz(x+(w+o+f-1.4*smooth((z-88)/7))*powr(sin(t),.94),y+(d+o+f-2.55*smooth((z-87)/8))*powr(cos(t),.94),z+.45*sin(3*t+.14*z))
   return clothes.tailor(panel_pants,t,z,o,s) if tailored else panel_pants
  hem=57 if bottom=='shorts' else 10
  t=polar(88)[None,:];z=L(hem,101,156)[:,None]
  grid(tan,pant(t,z),True,True,True)
  for dt in [0,.058]:tube(tanseam,pant(s*pi/2+dt,z[:,0],.037),.056,n=6)
  t1=s*L(.52,1.49,48);z1=L(96,79,48)
  tube(tan3,pant(t1,z1,.07),.18);tube(tanseam,pant(t1+.026,z1+.07,.15),.083)
  if bottom=='cargo':clothes.cargo_pocket(pant,s,btn)
  z=L(hem,hem+(2 if bottom in ('jeans','shorts') else 4),13)[:,None];p=pant(t,z,.46+.13*g((z-12)/1.6));grid(tan2,p,True,False,True)
  for a in [p[0],p[-1]]:tube(tan2,close(a),.216,n=9)
  stitches(tanseam,close(p[3]),.045)
 shoe_scale=recipe['foot_size']
 part('08 Zapatillas',foot,rot(0,0,angle)@np.diag([.925*shoe_scale,(.92 if feminine else .945)*shoe_scale,1.]))
 def shoe(t,z,w,fore,rear,offset=0):
  x=w*powr(sin(t),.81)*(1+.1*sin(2*t+pi/2)-.06*cos(3*t)+.102*cos(t))
  y=4+powr(cos(t),.81)*np.where(cos(t)>0,fore-4,4+rear)
  return xyz(x-s*.036*(y-2),y,z+offset*np.maximum(0,(y-12)/9)**2)
 def shape(k,p):
  zz,w,fore,rear=PC(np.arange(len(p)),p)(L(0,len(p)-1,len(p)*5)).T
  x=shoe(polar(80)[None,:],zz[:,None],w[:,None],fore[:,None],rear[:,None],1.5);grid(k,x,True,True,True);return x
 shape(rubber,[(.05,5.58,20.67,8.71),(.27,5.92,21.05,9.13),(.82,5.99,21.16,9.22),(1.05,5.96,21.11,9.18)])
 p=shape(sole,[(.77,5.98,21.11,9.24),(.95,6.12,21.29,9.39),(2.67,6.07,21.21,9.29),(3.15,5.97,21.01,9.18),(3.24,5.83,20.96,9.03)])
 tube(tee2,close(p[8]),.068,n=6);stitches(tee,close(p[11]),.049)
 upper=shape(canvas,[(2.96,5.86,20.96,9.02),(4.07,5.84,20.67,8.9),(5.13,5.64,19.73,8.56),(6.07,5.31,17.05,8.23),(7.11,5.13,11.66,8.04),(8.93,4.97,8.03,7.78),(11.21,4.66,5.82,7.31),(12.64,4.58,4.86,6.89)])
 tube(canvas,close(upper[-1]),.64)
 t=L(-1.14,1.14,55)[None,:];f=L(0,1,11)[:,None]
 p=shoe(t,3.19+2.16*f,5.98-.16*f,21.06-.92*f**1.75,9,1.4);grid(suede,p,False,False,True)
 tube(suede,p[-1],.11);stitches(tee,p[-2],.031)
 for a in [-1,1]:
  # leather overlays sewn to the vamp
  t=L(0,1,36)[None,:];v=L(0,1,9)[:,None]
  for mode in (0,1):
   theta=a*((1.07+.87*t+.07*v) if mode==0 else (1.35+.83*t+.05*v))
   height= (3.56+4.64*t+1.18*v if mode==0 else 7.25-3.89*t+1.44*v)
   w,fore,rear=np.moveaxis(PC([2.96,4.07,5.13,6.07,7.11,8.93,11.21,12.64],[[5.86,20.96,9.02],[5.84,20.67,8.9],[5.64,19.73,8.56],[5.31,17.05,8.23],[5.13,11.66,8.04],[4.97,8.03,7.78],[4.66,5.82,7.31],[4.58,4.86,6.89]])(height),-1,0)
   pp=shoe(theta,height,w,fore,rear)+xyz(a*(.102+.089*mode),0,0)
   grid(leather2 if not mode else suede,pp,False,False,a>0)
   for row in [pp[0],pp[-1],pp[:,0],pp[:,-1]]:tube(suede,row,.073,n=6)
   stitches(tee2,pp[2]+[a*.032,0,0],.033,.37)
 for j in range(6):
  y=13.67-1.42*j;z=6.54+.64*j+.035*(j-2)**2
  for a in [-1,1]:
   x=2.79*a-s*.04*y;ball(steel,[x,y,z-.43],[.41,.39,.107],rot(28,0,0),n=14,h=8)
   line(tee if classic else canvas,[[x,y,z-.35],[x*.53,y-.13,z+.06],[-.39*x,y-1,z+.51],[-2.63*a-s*.04*y,y-1.29,z+.49]],.17,n=8,h=10)
 for a in [-1,1]:
  line(tee if classic else canvas,[[0,7.82,10.04],[2.8*a,7.88,10.54],[3.61*a,9.21,9.64],[1.42*a,8.67,9.98],[0,7.82,10.04],[1.81*a,9.4,10.36],[3.81*a,10.6,8.12]],.155,n=8,h=32)
def sleeve(s):
 c=1 if s==1 else 0
 P=[[111.1, -25.17,-.97,.3,.4],[112,-25.22,-1,5.2,5.3],[114,-25.18,-.96,6.23,6.55],[117,-25,-.85,6.45,6.93],[122,-24.1,-.6,6.96,7.19],[129,-23.49,-.36,7.04,7.35],[137,-21.93,-.4,7.08,7.62],[140,-21.09,-.45,7.24,7.8],[143,-20.04,-.48,6.41,7.21],[146,-18.74,-.7,4.68,5.42],[147.44,-17.58,-.7,.11,.1]]
 if c:
  P=[[109,28,5,.14,.12],[110,28,5,4.1,4.2],[112.3,27.93,5.17,6,6.32],[116.11,27.76,5.22,6.65,7.39],[122,26.29,4.03,6.99,7.64],[130,23.42,2.41,7.12,7.75],[137,21.79,1.09,7.53,8.29],[142,20.09,.17,7.19,8.14],[146,18.26,-.11,6.12,6.69],[148,17.17,-.45,3.81,4.36],[148.86,16.3,-.49,.14,.1]]
 def wr(p,t,z):
  off=.19*sin(7*t+z*.36)+.13*cos(9*t-z*.31)
  for a,b,d in [(115,1.3,.91),(119,-2.36,.71),(123,1.53,.77),(126,-1.22,.45),(133,2.9,.47),(140,-2.4,.29)]:
   u=(z-a-b*sin(t+.1*z))/1.13;off+=d*(.76*g(u)-.63*g(u-1.27))*(.67+.31*cos(t+z*.26))
  if not c:off-=.72*smooth((122-z)/5)
  return p+xyz(sin(t)*off,cos(t)*off,0)*smooth((P[-1][0]-z)/4)[...,None]
 loft(denim,P,80,94,deform=wr)
sleeveMat=mat('Interior del puño','436d68',.77,0,.3)
part('09 Mangas')
if recipe['outer']=='overshirt':sleeve(-1)
# wrists
LW=WRIST;RW=A([17.4,19.17,134.75])
elbows=[ELBOW,A([27.8,6.43,115.03])]
def frame(v,a):
 c=unit(A(v));b=unit(np.cross(c,a));a=np.cross(b,c);return np.stack([a,b,c],axis=-1)
for i,(el,wr,axis) in enumerate(zip(elbows[:1],[LW,RW],[[.44,.89,.04],[.47,.04,.86]])):
 s=i*2-1
 v=wr-el;B=frame(v,axis);dist=np.linalg.norm(v)
 part('10 Antebrazos',el,B)
 def armshape(p,t,z):
  off=.13*sin(3*t+.14*z)+.1*sin(5*t-.11*z)+.23*g((z-dist+2)/1.56)*cos(t*2)
  return p+xyz(sin(t)*off,cos(t)*off,0)
 loft(skin,[(-2,0,0,3.5,3.5),(0,0,0,4.42,4.34),(6,.35,.03,5.31,5.16),(10,.48,.22,5.25,4.98),(14,.36,.27,4.79,4.31),(19,.1,.19,3.83,3.58),(dist-3,0,.1,3.21,2.56),(dist,0,0,3.16,2.22),(dist+1.61,0,0,2.94,1.77)],64,66,deform=armshape)
 if recipe['outer']=='overshirt':
  part('09 Puño',el,B)
  def cuff(p,t,z):return p+xyz(sin(t),cos(t),.84)*(.16*sin(t*4+.49*z)+.13*sin(t*7-.16*z)+.26*sin(t*2))[...,None]
  a=5.84 if i else 6.07
  loft(facing,[(a-4.87,0,0,5.91,6.05),(a-4.52,0,0,6.95,7.06),(a-2.91,0,0,7.22,7.31),(a-.64,0,0,6.97,7.22),(a,0,0,6.51,6.73),(a+.24,0,0,5.61,5.64)],72,26,deform=cuff)
  t=polar(75)
  for z,r,k in [(a-4.28,7.14,sleeveMat),(a-1.08,7.14,edge),(a-.48,6.96,facing)]:
   p=cuff(xyz(r*sin(t),(r+.15)*cos(t),z),t,z)
   tube(k,close(p),.14 if k!=edge else .071,n=8)
 else:clothes.sleeve(recipe,frame)
 if not i:
  t=polar(75)
  part('11 Reloj',el,B)
  # dorsal side local y negative
  dial=mat('Esfera','10282a',.33,.32)
  loft(leather,[(dist-5.6,0,0,3.66,3.04),(dist-5.46,0,0,3.81,3.26),(dist-3.18,0,0,3.59,2.91),(dist-3.06,0,0,3.44,2.76)],64,17)
  for z,r in [(dist-5.26,3.78),(dist-3.4,3.64)]:stitches(tanseam,close(xyz(r*sin(t),(r-.63)*cos(t),z)),.043,.34)
  o=A([0,-3.03,dist-4.33]);ball(steel,o,[2.21,.52,2.21],q=.83,n=48,h=18)
  ball(dial,o+[0,-.47,0],[1.99,.144,1.99],q=.91,n=48,h=12)
  tube(brass,close(o+xyz(2.04*sin(t),-.53,2.04*cos(t))),.103,n=9)
  for u in polar(12):tube(tee,o+xyz(sin(u)*A([1.54,1.84]),-.63,cos(u)*A([1.54,1.84])),.051,n=6)
  for u,r in [(.86,1.55),(-1.06,1.16)]:tube(brass,A([o+[0,-.7,0],o+[r*sin(u),-.7,r*cos(u)]]),.069,n=6)
  ball(steel,o+[2.22,0,0],[.24,.31,.34],n=12,h=9)
nail=mat('Uñas','dfa58f',.22);moon=mat('Borde ungueal','e1b399',.42);wrinkle=mat('Nudillos','ad6950',.64)
HAND=dict(palm=recipe['palm_width'],girth=recipe['finger_girth'],knuckle=recipe['knuckle_size'],nail=recipe['nail_length'])
def finger(points,r,ref,thumb=False):
 r=finger_radius(r,recipe)
 p=path(points,51)
 if not thumb:
  # The spline is parametrised by control point, not by length, so the joints at samples 5, 22 and 35 used to fall at 42 / 35 / 23 % of the
  # finger: a middle phalanx far too long. Put them at the proportions of a real finger (proximal 51, middle 29, distal 20 %).
  arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
  goal=np.interp(np.arange(51),[0,5,22,35,50],[0,arc[5],arc[5]+.51*(arc[50]-arc[5]),arc[5]+.80*(arc[50]-arc[5]),arc[50]])
  p=np.stack([np.interp(goal,arc,p[:,k]) for k in range(3)],axis=1)
 # Straight phalanges: the spline only sets the joints, each segment between
 # them is a rigid bone and the bend gathers in a short rounded corner.
 rigid=p.copy()
 for a,b in [(5,22),(22,35),(35,50)]:
  rigid[a:b+1]=p[a]+(p[b]-p[a])*L(0,1,b-a+1)[:,None]
 # The holding fingers follow the calibrated case contour. Straightening
 # their paths cuts across the rim, especially at the supporting little finger.
 if not grip:
  p=np.concatenate([p[:5],gaussian_filter1d(rigid,1.6,axis=0,mode='nearest')[5:]])
  r=r*HAND['girth']
 u=L(0,1,len(p));profile=PC([0,.13,.28,.43,.51,.63,.72,.83,.91,.964,.99,1],[1.19,1.04,.99,1.016,.954,.873,.891,.824,.78,.647,.39,.076])
 w=r*profile(u)
 c=unit(np.gradient(p,axis=0));b=unit(np.cross(c,ref));a=unit(np.cross(b,c))
 # nail plates
 flip=np.dot(b[-1],np.array([0,1,0]))<0 and not grip
 if flip:b*=-1
 # Joints, then the dorsal direction at each bone midpoint. The rig rolls each bone from it.
 geo.digits.append((rigid[[5,22,35,50]]@geo.M.T+geo.D).tolist())
 geo.dorsal.append((b[[13,28,42]]@geo.M.T).tolist())
 if grip:
  tube(skin,p,w,w*.95,24,ref=ref,q=.9)
  k=43
  m=stack([a[k],b[k],c[k]],-1)
  pos=p[k]+b[k]*r*.667
  ball(nail,pos,[.542*r,.16*r,.77*r],m,24,14,.68)
  z=L(-.49,.49,17);tube(moon,pos+(xyz(z,.114-.19*z**2,.63-.51*z**2)*r)@m.T,.039,n=6)
 else:
  # Same section as tube(), then local relief: each phalanx stays a rigid segment,
  # the dorsal knuckles protrude, the palmar creases sink at the joints and the
  # fingertip pad is fuller and broader than its dorsal side under the nail.
  sign=-1 if flip else 1
  bt=b*sign
  i=np.arange(len(p))[:,None]
  # Distal phalanx: wider than deep, flat under the nail, its end lifted toward
  # the nail edge so the pad curls up to meet it instead of a centred round cap.
  tipzone=smooth((i[:,0]-37)/7)
  # The end tapers gently over the last centimetre, without a bulb.
  taper=1-.13*smooth((i[:,0]-41)/9) if not thumb else 1-.22*smooth((i[:,0]-33)/15)
  lateral=taper*(1-.04*tipzone)
  lift=(.42*w*smooth((i[:,0]-42)/8)**1.5)[:,None]*b
  def surface(t):
   # Same section as tube(), then local relief: each phalanx stays a rigid segment,
   # the dorsal knuckles protrude, the palmar creases sink at the joints.
   cs,sn=powr(cos(t),.9),powr(sin(t),.9)
   dorsal=sn*sign
   relief=np.zeros((len(p),len(t)))
   for j,amount in ([(22,.12),(35,.1)] if thumb else [(22,.15),(35,.1)]):
    relief+=amount*HAND['knuckle']*g((i-j)/2.1)*np.maximum(dorsal,0)**2-.06*g((i-j+1)/1.3)*np.maximum(-dorsal,0)**2
   # The pad is a long palmar dome from the distal crease up to the nail edge.
   relief+=.16*g((i-43.5)/4.6)*np.maximum(-dorsal,0)**1.3
   # Nail bed: the skin sinks under the plate so the remeshed skin never shows
   # through it, and the plate's top stays flush with the surrounding skin.
   dt=np.angle(np.exp(1j*(t-sign*pi/2)))
   relief-=.1*smooth((i-37.6)/1.6)*smooth((47.6-i)/1.6)*smooth((.95-abs(dt))/.3)[None,:]
   depth=np.where(dorsal[None,:]>0,1-.12*tipzone[:,None],1.)*taper[:,None]
   return p[:,None,:]+lift[:,None,:]+(1+relief)[...,None]*(a[:,None,:]*(cs[None,:]*lateral[:,None])[...,None]*w[:,None,None]+bt[:,None,:]*(sn[None,:]*depth)[...,None]*(w*.95)[:,None,None])
  grid(skin,surface(polar(24)),True,True)
  # Nail plate: a thin shell that follows the dorsal curvature, sunk under the
  # proximal and lateral folds, its free edge running a little past the pad.
  from scipy.interpolate import RegularGridInterpolator as RGI
  t0=sign*pi/2;T=L(t0-1.3,t0+1.3,105);S=surface(T);axis=p+lift
  sample=RGI((np.arange(len(p)),T),S)
  centre=RGI((np.arange(len(p)),),axis)
  v=L(0,1,17)[:,None];phi=polar(20)[None,:];across=cos(phi)
  span=1.02*(.84+.16*smooth(v/.3))
  # The cuticle is a curve, lower at the centre than at the sides.
  rows=37.3+9.2*v+1.6*across**2*(1-v)
  top=sample(np.stack([rows,t0+span*across],-1))
  out=unit(top-centre(rows[...,None]))
  offset=.035*r-.04*r*(1-smooth(v/.16))-.035*r*smooth((abs(across)-.75)/.25)
  shell=top+out*(offset+.011*r*sin(phi))[...,None]
  # Free edge: continue the last row along the finger and round its corners.
  e=L(0,1,6)[1:,None]
  grow=(.14+.55*(HAND['nail']-1))*r
  edge=shell[-1][None]+c[49][None,None,:]*(e*grow)[...,None]
  edge=shell[-1][None].mean(1,keepdims=True)+(edge-shell[-1][None].mean(1,keepdims=True))*np.sqrt(np.clip(1-(e*.93)**2,0,1))[...,None]+c[49]*(e*grow)[...,None]*(1-np.sqrt(np.clip(1-(e*.93)**2,0,1)))[...,None]
  plate=np.concatenate([shell,edge])
  normal=np.cross(plate[8,1]-plate[8,0],plate[9,0]-plate[8,0])
  grid(nail,plate,True,True,np.dot(normal,out[8,0])<0)
 for j in ([22,35] if not thumb else [34]):
  for dz in [-.11,.11]:
   t=L(-.7,.7,14);s=.017
   q=p[j]+(cos(t)*w[j]*.949)[:,None]*b[j]+(sin(t)*w[j])[:,None]*a[j]+(dz+.08*cos(t*5))[:,None]*c[j]
   tube(wrinkle,q,[.004,s,.018,.005],n=5,cap=False)
# Copy only the bare forearm. Construct the hand and phalanges separately
# when the left hand holds a phone, preserving the right rest pose.
if recipe['phone']:
 vs,fs,n=meshes['10 Antebrazos',skin]
 meshes['10 Agarre',skin]=[vs.copy(),fs.copy(),n]
for grip in ([False,True] if recipe['phone'] else [False]):
 part('10 Agarre' if grip else '10 Antebrazos',LW,phone_grip.palm_axes())
 def palm(p,t,z):
  p[:,:,2]+=(.37*sin(t)-.57*sin(t)**2)*smooth(z/8)
  p[:,:,1]+=(.1*cos(6*t)+.11*cos(4*t))*g((z-7.86)/2.74)
  return p
 pw=1. if grip else HAND['palm']
 # Palm frame: +X toward the thumb, -Y palmar, +Z toward the fingers.
 geo.hand_frame.update(palmar=(geo.M@A([0.,-1.,0.])).tolist(),radial=(geo.M@A([1.,0.,0.])).tolist(),
                       origin=(geo.D).tolist())
 loft(skin,[(z,x*pw,y,w*pw,d) for z,x,y,w,d in [(-1.23,0,0,2.69,1.76),(.4,0,0,3.24,2.16),(1.9,.07,-.09,3.66,2.18),(4,.24,-.17,4.22,2.34),(6.46,.04,-.13,4.23,2),(8.53,0,-.08,4.36,1.71),(9.78,.19,-.04,4.18,1.34),(10.61,.38,-.25,3.73,.68),(10.87,.46,-.31,2.74,.1)]],66,45,.78,palm)
 ball(skin,[2.21*pw,-1.11,4.54],[2.38*pw,1.68,3.88],rot(0,22,0),32,24)
 # Index and ring lengths diverge with the 2D:4D ratio; the middle finger keeps its length.
 ratio=recipe['digit_ratio']**.5
 scales=[f*recipe['finger_length'] for f in (ratio*.95,.95,.95/ratio,.95)]   # base .95: the digits came out 5 % long against the palm
 for j,(x,z,length,r) in enumerate([(3.11,9.72,8.21,1.025),(.99,9.92,8.93,1.032),(-1.17,9.37,8.37,.98),(-3.21,8.73,6.83,.864)]):
  x*=pw
  kn=finger_radius(r,recipe)*(1. if grip else HAND['girth']*HAND['knuckle'])
  ball(skin,[x,.59 if j!=3 else .43,z-.68],[kn*1.03,kn*.91,kn*1.53],n=20,h=15)
  line(skin,[[x*.46,1.54,2.06],[x*.68,1.84-.047*x*x,5.4],[x*.93,1.49-.039*x*x,7.97],[x,.97,z-.64]],[.09,.21,.29,.39],[.13,.17,.18,.26],n=10,ref=[1,0,0])
  if not grip:
   a=[.27,.03,-.15,-.29][j];k=[.22,.31,.42,.52][j]
   points=[[x*.92,.02,z-1.15],[x,.06,z+.45],[x+a*2,-.13-k,z+.27*length],[x+a*3,-k*3.68,z+.51*length],[x+a*4,-.58-k*5.64,z+.73*length],[x+a*4.15,-1.46-k*6.02,z+.88*length],[x+a*4.36,-2.26-k*6.51,z+.96*length]]
   points=[q if i<2 else A(points[1])+(A(q)-points[1])*scales[j] for i,q in enumerate(points)]
   if j==3:
    # A real little finger is about 73 % of the middle one; the bare 2D:4D scales left it at 90 %.
    points=[A(q) if n<2 else A(points[1])+(A(q)-points[1])*.83 for n,q in enumerate(points)]
  else:
   points=phone_grip.finger_path(x,z,j,recipe)
   # The grip routes are fitted to the phone case: shorten them only a little (free hand 5 %), and not the little finger, or the case no longer seats.
   shrink=.97 if j<3 else 1.
   points=[A(q) if n<2 else A(points[1])+(A(q)-points[1])*shrink for n,q in enumerate(points)]
  finger(points,r,[1,0,0])
 if not grip:
  thumb=A([[2.21,-.79,3.21],[3.94,-1.44,5.21],[4.79,-2.11,6.57],[5.26,-2.81,8.12],[5.53,-3.56,9.53],[5.45,-4.12,10.74],[5.22,-4.51,11.66]])
  thumb=thumb[0]+(thumb-thumb[0])*recipe['thumb_length']+[2.21*(pw-1),0,0]
  finger(thumb,1.26,[.33,-1,-.19],True)
 else:
  finger(phone_grip.thumb_path(recipe),1.26,[-1,0,-.58],True)
fuzz=mat('Vello fino','654436',.8)
for i,(el,wr,axis) in enumerate(zip(elbows[:1],[LW,RW],[[.44,.89,.04],[.47,.04,.86]])):
 v=wr-el;B=frame(v,axis);dist=np.linalg.norm(v)
 part('10 Antebrazos',el,B)
 rad=PC([6,10,14,19,dist-3,dist],[[.35,.03,5.31,5.16],[.48,.22,5.25,4.98],[.36,.27,4.79,4.31],[.1,.19,3.83,3.58],[0,.1,3.21,2.56],[0,0,3.16,2.22]])
 for j in range(0 if feminine else min(470,max(0,(budget-280000)//1500))):
  t=R(-1.73,1.73)+(0 if i else pi);z=R(6.5,dist-2.13)
  u=L(0,1,6);z+=u*R(.39,1.12);t+=u*R(-.07,.23)
  x,y,w,d=rad(z).T;off=.13*sin(3*t+.14*z)+.1*sin(5*t-.11*z)+.23*g((z-dist+2)/1.56)*cos(t*2)+.062*sin(pi*u)-.023
  tube(fuzz,xyz(x+(w+off)*sin(t),y+(d+off)*cos(t),z),[.006,.009,.002],n=4,cap=False)

# Mirror the relaxed right arm across the sagittal plane. Reverse winding once.
for (sec,key),(vs,fs,n) in list(meshes.items()):
 if sec[:2] not in ('09','10','11'):continue
 del meshes[sec,key]
 fit=fit_sleeve if sec=='09 Mangas' else fit_arm
 arm=[fit(v,recipe) for v in vs]
 if sec=='10 Agarre':
  meshes['10 Antebrazos L',key]=[[v*[-1,1,1] for v in arm],[f[:,::-1] for f in fs],n]
  continue
 meshes[sec+' R',key]=[arm,fs,n]
 if sec=='10 Antebrazos' and recipe['phone']:continue
 if not sec.startswith('11'):
  meshes[sec+' L',key]=[[v*[-1,1,1] for v in arm],[f[:,::-1] for f in fs],n]
