"""One entry point. Run with Python 3 outside Blender."""
import argparse, json, tempfile, subprocess, os, shutil, re, sys
from pathlib import Path
sys.dont_write_bytecode=True
import fabric
from smartphone import MODELS
from controls import CONTROLS, validate, describe
from faces import PROFILES
from face import BONES as FACE_BONES
from options import ITEMS,LEVELS,level,selected,GARMENTS,OUTFITS
ROOT=Path(__file__).resolve().parent
FACE_RIGS=('none','basic')
DEFAULT=dict(name='Mateo',sex='male',detail='auto',seed=42,cut='swept',
             face_shape='oval',finish='natural',
             beard=True,watch=True,cap=False,backpack=False,purse=False,bag=False,phone=False,jewelry=False,skin='c48260',hair='251a19',eyes='6b492e',
             shirt='245051',tee='eddfc6',pants='966042',face_rig='none',triangles=[80000])
DEFAULT.update({k:v[0] for k,v in GARMENTS.items()})
DEFAULT.update({k:v.default for k,v in CONTROLS.items()})
PRESETS={'ana':dict(name='Ana',sex='female',seed=21,height=167,build=.98,face=.98,jaw=.95,nose=.94,
              cut='ponytail',beard=False,watch=False,shirt='934052',pants='354454',hair='39241d'),
         'sofia':dict(name='Sofia',face_shape='diamond',sex='female',seed=51,height=172,face=.96,cut='short',beard=False,
              skin='995b3f',hair='201b1a',shirt='536545',pants='3c3433'),
         'mateo':{},'leo':dict(name='Leo',face_shape='long',seed=63,height=173,build=.94,face=.96,jaw=.92,nose=.89,cut='short',
             beard=False,watch=False,skin='995b3f',hair='201b1a',shirt='833e32',pants='364357'),
         'tomas':dict(name='Tomas',face_shape='square',seed=170,height=187,build=1.06,face=1.02,jaw=1.0,nose=1.14,skin='d69b74',
             hair='583b2b',shirt='364960',pants='545642',eyes='527151')}
PRESETS.update({
 'ines': dict(name='Ines',sex='female',seed=75,face_shape='round',height=162,cut='short',
              beard=False,watch=False,hair='211715',skin='b97550',shirt='37677a',nose=.92),
 'elena': dict(name='Elena',sex='female',seed=92,face_shape='square',height=174,cut='ponytail',
               beard=False,hair='663c26',skin='df9e79',shirt='404660',jaw=.98,eye_spacing=1.035),
 'vera': dict(name='Vera',sex='female',seed=110,face_shape='heart',height=168,cut='swept',
              beard=False,watch=False,hair='362524',skin='905134',shirt='ac6b30',eyes='4e3425'),
 'clara': dict(name='Clara',sex='female',seed=222,face_shape='long',height=171,cut='ponytail',
               beard=False,hair='865030',skin='e5ae87',shirt='576950',eyes='566556',mouth=1.07),
 'bruno': dict(name='Bruno',seed=316,face_shape='round',height=176,build=1.06,cut='short',
               beard=False,skin='b07452',shirt='7c453d',hair='37211a'),
 'dario': dict(name='Dario',seed=183,face_shape='diamond',height=182,cut='short',
               beard=False,skin='895438',shirt='344b61',nose=1.12,eye_spacing=.975),
 'nico': dict(name='Nico',seed=298,face_shape='heart',height=175,cut='swept',
              beard=False,watch=False,skin='dda07b',hair='503021',shirt='596043',jaw=1.04),
})

