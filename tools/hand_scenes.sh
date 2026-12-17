#!/bin/bash
# Usage: bash tools/hand_scenes.sh rps|catalog <out_dir> [width x height]
# Requires Blender 4.3 in PATH, python3 with numpy, scipy and Pillow, and ffmpeg.
set -eu
case "${1:-}" in
  rps|catalog) ;;
  *) echo "Uso: $0 rps|catalog carpeta [1280x720]" >&2; exit 2 ;;
esac
R=$(cd "$(dirname "$0")/.." && pwd); MODE=$1; W=$(mkdir -p -- "$2" && cd -- "$2" && pwd); SIZE=${3:-1280x720}
if [ -e "$W/$MODE" ] || [ -e "$W/manos_$MODE.mp4" ]; then
  echo "La salida ya existe. Elige otra carpeta." >&2; exit 1
fi
mkdir -- "$W/$MODE"
PLAN=$R/examples/Manos/$([ "$MODE" = rps ] && echo piedra_papel_tijera.json || echo catalogo.json)
if [ ! -f "$W/modelo/Mateo-150000.blend" ]; then
  mkdir -- "$W/modelo"
  python3 "$R/scripts/create.py" --out "$W/modelo" --triangles 150000 --samples 2
fi
blender --disable-autoexec --python-exit-code 1 -b "$W/modelo/Mateo-150000.blend" -P "$R/tools/hand_scenes.py" -- "$MODE" "$PLAN" "$W/modelo/Mateo-control.json" "$W/$MODE" --size "$SIZE" --samples 32
python3 "$R/tools/caption_frames.py" "$W/$MODE"
ffmpeg -n -loglevel error -framerate 24 -i "$W/$MODE/final/f%04d.png" -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart "$W/manos_$MODE.mp4"
echo "Listo: $W/manos_$MODE.mp4"
