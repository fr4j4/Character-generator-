# Hablar con actuación

Un personaje que habla mueve más que los labios. `scripts/lipsync.py` arma una pista por cuadro con tres capas, y `tools/face_talk.sh` la renderiza con el audio:

1. **Labios**: visemas del español sacados de cada palabra con sus tiempos.
2. **Actuación**: la emoción de fondo, que cambia en las palabras que el agente elige.
3. **Gestos automáticos**: cejas, mirada, cabeza y parpadeos que acompañan el ritmo del habla.

El agente escribe la actuación. Las otras dos capas salen solas.

## Entradas

- **Voz**: un mp3 o wav de cualquier origen, sea una voz sintética o una grabación.
- **Palabras con tiempos**: una lista `[{"text": "Nadie", "start": 0.30, "end": 0.56}, ...]` en segundos y en orden, o un objeto que la traiga en `words`. Muchos servicios de voz la entregan junto con el audio (por ejemplo ElevenLabs), y un transcriptor con marcas por palabra la saca de cualquier audio (por ejemplo Whisper con `word_timestamps`). Si el servicio da tiempos por letra, agruparlos: cada palabra empieza con su primera letra y termina con la última.
- **Base**: la expresión de partida. Puede ser un preset (`worried`) o un JSON (`'{"base": "sad", "strength": 0.6}'`).
- **Guion de actuación**: opcional para el programa, obligatorio para un buen resultado.

Reglas de las palabras:

- Conservar tildes y puntuación en `text` (`"casa."`, `"¿En"`, `"noche..."`). Los gestos usan las tildes para el énfasis y los signos `.`, `?`, `!` y `…` al final de una palabra para asentir y parpadear al cerrar la frase.
- Las indicaciones entre corchetes (`[pausa]`, `[en voz baja]`) son para el motor de voz y no mueven la boca, aunque lleguen partidas en varias entradas.
- Sin tiempos por palabra no hay sincronía. Repartir el texto a ojo sobre la duración da una boca que se adelanta o se atrasa.

## Guion de actuación

Es una lista de cambios de expresión, cada uno anclado a una palabra o a un segundo. Este es el de `examples/Habla/`, para la línea «Nadie volvió de esa casa. Las luces siguen encendidas cada noche... y todavía se oyen pasos en el segundo piso.»:

```json
[
 {"at": 0, "pose": {"base": "worried", "strength": 0.7}, "blend": 0.1},
 {"word": "casa", "pose": {"base": "sad", "browInnerUp": 1}, "blend": 0.7},
 {"word": "luces", "pose": {"base": "suspicious", "strength": 0.55}, "blend": 0.6},
 {"word": "noche", "pose": {"base": "worried", "eyeWideLeft": 0.3, "eyeWideRight": 0.3}, "blend": 0.8},
 {"word": "pasos", "pose": {"base": "fear", "strength": 0.75}, "blend": 0.5},
 {"word": "piso", "pose": {"base": "fear", "strength": 0.55, "eye_pitch": 6}, "blend": 0.8}
]
```

- `word` es la palabra sin signos de puntuación. No distingue tildes ni mayúsculas. La búsqueda avanza desde la entrada anterior, así que las entradas van en el orden del texto y una palabra repetida se alcanza repitiendo la entrada. Si la palabra no está, el programa falla con «Palabra no encontrada».
- `word` también acepta un número: el índice de la palabra hablada, desde 0 y sin contar las indicaciones entre corchetes. `at` ancla la entrada a un segundo.
- `pose` es cualquier expresión: un preset o un objeto con `base`, retoques y `strength` ([expresiones.md](expresiones.md)). Cada pose es una cara completa, no una suma sobre la anterior.
- `blend` son los segundos de la transición, centrada en el inicio de la palabra. Por defecto vale 0,5. Un cambio de ánimo pide de 0,5 a 0,8 s y un sobresalto de 0,2 a 0,3 s.
- Cada entrada se mantiene hasta la siguiente. Antes de la primera rige `--base`.
- Las claves válidas son las de una expresión. La cabeza no se dirige desde el guion.

