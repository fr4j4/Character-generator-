"""Read-only subset of DBPF 2.1 for independent clothing meshes. Never runs mods."""
import argparse
import io
import json
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

GEOM, RLE2, DDS = 0x015A1849, 0x3453CF95, 0x00B2D882
TYPES = {GEOM:'GEOM', RLE2:'RLE2', DDS:'DDS', 0x034AEECB:'CASP', 0xBA856C78:'RLES'}
LIMIT = 64 << 20


def check(ok, reason='Recurso truncado o inválido'):
    if not ok:
        raise ValueError(reason)


def unpack(data, offset, fmt):
    layout = struct.Struct('<' + fmt)
    check(0 <= offset <= len(data) - layout.size)
    return layout.unpack_from(data, offset)


@dataclass(frozen=True)
class Entry:
    kind: int
    key: str
    start: int
    size: int
    raw: int
    codec: int


def index(data):
    check(unpack(data, 0, '4sII') == (b'DBPF', 2, 1), 'Se necesita DBPF 2.1')
    count, short, size = unpack(data, 36, '3I')
    start = short or unpack(data, 64, 'Q')[0]
    check(count <= 100000 and 96 <= start <= len(data)-size, 'Índice fuera de rango')
    buf = memoryview(data)[start:start+size]
    flags, = unpack(buf, 0, 'I')
    check(flags < 8, 'Índice DBPF desconocido')
    pos = 4

    def word():
        nonlocal pos
        result, = unpack(buf, pos, 'I')
        pos += 4
        return result

    shared = [word() if flags & bit else None for bit in (1, 2, 4)]
    for _ in range(count):
        kind, group, hi = (word() if v is None else v for v in shared)
        lo, at, stored, raw = word(), word(), word(), word()
        codec = word() & 65535 if stored >> 31 else 0
        if codec == 0xFFE0 or at == 0xFFFFFFFF:
            continue
        length = stored & 0x7FFFFFFF
        check(at <= len(data)-length, 'Recurso fuera del paquete')
        key = f'{kind:08X}-{group:08X}-{hi:08X}{lo:08X}'
        yield Entry(kind, key, at, length, raw, codec)


def payload(data, entry):
    check(max(entry.size, entry.raw) <= LIMIT, 'Recurso mayor de 64 MiB')
    buf = data[entry.start:entry.start+entry.size]
    if entry.codec == 0x5A42:
        decoder = zlib.decompressobj()
        try:
            buf = decoder.decompress(buf, entry.raw+1)
        except zlib.error as exc:
            raise ValueError('zlib dañado') from exc
        check(decoder.eof and not decoder.unused_data, 'Longitud zlib incorrecta')
    else:
        check(entry.codec == 0, f'Compresión sin soporte {entry.codec:04X}')
    check(len(buf) == entry.raw, 'Longitud incorrecta')
    return buf


def geometry(data):
    if not data.startswith(b'GEOM'):
        external, internal = unpack(data, 12, 'II')
        check(0 < internal <= 128 and external < 65536, 'RCOL inválido')
        table = 20 + 16*(internal+external)
        for i in range(internal):
            off, length = unpack(data, table+8*i, 'II')
            check(off <= len(data)-length)
            if data[off:off+4] == b'GEOM':
                data = data[off:off+length]
                break
    magic, version, _, _, shader = unpack(data, 0, '4s4I')
    check(magic == b'GEOM' and 12 <= version <= 15, 'GEOM requiere versión 12–15')
    pos = 20
    if shader:
        pos += 4 + unpack(data, pos, 'I')[0]
    n, fields = unpack(data, pos+8, 'II')
    check(3 <= n <= 300000 and 1 <= fields <= 32, 'Tamaño GEOM inválido')
    pos += 16
    offsets = {}
    stride = 0
    for _ in range(fields):
        usage, _, width = unpack(data, pos, 'IIB')
        pos += 9
        offsets.setdefault(usage, (stride, width))
        stride += width
    end = pos + n*stride
    check(end <= len(data))

    def channel(key, dims):
        offset, width = offsets.get(key, (0, 0))
        check(width == dims*4, 'Canal de vértices incompatible')
        array = np.ndarray((n,dims), '<f4', data, pos+offset, (stride,4))
        check(np.isfinite(array).all(), 'Coordenadas no finitas')
        return array

    vertices = channel(1,3)[:,[0,2,1]].copy()
    vertices[:,1] *= -1
    uv = None
    if 3 in offsets:
        uv = channel(3,2).copy()
        uv[:,1] = 1-uv[:,1]
    groups, width, count = unpack(data, end, 'IBI')
    check(groups == 1 and width in (2,4) and 0 < count <= 1800000 and count%3 == 0,
          'Índices GEOM incompatibles')
    check(end+9+count*width <= len(data))
    faces = np.frombuffer(data, f'<u{width}', count, end+9).reshape(-1,3)
    check(faces.max() < n, 'Índice de vértice inexistente')
    return vertices, faces, uv


