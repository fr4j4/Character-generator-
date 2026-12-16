"""Build an original vest fixture for the reader. Not an installable game mod."""
import math
from pathlib import Path
from struct import pack, pack_into
import sys
import zlib


def vest():
    rings = [(0,18,13),(.025,18,13),(.08,18,13),(.28,17,12),(.46,17,12),
             (.65,19,14),(.76,20,14),(.86,20,12),(.92,19,10),(.96,16,9),(1,7,7)]
    rows = bytearray()
    indices = []
    for j,(z,rx,ry) in enumerate(rings):
        for i in range(49):
            a = math.tau*i/48
            x,y = math.sin(a),math.cos(a)
            vneck = max(y,0)**9 * max(0,z-.9)*1.2
            rows.extend(pack('<5f', x*rx/100, 1+(z-vneck)*.52, y*ry/100, i/48,1-z))
            if i*j:
                k = j*49+i
                indices.extend([k-50,k-49,k,k-50,k,k-1])
    body = (pack('<5I',0,0,0,len(rows)//20,2)+pack('<IIBIIB',1,1,12,3,1,8)
            +rows+pack('<IBI',1,2,len(indices))+pack(f'<{len(indices)}H',*indices)+bytes(16))
    geom = pack('<4sIII',b'GEOM',15,len(body)+4,4)+body+bytes(4)
    return pack('<5IQ4I',3,1,0,0,1,1,0x015A1849,0,44,len(geom))+geom


def weave(base, trim):
    # BC3 colour endpoints, 32 x 32 opaque blocks, no extra mipmaps.
    colors = bytearray()
    for y in range(32):
        for x in range(32):
            accent = y in (0,1,28,30) or x in (0,31) or (7 <= y <= 11 and (x+y)%4 < 2)
            colors.extend(pack('<HH',trim if accent else base,0))
    end = 38+len(colors)
    return (pack('<8s4H5IH',b'DXT5RLE2',128,128,1,0,36,38,end,end+4096,end+4096,4098)
            +colors+bytes(4096))


def package(resources):
    data = bytearray(96)
    entries = bytearray(pack('<III',6,0,0))
    for i,(kind,raw) in enumerate(resources,1):
        stored = zlib.compress(raw)
        entries.extend(pack('<5IHH',kind,i,len(data),len(stored)|0x80000000,len(raw),0x5a42,1))
        data.extend(stored)
    pack_into('<4sII',data,0,b'DBPF',2,1)
    pack_into('<III',data,36,len(resources),0,len(entries))
    pack_into('<IQ',data,60,3,len(data))
    return data+entries


if __name__ == '__main__':
    with Path(sys.argv[1]).open('xb') as f:
        f.write(package([(0x015A1849,vest()),(0x3453CF95,weave(0x1270,0xf68b)),
                         (0x3453CF95,weave(0xa208,0xff16))]))
