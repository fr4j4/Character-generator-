"""One entry point. Run with Python 3 outside Blender."""
import argparse, json, tempfile, subprocess, os, shutil, re, sys
from pathlib import Path
sys.dont_write_bytecode=True
from options import ITEMS,LEVELS,level,selected
ROOT=Path(__file__).resolve().parent
DEFAULT=dict(name='Mateo',sex='male',detail='auto',seed=42,height=181,build=1.0,face=1.0,jaw=1.0,nose=1.0,cut='swept',
             beard=True,watch=True,cap=False,backpack=False,purse=False,bag=False,phone=False,jewelry=False,skin='c48260',hair='251a19',eyes='6b492e',
             shirt='245051',tee='eddfc6',pants='966042',triangles=[80000])
PRESETS={'ana':dict(name='Ana',sex='female',seed=21,height=167,build=.98,face=.98,jaw=.95,nose=.94,
              cut='ponytail',beard=False,watch=False,shirt='934052',pants='354454',hair='39241d'),
         'sofia':dict(name='Sofia',sex='female',seed=51,height=172,face=.96,cut='short',beard=False,
              skin='995b3f',hair='201b1a',shirt='536545',pants='3c3433'),
         'mateo':{},'leo':dict(name='Leo',seed=63,height=173,build=.94,face=.96,jaw=.92,nose=.89,cut='short',
             beard=False,watch=False,skin='995b3f',hair='201b1a',shirt='833e32',pants='364357'),
         'tomas':dict(name='Tomas',seed=170,height=187,build=1.06,face=1.04,jaw=1.07,nose=1.14,skin='d69b74',
             hair='583b2b',shirt='364960',pants='545642',eyes='527151')}
def recipe(args):
 c={**DEFAULT,**PRESETS[args.preset]}
 if args.base:
  new=json.loads(Path(args.base).read_text())
  if not isinstance(new,dict) or set(new)-set(DEFAULT):raise ValueError('Usar una receta .json creada por este generador')
  c.update(new)
 if args.sex and args.sex!=c['sex']:
  if args.sex=='female':
   if not args.base and args.preset=='mateo':c.update(PRESETS['ana'])
   c['beard']=False
  elif args.beard is None:c['beard']=False
 if args.accessories is not None:
  if 'none' in args.accessories and len(args.accessories)>1:raise ValueError('Usar none sin otros accesorios')
  c.update({key:key in args.accessories for key in ITEMS})
 for key in DEFAULT:
  if getattr(args,key,None) is not None:c[key]=getattr(args,key)
 if not re.fullmatch(r'[\w-]{1,48}',c['name']):raise ValueError('Nombre de 1 a 48 letras, números, _ o -')
 for key in ('skin','hair','eyes','shirt','tee','pants'):
  c[key]=c[key].lstrip('#').lower()
  if not re.fullmatch('[a-f0-9]{6}',c[key]):raise ValueError(key+' requiere 6 dígitos hexadecimales')
 for key,lo,hi in [('height',145,210),('build',.85,1.17),('face',.9,1.1),('jaw',.87,1.12),('nose',.8,1.2),('seed',0,2**32-1)]:
  if not lo<=c[key]<=hi:raise ValueError(f'{key} fuera del rango {lo}–{hi}')
 if c['sex'] not in ('female','male') or c['detail'] not in LEVELS:raise ValueError('Revisar sex o detail')
 if type(c['seed'])!=int or c['cut'] not in ['swept','short','bald','ponytail'] or any(type(c[k])!=bool for k in ('beard',*ITEMS)):raise ValueError('Revisar seed, cut, beard y accesorios')
 if not isinstance(c['triangles'],list) or not c['triangles'] or any(type(n)!=int or n<10000 for n in c['triangles']):raise ValueError('Usar uno o varios máximos enteros desde 10000. Para menos, retopologizar y verificar aparte.')
 c['triangles']=sorted(set(c['triangles']),reverse=True)
 return c
def main():
 ap=argparse.ArgumentParser(description='Humanos 3D con rig FK y presupuesto por LOD.')
 ap.add_argument('--out',type=Path,required=True)
 src=ap.add_mutually_exclusive_group()
 src.add_argument('--base');src.add_argument('--preset',choices=PRESETS,default='mateo')
 ap.add_argument('--accessories',nargs='+',choices=(*ITEMS,'none'),help='Reemplazar la selección completa. Usar --cap o --no-cap para cambios individuales.')
 for key,value in DEFAULT.items():
  if type(value)==bool:ap.add_argument('--'+key,action=argparse.BooleanOptionalAction,default=None)
  elif key=='sex':ap.add_argument('--sex',choices=['male','female'])
  elif key=='detail':ap.add_argument('--detail',choices=LEVELS)
  elif key=='triangles':ap.add_argument('--triangles',type=int,nargs='+')
  else:ap.add_argument('--'+key,type=type(value))
 ap.add_argument('--demo',action='store_true',help='Incluir el clip de diagnóstico en los archivos finales')
 ap.add_argument('--samples',type=int,default=8)
 args=ap.parse_args(); c=recipe(args)
 blender=shutil.which('blender')
 if not blender:raise SystemExit('Requiere Blender 4.3 en PATH')
 import geometry
 from verify import verify
 out=args.out.resolve();out.mkdir(exist_ok=True,parents=True)
 name=c['name']
 if any(out.glob(name+'-*')):raise SystemExit('Usar otro directorio o nombre para conservar la versión anterior.')
 with tempfile.TemporaryDirectory(dir=out) as tmp:
  tmp=Path(tmp)
  (tmp/(name+'-receta.json')).write_text(json.dumps(c,indent=2))
  results=[]
  for cap in c['triangles']:
   stem=name+'-'+str(cap)
   geometry.build(c,cap,tmp/'data.gz')
   cmd=[blender,'-b','--factory-startup','-t','6','--python-exit-code','1','-P',str(ROOT/'export.py'),'--',stem,str(cap),str(int(args.demo)),str(max(2,args.samples))]
   logfile=tmp/'build.log'
   with logfile.open('w') as log:
    result=subprocess.run(cmd,cwd=tmp,stdout=log,stderr=subprocess.STDOUT)
   if result.returncode:raise SystemExit(logfile.read_text(errors='replace')[-3500:]+'\nFalló Blender')
   report=verify(tmp/(stem+'.glb'),cap,args.demo,selected(c),level(c,cap))
   report['sex']=c['sex']
   if results and results[0]['hierarchy']!=report['hierarchy']:raise ValueError('Jerarquía inconsistente entre LOD')
   if results and results[0]['anatomy_cm']!=report['anatomy_cm']:raise ValueError('Cambió el reposo entre LOD')
   results.append(report)
   print(stem,report['triangles'],'triángulos',len(report['hierarchy']),'huesos',flush=True)
  (tmp/(name+'-control.json')).write_text(json.dumps(results,indent=2,ensure_ascii=False))
  for p in tmp.glob(name+'-*'):p.rename(out/p.name)
if __name__=='__main__':main()
