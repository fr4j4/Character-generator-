#!/bin/bash
# Video de poses de la mano derecha y fotos de cada pose.
# Uso: bash tools/hand_video.sh <carpeta_de_salida>
# Requiere Blender 4.3 en PATH, python3 con numpy y scipy, y ffmpeg.
set -e
R=$(cd "$(dirname "$0")/.." && pwd); W=$(mkdir -p "$1" && cd "$1" && pwd)
rm -rf "$W/modelo" "$W/frames"
python3 "$R/scripts/create.py" --out "$W/modelo" --triangles 150000 --poses "$R/examples/Manos/showcase.json" --samples 2
blender -b "$W/modelo/Mateo-150000.blend" -t 0 -P "$R/tools/hand_video.py" -- "$W/frames" 1 409 0.62,-0.25,0.15
ffmpeg -y -loglevel error -framerate 24 -i "$W/frames/f%04d.png" -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart "$W/manos.mp4"
mkdir -p "$W/fotos"; for f in 0001 0035 0069 0103 0137 0171 0205 0239 0273 0307 0341; do cp "$W/frames/f$f.png" "$W/fotos/pose_$f.png"; done
echo "Listo: $W/manos.mp4 y $W/fotos/"
