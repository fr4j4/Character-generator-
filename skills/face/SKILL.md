---
name: character-face
description: Dar expresiones, gestos, parpadeos, mirada y visemas a la cara de un personaje del generador (rig facial basic con 31 morfos ARKit y mandíbula), crear expresiones propias, revisar párpados, boca y dientes en primeros planos y grabar videos de transiciones. Usar cuando el pedido es sobre la cara, las emociones o el habla de un personaje ya generado o por generar.
---

# Caras y expresiones de personajes

La cara se anima con datos. Una expresión es un JSON con valores de 0 a 1 por morfo ARKit, más tres ángulos de hueso: `jaw_open` (0 a 25°), `eye_yaw` (±12°, positivo hacia la izquierda del personaje) y `eye_pitch` (±10°, positivo hacia arriba). `scripts/face.py` la resuelve, la recorta a su rango y avisa de lo que no entiende. Esta skill usa el generador de la skill general `crear-personajes-3d`.

## Preparación

1. `SKILL` es la carpeta de este archivo y `ROOT` la carpeta dos niveles arriba, la del generador. Usar rutas absolutas.
2. Comprobar `python3 -c "import numpy,scipy,PIL"`, `blender -v` (4.3 de preferencia) y, para videos, `ffmpeg -version`.
3. Trabajar en una carpeta de salida nueva, fuera del repositorio.
4. El personaje necesita el rig facial: `--face-rig basic` al generar (receta `face_rig`). Sin él no hay mandíbula, ojos móviles ni morfos.

## Camino rápido

| Pedido | Qué hacer |
|---|---|
| Personaje con cara animable | `python3 -B "$ROOT/scripts/create.py" --out "$PWD/salida" --preset ana --face-rig basic --triangles 150000` |
| Ver las expresiones incluidas | `python3 -B "$ROOT/scripts/face.py" --list` |
| Valores de una expresión | `python3 -B "$ROOT/scripts/face.py" smile` |
| Matizar sin tocar el repositorio | `python3 -B "$ROOT/scripts/face.py" sad --strength .6 --set jaw_open=4` |
| Expresiones propias | Escribirlas en un JSON y pasar `--presets /ruta/mias.json` |
| Primeros planos de ojos o boca | `blender -b X.blend -P "$ROOT/tools/face_render.py" -- revision closeup 32 512 eyes blink,smile 0,35` |
| Lámina de todas las expresiones | `blender -b X.blend -P "$ROOT/tools/face_render.py" -- lamina sheet 32 360 0,30` y luego `python3 "$ROOT/tools/face_sheet.py" lamina.jpg lamina` |
| Video de transiciones | `blender -b X.blend -P "$ROOT/tools/face_render.py" -- cuadros video 64 720 secuencia.json`, luego ffmpeg a 24 fps |
| Revisión completa (dos personajes) | `bash "$ROOT/tools/face_review.sh" revision 64 720` |
| Personaje hablando con una voz | `bash "$ROOT/tools/face_talk.sh" salida voz.mp3 palabras.json mateo sad 64 720` (palabras con tiempos `[{"text","start","end"}]`, como las da ElevenLabs o Whisper; `scripts/lipsync.py` arma la pista de visemas). Para que actúe, el 9.º argumento es un guion `[{"word": "casa", "pose": "sad", "blend": .7}, ...]` (ejemplo en `examples/Habla/actuacion.json`); los gestos automáticos (cejas en el énfasis, mirada, cabeza) van siempre salvo `GESTURES=0` |

## Flujo

1. Leer [references/expresiones.md](references/expresiones.md) antes de la primera expresión: qué hace cada morfo, sus magnitudes y el catálogo incluido.
2. Partir de la expresión incluida más cercana y cambiar solo lo pedido: `{"base": "smile", "mouthSmileLeft": 0.9, "strength": 0.8}`. Las bases se encadenan; un preset es un punto de partida, no un límite.
3. Componer por unidades de acción, no por intuición: una sonrisa verdadera sube la comisura (`mouthSmile`) y también la mejilla y el párpado inferior (`cheekSquint`, `eyeSquint`). La tabla de recetas por emoción está en la referencia.
4. Resolver con `scripts/face.py`. Si hay avisos (clave desconocida, valor fuera de rango, ciclo de bases), corregir la expresión, no los rangos.
5. Aplicar en Blender con `face.apply_pose(None, valores)` o en otro motor con los morph targets del GLB y los huesos `Jaw`, `LeftEye`, `RightEye`.
6. Revisar en primeros planos de ojos y boca, de frente y a 35°, con la lista de [references/verificacion.md](references/verificacion.md).
7. Para habla o animación, seguir [references/animacion.md](references/animacion.md): visemas, transiciones suaves y parpadeo.

## Usar la cara en otro motor

El GLB trae 31 morph targets con nombres ARKit en la piel, cejas, pestañas y labios, y los tres huesos hijos de `Head`. `Jaw` gira sobre su eje X local para abrir la boca; los ojos giran sobre Z (guiñada) y X (cabeceo). `resolve` suma un poco de `eyeBlink` al mirar abajo y de `eyeWide` al mirar arriba: si el motor mueve los ojos por su cuenta, hacer lo mismo para que el párpado siga al iris.

## Entregar

Entregar el GLB, el `.blend`, el JSON de expresiones propias y los primeros planos. Decir qué expresiones se recortaron y por qué. Si hay video, informar duración, resolución y cuadros por segundo.

## Límites

- No hay correctivos entre morfos (por ejemplo, sonrisa con la boca muy abierta) ni lengua móvil.
- Los dos ojos comparten guiñada: no hay convergencia.
- Con 30.000 triángulos los labios se ven facetados; para primeros planos usar 150.000 o más.
- Con la mandíbula a 25° el mentón se acerca al cuello; el pelo no sigue a las cejas.
