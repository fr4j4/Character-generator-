# Videos de manos

Tres herramientas graban la mano derecha de un personaje generado. Todas usan la GPU si Blender encuentra una y si no, la CPU. Un video de 15 a 40 s puede tardar horas en CPU, así que conviene probar primero unos fotogramas sueltos.

| Herramienta | Resultado | Plan |
|---|---|---|
| `bash "$ROOT/tools/hand_video.sh" <salida>` | `manos.mp4` (17 s) y fotos de cada pose | `examples/Manos/showcase.json` |
| `bash "$ROOT/tools/hand_scenes.sh" catalog <salida> [AxB]` | `manos_catalog.mp4`, cada pose con título y texto | `examples/Manos/catalogo.json` |
| `bash "$ROOT/tools/hand_scenes.sh" rps <salida> [AxB]` | `manos_rps.mp4`, dos jugadores al mejor de 3 con marcador | `examples/Manos/piedra_papel_tijera.json` |

El tamaño por defecto es 1280x720. Para vertical, pasar `720x1280`.

## Planes

`showcase.json` es un archivo de clips normal (ver [poses.md](poses.md)): las llaves de fotograma con la misma pose seguidas sostienen la pose, y entre dos poses distintas la mano pasa de una a otra.

`catalogo.json`:

```json
{"fps": 24, "hold": 40, "transition": 30,
 "poses": [{"pose": "fist", "title": "Puño", "text": "Dedos cerrados con el pulgar por fuera"}]}
```

`hold` son los fotogramas que se sostiene cada pose y `transition` los que dura el paso a la siguiente, con entrada y salida suaves. `pose` acepta un preset o una pose completa.

`piedra_papel_tijera.json`:

```json
{"fps": 24, "players": ["A", "B"],
 "moves": {"piedra": "fist", "papel": "flat", "tijera": "peace"},
 "rounds": [["papel", "piedra"], ["piedra", "piedra"]]}
```

Las claves de `moves` deben ser `piedra`, `papel` y `tijera`; cada valor es la pose de esa jugada. Cada ronda es la jugada de cada jugador. El juego termina cuando alguien gana dos rondas y los empates se repiten.

## Fotogramas sueltos

Para revisar antes de grabar todo, llamar a Blender directamente con `--frames A-B`:

```bash
blender -b modelo/Personaje-150000.blend -P "$ROOT/tools/hand_scenes.py" -- catalog "$ROOT/examples/Manos/catalogo.json" modelo/Personaje-control.json prueba --frames 40-40 --samples 16
python3 "$ROOT/tools/caption_frames.py" prueba
```

## Transiciones naturales

- Entre poses muy distintas, dar al menos 24 fotogramas (1 s a 24 fps). Menos se ve brusco.
- Sostener cada pose al menos 1,5 s si lleva texto.
- Si dos poses cierran dedos en orden distinto, pasar por una intermedia (por ejemplo `relaxed`) en vez de interpolar directo.
