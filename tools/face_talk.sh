#!/bin/bash
# Video of a character speaking: voice + timed words -> viseme track -> render -> MP4 with audio.
# Usage: bash tools/face_talk.sh <out> <voice.mp3|wav> <words.json> [preset] [base] [samples] [side_px] [angle] [acting.json]
#   preset: character (ana, mateo...); base: background expression (preset or JSON {"base":..., ...});
#   acting: expression changes per word (see scripts/lipsync.py). GESTURES=0 turns automatic gestures off.
#   angle: camera turn in degrees (0 = front). Each run deletes <out>/modelo and <out>/cuadros.
# Requires Blender 4.3 in PATH, python3 with numpy, scipy and Pillow, and ffmpeg.
# Output: <out>/habla_<preset>.mp4 (24 fps) and the frames in <out>/cuadros.
set -e
R=$(cd "$(dirname "$0")/.." && pwd); W=$(mkdir -p "$1" && cd "$1" && pwd)
VOICE=$2; WORDS=$3; P=${4:-mateo}; BASE=${5:-neutral}; S=${6:-64}; PX=${7:-720}; A=${8:-12}; ACT=(); [ -n "$9" ] && ACT=(--acting "$9")
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$VOICE")
rm -rf "$W/modelo" "$W/cuadros"
python3 "$R/scripts/create.py" --out "$W/modelo" --preset "$P" --face-rig basic --triangles 150000 --samples 2
python3 "$R/scripts/lipsync.py" "$WORDS" "$W/pista.json" --base "$BASE" --duration "$D" --gestures "${GESTURES:-1}" "${ACT[@]}"
B=$(ls "$W/modelo"/*.blend)
blender -b "$B" -t 0 -P "$R/tools/face_render.py" -- "$W/cuadros" track $S $PX "$W/pista.json" $A
ffmpeg -y -loglevel error -framerate 24 -i "$W/cuadros/f%04d.png" -i "$VOICE" -c:v libx264 -pix_fmt yuv420p -crf 18 \
  -c:a aac -b:a 192k -shortest -movflags +faststart "$W/habla_$P.mp4"
echo "Listo: $W/habla_$P.mp4"