def recipe(args):
 c={**DEFAULT,**PRESETS[args.preset]}
 if args.base:
  new=json.loads(Path(args.base).read_text())
  if not isinstance(new,dict) or set(new)-set(DEFAULT)-{'assets','nedo','smartphone','case_color','phone_action'}:raise ValueError('Usar una receta .json creada por este generador')
  c.update(new)
 if args.sex and args.sex!=c['sex']:
  if args.sex=='female':
   if not args.base and args.preset=='mateo':c.update(PRESETS['ana'])
   c['beard']=False
  elif args.beard is None:c['beard']=False
 if args.accessories is not None:
  if 'none' in args.accessories and len(args.accessories)>1:raise ValueError('Usar none sin otros accesorios')
  c.update({key:key in args.accessories for key in ITEMS})
 if getattr(args,'outfit',None):
  c.update(OUTFITS[args.outfit])
 elif getattr(args,'top',None) and not args.base:
  c['outer']='none'
 for key in DEFAULT:
  if getattr(args,key,None) is not None:c[key]=getattr(args,key)
 if not re.fullmatch(r'[\w-]{1,48}',c['name']):raise ValueError('Nombre de 1 a 48 letras, números, _ o -')
 for key in ('skin','hair','eyes','shirt','tee','pants'):
  c[key]=c[key].lstrip('#').lower()
  if not re.fullmatch('[a-f0-9]{6}',c[key]):raise ValueError(key+' requiere 6 dígitos hexadecimales')
 for key,choices in GARMENTS.items():
  if c[key] not in choices:raise ValueError(key+' debe ser uno de '+', '.join(choices))
 if getattr(args,'assets',None) or 'assets' in c:
  from assets import configure
  configure(c,getattr(args,'assets',None),args.base)
 action=getattr(args,'phone_action',None)
 if action or getattr(args,'smartphone',None) or getattr(args,'case_color',None):
  if args.phone is False:raise ValueError('No combinar --no-phone con un modelo, acción o color de teléfono')
  c['phone']=True
 if c['phone']:
  c['smartphone']=getattr(args,'smartphone',None) or c.get('smartphone','standard')
  if c['smartphone'] not in MODELS:raise ValueError('Modelo de teléfono no válido')
  if action or 'phone_action' in c or getattr(args,'demo',False):
   mode=action or c.get('phone_action','read' if c['bag'] else 'browse')
   if mode not in ('read','browse','hold'):raise ValueError('Acción de teléfono no válida')
   c['phone_action']=mode
  if getattr(args,'case_color',None):c['case_color']=args.case_color
  if 'case_color' in c:
   if not isinstance(c['case_color'],str) or not re.fullmatch('#?[a-fA-F0-9]{6}',c['case_color']):raise ValueError('Usa RRGGBB para --case-color')
   c['case_color']=c['case_color'].lstrip('#').lower()
 else:
  c.pop('smartphone',None)
  c.pop('case_color',None)
  c.pop('phone_action',None)
 fabric.configure(c,args)
 validate(c)
 if type(c['seed'])!=int or not 0<=c['seed']<=2**32-1:raise ValueError('Semilla fuera de rango')
 if c['face_shape'] not in PROFILES:raise ValueError('Usar una forma de rostro válida: '+', '.join(PROFILES))
 if c['finish'] not in ('classic','natural'):raise ValueError('Acabado inválido')
 if c['face_rig'] not in FACE_RIGS:raise ValueError('face_rig debe ser uno de '+', '.join(FACE_RIGS))
 if c['sex'] not in ('female','male') or c['detail'] not in LEVELS:raise ValueError('Revisar sex o detail')
 if type(c['seed'])!=int or c['cut'] not in ['swept','short','bald','ponytail'] or any(type(c[k])!=bool for k in ('beard',*ITEMS)):raise ValueError('Revisar seed, cut, beard y accesorios')
 if not isinstance(c['triangles'],list) or not c['triangles'] or any(type(n)!=int or n<10000 for n in c['triangles']):raise ValueError('Usar uno o varios máximos enteros desde 10000. Para menos, retopologizar y verificar aparte.')
 c['triangles']=sorted(set(c['triangles']),reverse=True)
 return c
