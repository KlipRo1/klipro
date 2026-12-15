# KLIPRO - ilustratii AI pentru stilul „Ilustratii" (desen sus + oameni jos).
# Slujbe: AI-ul de text (Qwen/Gemini/GitHub Models, prin ai.ask) scrie SCENELE (ce se vede la fiecare idee din clip);
#         FLUX.1-schnell de la NVIDIA (aceeasi cheie nvapi ca Qwen) DESENEAZA; Pollinations (fara cheie, lent) e ultima rezerva.
# Folosit de pipeline.py (generate: toate clipurile odata | illus: un singur clip din editor). Nimic nu se calculeaza la import.
import os, re, json, time, base64, threading, requests, cv2, numpy as np
from concurrent.futures import ThreadPoolExecutor
from common import C
import ai

W, H = 1152, 1024          # FLUX accepta aceste marimi; panoul final e 1080x960 (acelasi raport 1.125)
STY = {   # cheie: (nume in UI, descrierea stilului adaugata la fiecare scena)
    'toon': ('Cartoon 3D', 'stylized 3D cartoon illustration, expressive characters, vivid colors, soft studio lighting, clean shapes, high detail'),
    'comic': ('Comics', 'bold comic book illustration, thick ink outlines, halftone shading, dynamic angle, saturated colors'),
    'flat': ('Vector plat', 'modern flat vector illustration, simple geometric shapes, limited bold palette, clean minimal composition'),
    'real': ('Cinematic', 'cinematic digital painting, dramatic lighting, shallow depth of field, rich detail, realistic'),
}
SUF = ', no text, no letters, no words, no logos, no watermark'
MAXSHOTS = 9               # maxim imagini per clip (cost + timp)
MINGAP = 2.2               # secunde minime intre doua scene

# ---------------- 1. scene (AI de text) ----------------
def lines(words, a, b, step=4.0):
    """cuvintele clipului -> [(secunda, text)], cate ~4 s de vorbire, pentru AI"""
    out = []; cur = []; t0 = a
    for w in words:
        s = float(w[1])
        if s < a - 0.1 or s > b + 0.1: continue
        if cur and s - t0 >= step: out.append((t0, ' '.join(cur))); cur = []
        if not cur: t0 = s
        cur.append(str(w[0]))
    if cur: out.append((t0, ' '.join(cur)))
    return out

def prompt_plan(items, rules):
    body = '\n\n'.join(f'### clip {x["i"]} — {x["title"][:80]} (de la {x["a"]:.0f} s la {x["b"]:.0f} s)\n' + '\n'.join(f'[{t:.0f}] {tx[:200]}' for t, tx in x['lines']) for x in items)
    rl = f'\nRegulile campaniei (nu desena nimic care le încalcă): {rules}' if rules else ''
    return f"""Ești regizor de ilustrații pentru clipuri scurte verticale (podcast). Pentru fiecare clip alege între 4 și {MAXSHOTS} imagini care apar SUS pe ecran, în timp ce omul vorbește jos. Imaginea se schimbă când se schimbă ideea (la 3-6 secunde), nu la fiecare cuvânt.
Reguli: fiecare imagine = O SINGURĂ scenă concretă și ușor de desenat (personaj + acțiune + loc), sau o metaforă vizuală clară pentru o idee abstractă. FĂRĂ persoane reale sau celebre, FĂRĂ branduri sau logo-uri, FĂRĂ text în imagine, FĂRĂ violență grafică sau nuditate.{rl}
"at" = secunda (aceeași scară ca în transcript) la care imaginea apare; prima imagine apare la începutul clipului. "q" = descrierea scenei în ENGLEZĂ, 12-30 cuvinte, fără numele stilului.
Răspunde DOAR cu JSON: [{{"i":0,"shots":[{{"at":sec,"q":"..."}}]}}]
{body}"""

def local_shots(ln, a, b):
    """rezerva fara AI: o scena simbolica din cuvintele cele mai lungi ale fiecarei bucati"""
    out = []
    for t, tx in ln:
        ks = sorted({w.lower() for w in re.findall(r'[A-Za-zĂÂÎȘȚăâîșț]{6,}', tx)}, key=len, reverse=True)[:3]
        out.append({'at': t, 'q': 'symbolic scene illustrating the idea of ' + (', '.join(ks) if ks else 'a conversation') + ', one clear subject, centered composition'})
    return out

def clean(shots, a, b):
    """scene valide: sortate, in interval, la minim MINGAP una de alta, maxim MAXSHOTS, prima la `a`"""
    ok = []
    for s in shots or []:
        try: at = float(s['at']); q = re.sub(r'\s+', ' ', str(s['q'])).strip()[:280]
        except Exception: continue
        if q and a - 0.5 <= at <= b: ok.append({'at': max(a, at), 'q': q})
    ok.sort(key=lambda s: s['at']); out = []
    for s in ok:
        if not out or s['at'] - out[-1]['at'] >= MINGAP: out.append(s)
    if len(out) > MAXSHOTS:   # prea multe: le alegem echidistant
        idx = np.linspace(0, len(out) - 1, MAXSHOTS).round().astype(int); out = [out[i] for i in sorted(set(idx))]
    if out: out[0]['at'] = a
    return out

