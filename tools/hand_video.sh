#!/bin/bash
# Video of right-hand poses and a still of each pose.
# Usage: bash tools/hand_video.sh <out_dir>
# Requires Blender 4.3 in PATH, python3 with numpy and scipy, and ffmpeg.
set -eu
R=$(cd "$(dirname "$0")/.." && pwd); W=$(mkdir -p -- "$1" && cd -- "$1" && pwd)
for target in modelo frames fotos manos.mp4; do
  if [ -e "$W/$target" ] || [ -L "$W/$target" ]; then
    echo "Ya existe $W/$target. Elige otra carpeta." >&2; exit 1
  fi
done
mkdir -- "$W/modelo" "$W/frames" "$W/fotos"
python3 "$R/scripts/create.py" --out "$W/modelo" --triangles 150000 --poses "$R/examples/Manos/showcase.json" --samples 2
blender --disable-autoexec --python-exit-code 1 -b "$W/modelo/Mateo-150000.blend" -t 0 -P "$R/tools/hand_video.py" -- "$W/frames" 1 409 0.62,-0.25,0.15
ffmpeg -n -loglevel error -framerate 24 -i "$W/frames/f%04d.png" -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart "$W/manos.mp4"
for f in 0001 0035 0069 0103 0137 0171 0205 0239 0273 0307 0341; do cp "$W/frames/f$f.png" "$W/fotos/pose_$f.png"; done
echo "Listo: $W/manos.mp4 y $W/fotos/"