def diffuse(data):
    """Reconstruct mip zero from split BC3 streams, using Pillow for BC3."""
    if data.startswith(b'DDS '):
        with Image.open(io.BytesIO(data), formats=['DDS']) as im:
            check(im.width*im.height <= 16777216)
            return im.convert('RGBA')
    magic, w, h, levels = unpack(data, 0, '8s3H')
    check(magic == b'DXT5RLE2' and 0 < w*h <= 16777216 and 0 < levels <= 16,
          'Se necesita DDS o RLE2 DXT5')
    starts = list(unpack(data, 16, '5I'))
    ends = list(unpack(data, 36, '5I')) if levels > 1 else starts[1:] + [len(data)]
    check(16+20*levels <= starts[0] and all(a <= b <= c for a,b,c in
          zip(starts, ends, starts[1:]+[len(data)])))
    streams = [io.BytesIO(data[a:b]) for a,b in zip(starts, ends)]
    blocks = ((w+3)//4)*((h+3)//4)
    out = bytearray()
    for pos in range(starts[0], ends[0], 2):
        command, = unpack(data, pos, 'H')
        run, op = divmod(command, 4)
        check(op != 3 and 0 < run <= blocks and pos+2 <= ends[0], 'Comando RLE2 inválido')
        blocks -= run
        if op == 0:
            out.extend(bytes(16*run))
            continue
        for _ in range(run):
            alpha = streams[3].read(2)+streams[4].read(6) if op == 1 else b'\xff'+bytes(7)
            block = alpha+streams[1].read(4)+streams[2].read(4)
            check(len(block) == 16)
            out.extend(block)
    check(blocks == 0, 'RLE2 incompleto')
    return Image.frombytes('RGBA', (w,h), bytes(out), 'bcn', 3)


class Package:
    def __init__(self, path):
        path = Path(path)
        check(path.stat().st_size <= 256 << 20, 'Paquete mayor de 256 MiB')
        self.data = path.read_bytes()
        n = len(self.data)
        self.entries = ([Entry(GEOM,'GEOM',0,n,n,0)] if path.suffix.lower()=='.simgeom'
                        else list(index(self.data)))
        self.meshes = [e for e in self.entries if e.kind == GEOM]
        self.maps = [e for k in (RLE2,DDS) for e in self.entries if e.kind == k]

    def mesh(self, i):
        check(self.meshes, 'Sin GEOM. Para un recolor indica una malla base y usa el paquete como textura.')
        check(type(i) is int and 0 <= i < len(self.meshes), 'mesh fuera de rango')
        return geometry(payload(self.data,self.meshes[i]))

    def image(self, i):
        check(type(i) is int and 0 <= i < len(self.maps), 'swatch fuera de rango o sin mapa difuso')
        return diffuse(payload(self.data,self.maps[i]))

    def describe(self):
        meshes = []
        budget = 256 << 20
        for i,e in enumerate(self.meshes):
            info = dict(mesh=i,key=e.key)
            budget -= max(e.raw,4096)
            try:
                check(budget >= 0, 'Límite de inspección')
                v,f,uv = self.mesh(i)
                info.update(vertices=len(v),triangles=len(f),uv=uv is not None)
            except ValueError as exc:
                info['error'] = str(exc)
            meshes.append(info)
        return dict(meshes=meshes, textures=[dict(swatch=i,key=e.key,type=TYPES[e.kind])
                    for i,e in enumerate(self.maps)], resources=len(self.entries),
                    casp=sum(e.kind==0x034AEECB for e in self.entries))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Inspeccionar recursos sin ejecutar mods')
    parser.add_argument('file', type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(Package(args.file).describe(), indent=2, ensure_ascii=False))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
