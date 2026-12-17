# Hablar y gesticular con la mano

La cara y las manos se animan con datos distintos que comparten el reloj: la pista de habla trae un cuadro de cara por cada cuadro de video, y un clip de mano trae llaves en los mismos cuadros a 24 fps. Para que el personaje hable y mueva la mano se generan los dos sobre el mismo personaje y se renderizan juntos. Esta guía usa la skill de manos para las poses ([poses.md](../../hands/references/poses.md)).

No hay una herramienta en `tools/` para este plano. `face_talk.sh` encuadra solo la cara y las herramientas de manos encuadran solo la mano. El programa de abajo es corto y se guarda en la carpeta de trabajo.

## Pasos

1. Escribir las palabras con tiempos y el guion de actuación como en [habla.md](habla.md).
2. Listar el cuadro de cada palabra para saber dónde caen los gestos:

```bash
python3 -c "import json,sys; [print(round(w['start']*24)+1, w['text']) for w in json.load(open(sys.argv[1]))]" palabras.json
```

3. Escribir un archivo de clips con un solo clip para la mano derecha. Cada gesto llega a su pose en el cuadro de la palabra que acompaña, se sostiene y vuelve a `relaxed`. Este es para el ejemplo de `examples/Habla/` («casa.» cae en el cuadro 34, «noche...» en el 112 y «pasos» en el 162):

```json
{"clips": {"gestos": {"fps": 24, "keys": [
 {"frame": 1, "right": "relaxed"},
 {"frame": 26, "right": "relaxed"},
 {"frame": 36, "right": {"preset": "open", "spread": 0.3, "wrist": {"flex": -10}}},
 {"frame": 56, "right": "relaxed"},
 {"frame": 104, "right": "relaxed"},
 {"frame": 114, "right": {"grip": 0.5, "thumb": {"curl": 0.3, "opposition": 0.5}}},
 {"frame": 154, "right": {"grip": 0.5, "thumb": {"curl": 0.3, "opposition": 0.5}}},
 {"frame": 164, "right": "point"},
 {"frame": 190, "right": "point"},
 {"frame": 201, "right": "relaxed"}
]}}}
```

4. Generar el personaje con cara y clip, y la pista de habla:

```bash
E="$ROOT/examples/Habla"
python3 -B "$ROOT/scripts/create.py" --out "$PWD/modelo" --preset ana --face-rig basic --triangles 150000 --samples 2 --poses "$PWD/gestos.json" --strict
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$E/voz_sombria.mp3")
python3 -B "$ROOT/scripts/lipsync.py" "$E/palabras.json" "$PWD/pista.json" --base worried --acting "$E/actuacion.json" --duration "$D"
```

5. Revisar `hands.warnings` y `hands.contacts` en `modelo/Ana-control.json` como indica la skill de manos.
6. Guardar este programa como `hablar_y_gesticular.py`:

```python
"""blender -b X.blend -P hablar_y_gesticular.py -- ROOT pista.json clip salida [muestras] [lado_px] [A-B]"""
import bpy, json, math, sys
from pathlib import Path
from mathutils import Quaternion, Vector
a = sys.argv[sys.argv.index('--')+1:]
root, frames, clip, out = Path(a[0]), json.loads(Path(a[1]).read_text())['frames'], a[2], Path(a[3])
sys.path[:0] = [str(root/'scripts'), str(root/'tools')]
import face as fc, render_device
UPPER_ARM, FOREARM = -28, -125          # grados: más negativo en FOREARM sube la mano hacia la cara
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.samples = int(a[4]) if len(a) > 4 else 16
sc.render.resolution_x = sc.render.resolution_y = int(a[5]) if len(a) > 5 else 720
first, last = map(int, a[6].split('-')) if len(a) > 6 else (1, len(frames))
print('DEVICE', render_device.setup(sc))
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
for t in rig.animation_data.nla_tracks:
    t.mute = True
rig.animation_data.action = bpy.data.actions['pose_'+clip]


def turn(name, deg):
    p = rig.pose.bones[name]
    p.rotation_mode = 'QUATERNION'
    q = p.bone.matrix_local.to_quaternion()
    p.rotation_quaternion = q.inverted() @ Quaternion((1, 0, 0), math.radians(deg)) @ q


def pose(n):
    sc.frame_set(n)                      # la mano toma el cuadro n del clip
    turn('RightUpperArm', UPPER_ARM)     # el brazo sube para que la mano entre en el plano
    turn('RightLowerArm', FOREARM)
    v = frames[n-1]
    fc.apply_pose(None, v)               # morfos, mandíbula y ojos
    for name, w in (('Neck', .4), ('Head', .6)):
        b = rig.pose.bones[name]
        b.rotation_mode = 'XYZ'
        b.rotation_euler = [math.radians(w*s*v.get(k, 0.)) for k, s in (('head_pitch', -1), ('head_yaw', 1), ('head_roll', 1))]
    bpy.context.view_layer.update()


pose(first)
W, pb = rig.matrix_world, rig.pose.bones
top, hand = W @ pb['Head'].tail, W @ pb['RightHand'].tail
target = (top+hand)/2-Vector((0, 0, .2*(top-hand).length))
cam = sc.camera
cam.data.type, cam.data.lens = 'PERSP', 50
cam.location = target+Vector((-.25, -1, .05)).normalized()*1.9*(top-hand).length
cam.rotation_euler = (target-cam.location).to_track_quat('-Z', 'Y').to_euler()
out.mkdir(parents=True, exist_ok=True)
for n in range(first, min(last, len(frames))+1):
    pose(n)
    sc.render.filepath = str(out/f'f{n:04d}.png')
    bpy.ops.render.render(write_still=True)
```