def plan_many(items, rules=''):
    """items = [{i, title, a, b, lines}] -> {i: [{at, q}]}. Cereri mici (cateva clipuri pe cerere); daca AI-ul pica, scene locale."""
    res = {}; per = max(1, int(ai.GH_IN * ai.CH_PER_TOK * 0.55 / 1100))
    for s in range(0, len(items), per):
        part = items[s:s + per]
        try:
            for x in ai.ask(prompt_plan(part, rules), ('nvidia', 'gemini', 'github'))[0]:
                if isinstance(x, dict) and isinstance(x.get('i'), (int, float)): res[int(x['i'])] = x.get('shots') or []
        except Exception as e: print('ilustratii (scene AI):', str(e)[:140], flush=True)
    out = {}
    for x in items:
        sh = clean(res.get(x['i']), x['a'], x['b'])
        if len(sh) < 3: sh = clean(local_shots(x['lines'], x['a'], x['b']), x['a'], x['b']) or sh
        out[x['i']] = sh
    return out

# ---------------- 2. imagini ----------------
NV = {'dead': False, 'last': 0.0}; PL = {'n': 0, 'last': 0.0, 'fail': 0}; LK = threading.Lock()
def _jpg(raw):
    """bytes -> JPEG 1152x1024 (calitate 84); None daca imaginea e goala/stricata"""
    im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if im is None or im.std() < 6: return None
    if im.shape[:2] != (H, W): im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA if im.shape[1] > W else cv2.INTER_CUBIC)
    ok, buf = cv2.imencode('.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, 84])
    return buf.tobytes() if ok else None

def nvidia_image(p, seed):
    if not C.get('nvidia') or NV['dead']: return None
    for att in range(3):
        with LK:   # ~35 cereri pe minut (limita contului gratuit e 40)
            wait = NV['last'] + 1.7 - time.time()
            if wait > 0: time.sleep(wait)
            NV['last'] = time.time()
        try: r = requests.post('https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux.1-schnell', headers={'Authorization': 'Bearer ' + C['nvidia'], 'Accept': 'application/json'},
                               json={'prompt': p, 'width': W, 'height': H, 'seed': seed, 'steps': 4}, timeout=120)
        except requests.RequestException as e: print('flux retea:', type(e).__name__, flush=True); time.sleep(3); continue
        ai.CALLS['flux'] += 1
        if r.status_code == 200:
            try:
                a_ = r.json()['artifacts'][0]
                if a_.get('finishReason') != 'SUCCESS': print('flux:', a_.get('finishReason'), flush=True); return None
                return _jpg(base64.b64decode(a_['base64']))
            except Exception as e: print('flux raspuns:', repr(e)[:80], flush=True); return None
        print('flux', r.status_code, r.text[:100].replace('\n', ' '), flush=True)
        if r.status_code in (401, 402, 403): NV['dead'] = True; return None   # cheie gresita / fara credite: nu mai incercam
        if r.status_code == 429: time.sleep(10 * (att + 1)); continue
        if r.status_code >= 500: time.sleep(4); continue
        return None
    return None

def pollinations_image(p, seed):
    """rezerva fara cheie: 1 cerere la 15 s (limita anonima), maxim 10 imagini pe rulare"""
    with LK:
        if PL['n'] >= 10 or PL['fail'] >= 2: return None   # dupa 2 esecuri la rand nu mai pierdem timp
        PL['n'] += 1; wait = PL['last'] + 16 - time.time()
        if wait > 0: time.sleep(wait)
        PL['last'] = time.time()
    try:
        r = requests.get('https://image.pollinations.ai/prompt/' + requests.utils.quote(p[:700]), params={'width': W, 'height': H, 'model': 'flux', 'nologo': 'true', 'seed': seed}, timeout=150)
        ai.CALLS['pollinations'] += 1
        if r.status_code == 200 and r.headers.get('content-type', '').startswith('image'):
            jb = _jpg(r.content)
            if jb: PL['fail'] = 0; return jb
        print('pollinations', r.status_code, flush=True)
    except requests.RequestException as e: print('pollinations retea:', type(e).__name__, flush=True)
    PL['fail'] += 1
    return None

def draw(shots, style, out, seed0=1, end=None):
    """scenele -> imagini in `out` (ill0.jpg ...) + ill.json. Scenele fara imagine se sar (timpul lor trece la imaginea dinainte).
    -> [{a, b, q, f}] in aceeasi scara de timp ca `at`; `b` = inceputul scenei urmatoare (ultima: `end`, sfarsitul clipului)"""
    os.makedirs(out, exist_ok=True); sty = STY.get(style, STY['toon'])[1]; shots = list(shots or [])
    def one(k):
        p = f"{shots[k]['q']}, {sty}{SUF}"; seed = (int(seed0) * 7919 + k * 104729) % 4294967295 or 1
        for fn in (nvidia_image, pollinations_image):
            try: jb = fn(p, seed)
            except Exception as e: print('imagine:', fn.__name__, repr(e)[:80], flush=True); jb = None
            if jb:
                f = f'ill{k}.jpg'; open(f'{out}/{f}', 'wb').write(jb); return {'a': round(float(shots[k]['at']), 2), 'q': shots[k]['q'], 'f': f}
        return None
    with ThreadPoolExecutor(3) as ex: got = [g for g in ex.map(one, range(len(shots))) if g]
    got.sort(key=lambda g: g['a'])
    if got and shots: got[0]['a'] = round(float(shots[0]['at']), 2)   # prima imagine acopera si inceputul, chiar daca scena 1 n-a reusit
    for g, nx in zip(got, got[1:] + [None]): g['b'] = round(nx['a'], 2) if nx else (round(float(end), 2) if end is not None else None)
    json.dump({'style': style, 'segs': got}, open(f'{out}/ill.json', 'w'), ensure_ascii=False)
    print(f'ilustratii: {len(got)}/{len(shots)} imagini ({style})', flush=True)
    return got
