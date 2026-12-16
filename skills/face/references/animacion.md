# Animación, habla y video

## Transiciones

`tools/face_render.py video` lee una lista `[{"pose": <expresión>, "blend": cuadros, "hold": cuadros}]` y pasa de una pose a la siguiente interpolando cada valor (morfos y grados) con smootherstep. La primera entrada puede llevar `"angle"` para la cámara. Ejemplo: `examples/Rostro/expresiones.json`.

- A 24 fps: parpadeo de 4 cuadros al cerrar y 5 al abrir; cambios de emoción de 10 a 16 cuadros; visemas de 3 a 5 cuadros.
- Mantener cada emoción al menos medio segundo. Un parpadeo cada 3 a 5 s da vida a una toma quieta.
- Las expresiones de pocas unidades leen mejor en movimiento que las extremas.

## Habla

Para un diálogo con voz, usar `scripts/lipsync.py` o `tools/face_talk.sh`, que ponen los visemas solos a partir de las palabras con tiempos y suman actuación y gestos. Ver [habla.md](habla.md). Lo que sigue sirve para armar a mano una secuencia corta sin audio.

1. Pasar el texto a fonemas y cada fonema a su visema (`viseme_*`, ver `expresiones.md`).
2. Poner cada visema en el centro de su fonema con `blend` de 3 a 4 cuadros. Las consonantes bilabiales (`viseme_mbp`) deben cerrar del todo aunque duren poco.
3. Mezclar la emoción encima con `base`: `{"base": "viseme_a", "mouthSmileLeft": 0.3, "mouthSmileRight": 0.3, "cheekSquintLeft": 0.3, "cheekSquintRight": 0.3}`.
4. Revisar el resultado sin audio: la boca no debe quedar abierta en silencios.

## Video

`bash tools/face_review.sh <salida> [muestras] [px]` genera dos personajes, la lámina y un video por personaje. Usa la GPU si Blender la encuentra (`tools/render_device.py`: OptiX con su denoiser; si no, OIDN con prefiltro rápido).
