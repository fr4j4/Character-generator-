#!/usr/bin/env python3
"""Biblioteca de captura de movimiento: una carpeta padre con cada fuente separada.

    <biblioteca>/
      README.md            qué hay, de dónde viene, licencias y reglas (se regenera)
      fuentes.json         registro con el estado de cada fuente (se regenera)
      fuentes/<id>/
        FUENTE.md          nombre, página, licencia, atribución, uso permitido, cómo se bajó
        manifest.json      cada archivo de datos/ con tamaño y sha256, más la fecha y el origen
        original/          lo descargado tal cual (zip); no se toca
        datos/             listo para leer (asf/amc, bvh, glb); no se edita a mano
      catalogo/            índice de tomas y vistas previas (lo genera el catálogo)

Las fuentes conocidas están en presets/mocap_sources.json. Comandos:

    python3 tools/mocap_library.py init  BIB
    python3 tools/mocap_library.py add   BIB cmu --takes 02_09 35_22      (tomas sueltas de CMU)
    python3 tools/mocap_library.py add   BIB quaternius-ual2               (descarga del registro)
    python3 tools/mocap_library.py add   BIB accad --from ~/Descargas/accad_zips   (bajado a mano)
    python3 tools/mocap_library.py adopt BIB cmu /carpeta/con/asf_amc      (archivos que ya tenías)
    python3 tools/mocap_library.py check BIB                               (estructura, licencias, sumas)
    python3 tools/mocap_library.py readme BIB                              (regenera README y fuentes.json)

Ver docs/mocap_biblioteca.md.
"""
import argparse
import datetime as dt
import hashlib
import json
import shutil
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / 'presets' / 'mocap_sources.json'
DATA_EXT = {'.asf', '.amc', '.bvh', '.glb', '.gltf', '.fbx', '.c3d', '.txt', '.pdf', '.md'}
USE_TEXT = {
    'motor': 'Se puede usar, modificar y redistribuir lo derivado (con la atribución). Puede ir al motor y al repo.',
    'proyecto': 'Solo para un video o proyecto propio. Prohibido repartir los archivos: nunca al repo, al pack ni a un archivo compartido.',
    'no': 'No usar.',
}


def registry():
    return json.loads(REGISTRY.read_text(encoding='utf-8'))


