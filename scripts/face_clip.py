"""Append one silent facial performance to a generator GLB, leaving its meshes and other clips intact."""
import argparse
import json
from pathlib import Path
import struct

import numpy as np
from scipy.spatial.transform import Rotation


def bake(model, track):
    magic, version, size, length, kind = struct.unpack_from('<4s4I', model)
    if (magic, version, size, kind) != (b'glTF', 2, len(model), 0x4E4F534A):
        raise ValueError('Se requiere un GLB 2.0 del generador')
    doc = json.loads(model[20:20+length])
    n, kind = struct.unpack_from('<II', model, 20+length)
    if kind != 0x004E4942 or 28+length+n != size or len(doc['buffers']) != 1:
        raise ValueError('Se requiere un solo búfer integrado')
    data = bytearray(model[28+length:])
    animations = doc.setdefault('animations', [])
    if any(a.get('name') == 'Hablar' for a in animations):
        raise ValueError('El personaje ya tiene un clip Hablar')
    fps, frames = track['fps'], track['frames']
    if not frames or not np.isfinite(fps) or fps <= 0:
        raise ValueError('Pista facial vacía o velocidad inválida')
    samplers, channels = [], []

    def add(array, layout, time=False):
        values = np.asarray(array, dtype='<f4')
        if not np.isfinite(values).all():
            raise ValueError('Valor no finito en la pista')
        view = len(doc['bufferViews'])
        doc['bufferViews'].append(dict(buffer=0, byteOffset=len(data), byteLength=values.nbytes))
        data.extend(values.tobytes())
        accessor = dict(bufferView=view, componentType=5126, count=len(values), type=layout)
        if time:
            accessor.update(min=[0.], max=[float(values[-1])])
        doc['accessors'].append(accessor)
        return len(doc['accessors'])-1

    # Hold the final sample for exactly one frame, including in a one-frame track.
    frames = frames + [frames[-1]]
    clock = add(np.arange(len(frames))/fps, 'SCALAR', time=True)

    def channel(node, path, values, layout):
        output = add(values, layout)
        channels.append(dict(sampler=len(samplers), target=dict(node=node, path=path)))
        samplers.append(dict(input=clock, output=output, interpolation='LINEAR'))

    bones = {'Neck', 'Head', 'Jaw', 'LeftEye', 'RightEye'}
    found = set()
    for idx, node in enumerate(doc['nodes']):
        name = node.get('name', '')
        if name in bones:
            if name in found or 'matrix' in node:
                raise ValueError('Esqueleto incompatible')
            found.add(name)
            if name in ('Neck', 'Head'):
                w = .4 if name == 'Neck' else .6
                angles = [[-w*f.get('head_pitch', 0), w*f.get('head_yaw', 0), w*f.get('head_roll', 0)] for f in frames]
            elif name == 'Jaw':
                angles = [[f['jaw_open'], 0, 0] for f in frames]
            else:
                angles = [[-f['eye_pitch'], 0, f['eye_yaw']] for f in frames]
            # The generator exports glTF joints in their local Blender bone axes.
            rest = Rotation.from_quat(node.get('rotation', [0, 0, 0, 1]))
            local = rest * Rotation.from_euler('xyz', angles, degrees=True)
            channel(idx, 'rotation', local.as_quat(), 'VEC4')
        elif 'mesh' in node and name.startswith(('01 Rostro · ', '02 Barba y bigote · ')):
            mesh = doc['meshes'][node['mesh']]
            names = mesh.get('extras', {}).get('targetNames', [])
            if names:
                weights = [f[k] for f in frames for k in names]
                channel(idx, 'weights', weights, 'SCALAR')
    if found != bones or len(channels) <= len(bones):
        raise ValueError('Generar el personaje con --face-rig basic')
    animations.append(dict(name='Hablar', channels=channels, samplers=samplers))
    doc['buffers'][0]['byteLength'] = len(data)
    encoded = json.dumps(doc, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
    encoded += b' '*(-len(encoded) % 4)
    total = 28+len(encoded)+len(data)
    header = struct.pack('<4s4I', b'glTF', 2, total, len(encoded), 0x4E4F534A)
    return header + encoded + struct.pack('<II', len(data), 0x004E4942) + data


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Guardar una pista facial en un nuevo GLB como clip Hablar.')
    parser.add_argument('model', type=Path)
    parser.add_argument('track', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = bake(args.model.read_bytes(), json.loads(args.track.read_text(encoding='utf-8')))
    with args.output.open('xb') as file:
        file.write(result)
