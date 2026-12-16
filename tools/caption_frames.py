"""Draw scores and captions on the frames written by tools/hand_scenes.py.

python3 tools/caption_frames.py FRAMES_DIR   ->  FRAMES_DIR/final/fNNNN.png
"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

src = Path(sys.argv[1]); dst = src/'final'; dst.mkdir(exist_ok=True)
data = json.loads((src/'timeline.json').read_text())

def font(size, bold=False):
    for name in (('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'),
                 '/usr/share/fonts/truetype/dejavu/'+('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf')):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)

def text(d, xy, s, f, fill=(255, 255, 255, 255), anchor='mm'):
    x, y = xy
    d.text((x+2, y+3), s, font=f, fill=(0, 0, 0, int(fill[3]*.55)), anchor=anchor)
    d.text((x, y), s, font=f, fill=fill, anchor=anchor)

for rec in data['frames']:
    path = src/f"f{rec['frame']:04d}.png"
    if not path.exists():
        continue
    im = Image.open(path).convert('RGBA'); W, H = im.size; k = H/720
    layer = Image.new('RGBA', im.size); d = ImageDraw.Draw(layer)
    if data['mode'] == 'rps':
        a, b = rec['players']; sa, sb = rec['score']
        d.rounded_rectangle((W*.28, 14*k, W*.72, 78*k), 18*k, fill=(15, 18, 26, 170))
        text(d, (W*.36, 46*k), f'{a}  {sa}', font(int(34*k), True))
        text(d, (W*.64, 46*k), f'{sb}  {b}', font(int(34*k), True))
        text(d, (W/2, 46*k), f"Ronda {rec['round']}" if rec['round'] else '–', font(int(20*k)), (220, 225, 235, 255))
        if rec['center']:
            text(d, (W/2, H*.24), rec['center'], font(int(54*k), True))
        if rec.get('moves'):
            for x, m in zip((W*.3, W*.7), rec['moves']):
                text(d, (x, H*.8), m, font(int(36*k), True), (255, 236, 170, 255))
        if rec['bottom']:
            d.rounded_rectangle((W*.3, H-74*k, W*.7, H-22*k), 16*k, fill=(15, 18, 26, 170))
            text(d, (W/2, H-48*k), rec['bottom'], font(int(28*k), True))
    else:
        alpha = int(255*rec['alpha'])
        if alpha:
            d.rounded_rectangle((40*k, H-150*k, W-40*k, H-36*k), 20*k, fill=(15, 18, 26, int(170*rec['alpha'])))
            text(d, (70*k, H-118*k), rec['title'], font(int(40*k), True), (255, 255, 255, alpha), 'lm')
            text(d, (70*k, H-70*k), rec['text'], font(int(26*k)), (225, 230, 238, alpha), 'lm')
        text(d, (W-40*k, 40*k), f"{rec['index']}/{rec['count']}", font(int(22*k)), (235, 238, 245, 220), 'rm')
    Image.alpha_composite(im, layer).convert('RGB').save(dst/path.name)
