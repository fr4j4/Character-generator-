"""Arma la lámina de expresiones: una fila por personaje y ángulo, una columna por expresión.

python3 tools/face_sheet.py <lamina.jpg> <carpeta_personaje> [<carpeta_personaje> ...]
Con muchas expresiones se parte en bloques de COLS columnas (variable de entorno, 12 por defecto)."""
import json, os, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

out, dirs = Path(sys.argv[1]), [Path(d) for d in sys.argv[2:]]
info = json.loads((dirs[0]/'names.json').read_text())
names, angles = info['presets'], info['angles']
cell = Image.open(dirs[0]/f'{names[0]}_{int(angles[0])}.png').width
cols = min(len(names), int(os.environ.get('COLS', 12)))
blocks = [names[i:i+cols] for i in range(0, len(names), cols)]
top, left = max(30, cell//8), max(110, cell//2)
rows = len(dirs)*len(angles)
sheet = Image.new('RGB', (left+cell*cols, len(blocks)*(top+cell*rows)), (30, 30, 34))
draw = ImageDraw.Draw(sheet)
try:font = ImageFont.truetype('DejaVuSans.ttf', max(12, cell//16))
except OSError:font = ImageFont.load_default()
y0 = 0
for block in blocks:
    for c, name in enumerate(block):
        draw.text((left+c*cell+cell/2, y0+top/2), name, fill=(235, 235, 235), font=font, anchor='mm')
    r = 0
    for d in dirs:
        for a in angles:
            y = y0+top+r*cell
            draw.text((left/2, y+cell/2), f'{d.name}\n{int(a)}°', fill=(235, 235, 235), font=font, anchor='mm', align='center')
            for c, name in enumerate(block):
                sheet.paste(Image.open(d/f'{name}_{int(a)}.png').convert('RGB'), (left+c*cell, y))
            r += 1
    y0 += top+cell*rows
sheet.save(out, quality=92)
print(out)
