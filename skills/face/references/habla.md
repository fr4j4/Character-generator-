# Hablar con actuación

Un personaje que habla mueve más que los labios. `scripts/lipsync.py` arma una pista por cuadro con tres capas, y `tools/face_talk.sh` la renderiza con el audio:

1. **Labios**: visemas del español sacados de cada palabra con sus tiempos.
2. **Actuación**: la emoción de fondo, que cambia en las palabras que el agente elige.
3. **Gestos automáticos**: cejas, mirada, cabeza y parpadeos que acompañan el ritmo del habla.

El agente escribe la actuación. Las otras dos capas salen solas.

## Entradas

- **Voz**: un mp3 o wav. Da igual el motor (ElevenLabs, Qwen3-TTS, una grabación).
- **Palabras con tiempos**: `[{"text": "Nadie", "start": 0.30, "end": 0.56}, ...]` en segundos. ElevenLabs las entrega con el audio (`words`) y Whisper con `word_timestamps`. Si el motor de voz no las da, transcribir el audio. Las palabras entre corchetes (`[pausa]`, `[en voz baja]`) son indicaciones para la voz y no mueven la boca.
- **Base**: la expresión de partida. Puede ser un preset (`worried`) o un JSON (`{"base": "sad", "strength": .6}`).
- **Guion de actuación** (opcional, recomendado): ver abajo.

## Guion de actuación

Es una lista de cambios de expresión, cada uno anclado a una palabra o a un segundo:

```json
[
 {"at": 0, "pose": {"base": "worried", "strength": 0.7}, "blend": 0.1},
 {"word": "casa", "pose": {"base": "sad", "browInnerUp": 1}, "blend": 0.7},
 {"word": "luces", "pose": {"base": "suspicious", "strength": 0.55}, "blend": 0.6},
 {"word": "pasos", "pose": {"base": "fear", "strength": 0.75}, "blend": 0.5}
]
```

- `word` busca la palabra (sin tildes ni mayúsculas) a partir de la entrada anterior. Si se repite, la segunda entrada con el mismo texto toma la siguiente aparición. También acepta el índice de la palabra hablada (desde 0), y `at` acepta segundos.
- `pose` es cualquier expresión: preset, `base` más retoques, o `strength`.
- `blend` son los segundos de la transición, centrada en el inicio de la palabra. Un cambio de ánimo pide de 0,5 a 0,8 s y un sobresalto de 0,2 a 0,3 s.
- Cada entrada se mantiene hasta la siguiente.

Cómo escribirlo:

1. Leer el texto como un actor. Marcar dónde cambia lo que siente el personaje, no cada frase. De 3 a 6 cambios en 10 s es lo habitual.
2. Anclar el cambio a la palabra que lo provoca («casa» trae la pena y «pasos» el miedo), o a la palabra justo antes, para que la cara anticipe.
3. Usar `strength` entre 0,5 y 0,8 mientras habla. A 1 la expresión compite con los labios y se ve exagerada.
4. Mirada: `eye_pitch` negativo (abajo) para la tristeza o la vergüenza, y positivo para recordar o temer algo de arriba. Los gestos automáticos se suman encima.
5. Si una palabra pide un gesto puntual (guiño, sonrisa ladeada), meterlo con `blend` corto y volver a la emoción en la palabra siguiente.

Qué expresión usar para cada emoción está en [expresiones.md](expresiones.md), en las recetas y el catálogo.

## Gestos automáticos

Salen del ritmo del habla y son deterministas (`--seed`):

- **Énfasis**: en palabras con sílabas largas, tildes o fin de frase, las cejas suben (`browInnerUp`, `browOuterUp`) y la cabeza baja un poco.
- **Mirada**: fijaciones de 0,6 a 1,8 s con saltos rápidos. En pausas de más de 0,35 s la mirada se aparta hacia un lado y abajo, como quien piensa, y vuelve al retomar.
- **Cabeza**: acompaña un poco a la mirada y deriva despacio (±1,5°). Además asiente al cerrar cada frase (`.`, `?`, `!`, `…`).
- **Parpadeos**: uno cada 2,6 a 4,2 s, y otro al final de cada frase.
- **Boca con emoción**: las comisuras de la tristeza, el asco o la sonrisa se mantienen en un 70 % mientras articula.

`--gestures 0.5` los suaviza y `0` los apaga (con `face_talk.sh`, `GESTURES=0`). Un personaje nervioso tolera 1,3 y uno solemne pide de 0,6 a 0,8.

## Comandos

```bash
# Video completo: modelo, pista, render y MP4 con audio.
bash "$ROOT/tools/face_talk.sh" salida voz.mp3 palabras.json mateo worried 64 720 10 actuacion.json

# Solo la pista (para otro motor o para revisarla).
python3 -B "$ROOT/scripts/lipsync.py" palabras.json pista.json --base worried --acting actuacion.json --duration 8.4

# Render de una pista sobre un .blend ya generado.
blender -b X.blend -P "$ROOT/tools/face_render.py" -- cuadros track 64 720 pista.json 10
```

Ejemplo completo en `examples/Habla/` (voz de ElevenLabs, palabras y actuación).

## Usar la pista en otro motor

`pista.json` es `{"fps": 24, "frames": [valores, ...]}`. Cada cuadro trae los 31 morfos ARKit, `jaw_open`, `eye_yaw` y `eye_pitch` (los mismos que `face.resolve`), y además `head_pitch`, `head_yaw` y `head_roll` en grados. La cabeza usa el mismo convenio que la mirada: pitch negativo baja la cara y yaw gira hacia el mismo lado que los ojos. `face_render.py` reparte el giro entre `Neck` (40 %) y `Head` (60 %).

## Revisar

- Primero sin audio: la boca cierra en las m, b y p y no queda abierta en los silencios.
- Después con audio: las cejas suben en las palabras que el oído marca, y la emoción cambia donde cambia el texto.
- Si la cara se ve inquieta, bajar `--gestures`. Si se ve de cera, subirlo o agregar cambios al guion.
- Hacer una previa rápida (4 muestras, 360 px) antes del render final.
