# Videos de manos

Tres herramientas graban la mano derecha de un personaje generado. Todas usan la GPU si Blender encuentra una y, si no, la CPU. En CPU un video completo tarda de minutos a horas, así que conviene probar primero unos cuadros sueltos.

| Herramienta | Resultado | Plan | Costo en una CPU de 4 núcleos |
|---|---|---|---|
| `bash "$ROOT/tools/hand_video.sh" <salida>` | `manos.mp4` (17 s, 540 px) y fotos de cada pose en `fotos/` | `examples/Manos/showcase.json` | 409 cuadros a unos 2 s: cerca de 15 minutos |
| `bash "$ROOT/tools/hand_scenes.sh" catalog <salida> [AxB]` | `manos_catalog.mp4` (40 s), cada pose con título y texto | `examples/Manos/catalogo.json` | 950 cuadros a unos 14 s: cerca de 4 horas |
| `bash "$ROOT/tools/hand_scenes.sh" rps <salida> [AxB]` | `manos_rps.mp4` (18 s), dos jugadores al mejor de 3 con marcador | `examples/Manos/piedra_papel_tijera.json` | 438 cuadros a unos 17 s: cerca de 2 horas |

El tamaño por defecto de `hand_scenes.sh` es 1280x720 con 32 muestras. Para vertical, pasar `720x1280`. Las tres herramientas generan a Mateo en `<salida>/modelo` y usan siempre el plan de `examples/Manos/`. Para otro personaje, otro plan o menos muestras, llamar a Blender directamente como se muestra abajo.

## Planes

`showcase.json` es un archivo de clips normal (ver [poses.md](poses.md)): dos llaves seguidas con la misma pose la sostienen, y entre dos poses distintas la mano pasa de una a otra.

`catalogo.json`:

```json
{"fps": 24, "hold": 40, "transition": 30,
 "poses": [{"pose": "fist", "title": "Puño", "text": "Dedos cerrados con el pulgar por fuera"}]}
```

`hold` son los cuadros que se sostiene cada pose y `transition` los que dura el paso a la siguiente, con entrada y salida suaves. `pose` acepta un preset incluido o una pose completa, y cada entrada lleva `title` y `text`. La transición se interpola en ángulos anatómicos, así que las poses intermedias respetan los rangos. La cámara gira despacio alrededor de la mano.

`piedra_papel_tijera.json`:

```json
{"fps": 24, "players": ["A", "B"],
 "moves": {"piedra": "fist", "papel": "flat", "tijera": "peace"},
 "rounds": [["papel", "piedra"], ["piedra", "piedra"], ["tijera", "piedra"], ["tijera", "papel"]]}
```

Las claves de `moves` deben ser `piedra`, `papel` y `tijera`; cada valor es la pose de esa jugada. Cada ronda es la jugada de cada jugador. El juego termina cuando alguien gana dos rondas. Un empate no suma: la lista debe traer rondas suficientes para que alguien llegue a dos victorias.

## Plan propio o personaje propio

Catálogo con un plan propio sobre cualquier personaje generado (no necesita `--poses`):

```bash
python3 -B "$ROOT/scripts/create.py" --out "$PWD/modelo" --preset ana --triangles 150000 --samples 2
blender -b "$PWD/modelo/Ana-150000.blend" -P "$ROOT/tools/hand_scenes.py" -- catalog "$PWD/mi_plan.json" "$PWD/modelo/Ana-control.json" "$PWD/catalogo" --size 1280x720 --samples 16
python3 "$ROOT/tools/caption_frames.py" "$PWD/catalogo"
ffmpeg -y -loglevel error -framerate 24 -i "$PWD/catalogo/final/f%04d.png" -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart "$PWD/manos.mp4"
```

Un catálogo dura `poses × hold + (poses − 1) × transition` cuadros. Con `--samples 16` cada cuadro cuesta la mitad que con 32. `caption_frames.py` escribe los cuadros con texto en `final/`. El modo `rps` se llama igual, con `rps` en vez de `catalog`.

Clip propio sin textos: `tools/hand_video.py` reproduce el clip llamado `showcase`. Escribir el clip con ese nombre, generar con `--poses` y renderizar los cuadros que tenga:

```bash
python3 -B "$ROOT/scripts/create.py" --out "$PWD/modelo" --preset ana --triangles 150000 --samples 2 --poses "$PWD/mi_clip.json"
blender -b "$PWD/modelo/Ana-150000.blend" -t 0 -P "$ROOT/tools/hand_video.py" -- "$PWD/cuadros" 1 110 0.62,-0.25,0.15
ffmpeg -y -loglevel error -framerate 24 -i "$PWD/cuadros/f%04d.png" -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart "$PWD/manos.mp4"
```

Los argumentos de `hand_video.py` son la carpeta de cuadros, el primer cuadro, el último y la posición de la cámara respecto de la mano en metros. Renderiza a 540 px con 10 muestras.

## Cuadros sueltos

Para revisar antes de grabar todo, o para ver una pose con la mano entera, pedir un rango con `--frames A-B`:

```bash
blender -b "$PWD/modelo/Ana-150000.blend" -P "$ROOT/tools/hand_scenes.py" -- catalog "$ROOT/examples/Manos/catalogo.json" "$PWD/modelo/Ana-control.json" "$PWD/prueba" --frames 40-40 --samples 16
python3 "$ROOT/tools/caption_frames.py" "$PWD/prueba"
```

Con `hand_video.py`, poner el mismo número como primer y último cuadro. Abrir las imágenes y revisar que la pose se lee desde ese ángulo antes de lanzar el video.

## Transiciones naturales

- Entre poses muy distintas, dar al menos 24 cuadros (1 s a 24 fps). Menos se ve brusco.
- Sostener cada pose al menos 1,5 s si lleva texto.
- Si dos poses cierran dedos en orden distinto, pasar por una intermedia (por ejemplo `relaxed`) en vez de interpolar directo.
- Empezar y terminar en `relaxed` para que el video no corte en un gesto.