Cómo escribirlo:

1. Leer el texto como un actor. Marcar dónde cambia lo que siente el personaje, no cada frase. Lo habitual es de 3 a 6 cambios en 10 s.
2. Anclar el cambio a la palabra que lo provoca («casa» trae la pena y «pasos» el miedo), o a la palabra anterior para que la cara anticipe.
3. Usar `strength` entre 0,5 y 0,8 mientras habla. A 1 la expresión compite con los labios y se ve exagerada.
4. Dar un arco: empezar contenido, llegar al punto más intenso en la palabra clave y soltar al final. Dos entradas seguidas con la misma base y distinta `strength` hacen crecer o ceder la emoción.
5. Dirigir la mirada con `eye_pitch` y `eye_yaw`: abajo para la tristeza o la vergüenza, arriba para recordar o temer algo que está arriba, de lado para desconfiar. Los gestos automáticos se suman encima.
6. Para un gesto puntual (guiño, sonrisa ladeada, ojos en blanco), ponerlo con `blend` de 0,2 a 0,3 s y volver a la emoción en la palabra siguiente con otra entrada.
7. Evitar como fondo las expresiones de boca abierta (`laugh`, `surprised`, `yawn`, `scream_terror`, `shout_angry`): la boca se abre en cada silencio. Agregar `"jaw_open": 0` o usarlas solo en una pausa.

Otro arco, de la sorpresa a la gratitud, para «¿En serio? ¡No lo puedo creer! Gracias... de verdad.»:

```json
[
 {"at": 0, "pose": {"base": "surprised", "strength": 0.6, "jaw_open": 0}, "blend": 0.1},
 {"word": "no", "pose": {"base": "smile_open", "strength": 0.8}, "blend": 0.3},
 {"word": "gracias", "pose": {"base": "shy", "strength": 0.7}, "blend": 0.6},
 {"word": "verdad", "pose": {"base": "smile", "strength": 0.7}, "blend": 0.5}
]
```

## Gestos automáticos

Salen del ritmo del habla y son deterministas: la misma entrada con la misma `--seed` da la misma pista.

- **Énfasis**: en palabras de más de dos letras con sílabas largas, tilde o fin de frase, las cejas suben (`browInnerUp`, `browOuterUp`) y la cabeza baja un poco.
- **Mirada**: fijaciones de 0,6 a 1,8 s con saltos rápidos. En pausas de más de 0,35 s la mirada se aparta hacia un lado y abajo, como quien piensa, y vuelve al retomar.
- **Cabeza**: empieza a girar 55 ms después de la mirada y deriva despacio (entre 1 y 2°). Además asiente al cerrar cada frase (`.`, `?`, `!`, `…`). Queda limitada a ±8°.
- **Parpadeos**: cierre rápido y reapertura gradual. Se evitan parpadeos automáticos junto a los de fin de frase.
- **Boca con emoción**: `mouthSmile`, `mouthFrown` y `mouthShrugLower` de la expresión se mantienen en un 70 % mientras articula, así la sonrisa o la pena siguen en la boca.

Ajustes de `lipsync.py`:

| Opción | Efecto | Cuándo cambiarla |
|---|---|---|
| `--gestures 1` | Cantidad de gestos. `0` deja solo labios y actuación | Personaje nervioso o entusiasta: 1,2 a 1,3. Solemne, triste o cansado: 0,6 a 0,8 |
| `--seed 7` | Semilla de mirada, cabeza y parpadeos | Si un parpadeo o un desvío de mirada cae en mal momento, probar otra |
| `--strength 0.9` | Cuánto mandan los visemas en la boca | Susurro o desgano: 0,7. Articulación marcada o grito: 1 |
| `--duration s` | Largo de la pista. Por defecto, la última palabra más 0,6 s | Pasar la duración del audio para que el video no se corte |
| `--fps 24` | Cuadros por segundo | `face_talk.sh` usa 48 por defecto |

