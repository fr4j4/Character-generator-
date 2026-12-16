"""Pista facial por cuadro a partir de palabras con tiempos (sincronía de labios en español).

python3 scripts/lipsync.py palabras.json pista.json [--fps 24] [--base sad] [--strength .9]

palabras.json: lista [{"text": "Nadie", "start": 0.30, "end": 0.56}, ...] en segundos, el formato que
devuelven los servicios de voz con marcas por palabra (ElevenLabs, Whisper). Las palabras entre
corchetes ([pausa], [susurra]) son indicaciones de actuación y se ignoran.

Cada letra se convierte en un visema de presets/face_expressions.json (viseme_a ... viseme_ch) y se
reparte dentro de la duración de su palabra (las vocales duran más). Los visemas vecinos se mezclan
con una campana para que la boca no salte (coarticulación). La expresión base da cejas, ojos y el
gesto de la boca en silencio; al hablar, los visemas toman la boca. Los parpadeos son deterministas.
La pista es una lista de valores resueltos por cuadro (mismas claves que face.resolve)."""
import argparse, json, math, re, sys, unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import face as fc

MOUTH = ('jaw_open',)+tuple(n for n in fc.MORPHS if n.startswith(('mouth', 'jaw')))
VOWELS = {'a': 'a', 'e': 'e', 'i': 'i', 'o': 'o', 'u': 'u', 'y$': 'i'}
# Grafemas del español a visemas; los dígrafos primero. h es muda; v suena bilabial.
GRAPHEMES = (('ch', 'ch'), ('ll', 'ch'), ('rr', 'tdnl'), ('qu', 'tdnl'), ('gu', 'tdnl'),
             ('ñ', 'ch'), ('y', 'ch'), ('j', 'tdnl'), ('g', 'tdnl'), ('k', 'tdnl'), ('q', 'tdnl'),
             ('c', None), ('m', 'mbp'), ('b', 'mbp'), ('p', 'mbp'), ('v', 'mbp'), ('f', 'f'),
             ('t', 'tdnl'), ('d', 'tdnl'), ('n', 'tdnl'), ('l', 'tdnl'), ('r', 'tdnl'),
             ('s', 's'), ('z', 's'), ('x', 's'), ('w', 'u'), ('h', ''))


def strip_accents(text):
    return ''.join(ch for ch in unicodedata.normalize('NFD', text.lower()) if unicodedata.category(ch) != 'Mn' or ch == '̃')


def phonemes(word):
    """Visemas de una palabra, con su peso de duración (vocales 1,5, consonantes 1)."""
    w = unicodedata.normalize('NFC', strip_accents(word))
    w = re.sub(r'[^a-zñ]', '', w)
    out, i = [], 0
    while i < len(w):
        if w[i] in 'aeiou':
            out.append(('viseme_'+w[i], 1.5))
            i += 1
            continue
        if w[i] == 'y' and i == len(w)-1:
            out.append(('viseme_i', 1.5))
            break
        for g, v in GRAPHEMES:
            if w.startswith(g, i):
                if g == 'c':  # c suave ante e/i, dura en otro caso
                    v = 's' if w[i+1:i+2] in ('e', 'i') else 'tdnl'
                if v:
                    out.append(('viseme_'+v, 1.))
                i += len(g)
                break
        else:
            i += 1
    return out


def keys(words):
    """Lista (tiempo central, semiduración, visema) para todas las palabras habladas."""
    out = []
    for item in words:
        text = str(item['text'])
        if text.startswith('[') or text.endswith(']'):
            continue
        ph = phonemes(text)
        if not ph:
            continue
        t0, t1 = float(item['start']), float(item['end'])
        # Una palabra larga al final de frase suele llevar silencio dentro: la boca termina antes.
        t1 = min(t1, t0+.13*sum(w for _, w in ph)+.08)
        total = sum(w for _, w in ph)
        t = t0
        for name, w in ph:
            d = (t1-t0)*w/total
            out.append((t+d/2, d/2, name))
            t += d
    return out


def track(words, fps=24, base='neutral', strength=.9, presets=None, duration=None, seed=7):
    presets = fc.load_presets() if presets is None else presets
    rest, _ = fc.resolve(base, presets)
    vis = {}
    for name in {k for _, _, k in keys(words)}:
        vis[name], _ = fc.resolve(name, presets)
    ks = keys(words)
    end = duration or (max((float(w['end']) for w in words), default=0)+.6)
    n = int(math.ceil(end*fps))
    # Parpadeos cada 2,6-4,2 s (pseudoaleatorios pero fijos) y uno tras cada pausa larga.
    blinks, t, r = [], .9, seed
    while t < end:
        blinks.append(t)
        r = (r*1103515245+12345) % 2**31
        t += 2.6+1.6*r/2**31
    out = []
    for f in range(n):
        t = f/fps
        acc, wsum = {k: 0. for k in MOUTH}, 0.
        for c, h, name in ks:
            if abs(t-c) > .35:
                continue
            # Campana de ancho ligado a la duración del sonido; las bilabiales deben cerrar del todo.
            sig = max(.035, .9*h)
            w = math.exp(-.5*((t-c)/sig)**2)*(1.6 if name == 'viseme_mbp' else 1.)
            for k in MOUTH:
                acc[k] += w*vis[name][k]
            wsum += w
        talk = min(1., wsum)
        values = dict(rest)
        for k in MOUTH:
            mixed = acc[k]/wsum if wsum > 1e-6 else 0.
            values[k] = rest[k]*(1-talk)+strength*talk*mixed+(1-strength)*talk*rest[k]
        b = max((max(0., 1-abs(t-bt)/.075) for bt in blinks), default=0.)
        for side in ('Left', 'Right'):
            values['eyeBlink'+side] = max(values['eyeBlink'+side], b)
        lo_hi = fc.RANGES
        out.append({k: round(min(lo_hi[k][1], max(lo_hi[k][0], v)), 4) for k, v in values.items()})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('words')
    ap.add_argument('out')
    ap.add_argument('--fps', type=int, default=24)
    ap.add_argument('--base', default='neutral', help='Preset o JSON {"base":..., ...} para el resto de la cara')
    ap.add_argument('--strength', type=float, default=.9)
    ap.add_argument('--duration', type=float, help='Segundos (por defecto, la última palabra + 0,6 s)')
    a = ap.parse_args(argv)
    words = json.loads(Path(a.words).read_text())
    words = words.get('words', words) if isinstance(words, dict) else words
    base = json.loads(a.base) if a.base.startswith('{') else a.base
    frames = track(words, a.fps, base, a.strength, duration=a.duration)
    Path(a.out).write_text(json.dumps({'fps': a.fps, 'frames': frames}))
    print('FRAMES', len(frames))


if __name__ == '__main__':
    main()
