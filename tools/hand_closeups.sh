#!/bin/bash
# Primeros planos de la mano derecha en una lámina: filas = fotogramas, columnas = vistas.
# Uso: bash tools/hand_closeups.sh <personaje.blend> <carpeta_de_salida> [frames] [clip]
#   frames: lista separada por comas, "rest" es la pose de enlace (por defecto rest,1)
#   clip:   nombre del clip sin "pose_" (por defecto el primero)
# Requiere Blender 4.3 en PATH y python3 con pillow.
set -e
R=$(cd "$(dirname "$0")/.." && pwd); B=$1; W=$(mkdir -p "$2" && cd "$2" && pwd); FRAMES=${3:-rest,1}
VIEWS=web_dorsal,web_palmar,tips_dorsal,tips_palmar,tips_side
EXTRA=(); [ -n "$4" ] && EXTRA=(--clip "$4")
blender -b "$B" -P "$R/tools/hand_closeups.py" -- "$W" --frames "$FRAMES" --views "$VIEWS" "${EXTRA[@]}" > "$W/blender.log" 2>&1 || { tail -20 "$W/blender.log"; exit 1; }
python3 - "$W" "$FRAMES" "$VIEWS" <<'E'
import sys
from pathlib import Path
from PIL import Image, ImageDraw
w, frames, views = Path(sys.argv[1]), sys.argv[2].split(','), sys.argv[3].split(',')
s = 320
sheet = Image.new('RGB', (s*len(views), s*len(frames)), (24, 24, 24))
d = ImageDraw.Draw(sheet)
for r, f in enumerate(frames):
    for c, v in enumerate(views):
        sheet.paste(Image.open(w/f'{f}_{v}.png').resize((s, s)), (c*s, r*s))
        d.text((c*s+6, r*s+6), f'{f} {v}', fill='white', stroke_width=2, stroke_fill='black')
sheet.save(w/'lamina.png')
E
echo "Listo: $W/lamina.png"