Con `face_talk.sh`, ajustar los gestos con `GESTURES` y la velocidad de muestreo con `FPS` (24, 25, 30, 48, 50 o 60). Usar 24 si se combina con un clip de mano a 24 fps. Para las demás opciones, usar los pasos por separado.

## Comandos

```bash
# Video completo con una plantilla: modelo, pista, render y MP4 con audio.
# Argumentos: salida voz palabras [plantilla] [base] [muestras] [lado_px] [ángulo] [actuación]
FPS=24 bash "$ROOT/tools/face_talk.sh" "$PWD/previa" voz.mp3 palabras.json mateo worried 4 360 10 actuacion.json
GESTURES=0.7 bash "$ROOT/tools/face_talk.sh" "$PWD/final" voz.mp3 palabras.json mateo worried 16 720 10 actuacion.json

# Probar con el ejemplo incluido.
E="$ROOT/examples/Habla"
bash "$ROOT/tools/face_talk.sh" "$PWD/ejemplo" "$E/voz_sombria.mp3" "$E/palabras.json" mateo worried 4 360 10 "$E/actuacion.json"
```

`face_talk.sh` deja `habla_<plantilla>.mp4`, `pista.json`, el modelo en `modelo/` y los cuadros en `cuadros/`. Usar una carpeta nueva por versión. Si ya existe alguna salida, el proceso se detiene y conserva los archivos. El ángulo es el giro de la cámara en grados (0 de frente, positivo hacia la izquierda del personaje). La plantilla es cualquiera de `create.py --preset`.

Para un personaje propio (otra receta, ropa o un `.blend` ya generado) o para cambiar `--seed` y `--strength`, hacer los pasos por separado:

```bash
python3 -B "$ROOT/scripts/create.py" --out "$PWD/modelo" --preset ana --face-rig basic --triangles 150000 --samples 2
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 voz.mp3)
python3 -B "$ROOT/scripts/lipsync.py" palabras.json "$PWD/pista.json" --base worried --acting actuacion.json --duration "$D" --gestures 1 --seed 7
blender -b "$PWD/modelo/Ana-150000.blend" -t 0 -P "$ROOT/tools/face_render.py" -- "$PWD/cuadros" track 16 720 "$PWD/pista.json" 10
ffmpeg -y -loglevel error -framerate 24 -i "$PWD/cuadros/f%04d.png" -i voz.mp3 -c:v libx264 -pix_fmt yuv420p -crf 18 \
  -c:a aac -b:a 192k -shortest -movflags +faststart "$PWD/habla.mp4"
```

Si `lipsync.py` imprime líneas `AVISO`, una pose del guion tiene una clave desconocida o un valor fuera de rango: corregirla antes de renderizar.

## La pista

`pista.json` es `{"fps": 24, "frames": [valores, ...]}`. El cuadro `n` (desde 1) corresponde al segundo `(n − 1) / fps`, y una palabra que empieza en `start` cae en el cuadro `round(start × 24) + 1`. Cada cuadro trae los 31 morfos ARKit, `jaw_open`, `eye_yaw` y `eye_pitch` (los mismos que `face.resolve`), y además `head_pitch`, `head_yaw` y `head_roll` en grados. La cabeza usa el convenio de la mirada: `head_pitch` negativo baja la cara y `head_yaw` positivo gira hacia la izquierda del personaje. `head_roll` positivo inclina la cabeza hacia su hombro derecho. `face_render.py` reparte el giro entre `Neck` (40 %) y `Head` (60 %): en cada hueso gira `−head_pitch` en X, `head_yaw` en Y y `head_roll` en Z, en ese orden de Euler. En otro motor, aplicar los mismos valores a los morph targets y a los huesos.

La pista es un JSON común y se puede editar antes de renderizar. Sirve para dirigir la cabeza, que el guion no alcanza. Este programa suma un «no» o un «sí» en un segundo dado:

