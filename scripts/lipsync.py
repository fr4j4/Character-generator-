"""Pista facial por cuadro a partir de palabras con tiempos (sincronía de labios en español).

python3 scripts/lipsync.py palabras.json pista.json [--fps 24] [--base sad] [--strength .9]
        [--duration s] [--acting actuacion.json] [--gestures 1] [--seed 7]

palabras.json: lista [{"text": "Nadie", "start": 0.30, "end": 0.56}, ...] en segundos, el formato que
devuelven los servicios de voz con marcas por palabra (por ejemplo ElevenLabs o Whisper). Las
indicaciones entre corchetes ([pausa], [en voz baja]) no se pronuncian y se ignoran, aunque vengan
partidas en varias entradas.

Cada letra se convierte en un visema de presets/face_expressions.json (viseme_a ... viseme_ch) y se
reparte dentro de la duración de su palabra (las vocales duran más). Los visemas vecinos se mezclan
con una campana para que la boca no salte (coarticulación). La expresión base da cejas, ojos y el
gesto de la boca en silencio; al hablar, los visemas toman la boca. Los parpadeos son deterministas.
El guion de actuación (--acting) cambia la expresión de fondo en palabras o segundos concretos, con
transiciones suaves. Los gestos automáticos (--gestures) suben las cejas y cabecean en las palabras con
énfasis, mueven la mirada en fijaciones cortas, la apartan en las pausas y hacen derivar la cabeza.
La pista es una lista de valores por cuadro: las claves de face.resolve más head_pitch, head_yaw y
head_roll en grados (los aplica tools/face_render.py a Neck y Head)."""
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
    for item in spoken(words):
        text = str(item['text'])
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


HEAD = ('head_pitch', 'head_yaw', 'head_roll')
# Mientras habla, estas claves de la expresión base se mantienen en parte: la tristeza o el asco
# siguen en las comisuras aunque la boca articule.
KEEP = {k: .7 for k in fc.MORPHS if k.startswith(('mouthFrown', 'mouthShrug', 'noseSneer', 'mouthSmile'))}


def _rand(seed):
    """Generador congruencial: mismos gestos con la misma semilla en cualquier máquina."""
    state = [seed]

    def r():
        state[0] = (state[0]*1103515245+12345) % 2**31
        return state[0]/2**31
    return r


def _ease(u):
    u = min(1., max(0., u))
    return u*u*u*(u*(6*u-15)+10)


def spoken(words):
    """Palabras que se pronuncian. Una indicación entre corchetes se omite entera, también cuando el
    servicio de voz la parte en varias entradas ("[en", "voz", "baja]")."""
    texts = [str(w['text']).strip() for w in words]
    out, i = [], 0
    while i < len(words):
        if texts[i].startswith('[') and not texts[i].endswith(']'):
            close = next((j for j in range(i+1, len(words)) if texts[j].endswith(']')), i)
            i = close+1
            continue
        if not (texts[i].startswith('[') or texts[i].endswith(']')):
            out.append(words[i])
        i += 1
    return out


def acting_keys(acting, words, presets):
    """Guion de actuación -> [(tiempo, transición, valores)]. Cada entrada: {"at": s} o {"word": n|"texto"},
    "pose": expresión, "blend": segundos (0,5 por defecto). "word" de texto busca desde la entrada anterior."""
    said = spoken(words)
    out, cursor = [], 0
    for item in acting:
        if 'at' in item:
            t = float(item['at'])
        else:
            w = item['word']
            if isinstance(w, int):
                i = w
            else:
                key = strip_accents(str(w))
                i = next((j for j in range(cursor, len(said)) if strip_accents(re.sub(r'[^\w]', '', said[j]['text'])) == key), None)
                if i is None:
                    raise ValueError('Palabra no encontrada en el guion de actuación: '+str(w))
            cursor = i+1
            t = float(said[i]['start'])
        values, warnings = fc.resolve(item['pose'], presets)
        for w in warnings:
            print('AVISO', w)
        out.append((t, float(item.get('blend', .5)), values))
    return sorted(out, key=lambda k: k[0])


