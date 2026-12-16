#!/bin/bash
# Uso: bash tools/hand_scenes.sh rps|catalog <carpeta_de_salida> [ancho x alto]
# Requiere Blender 4.3 en PATH, python3 con numpy, scipy y pillow, y ffmpeg.
set -e
R=$(cd "$(dirname "$0")/.." && pwd); MODE=$1; W=$(mkdir -p "$2" && cd "$2" && pwd); SIZE=${3:-1280x720}
PLAN=$R/examples/Manos/$([ "$MODE" = rps ] && echo piedra_papel_tijera.json || echo catalogo.json)
if [ ! -f "$W/modelo/Mateo-150000.blend" ]; then
  rm -rf "$W/modelo"; python3 "$R/scripts/create.py" --out "$W/modelo" --triangles 150000 --samples 2
fi
rm -rf "$W/$MODE"
blender -b "$W/modelo/Mateo-150000.blend" -P "$R/tools/hand_scenes.py" -- "$MODE" "$PLAN" "$W/modelo/Mateo-control.json" "$W/$MODE" --size "$SIZE" --samples 32
python3 "$R/tools/caption_frames.py" "$W/$MODE"
ffmpeg -y -loglevel error -framerate 24 -i "$W/$MODE/final/f%04d.png" -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart "$W/manos_$MODE.mp4"
echo "Listo: $W/manos_$MODE.mp4"
