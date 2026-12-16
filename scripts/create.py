"""One entry point. Run with Python 3 outside Blender."""
import argparse, json, tempfile, subprocess, os, shutil, re, sys
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent
DEFAULT=dict(name='Mateo',seed=42,height=181,build=1.0,face=1.0,jaw=1.0,nose=1.0,cut='swept',
             beard=True,watch=True,skin='c48260',hair='251a19',eyes='6b492e',
             shirt='245051',tee='eddfc6',pants='966042',triangles=[80000])
PRESETS={'mateo':{},'leo':dict(name='Leo',seed=63,height=173,build=.94,face=.96,jaw=.92,nose=.89,cut='short',
             beard=False,watch=False,skin='995b3f',hair='201b1a',shirt='833e32',pants='364357'),
         'tomas':dict(name='Tomas',seed=170,height=187,build=1.06,face=1.04,jaw=1.07,nose=1.14,skin='d69b74',
             hair='583b2b',shirt='364960',pants='545642',eyes='527151')}
def recipe(args):
 c={**DEFAULT,**PRESETS[args.preset]}
 if args.base:
  new=json.loads(Path(args.base).read_text())
  if not isinstance(new,dict) or set(new)-set(DEFAULT):raise ValueError('Usar una receta .json creada por este generador')
  c.update(new)
 for key in DEFAULT:
  if getattr(args,key,None) is not None:c[key]=getattr(args,key)
 if not re.fullmatch(r'[\w-]{1,48}',c['name']):raise ValueError('Nombre de 1 a 48 letras, números, _ o -')
 for key in ('skin','hair','eyes','shirt','tee','pants'):
  c[key]=c[key].lstrip('#').lower()
  if not re.fullmatch('[a-f0-9]{6}',c[key]):raise ValueError(key+' requiere 6 dígitos hexadecimales')
 for key,lo,hi in [('height',145,210),('build',.85,1.17),('face',.9,1.1),('jaw',.87,1.12),('nose',.8,1.2),('seed',0,2**32-1)]:
  if not lo<=c[key]<=hi:raise ValueError(f'{key} fuera del rango {lo}–{hi}')
 if type(c['seed'])!=int or c['cut'] not in ['swept','short','bald'] or any(type(c[k])!=bool for k in ('beard','watch')):raise ValueError('Revisar seed, cut, beard y watch')
 if not isinstance(c['triangles'],list) or not c['triangles'] or any(type(n)!=int or n<10000 for n in c['triangles']):raise ValueError('Usar uno o varios máximos enteros desde 10000. Para menos, retopologizar y verificar aparte.')
 c['triangles']=sorted(set(c['triangles']),reverse=True)
 return c
def main():
 ap=argparse.ArgumentParser(description='Humanos 3D con rig FK y presupuesto por LOD.')
 ap.add_argument('--out',type=Path,required=True)
 src=ap.add_mutually_exclusive_group()
 src.add_argument('--base');src.add_argument('--preset',choices=PRESETS,default='mateo')
 for key,value in DEFAULT.items():
  if type(value)==bool:ap.add_argument('--'+key,action=argparse.BooleanOptionalAction,default=None)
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
   report=verify(tmp/(stem+'.glb'),cap,args.demo)
   if results and results[0]['hierarchy']!=report['hierarchy']:raise ValueError('Jerarquía inconsistente entre LOD')
   results.append(report)
   print(stem,report['triangles'],'triángulos',len(report['hierarchy']),'huesos',flush=True)
  (tmp/(name+'-control.json')).write_text(json.dumps(results,indent=2,ensure_ascii=False))
  for p in tmp.glob(name+'-*'):p.rename(out/p.name)
if __name__=='__main__':main()