def gestures(words, end, fps, seed, amount):
    """Gestos de habla por cuadro (aditivos): cejas y cabeceo en palabras con énfasis, mirada que salta
    y se aparta en las pausas, deriva lenta de la cabeza y parpadeos al cerrar frases."""
    r = _rand(seed)
    said = spoken(words)
    n = int(math.ceil(end*fps))
    g = [{k: 0. for k in ('browInnerUp', 'browOuterUpLeft', 'browOuterUpRight', 'eye_yaw', 'eye_pitch', 'blink')+HEAD} for _ in range(n)]
    if not said:
        return g

    def pulse(t0, key, amp, attack=.12, decay=.45):
        for f in range(max(0, int((t0-attack)*fps)), min(n, int((t0+decay)*fps)+1)):
            t = f/fps
            e = _ease((t-t0+attack)/attack) if t < t0 else 1-_ease((t-t0)/decay)
            g[f][key] += amp*e
    # Énfasis: sílabas largas, tildes y final de frase.
    durs = []
    for w in said:
        syl = max(1, len(re.findall(r'[aeiouáéíóú]+', w['text'].lower())))
        durs.append((float(w['end'])-float(w['start']))/syl)
    med = sorted(durs)[len(durs)//2]
    for w, d in zip(said, durs):
        text = w['text']
        strong = d > 1.35*med or re.search('[áéíóú]', text) or re.search(r'[.!?…]$', text)
        if strong and len(re.sub(r'[^\w]', '', text)) > 2:
            t = float(w['start'])+.05
            a = amount*(.6+.4*r())
            pulse(t, 'browInnerUp', .3*a)
            pulse(t, 'browOuterUpLeft', .22*a)
            pulse(t, 'browOuterUpRight', .22*a)
            pulse(t, 'head_pitch', -2.2*a, .15, .5)
        if re.search(r'[.!?…]+$', text):
            pulse(float(w['end'])-.1, 'head_pitch', -2.5*amount, .25, .7)
            pulse(float(w['end'])+.05, 'blink', 1., .07, .09)
    # Mirada: fijaciones de 0,6 a 1,8 s con saltos rápidos; en las pausas largas se aparta y baja.
    gaps = [(float(a['end']), float(b['start'])) for a, b in zip(said, said[1:]) if float(b['start'])-float(a['end']) > .35]
    t, yaw, pitch = 0., 0., 0.
    targets = []
    while t < end:
        away = next(((a, b) for a, b in gaps if a <= t < b), None)
        if away:
            side = -1 if r() < .5 else 1
            targets.append((t+.08, side*(5+3*r())*amount, -(2.5+2*r())*amount))
            t = away[1]-.1
            targets.append((t, (r()-.5)*3*amount, (r()-.5)*2*amount))
        else:
            targets.append((t, (r()-.5)*5*amount, (r()-.5)*3*amount))
        t += .6+1.2*r()
    for f in range(n):
        tt = f/fps
        prev = [k for k in targets if k[0] <= tt]
        if prev:
            t0, y1, p1 = prev[-1]
            i = len(prev)-1
            y0, p0 = (targets[i-1][1], targets[i-1][2]) if i else (0., 0.)
            u = _ease((tt-t0)/.07)
            yaw, pitch = y0+(y1-y0)*u, p0+(p1-p0)*u
        g[f]['eye_yaw'] += yaw
        g[f]['eye_pitch'] += pitch
        # La cabeza acompaña un poco la mirada y deriva despacio (suma de senos con fases fijas).
        ph = [r() * 6.283 for _ in range(3)] if f == 0 else ph
        g[f]['head_yaw'] += .35*yaw+amount*1.6*math.sin(.7*tt+ph[0])
        g[f]['head_pitch'] += .2*pitch+amount*1.1*math.sin(.9*tt+ph[1])
        g[f]['head_roll'] += amount*1.2*math.sin(.5*tt+ph[2])
    return g


def track(words, fps=24, base='neutral', strength=.9, presets=None, duration=None, seed=7, acting=None, amount=1.):
    presets = fc.load_presets() if presets is None else presets
    rest, _ = fc.resolve(base, presets)
    acts = acting_keys(acting or [], words, presets)
    vis = {}
    for name in {k for _, _, k in keys(words)}:
        vis[name], _ = fc.resolve(name, presets)
    ks = keys(words)
    end = duration or (max((float(w['end']) for w in words), default=0)+.6)
    n = int(math.ceil(end*fps))
    gest = gestures(words, end, fps, seed, amount)
    # Parpadeos cada 2,6-4,2 s (pseudoaleatorios pero fijos), además de los de fin de frase.
    blinks, t, r = [], .9, _rand(seed+1)
    while t < end:
        blinks.append(t)
        t += 2.6+1.6*r()
    out = []
    for f in range(n):
        t = f/fps
        # Expresión de fondo: la base y, encima, cada entrada del guion de actuación ya alcanzada.
        cur = dict(rest)
        for t0, blend, values in acts:
            u = _ease((t-t0+blend/2)/max(blend, 1e-3))
            if u <= 0:
                break
            cur = {k: cur[k]+(values[k]-cur[k])*u for k in cur}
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
        values = dict(cur)
        for k in MOUTH:
            mixed = acc[k]/wsum if wsum > 1e-6 else 0.
            keep = KEEP.get(k, 1-strength)
            values[k] = cur[k]*(1-talk)+talk*(strength*mixed+keep*cur[k])
        g = gest[f]
        for k in ('browInnerUp', 'browOuterUpLeft', 'browOuterUpRight', 'eye_yaw', 'eye_pitch'):
            values[k] += g[k]
        b = max([max(0., 1-abs(t-bt)/.075) for bt in blinks]+[g['blink']])
        for side in ('Left', 'Right'):
            values['eyeBlink'+side] = max(values['eyeBlink'+side], b)
        lo_hi = fc.RANGES
        frame = {k: round(min(lo_hi[k][1], max(lo_hi[k][0], v)), 4) for k, v in values.items()}
        for k in HEAD:
            frame[k] = round(min(8., max(-8., g[k])), 3)
        out.append(frame)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('words')
    ap.add_argument('out')
    ap.add_argument('--fps', type=int, default=24)
    ap.add_argument('--base', default='neutral', help='Preset o JSON {"base":..., ...} para el resto de la cara')
    ap.add_argument('--strength', type=float, default=.9)
    ap.add_argument('--duration', type=float, help='Segundos (por defecto, la última palabra + 0,6 s)')
    ap.add_argument('--acting', help='Guion de actuación JSON: [{"word": "casa", "pose": "sad", "blend": .6}, ...]')
    ap.add_argument('--gestures', type=float, default=1., help='Cantidad de gestos automáticos (0 = cara quieta)')
    ap.add_argument('--seed', type=int, default=7)
    a = ap.parse_args(argv)
    words = json.loads(Path(a.words).read_text())
    words = words.get('words', words) if isinstance(words, dict) else words
    base = json.loads(a.base) if a.base.startswith('{') else a.base
    acting = json.loads(Path(a.acting).read_text()) if a.acting else None
    frames = track(words, a.fps, base, a.strength, duration=a.duration, seed=a.seed, acting=acting, amount=a.gestures)
    Path(a.out).write_text(json.dumps({'fps': a.fps, 'frames': frames}))
    print('FRAMES', len(frames))


if __name__ == '__main__':
    main()