def source_info(sid):
    reg = registry()['sources']
    if sid not in reg:
        sys.exit(f'fuente desconocida: {sid}. Agrégala primero a {REGISTRY.relative_to(ROOT)}.')
    return reg[sid]


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def now():
    return dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def download(url, dest, tries=5):
    """Descarga con reintentos y continuación (los servidores académicos fallan a ratos)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + '.part')
    for k in range(tries):
        try:
            have = part.stat().st_size if part.exists() else 0
            req = urllib.request.Request(url, headers={'User-Agent': 'mocap-library/1', **({'Range': f'bytes={have}-'} if have else {})})
            with urllib.request.urlopen(req, timeout=60) as r, open(part, 'ab' if have and r.status == 206 else 'wb') as f:
                shutil.copyfileobj(r, f, 1 << 20)
            part.rename(dest)
            return dest
        except Exception as e:  # noqa: BLE001
            wait = 5 * (k + 1)
            print(f'  {url}: {e}; reintento en {wait} s', file=sys.stderr)
            time.sleep(wait)
    sys.exit(f'no se pudo bajar {url}')


def src_dir(lib, sid):
    return Path(lib) / 'fuentes' / sid


def describe_origin(o):
    k = o.get('kind')
    if k == 'per_take':
        return f'tomas sueltas {" ".join(o["takes"])}'
    if k == 'download':
        return 'descarga de ' + ', '.join(o['urls'])
    if k == 'manual':
        return 'bajado a mano: ' + ', '.join(o['files'])
    if k == 'adopt':
        return f'copiado de {o["from"]}'
    return k or '?'


def write_fuente_md(lib, sid):
    info = source_info(sid)
    d = src_dir(lib, sid)
    m = json.loads((d / 'manifest.json').read_text(encoding='utf-8'))
    how = '\n'.join(f'- {o["when"][:10]}: {describe_origin(o)}' for o in m['origins']) or '- (sin registro)'
    lines = [
        f'# {info["name"]}', '',
        f'- Página: {info["page"]}',
        f'- Licencia: {info["license"]} ({info.get("license_url", "")})',
        f'- Atribución: {info.get("attribution") or "no exige"}',
        f'- Uso permitido: **{info["use"]}**. {USE_TEXT[info["use"]]}',
    ]
    if info.get('share_alike'):
        lines.append('- Compartir igual: lo que se derive de estos datos sale con la misma licencia.')
    lines += [f'- Formato: {info["format"]}', f'- Contenido: {info.get("contents", "")}', '', '## Cómo se obtuvo', '', how, '',
              '## Carpetas', '', '- `original/`: lo descargado tal cual. No se toca.',
              '- `datos/`: listo para leer. No se edita a mano; si hay que corregir algo, se hace al hornear.',
              '- `manifest.json`: cada archivo de `datos/` con tamaño y sha256.', '']
    (d / 'FUENTE.md').write_text('\n'.join(lines), encoding='utf-8')


def write_manifest(lib, sid, origin):
    d = src_dir(lib, sid)
    old = {}
    mf = d / 'manifest.json'
    if mf.exists():
        old = json.loads(mf.read_text(encoding='utf-8'))
    known = {f['path']: f for f in old.get('files', [])}
    files = []
    changed = []
    for f in sorted((d / 'datos').rglob('*')):
        if f.is_file():
            rel = str(f.relative_to(d / 'datos'))
            entry = {'path': rel, 'bytes': f.stat().st_size, 'sha256': sha256(f)}
            if rel in known and known[rel]['sha256'] != entry['sha256']:
                changed.append(rel)
            files.append(entry)
    if changed:
        sys.exit(f'{sid}: estos archivos cambiaron respecto del manifiesto y no se aceptan: '
                 f'{", ".join(changed[:10])}. Restaurarlos desde original/ o la fuente.')
    origins = old.get('origins', [])
    if origin:
        origins.append({'when': now(), **origin})
    data = {'source': sid, 'updated': now(), 'origins': origins, 'files': files}
    mf.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return data


def extract(archive, into):
    into.mkdir(parents=True, exist_ok=True)
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as z:
            for m in z.infolist():
                p = Path(m.filename)
                if m.is_dir() or p.suffix.lower() not in DATA_EXT or '__MACOSX' in p.parts:
                    continue
                target = into / p
                if not target.resolve().is_relative_to(into.resolve()):
                    continue  # rutas que salen de la carpeta: se ignoran
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(m) as a, open(target, 'wb') as b:
                    shutil.copyfileobj(a, b)
    else:
        shutil.copy2(archive, into / archive.name)


def ensure_source(lib, sid):
    d = src_dir(lib, sid)
    for sub in ('original', 'datos'):
        (d / sub).mkdir(parents=True, exist_ok=True)
    return d


def cmd_init(a):
    lib = Path(a.lib)
    (lib / 'fuentes').mkdir(parents=True, exist_ok=True)
    (lib / 'catalogo').mkdir(exist_ok=True)
    write_readme(lib)
    print(f'biblioteca lista en {lib}')


def cmd_add(a):
    lib = Path(a.lib)
    info = source_info(a.source)
    d = ensure_source(lib, a.source)
    if a.takes:
        tpl = info.get('per_take')
        if not tpl:
            sys.exit(f'{a.source} no permite bajar tomas sueltas')
        got = []
        for take in a.takes:
            subject = take.split('_')[0]
            for kind, name in (('asf', f'{subject}.asf'), ('amc', f'{take}.amc')):
                dest = d / 'datos' / name
                if not dest.exists():
                    download(tpl[kind].format(subject=subject, take=take), dest)
                    got.append(name)
        origin = {'kind': 'per_take', 'takes': a.takes}
    elif a.from_dir:
        src = Path(a.from_dir).expanduser()
        items = [src] if src.is_file() else sorted(p for p in src.iterdir() if p.is_file())
        for p in items:
            shutil.copy2(p, d / 'original' / p.name)
            extract(d / 'original' / p.name, d / 'datos')
        origin = {'kind': 'manual', 'files': [p.name for p in items]}
    else:
        if not info.get('downloads'):
            sys.exit(f'{a.source} se baja a mano: {info.get("manual", "ver la página")}')
        for dl in info['downloads']:
            dest = d / 'original' / dl['file']
            if not dest.exists():
                print(f'bajando {dl["url"]}')
                download(dl['url'], dest)
            extract(dest, d / 'datos')
        origin = {'kind': 'download', 'urls': [x['url'] for x in info['downloads']],
                  'archives': {x['file']: sha256(d / 'original' / x['file']) for x in info['downloads']}}
    if info['use'] == 'proyecto':
        print('AVISO: fuente de uso «proyecto»: no subir estos archivos al repo ni compartirlos.')
    m = write_manifest(lib, a.source, origin)
    write_fuente_md(lib, a.source)
    write_readme(lib)
    print(f'{a.source}: {len(m["files"])} archivos en {d / "datos"}')


def cmd_adopt(a):
    lib = Path(a.lib)
    info = source_info(a.source)
    d = ensure_source(lib, a.source)
    src = Path(a.folder).expanduser()
    n = 0
    for p in sorted(src.rglob('*')):
        if p.is_file() and p.suffix.lower() in DATA_EXT:
            t = d / 'datos' / p.relative_to(src)
            t.parent.mkdir(parents=True, exist_ok=True)
            if not t.exists():
                shutil.copy2(p, t)
                n += 1
    write_manifest(lib, a.source, {'kind': 'adopt', 'from': str(src)})
    write_fuente_md(lib, a.source)
    write_readme(lib)
    print(f'{a.source}: {n} archivos nuevos')


def check(lib):
    lib = Path(lib)
    reg = registry()['sources']
    problems = []
    if not (lib / 'fuentes').is_dir():
        return [f'{lib}: falta la carpeta fuentes/ (correr init)']
    for d in sorted((lib / 'fuentes').iterdir()):
        if not d.is_dir():
            problems.append(f'{d.name}: archivo suelto en fuentes/ (cada fuente va en su carpeta)')
            continue
        if d.name not in reg:
            problems.append(f'{d.name}: no está en el registro {REGISTRY.name}')
        for need in ('FUENTE.md', 'manifest.json', 'datos'):
            if not (d / need).exists():
                problems.append(f'{d.name}: falta {need}')
        extra = [p.name for p in d.iterdir() if p.name not in ('FUENTE.md', 'manifest.json', 'datos', 'original')]
        if extra:
            problems.append(f'{d.name}: sobra {", ".join(extra)} (solo FUENTE.md, manifest.json, original/ y datos/)')
        mf = d / 'manifest.json'
        if mf.exists():
            m = json.loads(mf.read_text(encoding='utf-8'))
            listed = {f['path']: f for f in m['files']}
            on_disk = {str(p.relative_to(d / 'datos')) for p in (d / 'datos').rglob('*') if p.is_file()}
            for p in sorted(on_disk - set(listed)):
                problems.append(f'{d.name}: datos/{p} no está en el manifiesto')
            for p, f in listed.items():
                fp = d / 'datos' / p
                if not fp.exists():
                    problems.append(f'{d.name}: falta datos/{p}')
                elif fp.stat().st_size != f['bytes'] or sha256(fp) != f['sha256']:
                    problems.append(f'{d.name}: datos/{p} cambió (no se editan los datos)')
    return problems


def cmd_check(a):
    p = check(a.lib)
    for x in p:
        print('  ' + x)
    print('biblioteca en orden' if not p else f'{len(p)} problemas')
    sys.exit(1 if p else 0)


def write_readme(lib):
    lib = Path(lib)
    reg = registry()
    state = {}
    rows = []
    for sid, info in reg['sources'].items():
        d = src_dir(lib, sid)
        mf = d / 'manifest.json'
        n = len(json.loads(mf.read_text(encoding='utf-8'))['files']) if mf.exists() else 0
        state[sid] = {**info, 'present': mf.exists(), 'files': n, 'folder': f'fuentes/{sid}'}
        rows.append(f'| {sid} | {info["name"]} | {info["license"]} | {info["use"]} | {n if mf.exists() else "no bajada"} |')
    (lib / 'fuentes.json').write_text(json.dumps({'updated': now(), 'sources': state, 'rejected': reg.get('rejected', {})},
                                                 ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    text = f"""# Biblioteca de captura de movimiento

