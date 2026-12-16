#!/bin/bash
# Expression sheet and transition video of the basic face rig.
# Usage: bash tools/face_review.sh <out_dir> [samples] [side_px]
# Requires Blender 4.3 in PATH, python3 with numpy, scipy and Pillow, and ffmpeg.
# Output: lamina_expresiones.jpg, expresiones_<character>.mp4 (24 fps) and the single frames.
set -e
R=$(cd "$(dirname "$0")/.." && pwd); W=$(mkdir -p "$1" && cd "$1" && pwd)
S=${2:-64}; PX=${3:-720}
rm -rf "$W/modelos" "$W/lamina" "$W/video"
for p in ana mateo; do
 python3 "$R/scripts/create.py" --out "$W/modelos/$p" --preset $p --face-rig basic --triangles 150000 --samples 2
 B=$(ls "$W/modelos/$p"/*.blend)
 blender -b "$B" -t 0 -P "$R/tools/face_render.py" -- "$W/lamina/$p" sheet $S $((PX/2)) 0,30
 blender -b "$B" -t 0 -P "$R/tools/face_render.py" -- "$W/video/$p" video $S $PX "$R/examples/Rostro/expresiones.json"
 ffmpeg -y -loglevel error -framerate 24 -i "$W/video/$p/f%04d.png" -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart "$W/expresiones_$p.mp4"
done
python3 "$R/tools/face_sheet.py" "$W/lamina_expresiones.jpg" "$W/lamina/ana" "$W/lamina/mateo"
echo "Listo: $W/lamina_expresiones.jpg, $W/expresiones_ana.mp4 y $W/expresiones_mateo.mp4"