7. Renderizar primero tres o cuatro cuadros sueltos, uno por gesto, y abrirlos. Después el video completo y el audio:

```bash
blender -b "$PWD/modelo/Ana-150000.blend" -t 0 -P "$PWD/hablar_y_gesticular.py" -- "$ROOT" "$PWD/pista.json" gestos "$PWD/prueba" 8 480 36-36
blender -b "$PWD/modelo/Ana-150000.blend" -t 0 -P "$PWD/hablar_y_gesticular.py" -- "$ROOT" "$PWD/pista.json" gestos "$PWD/cuadros" 16 720
ffmpeg -y -loglevel error -framerate 24 -i "$PWD/cuadros/f%04d.png" -i "$E/voz_sombria.mp3" -c:v libx264 -pix_fmt yuv420p -crf 18 \
  -c:a aac -b:a 192k -shortest -movflags +faststart "$PWD/habla_con_manos.mp4"
```

El plano es un busto en perspectiva, visto desde el lado derecho del personaje, que incluye la cabeza y la mano derecha levantada. En una CPU de 4 núcleos cada cuadro cuesta unos 3 s con 16 muestras y 720 px.

## Gestos que acompañan al habla

| Momento del texto | Gesto de la mano |
|---|---|
| Explicar, ofrecer, preguntar | `{"preset": "open", "spread": 0.3, "wrist": {"flex": -10}}`: mano abierta y suelta |
| Marcar un punto, advertir, indicar | `point` |
| Precisar un detalle | `pinch` |
| Frenar, pedir calma | `{"preset": "flat", "wrist": {"flex": -40}}`: palma al frente |
| Tensión, rabia contenida | `fist` o `{"grip": 0.5, "thumb": {"curl": 0.3, "opposition": 0.5}}` |
| Aprobar | `thumbs_up` u `ok` |
| Contar | `point`, `peace` y `{"preset": "peace", "ring": {"curl": 0.05}}` en palabras sucesivas |
| Pausa, escucha | `relaxed` |

Criterios para que se vea humano:

- El gesto llega a su pose en la palabra acentuada o hasta 3 cuadros antes, nunca después. Empezar el movimiento de 8 a 12 cuadros antes.
- Sostener el gesto mientras dura la idea (al menos 12 cuadros) y soltar a `relaxed` en la pausa. Una mano que cambia en cada palabra distrae.
- Usar de 2 a 4 gestos en 10 s. El resto del tiempo la mano descansa en `relaxed`.
- El gesto y la cara dicen lo mismo: mano abierta con expresiones abiertas, puño o agarre con enojo o miedo.
- Entre dos poses cerradas distintas, pasar por `relaxed`.

## Límites

- El brazo queda fijo en la posición levantada: solo se mueven la muñeca y los dedos. Mover el brazo durante el plano pide animar `RightUpperArm` y `RightLowerArm` a mano dentro de `pose(n)`.
- El programa posa el brazo derecho. Si el clip trae poses para la mano izquierda, se aplican, pero el brazo izquierdo queda abajo y fuera del plano.
- No hay contacto entre la mano y la cara ni con objetos.
- En otro motor no hace falta el programa: el GLB generado con `--face-rig basic --poses` trae la animación `pose_gestos` y los morph targets. Reproducir el clip y aplicar la pista cuadro a cuadro.
