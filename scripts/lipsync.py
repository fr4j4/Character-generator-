"""Per-frame face track from timed words (Spanish lip sync).

python3 scripts/lipsync.py words.json track.json [--fps 24] [--base sad] [--strength .9]
        [--duration s] [--acting acting.json] [--gestures 1] [--seed 7]

words.json: a list [{"text": "Nadie", "start": 0.30, "end": 0.56}, ...] in seconds, the format that
speech services return with per-word timestamps (for example ElevenLabs or Whisper). Directions in
square brackets ([pausa], [en voz baja]) are not spoken and are ignored, even when split across
several entries.

Each letter becomes a viseme from presets/face_expressions.json (viseme_a ... viseme_ch) placed
within its word's duration (vowels last longer). Neighbouring visemes blend with a bell curve so the
mouth does not jump (coarticulation). The base expression drives brows, eyes and the mouth shape in
silence; while speaking, the visemes take over the mouth. Blinks are deterministic.
The acting script (--acting) changes the background expression at given words or seconds, with
smooth transitions. Automatic gestures (--gestures) raise the brows and nod on stressed words, move
the gaze in short fixations, look away during pauses and let the head drift.
The track is a list of per-frame values: the keys of face.resolve plus head_pitch, head_yaw and
head_roll in degrees (tools/face_render.py applies them to Neck and Head)."""
import argparse, json, math, re, sys, unicodedata
from bisect import bisect_left
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import face as fc

MOUTH = ('jaw_open',)+tuple(n for n in fc.MORPHS if n.startswith(('mouth', 'jaw')))
VOWELS = {'a': 'a', 'e': 'e', 'i': 'i', 'o': 'o', 'u': 'u', 'y$': 'i'}
# Spanish graphemes to visemes, digraphs first. h is silent; v sounds bilabial.
GRAPHEMES = (('ch', 'ch'), ('ll', 'ch'), ('rr', 'tdnl'), ('qu', 'tdnl'), ('gu', 'tdnl'),
             ('ñ', 'ch'), ('y', 'ch'), ('j', 'tdnl'), ('g', 'tdnl'), ('k', 'tdnl'), ('q', 'tdnl'),
             ('c', None), ('m', 'mbp'), ('b', 'mbp'), ('p', 'mbp'), ('v', 'mbp'), ('f', 'f'),
             ('t', 'tdnl'), ('d', 'tdnl'), ('n', 'tdnl'), ('l', 'tdnl'), ('r', 'tdnl'),
             ('s', 's'), ('z', 's'), ('x', 's'), ('w', 'u'), ('h', ''))


def strip_accents(text):
    return ''.join(ch for ch in unicodedata.normalize('NFD', text.lower()) if unicodedata.category(ch) != 'Mn' or ch == '̃')


def phonemes(word):
    """Visemes of a word with their duration weight (vowels 1.5, consonants 1)."""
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
                if g == 'c':  # soft c before e/i, hard otherwise
                    v = 's' if w[i+1:i+2] in ('e', 'i') else 'tdnl'
                if v:
                    out.append(('viseme_'+v, 1.))
                i += len(g)
                break
        else:
            i += 1
    return out


def keys(words):
    """List of (centre time, half duration, viseme) for every spoken word."""
    out = []
    for item in spoken(words):
        text = str(item['text'])
        ph = phonemes(text)
        if not ph:
            continue
        t0, t1 = float(item['start']), float(item['end'])
        # A long word at the end of a sentence usually contains silence: the mouth finishes earlier.
        t1 = min(t1, t0+.13*sum(w for _, w in ph)+.08)
        total = sum(w for _, w in ph)
        t = t0
        for name, w in ph:
            d = (t1-t0)*w/total
            out.append((t+d/2, d/2, name))
            t += d
    return out


HEAD = ('head_pitch', 'head_yaw', 'head_roll')
# While speaking these keys of the base expression partly remain: sadness or disgust stay in the
# mouth corners while the mouth articulates.
KEEP = {k: .7 for k in fc.MORPHS if k.startswith(('mouthFrown', 'mouthShrug', 'noseSneer', 'mouthSmile'))}


def _rand(seed):
    """Linear congruential generator: same gestures for the same seed on any machine."""
    state = [seed]

    def r():
        state[0] = (state[0]*1103515245+12345) % 2**31
        return state[0]/2**31
    return r


def _ease(u):
    u = min(1., max(0., u))
    return u*u*u*(u*(6*u-15)+10)


def spoken(words):
    """Spoken words. A bracketed direction is skipped entirely, also when the speech service splits
    it across several entries ("[en", "voz", "baja]")."""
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
    """Acting script -> [(time, transition, values)]. Each entry: {"at": s} or {"word": n|"text"},
    "pose": expression, "blend": seconds (.5 by default). A text "word" is searched from the previous entry on."""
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


def _blink(dt):
    """Fast closure, a brief seal and slower reopening, all in seconds."""
    if dt < 0:
        return _ease(1+dt/.078)
    return 1-_ease((dt-.025)/.145)


def _follow(targets, t, delay, duration):
    """Blend overlapping movements without completing a jump when a new target arrives."""
    end = bisect_left(targets, (t-delay,))
    first = bisect_left(targets, (t-delay-duration,), 0, end)
    yaw, pitch = targets[first-1][1:] if first else (0., 0.)
    for when, y, p in targets[first:end]:
        u = _ease((t-when-delay)/duration)
        yaw += (y-yaw)*u
        pitch += (p-pitch)*u
    return yaw, pitch