def main():
 ap=argparse.ArgumentParser(description='Humanos 3D con rig FK y presupuesto por LOD.')
 ap.add_argument('--list-controls',action='store_true',help='Mostrar los controles anatómicos y sus límites')
 ap.add_argument('--list-outfits',action='store_true',help='Mostrar conjuntos y cortes')
 ap.add_argument('--outfit',choices=OUTFITS,help='Aplicar el conjunto antes de las prendas y colores individuales')
 ap.add_argument('--phone-action',choices=('read','browse','hold'),help='Leer, deslizar y tocar con el pulgar o solo sostener el teléfono')
 ap.add_argument('--smartphone',choices=MODELS,help='Modelo de teléfono en la mano izquierda')
 ap.add_argument('--case-color',help='Color de la funda RRGGBB')
 ap.add_argument('--nedo',choices=('off',*fabric.SLOTS),help='Simular la caída en reposo antes de crear los niveles de detalle')
 ap.add_argument('--nedo-root',type=Path,help='Repositorio local de NeDO de confianza. También admite NEDO_ROOT')
 ap.add_argument('--fabric',choices=fabric.MATERIALS,help='Material de la prenda simulada')
 ap.add_argument('--settle',type=int,help='Fotogramas de asentamiento NeDO (2–120)')
 ap.add_argument('--assets',type=Path,help='Lista JSON de prendas y accesorios externos')
 ap.add_argument('--out',type=Path)
 src=ap.add_mutually_exclusive_group()
 src.add_argument('--base');src.add_argument('--preset',choices=PRESETS,default='mateo')
 ap.add_argument('--accessories',nargs='+',choices=(*ITEMS,'none'),help='Reemplazar la selección completa. Usar --cap o --no-cap para cambios individuales.')
 for key,value in DEFAULT.items():
  if type(value)==bool:ap.add_argument('--'+key,action=argparse.BooleanOptionalAction,default=None)
  elif key in GARMENTS:ap.add_argument('--'+key,choices=GARMENTS[key])
  elif key=='face_rig':ap.add_argument('--face-rig',choices=FACE_RIGS,help='Rig facial: none (53 huesos) o basic (mandíbula, ojos y 31 morfos)')
  elif key=='face_shape':ap.add_argument('--face-shape',choices=PROFILES)
  elif key in CONTROLS:
   spec=CONTROLS[key]
   ap.add_argument('--'+key.replace('_','-'),type=type(value),help=f'{spec.label} ({spec.low}–{spec.high})')
  elif key=='sex':ap.add_argument('--sex',choices=['male','female'])
  elif key=='finish':ap.add_argument('--finish',choices=['natural','classic'])
  elif key=='detail':ap.add_argument('--detail',choices=LEVELS)
  elif key=='triangles':ap.add_argument('--triangles',type=int,nargs='+')
  else:ap.add_argument('--'+key,type=type(value))
 ap.add_argument('--portrait',action='store_true',help='Añadir retratos frontal y tres cuartos de cada nivel')
 ap.add_argument('--demo',action='store_true',help='Incluir el clip de diagnóstico en los archivos finales')
 ap.add_argument('--samples',type=int,default=8)
 ap.add_argument('--poses',type=Path,help='Archivo JSON de clips de manos que se hornean en el GLB como pose_<nombre>')
 ap.add_argument('--pose-presets',type=Path,nargs='+',default=[],help='Presets de mano propios; pisan a los del generador con el mismo nombre')
 ap.add_argument('--strict',action='store_true',help='Fallar si una pose pide algo fuera de la anatomía en vez de recortarlo')
 ap.add_argument('--list-poses',action='store_true',help='Mostrar los presets de mano')
 args=ap.parse_args()
 if args.list_controls:return describe()
 if args.list_poses:
  import hand
  for name,pose in hand.load_presets(*args.pose_presets).items():print(f'{name:<12}',json.dumps(pose,ensure_ascii=False))
  return
 if args.list_outfits:
  print('Conjunto     Superior      Inferior      Exterior     --tee   --pants --shirt')
  for name,c in OUTFITS.items():
   print(f"{name:<12} {c['top']:<13} {c['bottom']:<13} {c['outer']:<12} {c['tee']}  {c['pants']}  {c['shirt']}")
  return
 if args.out is None:ap.error('Falta --out')
 try:
  c=recipe(args)
  clips={}
  if args.poses:
   import hand
   clips=hand.clips(json.loads(args.poses.read_text()),c['joint_laxity'],hand.load_presets(*args.pose_presets),args.strict)
   if c['phone'] and any(key['left'] is not None for clip in clips.values() for key in clip['keys']):
    raise ValueError('El teléfono ocupa la mano izquierda. Usa right, deja left en rest o desactiva el teléfono con --no-phone.')
 except (OSError,ValueError) as e:ap.error(str(e))
 if c.get('phone_action') in ('read','browse'):args.demo=True
 blender=shutil.which('blender')
 if not blender:raise SystemExit('Requiere Blender 4.3 en PATH')
 import geometry,joints
 from verify import verify
 out=args.out.resolve();out.mkdir(exist_ok=True,parents=True)
 name=c['name']
 if any(out.glob(name+'-*')):raise SystemExit('Usar otro directorio o nombre para conservar la versión anterior.')
 with tempfile.TemporaryDirectory(dir=out) as tmp:
  tmp=Path(tmp)
  from assets import stage,portable
  try:
   addon=fabric.addon_root(args.nedo_root) if 'nedo' in c else None
   stage(c.get('assets',[]),tmp)
  except (OSError,ValueError) as exc:ap.error(str(exc))
  (tmp/(name+'-receta.json')).write_text(json.dumps(portable(c,out),indent=2))
  if clips:(tmp/'poses.json').write_text(json.dumps(clips))
  results=[]
  for cap in c['triangles']:
   stem=name+'-'+str(cap)
   geometry.build(c,cap,tmp/'data.gz')
   cmd=[blender,'-b','--factory-startup','--disable-autoexec','-t','6','--python-exit-code','1','-P',str(ROOT/'export.py'),'--',stem,str(cap),str(int(args.demo)),str(max(2,args.samples)),str(int(args.portrait))]
   if addon:cmd.append(addon)
   logfile=tmp/'build.log'
   with logfile.open('w') as log:
    result=subprocess.run(cmd,cwd=tmp,stdout=log,stderr=subprocess.STDOUT)
   if result.returncode:raise SystemExit(logfile.read_text(errors='replace')[-3500:]+'\nFalló Blender')
   skeleton=json.loads((tmp/'skeleton.json').read_text())
   limits=joints.embed(skeleton,tmp/(stem+'.glb'),c['joint_laxity'])
   report=verify(tmp/(stem+'.glb'),cap,args.demo,selected(c),level(c,cap),clips=list(clips),phone_action=c.get('phone_action'))
   if c.get('assets'):
    fit=json.loads((tmp/'fit.json').read_text())
    if set(fit)!=set(report['external']):raise ValueError('Faltan recursos externos en GLB')
    for slot,value in fit.items():
     report['external'][slot].update(value)
   report['joint_limits']=limits
   report['hands']=json.loads((tmp/'hands.json').read_text())
   report['hands']['warnings']=[w for clip in clips.values() for k in clip['keys'] for w in k.get('warnings',[])]
   report['clothes']={k:c[k] for k in GARMENTS}
   if c['phone']:report['smartphone']=dict(model=c['smartphone'],case_color=c.get('case_color',MODELS[c['smartphone']][1]))
   if c.get('phone_action') in ('read','browse'):
    report['smartphone'].update(json.loads((tmp/'mobile.json').read_text()))
    from mobile_motion import check_export
    report['clips']=check_export(tmp/(stem+'.glb'),report['smartphone'])
   if addon:report['nedo']=json.loads((tmp/'drape.json').read_text())
   report['sex']=c['sex']
   report['face_shape']=c['face_shape']
   report['face']=dict(rig=c['face_rig'],bones=[b for b in FACE_BONES if b in report['hierarchy']],morphs=report['morphs'].get('01 Rostro · Piel',[]))
   if bool(report['face']['bones'])!=(c['face_rig']=='basic'):raise ValueError('El rig facial del GLB no coincide con la receta')
   if results and results[0]['hierarchy']!=report['hierarchy']:raise ValueError('Jerarquía inconsistente entre LOD')
   if results and results[0]['anatomy_cm']!=report['anatomy_cm']:raise ValueError('Cambió el reposo entre LOD')
   if results and results[0]['hands']['axes']!=report['hands']['axes']:raise ValueError('Cambiaron los ejes de la mano entre LOD')
   if results and results[0]['joint_limits']!=report['joint_limits']:raise ValueError('Cambiaron los límites articulares entre LOD')
   results.append(report)
   print(stem,report['triangles'],'triángulos',len(report['hierarchy']),'huesos',flush=True)
  (tmp/(name+'-control.json')).write_text(json.dumps(results,indent=2,ensure_ascii=False))
  for p in tmp.glob(name+'-*'):p.rename(out/p.name)
if __name__=='__main__':main()
