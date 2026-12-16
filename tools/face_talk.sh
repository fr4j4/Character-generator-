#!/bin/bash
# Video de un personaje hablando: voz + palabras con tiempos -> pista de visemas -> render -> MP4 con audio.
# Uso: bash tools/face_talk.sh <salida> <voz.mp3|wav> <palabras.json> [preset] [base] [muestras] [lado_px] [ángulo] [actuación.json]
#   preset: personaje (ana, mateo...); base: expresión de fondo (preset o JSON {"base":..., ...});
#   actuación: cambios de expresión por palabra (ver scripts/lipsync.py). GESTURES=0 apaga los gestos automáticos.
#   ángulo: giro de la cámara en grados (0 de frente). Borra <salida>/modelo y <salida>/cuadros en cada corrida.
# Requiere Blender 4.3 en PATH, python3 con numpy, scipy y Pillow, y ffmpeg.
# Salida: <salida>/habla_<preset>.mp4 (24 fps) y los cuadros en <salida>/cuadros.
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
