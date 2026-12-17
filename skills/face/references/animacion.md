# Animación sin voz y video

Para un diálogo con voz, usar [habla.md](habla.md). Esta guía cubre las transiciones entre expresiones sin audio: una reacción, un parpadeo, una mirada, una muestra de emociones.

## Secuencia de transiciones

`tools/face_render.py video` lee una lista de pasos y pasa de una pose a la siguiente interpolando cada valor (morfos y grados) con una curva suave:

```json
[
 {"pose": "neutral", "blend": 1, "hold": 12, "angle": 12},
 {"pose": "blink", "blend": 4, "hold": 1},
 {"pose": "neutral", "blend": 5, "hold": 10},
 {"pose": {"base": "neutral", "eye_yaw": -9, "eye_pitch": -3}, "blend": 4, "hold": 14},
 {"pose": {"base": "surprised", "strength": 0.8}, "blend": 6, "hold": 14},
 {"pose": {"base": "smile", "mouthSmileLeft": 0.85}, "blend": 14, "hold": 24},
 {"pose": "neutral", "blend": 14, "hold": 12}
]
```

- `pose` es un preset o una expresión completa ([expresiones.md](expresiones.md)).
- `blend` son los cuadros de transición hacia esa pose (12 por defecto) y `hold` los cuadros que se sostiene (18 por defecto).
- `angle` gira la cámara en grados y solo se lee en el primer paso (12 por defecto; 0 es de frente).
- Dar `"blend": 1` al primer paso: sus cuadros de transición se renderizan aunque no haya nada que interpolar.
- Los cuadros de `hold` se copian sin renderizar, así que sostener una pose no cuesta tiempo.
- La cabeza no se mueve en este modo. Para moverla, usar una pista ([habla.md](habla.md), secciones «La pista» y «Pista sin voz»).

```bash
blender -b X.blend -t 0 -P "$ROOT/tools/face_render.py" -- "$PWD/cuadros" video 16 720 "$PWD/secuencia.json"
ffmpeg -y -loglevel error -framerate 24 -i "$PWD/cuadros/f%04d.png" -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart "$PWD/expresiones.mp4"
```

Un ejemplo largo, con 25 pasos, está en `examples/Rostro/expresiones.json`.

## Tiempos que se ven humanos (a 24 fps)

| Movimiento | Cuadros |
|---|---|
| Parpadeo | 4 al cerrar, 1 cerrado y 5 al abrir |
| Salto de mirada | 2 a 4 |
| Sobresalto o sorpresa | 5 a 7 de entrada |
| Cambio de emoción | 10 a 16 |
| Volver a neutral | 12 a 18: soltar es más lento que reaccionar |
| Visema hecho a mano | 3 a 5 |

- Sostener cada emoción al menos medio segundo (12 cuadros) para que se lea.
- Poner un parpadeo cada 3 a 5 s y otro al cambiar la mirada de lado. Una toma sin parpadeos se ve artificial.
- Ordenar una reacción como en la vida: primero se mueven los ojos, después las cejas y al final la boca. Con dos pasos seguidos se consigue: uno solo con la mirada y el siguiente con la expresión.
- Las expresiones de pocas unidades leen mejor en movimiento que las extremas.
- Terminar en una pose de descanso (`neutral` o `smile_soft`) para que el video no corte en un gesto.

## Visemas a mano

Para una palabra suelta sin audio se puede armar la boca con pasos de la secuencia. Para cualquier frase con voz, `lipsync.py` lo hace mejor y solo.

1. Pasar el texto a sonidos y cada sonido a su visema (`viseme_*`, ver [expresiones.md](expresiones.md)).
2. Dar a cada visema un `blend` de 3 a 4 cuadros y un `hold` de 1 a 3. Las consonantes bilabiales (`viseme_mbp`) deben cerrar del todo aunque duren poco.
3. Mezclar la emoción encima con `base`: `{"base": "viseme_a", "mouthSmileLeft": 0.3, "mouthSmileRight": 0.3, "cheekSquintLeft": 0.3, "cheekSquintRight": 0.3}`.
4. Cerrar con `neutral` o con la emoción: la boca no debe quedar abierta en silencio.

## Revisión de las 47 expresiones

`bash "$ROOT/tools/face_review.sh" <salida> [muestras] [lado_px]` genera a Ana y a Mateo, la lámina de todas las expresiones de frente y a 30° (`lamina_expresiones.jpg`) y un video por personaje con `examples/Rostro/expresiones.json` (`expresiones_ana.mp4` y `expresiones_mateo.mp4`, 24 fps). Los valores por defecto son 64 muestras y 720 px. Por personaje son 94 imágenes de lámina y 213 cuadros de video renderizados: en CPU conviene `16 720`, que tarda del orden de una hora en total, o `8 360` para una pasada rápida. Usar una carpeta nueva por versión. Si ya existe alguna salida, el proceso se detiene y conserva los archivos.
