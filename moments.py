# KLIPRO - de la audio la lista finala de momente: transcriere (Groq, rezerva: subtitrari YouTube), scor local, AI, verificare.
import os, re, json, glob, time, subprocess as sp
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from common import C, J, Fatal, yt, prog, mark, CL
import ai

# ---- ezitari (umplutura din vorbire)
FILL = re.compile(r'^(?:ă+h*|e{2,}h*|î{2,}|m{2,}|hm+|mhm|uh+m?|um+|a{3,}|h+m+)$')
OPW = {'și', 'dar', 'deci', 'păi', 'ok', 'bun', 'da', 'exact', 'aha', 'mhm', 'sigur', 'corect', 'bine', 'hai', 'nu', 'salut', 'așa', 'mersi', 'mulțumesc', 'ei'}
EMO = re.compile('[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200d]')
def nrm(x): return re.sub(r'[^a-zăâîșț]', '', x.lower().replace('ş', 'ș').replace('ţ', 'ț'))
def is_fill(x): return bool(FILL.match(nrm(x)))
def clean_txt(t): return re.sub(r'\s+', ' ', ' '.join(x for x in t.split() if not is_fill(x))).strip()
def noemo(s): return EMO.sub('', str(s or '')).strip()

# ---------------- transcriere ----------------
def transcribe(audio):
    """-> (W cuvinte [(txt, start, end)], SG segmente [(start, end, txt)]). Groq in paralel pe bucati de 20 min; fara cheie/limita -> subtitrari YouTube."""
    err = None
    if C.get('groq'):
        try: sp.run(['ffmpeg', '-y', '-v', 'error', '-i', audio, '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'libmp3lame', '-b:a', '24k', '-f', 'segment', '-segment_time', '1200', 'c%03d.mp3'], check=True, timeout=900)
        except (sp.CalledProcessError, sp.TimeoutExpired) as e_: raise Fatal('download', 'audio ilizibil: ' + str(e_)[:120])
        ch = sorted(glob.glob('c*.mp3')); done = [0]
        def one(a):
            i, f = a; r = ai.whisper(f, i * 1200.0); done[0] += 1; prog(12 + int(23 * done[0] / len(ch)), f'Transcriu partea {done[0]}/{len(ch)}'); return r
        try:
            with ThreadPoolExecutor(min(3, max(1, len(ch)))) as ex: parts = list(ex.map(one, enumerate(ch)))
            W = [w for p in parts for w in p[0]]; SG = [s for p in parts for s in p[1]]
            if W: return W, [(a, b, clean_txt(t)) for a, b, t in SG if clean_txt(t)]
            err = 'transcript gol'
        except Exception as e: err = str(e)
        print('Groq esuat, incerc subtitrarile YouTube:', err[:120], flush=True)
    else: print('Fara cheie Groq: incerc subtitrarile YouTube', flush=True)
    W, SG = yt_captions()
    if not W: raise Fatal('groq', err or 'Lipsește cheia Groq și videoclipul nu are subtitrări')
    return W, SG

def yt_captions():
    """rezerva fara cheie: subtitrarea (automata) YouTube in romana, format json3 (cu timpi pe cuvant)"""
    for z in glob.glob('cap.*'): os.remove(z)
    for cl in CL[:2] + [None]:
        p = yt(['--skip-download', '--write-subs', '--write-auto-subs', '--sub-langs', 'ro', '--sub-format', 'json3', '-o', 'cap'], cl)
        fs = glob.glob('cap*.json3')
        if p.returncode == 0 and fs: break
    else: return [], []
    ev = json.load(open(fs[0])).get('events', []); W = []; SG = []
    for e in ev:
        sg = e.get('segs') or []; t0 = e.get('tStartMs', 0) / 1000; d = e.get('dDurationMs', 0) / 1000
        ws = [(s['utf8'].strip(), t0 + s.get('tOffsetMs', 0) / 1000) for s in sg if s.get('utf8', '').strip()]
        if not ws: continue
        if all(abs(x[1] - ws[0][1]) < 1e-6 for x in ws) and len(ws) > 1: ws = [(x[0], t0 + d * k / len(ws)) for k, x in enumerate(ws)]   # subtitrare manuala: fara timpi pe cuvant
        for k, (u, s) in enumerate(ws):
            en = ws[k + 1][1] if k + 1 < len(ws) else t0 + d
            for u2 in u.split(): W.append((u2, s, max(s + 0.15, min(en, s + 1.2))))
        SG.append((t0, t0 + max(d, 0.5), clean_txt(' '.join(x[0] for x in ws))))
    W.sort(key=lambda x: x[1]); SG = [x for x in sorted(SG) if x[2]]
    # evenimentele YouTube se suprapun (rolling): pastram doar cuvintele cu timp crescator
    out = []
    for w in W:
        if not out or w[1] > out[-1][1] + 0.01: out.append(w)
    return out, SG

# ---------------- scor local (fara LLM): preselectia ferestrelor ----------------
HOOKW = re.compile(r'\b(secret\w*|greșeal\w*|greșit\w*|nimeni|niciodat[ăa]|adev[ăa]r\w*|problem\w*|de ce|banii|bani|mili\w+|euro|lei|dolari|prost\w*|pericol\w*|incredibil|fals\w*|minciun\w*|trebuie)\b', re.I)
def lscore(SG, a, b):
    sg = [x for x in SG if x[0] >= a - .3 and x[1] <= b + .3]
    if not sg: return 0
    txt = ' '.join(x[2] for x in sg); d = max(1, sg[-1][1] - sg[0][0]); rate = len(txt.split()) / d
    gaps = sum(1 for p, q in zip(sg, sg[1:]) if q[0] - p[1] > 1.5)
    s = 3 + min(2.5, max(0, rate - 1.6) * 1.6) + min(1.5, txt.count('?') * .5 + txt.count('!') * .4) + min(1.2, len(HOOKW.findall(txt)) * .3) + min(.8, len(re.findall(r'\d+', txt)) * .2) - gaps * .6
    f = sg[0][2].split()
    if f and nrm(f[0]) in OPW: s -= 1.5
    return max(1, min(10, s))
def local_windows(SG, n, lo, hi):
    cand = []
    for i, x in enumerate(SG):
        for tgt in (lo + 8, (lo + hi) / 2):
            e = None
            for y in SG[i:]:
                if y[1] - x[0] >= tgt: e = y[1]; break
            if e and e - x[0] <= hi: cand.append((lscore(SG, x[0], e), x[0], e))
    cand.sort(reverse=True); out = []
    for sc, a_, e in cand:
        if any(min(e, o['end']) - max(a_, o['start']) > 0 for o in out): continue
        t = SG[min(range(len(SG)), key=lambda j: abs(SG[j][0] - a_))][2].split()
        out.append({'start': a_, 'end': e, 'score': round(sc, 1), 'title': ' '.join(t[:7]), 'hooks': [' '.join(t[:8])], 'why': 'ales local: ritm, întrebări, cifre', 'keys': []})
        if len(out) >= n: break
    return out
def lines_of(SG, a=None, b=None): return [f'[{x[0]:.1f}-{x[1]:.1f}] {x[2]}' for x in SG if a is None or a <= x[0] < b]

# ---------------- limite exacte pe cuvinte ----------------
def refine_bounds(SG, c, lo):
    sg = [x for x in SG if x[0] >= c['start'] - 0.3 and x[1] <= c['end'] + 0.3]
    weak = lambda x: len(x[2].split()) <= 5 and x[1] - x[0] <= 2.6 and nrm(x[2].split()[0]) in OPW
    n0 = 0
    while len(sg) > 2 and n0 < 2 and weak(sg[0]) and sg[-1][1] - sg[1][0] >= lo - 5: sg = sg[1:]; n0 += 1
    n1 = 0
    while len(sg) > 2 and n1 < 2 and weak(sg[-1]) and sg[-2][1] - sg[0][0] >= lo - 5: sg = sg[:-1]; n1 += 1
    if n0 or n1: c['start'], c['end'] = sg[0][0], sg[-1][1]
def snap_words(c, Wc, SG, hi):
    """start = primul cuvant al hook-ului (-0.15 s), final = ultimul cuvant al payoff-ului (+0.25 s)"""
    ws = [x[0] for x in SG] or [w[1] for w in Wc]; we = [x[1] for x in SG] or [w[2] for w in Wc]
    s = min(ws, key=lambda x: abs(x - c['start'])); e = min(we, key=lambda x: abs(x - c['end']))
    first = next((w for w in Wc if w[1] >= s - 0.05), None); last = [w for w in Wc if w[2] <= e + 0.05][-1:]
    if first and last and last[0][2] > first[1]: s, e = max(0.0, first[1] - 0.15), last[0][2] + 0.25
    c['start'], c['end'] = s, min(e, s + hi)

END_P = re.compile(r'[.?!…]["”»)]*\s*$')
GAP_END = 1.2      # pauza dupa care ideea nu mai continua
TAIL = 0.45        # respiratie dupa ultimul cuvant
def end_sentence(c, Wc, SG, lo, hi):
    """finalul cade pe capat de fraza si nu depaseste lungimea maxima; altfel ramane cum era, dar pe capat de segment"""
    s = c['start']; e = c['end']
    seg = [x for x in SG if x[1] > s + 0.5]
    if not seg: return
    i = min(range(len(seg)), key=lambda k: abs(seg[k][1] - e))
    j = i
    while j + 1 < len(seg) and not END_P.search(seg[j][2]) and seg[j + 1][0] - seg[j][1] < GAP_END and seg[j + 1][1] - s <= hi: j += 1
    end = seg[j][1]
    if end - s > hi or not (END_P.search(seg[j][2]) or (j + 1 >= len(seg)) or seg[j + 1][0] - seg[j][1] >= GAP_END):
        back = [x[1] for x in seg if END_P.search(x[2]) and lo - 5 <= x[1] - s <= hi]
        if back: end = min(back, key=lambda t: abs(t - e))
        elif end - s > hi: end = max([x[1] for x in seg if x[1] - s <= hi] or [s + hi])
    ins = [w for w in Wc if s <= w[1] < end - 0.05]
    if ins:
        last = max(w[2] for w in ins)
        nxt = min((w[1] for w in Wc if w[1] > ins[-1][1] + 0.01), default=last + 9)
        end = max(last, min(last + TAIL, nxt - 0.03))
    c['end'] = end

# ---- hook-uri slabe
BAD_HOOK = re.compile(r'nu o să[- ]?ți vină să crezi|nu vei crede|trebuie să vezi|uite ce s-a întâmplat|așteaptă până la final|șocant', re.I)
def good_hooks(hooks, first):
    out = []
    for h in hooks:
        if h.isupper(): h = h.capitalize()
        k = [nrm(x) for x in h.split()]
        if len(k) > 10 or len(h) > 70 or BAD_HOOK.search(h) or k == [nrm(x) for x in first[:len(k)]]: continue
        if h not in out: out.append(h)
    return out

def _bag(c, Wc):
    return {nrm(w[0]) for w in Wc if c['start'] <= w[1] <= c['end'] and len(nrm(w[0])) > 3}
def similar(c, d, Wc):
    """doua clipuri care spun aproape aceleasi cuvinte (aceeasi idee repetata) -> al doilea cade"""
    a, b = _bag(c, Wc), _bag(d, Wc)
    return len(a) >= 12 and len(b) >= 12 and len(a & b) / max(1, min(len(a), len(b))) > 0.6
def loud(audio, SG):
    """indicii segmentelor cu voce clar mai tare decat de obicei (ras, surpriza, nervi), calculat local"""
    try:
        raw = sp.run(['ffmpeg', '-v', 'error', '-i', audio, '-vn', '-ac', '1', '-ar', '4000', '-f', 's16le', '-'], capture_output=True, check=True, timeout=600).stdout
        x = np.frombuffer(raw, np.int16).astype(np.float32)
        r = [float(np.sqrt(np.mean(x[int(a * 4000):int(b * 4000)] ** 2))) if int(a * 4000) < min(len(x), int(b * 4000)) else 0.0 for a, b, _ in SG]
        lim = max(np.percentile(r, 90), np.median(r) * 1.5)
        return {i for i, v in enumerate(r) if v > lim}
    except Exception as e:
        print('volum indisponibil:', str(e)[:100], flush=True); return set()

def choose(W, SG, n, lo, hi, rules, audio=None):
    """cere AI-ului principal momentele, apoi: valideaza, taie exact pe cuvinte, scoate dublurile. -> max n clipuri (dict), cele mai bune primele"""
    hot = {lines_of([SG[i]])[0] for i in loud(audio, SG)} if audio else set()
    total = W[-1][2]; Wc = [w for w in W if not is_fill(w[0])]
    full = lines_of(SG); long_ = total > float(J.get('chunk_s', 2400)) * 1.8 or sum(len(x) + 1 for x in full) > 60_000
    if long_:   # transcript lung: AI-ul primeste doar ferestrele preselectate local (mult mai putine token-uri, aceeasi calitate pe momentele bune)
        lines = []
        for c in local_windows(SG, n * 4, lo, hi): lines += lines_of(SG, c['start'] - 15, c['end'] + 8) + ['--']
    else: lines = full
    lines = [l + ' (voce ridicată)' if l in hot else l for l in lines]
    try: raw, who = ai.select(lines, n, lo, hi, rules, total); print('alegere momente:', who, len(raw), flush=True)
    except Exception as e:
        print('AI indisponibil pentru alegere, scor local:', str(e)[:160], flush=True); raw = local_windows(SG, n, lo, hi); who = 'local'
    out = []
    for c in sorted([x for x in raw if isinstance(x, dict) and isinstance(x.get('start'), (int, float)) and isinstance(x.get('end'), (int, float))], key=lambda c: -float(c.get('score') or 0)):
        if c.get('violates'): continue
        c = dict(c)
        if who != 'local':
            snap_words(c, Wc, SG, hi)
            if c['end'] - c['start'] < lo - 5: continue
            try: refine_bounds(SG, c, lo)
            except Exception as e_: print('limite:', e_, flush=True)
        end_sentence(c, Wc, SG, lo, hi)
        if any(min(c['end'], d['end']) - max(c['start'], d['start']) > 0.3 * min(c['end'] - c['start'], d['end'] - d['start']) for d in out): continue
        if any(similar(c, d, Wc) for d in out): print('scos (repetitiv):', str(c.get('title'))[:50], flush=True); continue
        hooks = [noemo(h) for h in (c.get('hooks') or ([c['hook']] if c.get('hook') else [])) if isinstance(h, str) and noemo(h)][:3]
        c['title'] = noemo(c.get('title')) or (hooks[0] if hooks else 'Clip'); c['hooks'] = good_hooks(hooks, [w[0] for w in Wc if w[1] >= c['start'] - 0.05][:12]) or [c['title'][:60]]
        c['keys'] = [x for x in (c.get('keys') or []) if isinstance(x, str)][:10]; c['why'] = str(c.get('why') or c.get('reason') or '')[:200]
        c['score'] = round(float(c.get('score') or 0), 1)
        c['text'] = ' '.join(w[0] for w in Wc if c['start'] <= w[1] <= c['end']); c['desc'] = noemo(c.get('desc'))[:400]
        out.append(c)
    good = [c for c in out if c['score'] >= 5.5]   # scor sub 5.5 = slab; il pastram doar daca altfel nu ar mai ramane clipuri
    if who != 'local' and len(good) >= min(n, 2): out = good
    out.sort(key=lambda c: -(c['score'] + 0.2 * lscore(SG, c['start'], c['end'])))
    return out[:n + 3], who

def finalize(cands, n, rules):
    """Gemini: verifica regulile + scrie descrierea cu hashtag-uri (1 apel). Clipurile care incalca regulile cad; raman maxim n."""
    if not cands: return []
    if all(c.get('desc') for c in cands):   # AI-ul principal a dat deja descrierile si a verificat regulile in acelasi apel: niciun apel in plus
        print('verificare + descrieri: incluse in alegere (0 apeluri extra)', flush=True); return cands[:n]
    try:
        res, who = ai.verify([{'title': c['title'], 'text': c['text']} for c in cands], rules); print('verificare + descrieri:', who, flush=True)
        keep = []
        for c, r in zip(cands, res):
            if r.get('ok') is False: print('scos (reguli):', c['title'], '-', r.get('why', ''), flush=True); continue
            c['desc'] = noemo(r.get('desc'))[:400]; keep.append(c)
        if not keep: raise Fatal('rules', 'Niciun moment nu respectă regulile campaniei')
        cands = keep
    except Fatal: raise
    except Exception as e:
        print('verificare indisponibila (clipurile raman):', str(e)[:140], flush=True)
        if rules:
            for c in cands: c['unv'] = 'NEVERIFICAT: regulile campaniei nu au putut fi verificate'
    for c in cands: c.setdefault('desc', '')
    return cands[:n]