def gestures(words, end, fps, seed, amount):
    """Per-frame speech gestures (additive): brows and nods on stressed words, a gaze that jumps and
    looks away during pauses, slow head drift and blinks at the end of sentences."""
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
    sentence_blinks = []
    # Stress: long syllables, written accents and the end of a sentence.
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
            sentence_blinks.append(float(w['end'])+.05)
    # Gaze: fixations of .6 to 1.8 s with quick jumps; during long pauses it looks away and down.
    gaps = [(float(a['end']), float(b['start'])) for a, b in zip(said, said[1:]) if float(b['start'])-float(a['end']) > .35]
    t = 0.
    targets = []
    while t < end:
        away = next(((a, b) for a, b in gaps if a <= t < b), None)
        if away:
            side = -1 if r() < .5 else 1
            targets.append((away[0]+.08, side*(5+3*r())*amount, -(2.5+2*r())*amount))
            t = away[1]-.1
            targets.append((t, (r()-.5)*3*amount, (r()-.5)*2*amount))
        else:
            targets.append((t, (r()-.5)*5*amount, (r()-.5)*3*amount))
        t += .6+1.2*r()
    targets.sort()
    ph = [r() * math.tau for _ in range(3)]
    for f, pose in enumerate(g):
        tt = f/fps
        # Let the eyes lead. A turn of the neck takes much longer than a saccade.
        yaw, pitch = _follow(targets, tt, 0., .095)
        hy, hp = _follow(targets, tt, .055, .36)
        pose['eye_yaw'] = yaw-.25*hy
        pose['eye_pitch'] = pitch-.16*hp
        pose['head_yaw'] += .35*hy+amount*1.6*math.sin(.7*tt+ph[0])
        pose['head_pitch'] += .2*hp+amount*1.1*math.sin(.9*tt+ph[1])
        pose['head_roll'] += amount*1.2*math.sin(.5*tt+ph[2])
        pose['blink'] = max((_blink(tt-bt) for bt in sentence_blinks), default=0.)
    return g


def track(words, fps=24, base='neutral', strength=.9, presets=None, duration=None, seed=7, acting=None, amount=1.):
    if fps <= 0:
        raise ValueError('fps debe ser positivo')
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
    # Blinks every 2.6-4.2 s (pseudo-random but fixed), plus those at the end of sentences.
    blinks, t, r = [], .9, _rand(seed+1)
    while t < end:
        near = gest[max(0, int((t-.4)*fps)):int((t+.4)*fps)+1]
        if not any(g['blink'] > .5 for g in near):
            blinks.append(t)
        t += 2.6+1.6*r()
    out = []
    for f in range(n):
        t = f/fps
        # Background expression: the base and, on top, every acting entry already reached.
        cur = dict(rest)
        for t0, blend, values in acts:
            u = _ease((t-t0+blend/2)/max(blend, 1e-3))
            if u <= 0:
                break
            cur = {k: cur[k]+(values[k]-cur[k])*u for k in cur}
        acc, wsum = {k: 0. for k in MOUTH}, 0.
        for c, h, name in ks:
            if abs(t-c) > max(.35, 4*h):
                continue
            # Bell width tied to the sound's duration; bilabials must close fully.

            sig = max(.043, .95*h)
            w = math.exp(-.5*((t-c)/sig)**2)*(1.6 if name == 'viseme_mbp' else 1.)
            for k in MOUTH:
                acc[k] += w*vis[name][k]
            wsum += w
        talk = min(1., wsum)
        talk = talk*talk*(3-2*talk)
        values = dict(cur)
        for k in MOUTH:
            mixed = acc[k]/wsum if wsum > 1e-6 else 0.
            keep = KEEP.get(k, 1-strength)
            values[k] = cur[k]*(1-talk)+talk*(strength*mixed+keep*cur[k])
        g = gest[f]
        for k in ('browInnerUp', 'browOuterUpLeft', 'browOuterUpRight', 'eye_yaw', 'eye_pitch'):
            values[k] += g[k]
        b = max([_blink(t-bt) for bt in blinks]+[g['blink']]) if amount else 0.
        for side in ('Left', 'Right'):
            values['eyeBlink'+side] = max(values['eyeBlink'+side], b)
            values['eyeWide'+side] *= 1-b
        lo_hi = fc.RANGES
        frame = {k: round(min(lo_hi[k][1], max(lo_hi[k][0], v)), 4) for k, v in values.items()}
        for k in HEAD:
            frame[k] = round(min(8., max(-8., g[k])), 3)
        out.append(frame)
    # The jaw has more inertia than the lips. A symmetric time kernel preserves
    # sync and leaves fast bilabial lip closures and deliberate pauses untouched.
    width = max(1, math.ceil(.06*fps))
    kernel = [(j, math.exp(-.5*(j/(.029*fps))**2)) for j in range(-width, width+1)]
    norm = sum(w for _, w in kernel)
    jaw = [v['jaw_open'] for v in out]
    for i, v in enumerate(out):
        v['jaw_open'] = round(sum(w*jaw[min(n-1, max(0, i+j))] for j, w in kernel)/norm, 4)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description='Pista facial por cuadro a partir de palabras con tiempos (sincronía de labios en español).')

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