Cada fuente vive separada en `fuentes/<id>/`, con su licencia y su manifiesto. Este archivo y `fuentes.json` se regeneran con `tools/mocap_library.py` del repo del generador; no se editan a mano.

| id | Fuente | Licencia | Uso | Archivos |
| --- | --- | --- | --- | --- |
{chr(10).join(rows)}

Uso: **motor** = se puede usar, modificar y redistribuir lo derivado, con la atribución. **proyecto** = solo dentro de un video o proyecto propio; los archivos nunca salen de esta máquina.

## Reglas

1. Una fuente nueva se agrega primero al registro (`presets/mocap_sources.json` del repo) y después con `mocap_library.py add`. Nada se copia a mano dentro de `fuentes/`.
2. `original/` y `datos/` no se editan. Los recortes, espejos y arreglos se hacen al hornear (`tools/motion_bake.py`) y la salida va a la carpeta del proyecto, no aquí.
3. `mocap_library.py check` revisa la estructura, que cada fuente tenga licencia y que ningún archivo haya cambiado. Correrlo después de cualquier cambio.
4. Los clips horneados llevan la fuente y la atribución en sus metadatos; al publicar, la atribución va en los créditos.

Rechazadas por licencia: {'; '.join(reg.get('rejected', {}).values())}.
"""
    (lib / 'README.md').write_text(text, encoding='utf-8')


def cmd_readme(a):
    write_readme(a.lib)
    print('README.md y fuentes.json regenerados')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    p = sp.add_parser('init'); p.add_argument('lib'); p.set_defaults(f=cmd_init)
    p = sp.add_parser('add'); p.add_argument('lib'); p.add_argument('source')
    p.add_argument('--takes', nargs='*', help='tomas sueltas (CMU: 02_09 35_22 …)')
    p.add_argument('--from', dest='from_dir', help='zip o carpeta bajados a mano')
    p.set_defaults(f=cmd_add)
    p = sp.add_parser('adopt'); p.add_argument('lib'); p.add_argument('source'); p.add_argument('folder'); p.set_defaults(f=cmd_adopt)
    p = sp.add_parser('check'); p.add_argument('lib'); p.set_defaults(f=cmd_check)
    p = sp.add_parser('readme'); p.add_argument('lib'); p.set_defaults(f=cmd_readme)
    a = ap.parse_args()
    a.f(a)


if __name__ == '__main__':
    main()
