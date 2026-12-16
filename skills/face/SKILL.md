---
name: character-face
description: Dar expresiones y emociones a la cara de un personaje del generador (rig facial basic con 31 morfos ARKit, mandíbula y ojos móviles), hacerlo hablar con una voz (labios sincronizados desde palabras con tiempos, guion de actuación que cambia la emoción por palabra y gestos automáticos de cejas, mirada, cabeza y parpadeo), animar transiciones sin voz, combinar el habla con gestos de la mano y revisar el resultado en primeros planos, láminas y videos. Usar cuando el pedido menciona la cara, una emoción, un gesto facial, la mirada, un parpadeo, decir un texto, sincronizar labios con un audio o actuar una línea, para un personaje ya generado o por generar. Para poses de manos sin cara, usar character-hands.
---

# Caras, expresiones y habla de personajes

La cara se anima con datos. Una expresión es un JSON con valores de 0 a 1 por morfo ARKit, más tres ángulos de hueso: `jaw_open` (0 a 25°), `eye_yaw` (±12°, positivo hacia la izquierda del personaje) y `eye_pitch` (±10°, positivo hacia arriba). `scripts/face.py` la resuelve, la recorta a su rango y avisa de lo que no entiende. `Left` y `Right` son los lados del personaje: su izquierda queda a la derecha de la imagen cuando mira a la cámara.

## Qué se puede hacer

| Capacidad | Herramienta | Guía |
|---|---|---|
| Usar 47 expresiones incluidas: emociones, gestos y 10 visemas | `presets/face_expressions.json`, `scripts/face.py` | [expresiones.md](references/expresiones.md) |
| Crear expresiones propias con `base`, retoques y `strength` | `scripts/face.py --presets` | [expresiones.md](references/expresiones.md) |
| Mover mirada, párpados y mandíbula | `eye_yaw`, `eye_pitch`, `eyeBlink*`, `jaw_open` | [expresiones.md](references/expresiones.md) |
| Hablar con una voz y actuar la línea | `scripts/lipsync.py`, `tools/face_talk.sh` | [habla.md](references/habla.md) |
| Animar transiciones sin voz | `tools/face_render.py video` | [animacion.md](references/animacion.md) |
| Hablar y gesticular con la mano en el mismo plano | Pista de habla más un clip de mano | [cara-y-manos.md](references/cara-y-manos.md) |
| Revisar ojos, boca, láminas y videos | `tools/face_render.py closeup` y `sheet` | [verificacion.md](references/verificacion.md) |

## Preparación

1. `ROOT` es la carpeta del generador, dos niveles arriba de este archivo: la que contiene `scripts/`, `tools/` y `presets/`. Asignar su ruta absoluta (`ROOT=/ruta/al/generador`) y usar rutas absolutas.
2. Comprobar `python3 -c "import numpy,scipy,PIL"`, `blender -v` (4.3 de preferencia) y, para videos, `ffmpeg -version`.
3. Trabajar en una carpeta de salida nueva, fuera del repositorio. `create.py` no escribe sobre un personaje que ya existe en la carpeta.
4. El personaje necesita el rig facial: `--face-rig basic` al generar (receta `face_rig`). Sin él no hay mandíbula, ojos móviles ni morfos. Para primeros planos, generar con `--triangles 150000`.

## Camino rápido

En los comandos, `X.blend` es el archivo generado, por ejemplo `salida/Ana-150000.blend`.

| Pedido | Qué hacer |
|---|---|
| Personaje con cara animable | `python3 -B "$ROOT/scripts/create.py" --out "$PWD/salida" --preset ana --face-rig basic --triangles 150000` |
| Ver las expresiones incluidas | `python3 -B "$ROOT/scripts/face.py" --list` |
| Valores de una expresión | `python3 -B "$ROOT/scripts/face.py" smile` |
| Matizar una expresión | `python3 -B "$ROOT/scripts/face.py" sad --strength .6 --set jaw_open=4` (`strength` también multiplica lo que pone `--set`) |
| Probar expresiones propias | Escribirlas en `mias.json` y resolver con `python3 -B "$ROOT/scripts/face.py" mia --presets "$PWD/mias.json"` |
| Primeros planos de ojos o boca | `blender -b X.blend -P "$ROOT/tools/face_render.py" -- "$PWD/revision" closeup 32 512 eyes blink,smile 0,35` (regiones: `eyes`, `eye`, `mouth`) |
| Lámina de todas las expresiones | `blender -b X.blend -P "$ROOT/tools/face_render.py" -- "$PWD/lamina" sheet 16 256 0,30` y luego `python3 "$ROOT/tools/face_sheet.py" "$PWD/lamina.jpg" "$PWD/lamina"` |
| Foto de una expresión propia | Escribir `foto.json` con `[{"pose": {"base": "sad", "browInnerUp": 1}, "blend": 1, "hold": 0, "angle": 0}]` y usar el modo `video` de la fila siguiente: deja un solo cuadro |
| Video de transiciones sin voz | `blender -b X.blend -P "$ROOT/tools/face_render.py" -- "$PWD/cuadros" video 16 720 secuencia.json`, luego ffmpeg a 24 fps ([animacion.md](references/animacion.md)) |
| Previa de un personaje hablando | `bash "$ROOT/tools/face_talk.sh" "$PWD/previa" voz.mp3 palabras.json mateo worried 4 360 10 actuacion.json` |
| Video final hablando y actuando | El mismo comando con otra carpeta y `16 720` o `64 720` en vez de `4 360` |
| Solo la pista de habla | `python3 -B "$ROOT/scripts/lipsync.py" palabras.json pista.json --base worried --acting actuacion.json` |
| Revisión completa de Ana y Mateo | `bash "$ROOT/tools/face_review.sh" "$PWD/revision" 16 720` |