```python
"""python3 gesto_cabeza.py pista.json <no|si> <segundo de inicio> [duración] [grados]"""
import json, math, sys
pista, kind, t0 = sys.argv[1], sys.argv[2], float(sys.argv[3])
dur = float(sys.argv[4]) if len(sys.argv) > 4 else (1.0 if kind == 'no' else 0.5)
amp = float(sys.argv[5]) if len(sys.argv) > 5 else 6.
d = json.load(open(pista))
for n, f in enumerate(d['frames']):
    u = (n/d['fps']-t0)/dur
    if 0 <= u <= 1:
        if kind == 'no':    # dos vaivenes que crecen y se apagan
            f['head_yaw'] = round(f['head_yaw']+amp*math.sin(math.pi*u)*math.sin(4*math.pi*u), 3)
        else:               # un asentimiento: baja y vuelve
            f['head_pitch'] = round(f['head_pitch']-amp*math.sin(math.pi*u), 3)
json.dump(d, open(pista, 'w'))
```

Mantener la cabeza dentro de unos ±15°: el cuerpo no acompaña el giro. Con el mismo método se puede sostener una mirada o cerrar los ojos en un tramo.

## Reproducir el habla en Godot

El comando `python scripts/face_clip.py modelo.glb pista.json modelo-habla.glb` crea otro archivo con un clip `Hablar`. Usar un GLB del generador con `--face-rig basic` y una pista completa de `lipsync.py` o `face_talk.sh`. No sobrescribe archivos existentes. Conserva la malla, los materiales y las animaciones previas. El clip mueve los ojos, el cuello, la cabeza, la mandíbula y los morfos de cada malla facial. Para combinarlo con otra acción que mueva la cabeza, elegir qué pista controla esos huesos al mezclar las animaciones.

Configurar en Godot la frecuencia de importación de la animación según el campo `fps` de la pista (48 por defecto en los videos de habla). Usar `--speech` en el verificador de Godot para exigir el clip y comprobar las pistas de mandíbula y morfos. Iniciar el audio original y `Hablar` al mismo tiempo. El GLB no incluye audio.

## Pista sin voz

Con una lista de palabras vacía (`echo '[]' > nada.json`), `--duration` y un guion con entradas `at`, `lipsync.py` da una pista muda con cambios de emoción por segundo y parpadeos automáticos. Sirve para un personaje que escucha o reacciona. Sin palabras no hay gestos de mirada ni de cabeza: dirigir la mirada en las poses del guion.

## Revisar

1. Hacer una previa con 4 muestras y 360 px antes del render final.
2. Abrir cuadros sueltos de `cuadros/`. Elegir el cuadro de cada palabra con cambio de emoción, de dos o tres palabras con m, b o p, y de cada pausa.
3. Armar una hoja de contacto para ver el arco completo: `ffmpeg -y -loglevel error -i habla.mp4 -vf "fps=2,scale=240:-1,tile=8x3" -frames:v 1 hoja.jpg` (24 cuadros: alcanza para 12 s).
4. Comprobar la lista:

| Qué mirar | Correcto | Si falla |
|---|---|---|
| Boca en m, b y p | Labios cerrados | Revisar los tiempos de esa palabra o subir `--strength` |
| Boca en las pausas | Cerrada o en la forma de la emoción | Quitar `jaw_open` de la pose de fondo |
| Emoción en cada tramo | Se reconoce y cambia donde cambia el texto | Mover la entrada a otra palabra o subir `strength` |
| Transiciones | No hay saltos ni cambios dormidos | Ajustar `blend` |
| Cejas y cabeza | Acompañan las palabras que la voz marca | Cara inquieta: bajar `--gestures`. Cara de cera: subirlo o agregar cambios al guion |
| Mirada | Vuelve a la cámara al retomar la frase | Probar otra `--seed` |
| Final | La cara queda quieta al terminar el audio | Pasar `--duration` con la duración del audio |

Si no se puede oír el video, la sincronía se comprueba por tiempos: en el cuadro `round(start × 24) + 1` la boca debe estar entrando en el primer sonido de esa palabra.