El ejemplo de habla completo está en `examples/Habla/` (`voz_sombria.mp3`, `palabras.json`, `actuacion.json`) y el de transiciones en `examples/Rostro/expresiones.json`.

## Flujo

1. Leer [references/expresiones.md](references/expresiones.md) antes de la primera expresión: tabla para elegir por emoción, formato, morfos y recetas.
2. Partir de la expresión incluida más cercana y cambiar solo lo pedido: `{"base": "smile", "mouthSmileLeft": 0.9, "strength": 0.8}`. Un preset es un punto de partida, no un límite.
3. Componer por unidades de acción: una sonrisa verdadera sube la comisura (`mouthSmile`) y también la mejilla y el párpado inferior (`cheekSquint`, `eyeSquint`). Una emoción se lee en cejas, ojos y boca a la vez.
4. Resolver con `scripts/face.py`. Si hay avisos (clave desconocida, valor fuera de rango, ciclo de bases), corregir la expresión, no los rangos. El comando termina con código 1 cuando hay avisos.
5. Revisar en primeros planos de ojos y boca, de frente y a 35°, con la lista de [references/verificacion.md](references/verificacion.md). Abrir las imágenes y compararlas con `neutral`.
6. Para un personaje que habla, seguir [references/habla.md](references/habla.md). Escribir siempre un guion de actuación: la emoción cambia en las palabras que la provocan, y los gestos automáticos (cejas en el énfasis, mirada que se mueve y se aparta en las pausas, cabeza que asiente, parpadeos) se suman solos. Una sola expresión fija durante todo el diálogo se ve sin vida.
7. Para animación sin voz, seguir [references/animacion.md](references/animacion.md). Si además gesticula con la mano, seguir [references/cara-y-manos.md](references/cara-y-manos.md).
8. Hacer una previa barata, mirarla cuadro a cuadro, corregir el guion y recién entonces lanzar el render final.

## Criterios de calidad

- La emoción se reconoce sin leer el nombre de la expresión, de frente y a 35°.
- La intensidad acompaña al texto: valores de 0,5 a 0,8 al hablar y picos de 1 solo en un grito, un llanto o una carcajada.
- La cara nunca queda quieta más de dos segundos: hay parpadeos, cambios de mirada o un cambio de emoción.
- Los cambios de emoción caen en la palabra que los provoca o justo antes, no en el corte entre frases.
- La boca cierra en m, b y p, y no queda abierta en los silencios.
- Ningún párpado deja ver esclerótica al cerrar y nada del interior de la boca atraviesa los labios.

## Costo de los renders

Las herramientas usan la GPU si Blender encuentra una y, si no, la CPU. En una CPU de 4 núcleos un cuadro de cara cuesta cerca de 0,6 s con 4 muestras y 360 px, 6 s con 16 muestras y 720 px, y 26 s con 64 muestras y 720 px. Un video de 10 s tiene 240 cuadros: unos 3 minutos en calidad de previa, 25 minutos con 16 muestras y casi 2 horas con 64. Medir un cuadro antes de lanzar un video largo. Con el denoiser, 16 muestras ya dan una imagen limpia. Los cuadros idénticos al anterior se copian sin renderizar.

## Usar la cara en otro motor

El GLB trae 31 morph targets con nombres ARKit en la piel, cejas, pestañas, labios y barba, y los huesos `Jaw`, `LeftEye` y `RightEye`, hijos de `Head`. Las herramientas de Blender giran `Jaw` en su eje X local `jaw_open` grados, y cada ojo `−eye_pitch` grados en X y `eye_yaw` grados en Z. `resolve` suma 0,025 de `eyeBlink` por grado al mirar abajo y 0,02 de `eyeWide` por grado al mirar arriba: si el motor mueve los ojos por su cuenta, hacer lo mismo para que el párpado siga al iris. Para habla, la pista de `lipsync.py` ya trae cada cuadro resuelto, cabeza incluida ([habla.md](references/habla.md)).

## Entregar

Entregar el GLB, el `.blend`, el JSON de expresiones propias, el guion de actuación y la pista si hubo habla, y los primeros planos. Decir qué valores se recortaron y por qué. Si hay video, informar duración, resolución, cuadros por segundo y muestras.

## Límites

- La cabeza solo se mueve en las pistas (`track`), con los gestos automáticos o editando la pista. El cuerpo no acompaña.
- No hay correctivos entre morfos (por ejemplo, sonrisa con la boca muy abierta) ni lengua móvil.
- Los dos ojos comparten guiñada: no hay convergencia.
- `lipsync.py` convierte letras del español en visemas. Con otro idioma la boca se mueve a tiempo, pero las formas son aproximadas.
- `face_render.py` y `lipsync.py` solo conocen los presets incluidos. Una expresión propia se escribe completa (`{"base": ..., ...}`) en la secuencia, el guion o `--base`.
- Los modos `closeup` y `sheet` solo aceptan nombres de presets incluidos.
- Con 30.000 triángulos los labios se ven facetados. Con la mandíbula a 25° el mentón se acerca al cuello. El pelo no sigue a las cejas.
