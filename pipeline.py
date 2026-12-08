import os, re, sys, json, glob, time, subprocess as sp, requests, cv2, numpy as np
JF, CF, CK, OUT = sys.argv[1:5]
J = json.load(open(JF)); C = json.load(open(CF))
for v in (C.get('groq'), C.get('gemini'), C.get('nvidia')):
    if v: print('::add-mask::' + v)
URL = J['url']; N = int(J.get('clips', 5)); LO = int(J.get('min', 40)); HI = int(J.get('max', 60))
Q = 1080  # iesire fixa 1080x1920 (fara 720p); sursa se ia pana la 1440p ca sa nu fie mareala
OH = 1920; OW = 1080
SRCQ = 1440
SRC_H = {}
os.makedirs(OUT, exist_ok=True)
T0 = time.time(); TM = {}
def mark(k, t): TM[k] = round(time.time() - t)
import base64
JOB = os.path.basename(JF)[:-5]
def prog(p, t):
    print(f'[{p}%] {t}', flush=True)
    try:
        u = f"https://api.github.com/repos/{os.environ.get('OWNER')}/klipro-storage/contents/progress/{JOB}.json"; h = {'Authorization': 'Bearer ' + os.environ.get('STORAGE_TOKEN', '')}
        g = requests.get(u, headers=h, timeout=20); sha = g.json().get('sha') if g.ok else None
        requests.put(u, headers=h, json={'message': 'p', 'content': base64.b64encode(json.dumps({'pct': p, 'text': t}).encode()).decode(), 'sha': sha}, timeout=20)
    except Exception as e: print('prog', e)

def fail(code, msg=''):
    json.dump({'ok': False, 'code': code, 'msg': msg[-300:]}, open(OUT + '/result.json', 'w')); sys.exit(1)

CL = ['tv_samsung,visionos,web', 'android_vr', 'default,mweb']
def yt(a, cf=CK, cl=None):
    c = ['--cookies', cf] if os.environ.get('USE_COOKIES', '0') == '1' and os.path.exists(cf) and os.path.getsize(cf) > 20 else []
    ex = ['--extractor-args', 'youtube:player_client=' + cl] if cl else []
    return sp.run(['yt-dlp', '--js-runtimes', 'node', '--no-playlist', '--no-warnings', '-4'] + c + ex + a + [URL], capture_output=True, text=True)
def hok(f):
    try: return int(sp.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=height', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.strip() or 0) >= 1080
    except Exception: return False

# 1. audio -> mono mp3 chunks of 20 min (Groq limit 25 MB)
prog(3, 'Descarc audiul din YouTube'); T3 = time.time()
for cl in CL + [None]:
    p = yt(['-f', 'ba/b', '-o', 'a.%(ext)s'], CK, cl)
    if p.returncode == 0: break
if p.returncode: fail('cookies' if ('Sign in' in p.stderr or 'not a bot' in p.stderr) else 'download', p.stderr)
mark('descarcare_audio', T3)
sp.run(['ffmpeg', '-y', '-v', 'error', '-i', glob.glob('a.*')[0], '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'libmp3lame', '-b:a', '24k', '-f', 'segment', '-segment_time', '1200', 'c%03d.mp3'], check=True)

# 2. transcript with word timestamps (Groq Whisper, romana)
W = []; SG = []; CH = sorted(glob.glob('c*.mp3')); prog(15, 'Transcriu în română'); T1 = time.time()
for i, f in enumerate(CH):
    for _ in range(4):
        r = requests.post('https://api.groq.com/openai/v1/audio/transcriptions', headers={'Authorization': 'Bearer ' + C['groq']}, files={'file': open(f, 'rb')},
                          data=[('model', 'whisper-large-v3'), ('language', 'ro'), ('prompt', 'Ăă, deci, păi... ăăă, adică, mmm, na, eee, hai să vedem, ăă, nu știu.'), ('response_format', 'verbose_json'), ('timestamp_granularities[]', 'word'), ('timestamp_granularities[]', 'segment')], timeout=300)
        if r.status_code != 429: break
        time.sleep(30)
    if r.status_code != 200: fail('groq', r.text)
    prog(15 + int(20 * (i + 1) / len(CH)), f'Transcriu partea {i + 1}/{len(CH)}')
    W += [(w['word'].strip(), w['start'] + i * 1200, w['end'] + i * 1200) for w in r.json().get('words', [])]
    SG += [(x['start'] + i * 1200, x['end'] + i * 1200, x['text'].strip()) for x in r.json().get('segments', []) if x.get('text', '').strip()]
FILL = re.compile(r'^(?:ă+h*|e{2,}h*|î{2,}|m{2,}|hm+|mhm|uh+m?|um+|a{3,}|h+m+)$')
STUT = {'că', 'și', 'să', 'de', 'la', 'în', 'o', 'un', 'nu', 'se', 'ce', 'cu', 'pe', 'am', 'era', 'este', 'mai', 'dar', 'care', 'deci', 'adică', 'el', 'ea', 'sunt'}
def nrm(x): return re.sub(r'[^a-zăâîșț]', '', x.lower().replace('ş', 'ș').replace('ţ', 'ț'))
def is_fill(x): return bool(FILL.match(nrm(x)))
def clean_txt(t): return re.sub(r'\s+', ' ', ' '.join(x for x in t.split() if not is_fill(x))).strip()
SG = [(a, b, clean_txt(t)) for a, b, t in SG]; SG = [x for x in SG if x[2]]
if not W: fail('download', 'transcript gol')
mark('transcriere', T1)
T = '\n'.join(f'[{int(a)}] {t}' for a, b, t in SG) if SG else '\n'.join(f"[{int(W[i][1])}] " + ' '.join(x[0] for x in W[i:i + 14]) for i in range(0, len(W), 14))

# 3. AI in 3 pasi: candidati -> judecator -> hook-uri (Gemini + NVIDIA NIM optional)
def parse_json(t):
    t = t.strip(); i = [x for x in (t.find('['), t.find('{')) if x >= 0]; j = max(t.rfind(']'), t.rfind('}'))
    return json.loads(t[min(i):j + 1])
def gem_models():
    out = []
    try:
        r = requests.get('https://generativelanguage.googleapis.com/v1beta/models?pageSize=200', headers={'x-goog-api-key': C['gemini']}, timeout=30)
        for m in r.json().get('models', []):
            n = m['name'].split('/')[-1]
            if 'generateContent' in m.get('supportedGenerationMethods', []) and 'flash' in n and not any(x in n for x in ('image', 'tts', 'live', 'audio', 'embed', 'robotics')): out.append(n)
    except Exception as e: print('gemini models:', e, flush=True)
    def key(n): v = re.findall(r'\d+(?:\.\d+)?', n); return (float(v[0]) if v else 0, 'lite' not in n, 'preview' not in n and 'exp' not in n)
    out = sorted(set(out), key=key, reverse=True)[:4]
    return out + [x for x in os.environ.get('GM', 'gemini-3.8-flash,gemini-3.6-flash,gemini-3.5-flash-lite,gemini-2.5-flash').split(',') if x not in out]
def gemini(p):
    last = None
    for m in gem_models()[:6]:
        for _ in range(2):
            r = requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent', headers={'x-goog-api-key': C['gemini']},
                              json={'contents': [{'parts': [{'text': p}]}], 'generationConfig': {'responseMimeType': 'application/json'}}, timeout=300)
            if r.status_code == 200:
                try: return r.json()['candidates'][0]['content']['parts'][0]['text']
                except Exception as e: last = RuntimeError(f'gemini {m} raspuns gol'); break
            last = RuntimeError(f'gemini {m} {r.status_code} {r.text[:140]}')
            if r.status_code in (500, 503): time.sleep(5); continue
            break
    raise last or RuntimeError('gemini')
def groq_chat(p):
    last = None
    for m in ('llama-3.3-70b-versatile', 'openai/gpt-oss-120b'):
        for _ in range(3):
            r = requests.post('https://api.groq.com/openai/v1/chat/completions', headers={'Authorization': 'Bearer ' + C['groq']}, json={'model': m, 'messages': [{'role': 'user', 'content': p}], 'temperature': 0.5, 'max_tokens': 4096}, timeout=120)
            if r.status_code == 200:
                try: return r.json()['choices'][0]['message']['content']
                except Exception: last = RuntimeError(f'groq {m} raspuns gol'); break
            last = RuntimeError(f'groq {m} {r.status_code} {r.text[:100]}')
            if r.status_code == 429: time.sleep(12); continue
            break
    raise last or RuntimeError('groq')
def nim(p):
    h = {'Authorization': 'Bearer ' + C['nvidia']}
    ids = [m['id'] for m in requests.get('https://integrate.api.nvidia.com/v1/models', headers=h, timeout=30).json().get('data', [])]
    pref = sorted([i for i in ids if i.startswith('deepseek-ai/deepseek-v4-flash')], reverse=True) + sorted([i for i in ids if i.startswith('deepseek-ai/deepseek-v4-pro')], reverse=True) + [i for i in ('meta/llama-3.3-70b-instruct', 'openai/gpt-oss-120b') if i in ids]
    last = None
    for m in pref[:4]:
        for extra in ({'chat_template_kwargs': {'thinking': False}}, {}):
            r = requests.post('https://integrate.api.nvidia.com/v1/chat/completions', headers=h, json={'model': m, 'messages': [{'role': 'user', 'content': p}], 'temperature': 0.5, 'max_tokens': 8192, **extra}, timeout=150)
            if r.status_code == 200:
                try: return r.json()['choices'][0]['message']['content']
                except Exception as e: last = e; break
            last = RuntimeError(f'nim {m} {r.status_code}')
            if r.status_code == 429: time.sleep(10)
            if r.status_code not in (400, 422): break
    raise last or RuntimeError('nim')
DEAD = set()
def llm(p, order):
    errs = []
    for k in order:
        if not C.get(k) or k in DEAD: continue
        try: return parse_json({'nvidia': nim, 'groq': groq_chat}.get(k, gemini)(p))
        except Exception as e: errs.append(f'{k}: {str(e)[:90]}'); DEAD.add(k); print('llm', errs[-1], flush=True)
    raise RuntimeError('; '.join(errs) or 'nicio cheie AI')
def excerpt(c, n=900):
    t = ' '.join(x[2] for x in SG if x[0] >= c['start'] - 0.5 and x[1] <= c['end'] + 0.5) or ' '.join(w[0] for w in W if c['start'] <= w[1] <= c['end'])
    return t[:n]
N2 = min(max(N + 3, int(N * 1.8)), 16)
prog(36, 'AI alege candidatele (1/3)'); T2 = time.time()
def cprompt(n, tr): return f"""Ești editor expert de shorts (TikTok, Reels, YouTube Shorts) pentru conținut românesc. Mai jos e transcriptul, cu timp în secunde [t].
Alege cele mai bune {n} momente CANDIDATE (le vom nota după). Fiecare: între {LO} și {HI} secunde, începe la începutul unei replici [t] și se termină la sfârșitul unei replici (nu tăia în mijlocul ideii).
Un clip bun are un MINI-ARC complet: HOOK în primele 3 secunde (afirmație tăioasă, întrebare, conflict, cifră sau poveste începută in medias res), apoi dezvoltare cu miză, apoi FINAL clar (concluzie, punchline sau întorsătură) care te face să reiei clipul.
Criterii: 1) începe direct cu ideea, NU cu „salut\", „deci\", „ok\", „și\", „păi\", răspuns scurt de confirmare sau context lipsă („el\", „asta\" fără să știi la ce se referă); 2) are sens complet singur, fără să fi văzut restul episodului; 3) valoare reală: răspunde la o întrebare, rezolvă o problemă, dă o opinie tăioasă, o poveste, o cifră concretă sau un moment amuzant sau emoționant; 4) energie: vorbit viu, nu monoton; 5) hook-ul trebuie să reflecte ce se spune cu adevărat în clip (fără păcăleală).
EVITĂ: introduceri, reclame, „abonați-vă\", mulțumiri și încheieri de episod, digresiuni, pauze lungi, momente fără energie, clipuri care repetă același subiect.
Reguli de campanie (clipul NU are voie să le încalce): {J.get('rules') or 'nu există'}
Răspunde DOAR cu JSON: [{{"start":sec,"end":sec,"hook":"max 8 cuvinte, română CU diacritice","desc":"descriere de postare, 1-2 propoziții + 3-5 hashtaguri","reason":"scurt","score":1-10,"violates":true/false,"emph":[max 3 secunde absolute ale replicilor cele mai puternice],"keys":[max 10 cuvinte cheie din clip, exact cum apar în transcript: doar cuvintele care poartă sensul (cifre, nume, termeni tari, negații puternice), niciodată cuvinte de legătură]}}]
Transcript:
{tr}"""
def gen_cands():
    # episoade lungi: ferestre cu suprapunere, ca sa nu alegem doar din inceput/sfarsit
    tot = W[-1][2]; ch = float(J.get('chunk_s', 1500))
    if tot <= ch * 1.8:
        return llm(cprompt(N2, T), ('gemini', 'nvidia'))
    k = int(np.ceil(tot / ch)); ov = min(60.0, ch / 10); out = []; per = int(np.ceil(N2 / k)) + 1
    print(f'episod lung ({tot / 60:.0f} min): {k} ferestre', flush=True)
    for j in range(k):
        a_, b_ = j * ch - (ov if j else 0), (j + 1) * ch + ov
        tr = '\n'.join(f'[{int(x[0])}] {x[2]}' for x in SG if a_ <= x[0] < b_) if SG else '\n'.join(f"[{int(W[i][1])}] " + ' '.join(x[0] for x in W[i:i + 14]) for i in range(0, len(W), 14) if a_ <= W[i][1] < b_)
        if not tr.strip(): continue
        try: out += llm(cprompt(per, tr), ('gemini', 'nvidia'))
        except Exception as e: print('fereastra', j, 'esuata:', e, flush=True)
        time.sleep(2)
    if not out: raise RuntimeError('toate ferestrele au esuat')
    return out
try: L = gen_cands()
except Exception as e1:
    print('Gemini/NIM au esuat, trec pe Groq pe ferestre:', e1, flush=True); L = []; wins = []; cur = []
    for a_, b_, t_ in SG or [(w[1], w[2], w[0]) for w in W]:
        if cur and a_ - cur[0][0] > 480: wins.append(cur); cur = []
        cur.append((a_, b_, t_))
    if cur: wins.append(cur)
    for k_, wn in enumerate(wins):
        try: L += llm(cprompt(3, '\n'.join(f'[{int(a_)}] {t_}' for a_, b_, t_ in wn)), ('groq',))
        except Exception as e2: print('fereastra', k_, 'esuata:', e2, flush=True)
        time.sleep(4)
    if not L: fail('gemini', str(e1))
ws = [x[0] for x in SG] or [w[1] for w in W]; we = [x[1] for x in SG] or [w[2] for w in W]; cands = []
for c in sorted([x for x in L if isinstance(x, dict) and isinstance(x.get('start'), (int, float)) and isinstance(x.get('end'), (int, float))], key=lambda c: -float(c.get('score') or 0)):
    if c.get('violates'): continue
    s = min(ws, key=lambda x: abs(x - c['start'])); e = min(min(we, key=lambda x: abs(x - c['end'])), s + HI)
    if e - s < LO - 5: continue
    cands.append({**c, 'start': s, 'end': e})
cands = cands[:N2]
# --- limite curate: scoate replici scurte de confirmare de la inceput / sfarsit
OPW = {'și', 'dar', 'deci', 'păi', 'ok', 'bun', 'da', 'exact', 'aha', 'mhm', 'sigur', 'corect', 'bine', 'hai', 'nu', 'salut', 'așa', 'mersi', 'mulțumesc', 'ei'}
def refine_bounds(c):
    sg = [x for x in SG if x[0] >= c['start'] - 0.3 and x[1] <= c['end'] + 0.3]
    weak = lambda x: len(x[2].split()) <= 5 and x[1] - x[0] <= 2.6 and nrm(x[2].split()[0]) in OPW
    n0 = 0
    while len(sg) > 2 and n0 < 2 and weak(sg[0]) and sg[-1][1] - sg[1][0] >= LO - 5: sg = sg[1:]; n0 += 1
    n1 = 0
    while len(sg) > 2 and n1 < 2 and weak(sg[-1]) and sg[-2][1] - sg[0][0] >= LO - 5: sg = sg[:-1]; n1 += 1
    if n0 or n1: c['start'], c['end'] = sg[0][0], sg[-1][1]; c['trim'] = (n0, n1)
for c in cands:
    try: refine_bounds(c)
    except Exception as e: print('limite:', e, flush=True)
# --- semnale locale: ritm de vorbire, liniste, dinamica vocii (relativ la celelalte candidate)
def loud10(f):
    raw = sp.run(['ffmpeg', '-v', 'error', '-i', f, '-vn', '-ac', '1', '-ar', '4000', '-f', 's16le', '-'], capture_output=True).stdout
    x = np.frombuffer(raw[:len(raw) // 2 * 2], np.int16).astype(np.float32); n = len(x) // 400
    return 20 * np.log10(np.sqrt((x[:n * 400].reshape(n, 400) ** 2).mean(1)) + 1.0)
try: AL = loud10(glob.glob('a.*')[0])
except Exception as e: AL = None; print('semnale audio indisponibile:', e, flush=True)
def local_feats(c):
    d = max(1.0, c['end'] - c['start']); nw = sum(1 for w in W if c['start'] <= w[1] < c['end'] and not is_fill(w[0]))
    f = {'wps': nw / d, 'dead': 0.0, 'dyn': 0.0}
    if AL is not None and len(AL) > 20:
        sl = np.percentile(AL, 75); q = AL[int(c['start'] * 10):int(c['end'] * 10)]
        if len(q) > 10:
            f['dead'] = float((q < sl - 20).mean()); v = q[q >= sl - 20]
            if len(v) > 10: f['dyn'] = float(np.percentile(v, 90) - np.percentile(v, 50))
    return f
def pct(vals, v): return sum(1 for x in vals if x < v) / max(1, len(vals) - 1) if len(vals) > 1 else 0.5
try:
    for c in cands: c['lf'] = local_feats(c)
    for c in cands:
        ws_ = [x['lf']['wps'] for x in cands]; dy_ = [x['lf']['dyn'] for x in cands]; f = c['lf']
        adj = (pct(ws_, f['wps']) - 0.5) * 0.8 + ((pct(dy_, f['dyn']) - 0.5) * 0.8 if AL is not None else 0) - (0.8 if f['dead'] > 0.25 else 0) - (0.6 if f['wps'] < 1.6 else 0)
        c['adj'] = max(-1.5, min(1.0, adj))
except Exception as e: print('semnale locale esuate:', e, flush=True)
if len(cands) > N:
    prog(41, 'AI judecă candidatele (2/3)')
    PJ = f"""Ești judecător strict de shorts virale (TikTok, Reels, YouTube Shorts). Primești {len(cands)} clipuri candidate dintr-un podcast românesc.
Reguli de campanie: {J.get('rules') or 'nu există'}
Notează FIECARE candidat de la 1 la 10 (9-10 doar pentru momente excepționale; folosește toată scala, nu da 7-8 la toate) pe 5 criterii: hook (primele 3 secunde prind atenția, nu începe cu introduceri sau confirmări), flow (ideea curge logic și are final satisfăcător, nu e tăiată), value (răspunde la ceva, dă opinie, poveste, cifră sau amuzament real), emotion (emoție, surpriză, umor sau controversă), standalone (are sens complet fără restul episodului). Adaugă topic (2-4 cuvinte) ca să nu alegem două clipuri pe același subiect. violates=true dacă încalcă regulile campaniei sau conține ceva nepotrivit.
Răspunde DOAR cu JSON: [{{"id":0,"hook":7,"flow":8,"value":6,"emotion":7,"standalone":8,"topic":"...","violates":false,"why":"max 12 cuvinte"}}]
Candidate:
""" + '\n'.join(f"[{i}] ({c['end'] - c['start']:.0f}s) {excerpt(c)}" for i, c in enumerate(cands))
    try:
        for x in llm(PJ, ('nvidia', 'gemini', 'groq')):
            if isinstance(x, dict) and 0 <= int(x.get('id', -1)) < len(cands):
                c = cands[int(x['id'])]; g = lambda k: float(x.get(k) or 0)
                sub = {k: g(k) for k in ('hook', 'flow', 'value', 'emotion', 'standalone')}
                c['sub'] = sub; c['jscore'] = (0.30 * sub['hook'] + 0.20 * sub['flow'] + 0.20 * sub['value'] + 0.20 * sub['emotion'] + 0.10 * sub['standalone']) if all(sub.values()) else float(x.get('score') or 0)
                c['topic'] = str(x.get('topic', '')); c['why'] = x.get('why', ''); c['violates'] = bool(x.get('violates')) or c.get('violates', False)
    except Exception as e: print('judecator esuat:', e, flush=True)
cands = [c for c in cands if not c.get('violates')]
for c in cands: c['final'] = float(c.get('jscore', c.get('score') or 0)) + c.get('adj', 0)
cl = []; seen = []
tw = lambda t: {w_ for w_ in nrm(t).split() if len(w_) > 3} if t else set()
while cands and len(cl) < N:
    def eff(c):
        pen = 0.0; a_ = set(re.findall(r'[a-zăâîșț]{4,}', c.get('topic', '').lower()))
        for t_ in seen:
            if a_ and t_ and len(a_ & t_) / len(a_ | t_) >= 0.5: pen = 1.5
        return c['final'] - pen
    c = max(cands, key=eff); cands.remove(c)
    if any(c['start'] < b['end'] + 8 and c['end'] > b['start'] - 8 for b in cl): continue
    cl.append(c); seen.append(set(re.findall(r'[a-zăâîșț]{4,}', c.get('topic', '').lower())))
for c in cl: print(f"moment {c['start']:.0f}-{c['end']:.0f}s final={c['final']:.1f} (llm={c.get('jscore', c.get('score'))}, local={c.get('adj', 0):+.1f}) {c.get('sub', '')} trim={c.get('trim', '-')} lf={ {k: round(v, 2) for k, v in c.get('lf', {}).items()} }", flush=True)
if not cl: fail('nomoments')
# --- tăiere finală: clipul începe la hook-ul real și se termină la payoff (fără încălzire, fără coadă)
TERM = re.compile(r'[.?!…]["”»)]*\s*$')
def seg_of(c): return [x for x in SG if x[0] >= c['start'] - 0.3 and x[1] <= c['end'] + 0.3]
def tighten(cl):
    if not SG: return
    MIN = max(15.0, LO * 0.6); blocks = []
    for i, c in enumerate(cl):
        c['_sg'] = seg_of(c)
        pre = [x for x in SG if c['start'] - 12 <= x[0] < c['start'] - 0.3][-2:]
        blocks.append(f"CLIP {i} ({c['end'] - c['start']:.0f}s)\n" + '\n'.join(f"[{j}] ({x[0]:.0f}-{x[1]:.0f}s) {clean_txt(x[2])}" for j, x in enumerate(c['_sg'])) + ('\n(context dinainte, NU face parte din clip: ' + ' / '.join(clean_txt(x[2]) for x in pre) + ')' if pre else ''))
    PT = f"""Ești editor de shorts. Pentru fiecare clip de mai jos, replicile sunt numerotate [j]. Alege:
- first = replica de la care trebuie să înceapă clipul: cea care conține HOOK-ul real (afirmația tăioasă, întrebarea, cifra, conflictul). Sari peste încălzire, context lent, introduceri, confirmări și replici care nu se înțeleg fără ce a fost înainte („el\", „asta\", „și atunci\"). Dacă replica 0 e deja hook, first=0.
- last = replica la care se termină clipul: cea care încheie ideea cu payoff, concluzie sau punchline. Taie coada slabă (mulțumiri, repetări, digresiuni, replici lăsate neterminate).
Nu scoate mai mult decât e nevoie: clipul trebuie să rămână cu sens complet și de cel puțin {MIN:.0f} secunde. Nu inventa replici.
Reguli de campanie: {J.get('rules') or 'nu există'}
Răspunde DOAR cu JSON: [{{"id":0,"first":0,"last":5,"why":"max 10 cuvinte"}}]
""" + '\n\n'.join(blocks)
    try: R = llm(PT, ('nvidia', 'gemini', 'groq'))
    except Exception as e: print('tăiere finală: AI indisponibil:', e, flush=True); R = []
    for x in R:
        try:
            c = cl[int(x['id'])]; sg = c['_sg']; n = len(sg)
            if n < 2: continue
            a = max(0, min(int(x.get('first', 0)), n - 1)); b = max(0, min(int(x.get('last', n - 1)), n - 1))
            if b < a: continue
            c['_ai'] = (a, b)
        except Exception: continue
    for c in cl:
        sg = c.pop('_sg', None)
        if not sg or len(sg) < 2: continue
        a, b = c.pop('_ai', (0, len(sg) - 1))
        # final pe sfârșit de propoziție: dacă ultima replică e lăsată în aer, urcă cel mult o replică
        if not TERM.search(sg[b][2].strip()) and b > a and TERM.search(sg[b - 1][2].strip()): b -= 1
        d = sg[b][1] - sg[a][0]
        while d < MIN and (a > 0 or b < len(sg) - 1):
            if b < len(sg) - 1: b += 1
            else: a -= 1
            d = sg[b][1] - sg[a][0]
        if a == 0 and b == len(sg) - 1: continue
        c['start'], c['end'] = sg[a][0], sg[b][1]; c['cut'] = (a, len(sg) - 1 - b)
try: tighten(cl)
except Exception as e: print('tăiere finală eșuată:', e, flush=True)
for c in cl: print(f"tăiat clip {c['start']:.1f}-{c['end']:.1f}s ({c['end'] - c['start']:.0f}s) cut={c.get('cut', '-')}", flush=True)
HSD = {'auto': 'alege formula cea mai potrivită pentru fiecare clip', 'intrebare': 'întrebare care provoacă curiozitate', 'soc': 'afirmație șocantă sau contra-intuitivă', 'citat': 'cea mai tare replică din clip, citată exact', 'poveste': 'început in medias res, ca o poveste'}
prog(44, 'AI scrie hook-urile (3/3)')
PH = f"""Ești copywriter pentru shorts românești. Pentru fiecare clip scrie hook-ul afișat pe ecran în primele 3 secunde și descrierea postării.
Stil cerut pentru hook: {HSD.get(J.get('hookstyle'), HSD['auto'])}.
Reguli hook: maxim 7 cuvinte, română cu diacritice corecte, specific (nume, cifre, situații concrete din clip), adevărat față de ce se spune în clip (fără clickbait mincinos), fără emoji, fără formule goale ca „Nu o să-ți vină să crezi". Formule bune: întrebare cu curiozitate, afirmație contra-intuitivă, replica cea mai tare citată exact, început in medias res. Scrie 3 variante și alege-o pe cea mai bună ca hook.
Descriere: 1-2 propoziții + 3-5 hashtaguri românești relevante.
Răspunde DOAR cu JSON: [{{"id":0,"hook":"...","alts":["...","..."],"desc":"..."}}]
Clipuri:
""" + '\n'.join(f"[{i}] {excerpt(c, 700)}" for i, c in enumerate(cl))
try:
    for x in llm(PH, ('nvidia', 'gemini', 'groq')):
        if isinstance(x, dict) and 0 <= int(x.get('id', -1)) < len(cl):
            c = cl[int(x['id'])]
            if x.get('hook'): c['hook'] = str(x['hook'])
            if x.get('desc'): c['desc'] = str(x['desc'])
            c['alts'] = [a for a in x.get('alts', []) if isinstance(a, str)][:3]
except Exception as e: print('hook esuat:', e, flush=True)
mark('selectie_ai', T2)
prog(45, f'{len(cl)} momente alese, încep randarea')

# 4. subtitrari + hook (ASS)
FONTS = {'impl': ('Montserrat', -1, 1.0), 'montserrat': ('Montserrat', -1, 1.0), 'poppins': ('Poppins', -1, 1.0), 'anton': ('Anton', 0, 1.1), 'bebas': ('Bebas Neue', 0, 1.3), 'bangers': ('Bangers', 0, 1.15), 'archivo': ('Archivo Black', 0, 0.95)}
def get_fonts():
    os.makedirs('fonts', exist_ok=True)
    for p in ('anton/Anton-Regular.ttf', 'bebasneue/BebasNeue-Regular.ttf', 'bangers/Bangers-Regular.ttf', 'archivoblack/ArchivoBlack-Regular.ttf', 'poppins/Poppins-Bold.ttf'):
        f = 'fonts/' + p.split('/')[1]
        if os.path.exists(f) and os.path.getsize(f) > 1000: continue
        try: open(f, 'wb').write(requests.get('https://raw.githubusercontent.com/google/fonts/main/ofl/' + p, timeout=20).content)
        except Exception as e: print('font esuat', p, e, flush=True)
get_fonts()
# sz = marime de baza, mw = cuvinte pe rand (implicit), up = MAJUSCULE implicit
CAPS = {
    'karaoke': dict(sz=62, mw=3, up=1), 'evid': dict(sz=62, mw=3, up=1), 'word': dict(sz=120, mw=1, up=1),
    'clasic': dict(sz=64, mw=3, up=1), 'colorat': dict(sz=64, mw=3, up=1), 'neon': dict(sz=64, mw=3, up=1),
    'cutie': dict(sz=60, mw=3, up=1), 'simplu': dict(sz=62, mw=1, up=0), 'fara': dict(sz=62, mw=3, up=0),
}
CAPN = {'hormozi': 'evid', 'pop': 'word', 'minimal': 'simplu'}
def bgr(h, dflt='FFE600'):
    h = (h or '').lstrip('#')
    if not re.fullmatch(r'[0-9a-fA-F]{6}', h): h = dflt
    return f'&H00{h[4:6]}{h[2:4]}{h[0:2]}&'.upper().replace('&H', '&H', 1)
def cfg():
    cap = CAPN.get(J.get('cap'), J.get('cap')); cap = cap if cap in CAPS else 'clasic'
    st = dict(CAPS[cap]); st['name'] = cap
    fn, bold, fk = FONTS.get(J.get('font'), FONTS['impl'])
    st['font'] = fn; st['b'] = bold
    st['sz'] = int(st['sz'] * {'mic': .85, 'mare': 1.25}.get(J.get('size'), 1.0) * fk)
    try: st['mw'] = max(1, min(5, int(J.get('wpl') or st['mw'])))
    except Exception: pass
    st['col'] = bgr(J.get('color'))
    lit = J.get('lit'); st['maj'] = True if lit == 'maj' else (False if lit == 'norm' else bool(st['up']))
    pos = J.get('pos'); st['an'], st['mv'] = {'sus': (8, 520), 'mijloc': (5, 0)}.get(pos, (2, 640))
    return st
def hdr(st):
    c = st['col']; n = st['name']; sz = st['sz']
    bs, ol, sh, oc, pr = 1, 6, 0, '&H00000000&', '&H00FFFFFF&'
    if n == 'simplu': ol, sh = 0, 3
    elif n == 'cutie': bs, ol, oc = 3, 14, '&H00000000&'
    elif n == 'neon': ol, oc = 2, c
    elif n == 'word': pr = c
    elif n == 'colorat': pr = c
    hd = J.get('hookd', 'cutie'); hf = FONTS.get(J.get('font'), FONTS['impl'])
    hbox = '&H002E1DE1'
    S = lambda *a: 'Style: ' + ','.join(str(x) for x in a) + '\n'
    return ('[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n'
            + S('S', st['font'], sz, pr, pr, oc, '&H96000000', st['b'], 0, 0, 0, 100, 100, 0, 0, bs, ol, sh, st['an'], 150, 150, st['mv'], 1)
            + S('B', st['font'], sz, '&H00FFFFFF&', '&H00FFFFFF&', c, '&H00000000', st['b'], 0, 0, 0, 100, 100, 0, 0, 3, 12, 0, st['an'], 150, 150, st['mv'], 1)
            + S('H', hf[0], int(58 * hf[2]), '&H00FFFFFF', '&H00FFFFFF', hbox, '&H00000000', hf[1], 0, 0, 0, 100, 100, 0, 0, 3, 16, 0, 8, 120, 120, 300, 1)
            + S('G', hf[0], int(76 * hf[2]), '&H00FFFFFF' if hd == 'neon' else c, '&H00FFFFFF', '&H00000000' if hd != 'neon' else c, '&H00000000', hf[1], 0, 0, 0, 100, 100, 0, 0, 1, 8 if hd != 'neon' else 3, 0, 8, 100, 100, 300, 1)
            + '[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n')
def tm(t): return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"
def ass(c, CW, d, splits=()):
    st = cfg(); n = st['name']; col = '&H' + st['col'][4:]; fx = J.get('fx', True); s = hdr(st)
    ks = {k.lower().strip('.,!?;:"') for k in c.get('keys', []) if isinstance(k, str)}
    tx = lambda x: x.upper() if st['maj'] else x
    kwon = bool(J.get('kw', True)) and fx and n in ('evid', 'clasic', 'cutie')
    kc = lambda x: ('{\\c' + col + '}' + tx(x) + '{\\r}') if (kwon and x.lower().strip('.,!?;:"') in ks) else tx(x)
    pt = lambda ts: '{\\an5\\pos(540,960)}' if any(a <= ts < b for a, b in splits) else ''
    POP = '\\fscx118\\fscy118\\t(0,140,\\fscx100\\fscy100)'
    if J.get('hook', True) and c.get('hook'):
        h = c['hook'].upper(); hd = J.get('hookd', 'cutie'); a = '{\\fad(120,300)\\move(540,345,540,300,0,260)\\fscx55\\fscy55\\t(0,200,\\fscx112\\fscy112)\\t(200,360,\\fscx100\\fscy100)}'
        if any(p_ <= 0.2 < q_ for p_, q_ in splits): a = '{\\an2\\pos(540,900)\\fad(120,300)\\fscx55\\fscy55\\t(0,200,\\fscx112\\fscy112)\\t(200,360,\\fscx100\\fscy100)}'  # split: hook deasupra cusaturii, nu peste fata de sus
        if hd == 'neon': s += f"Dialogue: 0,{tm(0)},{tm(3.4)},G,,0,0,0,,{a[:-1]}\\1a&HFF&\\3c{col}\\bord10\\blur10}}{h}\n"
        s += f"Dialogue: 1,{tm(0)},{tm(3.4)},{'H' if hd == 'cutie' else 'G'},,0,0,0,,{a}{h}\n"
    if fx: s += f"Dialogue: 2,{tm(0)},{tm(d)},S,,0,0,0,,{{\\an7\\pos(0,1906)\\bord0\\shad0\\1c&H002E1DE1&\\fscx1\\p1\\t(0,{int(d * 1000)},\\fscx100)}}m 0 0 l 1080 0 l 1080 8 l 0 8\n"
    if not J.get('subs', True) or n == 'fara': return s
    G_, cur = [], []
    for x in CW:
        if cur and (len(cur) >= st['mw'] or sum(len(z[0]) for z in cur) + len(x[0]) > 24): G_.append(cur); cur = []
        cur.append(x)
    if cur: G_.append(cur)
    for G in G_:
        for k, w in enumerate(G):
            b = G[k + 1][1] if k + 1 < len(G) else w[2]; head = f"{tm(w[1])},{tm(b)}"
            if n == 'word': s += f"Dialogue: 1,{head},S,,0,0,0,,{pt(w[1])}{{\\an5\\pos(540,960)\\fscx80\\fscy80\\t(0,110,\\fscx108\\fscy108)\\t(110,200,\\fscx100\\fscy100)}}{tx(w[0])}\n"; continue
            plain = ' '.join(kc(x[0]) for x in G)
            if n == 'karaoke': t = ' '.join(('{\\c' + col + POP + '}' + tx(x[0]) + '{\\r}') if j == k else tx(x[0]) for j, x in enumerate(G))
            elif n == 'evid':
                s += f"Dialogue: 0,{head},B,,0,0,0,,{pt(w[1])}" + ' '.join(('{\\alpha&H00&}' if j == k else '{\\alpha&HFF&}') + tx(x[0]) for j, x in enumerate(G)) + '\n'
                t = plain
            elif n == 'neon':
                s += f"Dialogue: 0,{head},S,,0,0,0,,{pt(w[1])}{{\\1a&HFF&\\3c{col}\\bord10\\blur10}}{plain}\n"; t = plain
            elif n == 'clasic': t = plain
            else: t = plain
            s += f"Dialogue: 1,{head},S,,0,0,0,,{pt(w[1])}{t}\n"
    return s

# --- taieturi pe liniste reala (energie audio), scene, layout pe scene, tracking
GAP = 0.40
def load_env(f):
    raw = sp.run(['ffmpeg', '-v', 'error', '-i', f, '-vn', '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True).stdout
    if len(raw) < 3200: return None
    x = np.frombuffer(raw[:len(raw) // 2 * 2], np.int16).astype(np.float32); n = len(x) // 160
    return 20 * np.log10(np.sqrt((x[:n * 160].reshape(n, 160) ** 2).mean(1)) + 1.0)
def quiet(E, t, lo, hi):
    if E is None: return t
    i0 = max(0, int(round((t - lo) * 100))); i1 = min(len(E), int(round((t + hi) * 100)) + 1)
    if i1 <= i0: return t
    q = E[i0:i1]; idx = np.where(q <= q.min() + 2.0)[0]
    return (i0 + idx[np.argmin(np.abs((i0 + idx) / 100 - t))]) / 100
def drops(ws0):
    # cuvinte de scos din audio: ezitari (ăă, eee, mmm) si bâlbâieli (o functie repetata imediat: "că că")
    ws = []; fl = []; pend = None
    for i, w in enumerate(ws0):
        nx = ws0[i + 1] if i + 1 < len(ws0) else None
        bad = is_fill(w[0]) or (nx is not None and nrm(w[0]) in STUT and nrm(w[0]) == nrm(nx[0]) and nx[1] - w[2] < 0.5)
        if bad: pend = (pend[0] if pend else w[1], w[2]); continue
        ws.append(w); fl.append(pend); pend = None
    return ws, fl
# marje (inainte de cuvant / dupa cuvant, domeniu de cautare in liniste) pe tip de tăietură
MG_S = {'first': (0.22, 0.10, 0.08), 'gap': (0.14, 0.07, 0.07), 'fill': (0.05, 0.03, 0.03)}
MG_E = {'last': (0.30, 0.12, 0.20), 'gap': (0.10, 0.07, 0.07), 'fill': (0.05, 0.03, 0.03)}
def keeps(t0, t1, s0, fps, E):
    ws0 = [w for w in W if w[1] >= t0 - 0.15 and w[2] <= t1 + 0.2] or [('', t0, t1)]
    ws, fl = drops(ws0) if J.get('cuts', True) else (ws0, [None] * len(ws0))
    if not ws: ws, fl = ws0, [None] * len(ws0)
    segs = []; a = ws[0][1]; at = 'first'
    for k in range(1, len(ws)):
        p, q = ws[k - 1], ws[k]; fo = fl[k]
        kind = 'fill' if (fo and fo[1] - fo[0] >= 0.18) else ('gap' if q[1] - p[2] > GAP else None)
        if kind and J.get('cuts', True): segs.append([a, p[2], at, kind]); a = q[1]; at = kind
    segs.append([a, ws[-1][2], at, 'last']); out = []
    for (a, b, ta, tb) in segs:
        ms, ml, mh = MG_S[ta]; me, el, eh = MG_E[tb]
        af = quiet(E, a - s0 - ms, ml, mh) if E is not None else a - s0 - ms
        bf = quiet(E, b - s0 + me, el, eh) if E is not None else b - s0 + me
        if out and af < out[-1][1] + (0.0 if ta == 'fill' else 0.06): out[-1][1] = max(bf, out[-1][1])
        else: out.append([af, bf])
    sn = lambda t: round(t * fps) / fps
    return [(max(0, sn(x)), sn(y)) for x, y in out if sn(y) - sn(x) >= 2 / fps]
def beats(CW, S0, D):
    B = sorted({0.0, *S0, D}); out = [B[0]]
    for nx in B[1:]:
        while nx - out[-1] > 4.2:
            tgt = out[-1] + 3.3; cand = [x[1] for x in CW if out[-1] + 2.3 <= x[1] <= out[-1] + 4.2]
            out.append(min(cand, key=lambda z: abs(z - tgt)) if cand else tgt)
        out.append(nx)
    return out
def tmap(K):
    st = []; c = 0
    for a, b in K: st.append(c); c += b - a
    def m(t):
        for (a, b), s in zip(K, st):
            if a - 1e-6 <= t <= b + 1e-6: return s + t - a
    return m, c, st
def xexpr(pts, X0):
    if not pts: return X0
    X = f'{pts[-1][1]:.1f}'
    for (ta, xa), (tb, xb) in reversed(list(zip(pts, pts[1:]))):
        if tb - ta > 1e-3: X = f'if(lt(t,{tb:.3f}),{xa:.1f}+({xb - xa:.1f})*(t-{ta:.3f})/{tb - ta:.3f},{X})'
    return f'if(lt(t,{pts[0][0]:.3f}),{pts[0][1]:.1f},{X})'
def fill_faces(out):
    """o fata vazuta in cadrul dinainte SI in cel de dupa, dar ratata la mijloc, se pune la loc (detectorul clipeste); nu inventeaza fete la taieturi"""
    def near(p, q): return abs(p[0] - q[0]) < 0.6 * max(p[2], q[2]) and abs(p[1] - q[1]) < 0.6 * max(p[3], q[3])
    res = []
    for k, fl in enumerate(out):
        cur = list(fl)
        if 0 < k < len(out) - 1:
            for p in out[k - 1]:
                m = next((q for q in out[k + 1] if near(p, q)), None)
                if m is not None and not any(near(p, c) for c in cur): cur.append(tuple((a + b) / 2 for a, b in zip(p, m)))
        res.append(sorted(cur))
    return res
def persons(im, w, h, sw, sh):
    """YOLOX nano (clasa 'person'), intrare 416: intoarce casete (x, y, lat, inalt, scor) in coordonatele sursei"""
    if PNET is None: return []
    S = 416; r = min(S / sh, S / sw); nh, nw = int(sh * r), int(sw * r)
    pad = np.full((S, S, 3), 114, np.uint8); pad[:nh, :nw] = cv2.resize(im, (nw, nh))
    PNET.setInput(pad.astype(np.float32).transpose(2, 0, 1)[None]); o = PNET.forward()[0]
    gs = []; ss = []
    for st in (8, 16, 32):
        n = S // st; xv, yv = np.meshgrid(np.arange(n), np.arange(n)); gs.append(np.stack((xv, yv), 2).reshape(-1, 2)); ss.append(np.full((n * n, 1), st))
    g = np.concatenate(gs); st = np.concatenate(ss)
    if len(g) != len(o): return []
    xy = (o[:, :2] + g) * st; wh = np.exp(np.clip(o[:, 2:4], -10, 6)) * st; sc = o[:, 4] * o[:, 5]; k = sc > 0.35
    if not k.any(): return []
    bx = np.concatenate([xy[k] - wh[k] / 2, wh[k]], 1) / r; s_ = sc[k]
    idx = cv2.dnn.NMSBoxes(bx.tolist(), s_.tolist(), 0.35, 0.45)
    return [(float(bx[i][0] * w / sw), float(bx[i][1] * h / sh), float(bx[i][2] * w / sw), float(bx[i][3] * h / sh), float(s_[i])) for i in np.array(idx).flatten()]
def heads_from(faces, pers, w, h):
    """capuri = fete detectate + (pentru oamenii mari fara fata detectata) un cap estimat din casuta corpului. (cx, cy, lat, inalt, apropiere)"""
    out = [(q[0], q[1], q[2], q[3], q[2] / w) for q in faces]
    for (x, y, bw, bh, sc) in pers:
        if bh < 0.30 * h or sc < 0.40: continue
        if any(x - 0.1 * bw <= q[0] <= x + 1.1 * bw and y - 0.1 * bh <= q[1] <= y + 0.7 * bh for q in faces): continue
        fw = 0.18 * bh; out.append((x + bw / 2, y + 0.12 * bh, fw, 1.25 * fw, 0.18 * bh / h))
    return out
def faces_for(f, a0, dur, w, h):
    sw = 640 if w / h >= 1.3 else 480; sh = int(h * sw / w) // 2 * 2  # cadre largi: fetele sunt mici, deci rezolutie mai mare
    raw = sp.run(['ffmpeg', '-v', 'error', '-ss', str(a0), '-t', str(dur), '-i', f, '-vf', f'fps=3,scale={sw}:{sh}', '-pix_fmt', 'bgr24', '-f', 'rawvideo', '-'], capture_output=True).stdout
    fs = sw * sh * 3; n = len(raw) // fs
    det = cv2.FaceDetectorYN.create(YU, '', (sw, sh), 0.5, 0.3, 5000) if YU else cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    nof = (not YU) and det.empty()
    out = []; wide = w / h >= 1.3
    for k in range(n):
        im = np.frombuffer(raw, np.uint8, fs, k * fs).reshape(sh, sw, 3); r = []
        if not nof:
            if YU: r = det.detect(im)[1]; r = [] if r is None else r
            else: r = det.detectMultiScale(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), 1.15, 4, minSize=(16, 16))
        fc = sorted(((q[0] + q[2] / 2) * w / sw, (q[1] + q[3] / 2) * h / sh, q[2] * w / sw, q[3] * h / sh) for q in r if q[2] * w / sw >= 0.03 * w)
        try: pr = persons(im, w, h, sw, sh) if (wide and PNET is not None) else []
        except Exception as e: pr = []
        out.append(sorted(heads_from(fc, pr, w, h)))
    return fill_faces(out)
def shots(f, a0, dur):
    try:
        r = sp.run(['ffmpeg', '-v', 'info', '-ss', str(a0), '-t', str(dur), '-i', f, '-vf', "scale=320:-2,select='gt(scene,0.30)',showinfo", '-an', '-f', 'null', '-'], capture_output=True, text=True)
        return sorted(float(x) + a0 for x in re.findall(r'pts_time:([0-9.]+)', r.stderr))
    except Exception: return []
def runs(smp, a0, x, y):
    idx = [j for j in range(len(smp)) if x <= a0 + j / 3 < y]
    if len(idx) < 7: return []
    c = [len(smp[j]) for j in idx]; mf = [int(np.median(c[max(0, k - 1):k + 2])) for k in range(len(c))]; out = []; last = 0
    for k in range(3, len(mf) - 2):
        if mf[k] != mf[k - 1] and len(set(mf[k:k + 3])) == 1 and k - last >= 3 and len(mf) - k >= 3: out.append(a0 + idx[k] / 3); last = k
    return out
def spn(fs): return max(q[0] + q[2] / 2 for q in fs) - min(q[0] - q[2] / 2 for q in fs)
def decide(S, w, h, cw):
    """1 om = ecran plin 9:16 pe el. 2+ oameni = cadru larg (toti se vad). Doua fete care incap in crop primesc ('one','multi'): crop FARA zoom."""
    cnt = [len(x) for x in S]; n = int(np.median(cnt)) if S else 0
    # 2+ oameni daca cel putin 25% din cadre ii vad (detectorul rateaza fete in profil / care se uita in jos)
    if len(cnt) >= 3:
        n2 = max([c for c in set(cnt) if sum(k >= c for k in cnt) >= 0.25 * len(cnt)] or [0])
        if n2 > n and sum(k >= n2 for k in cnt) >= 2: n = n2
    if J.get('layout') == 'crop' or n == 0 or w / h < 1.3: return ('one', None)
    if n == 1:
        # chiar daca mediana e 1: daca in destule cadre se vad 2 fete departate, nu mai taiem pe unul
        far = sum(1 for x in S if len(x) >= 2 and spn(x) > 0.6 * cw)
        if far < max(2, 0.2 * len(S)): return ('one', None)
        n = 2
    fr = [x for x in S if len(x) == n] or [x[:n] for x in S if len(x) >= n]
    fa = np.mean([[list(fc) for fc in x] for x in fr], axis=0) if fr else None
    if fa is None: return ('wide', None)
    lay = J.get('layout', 'auto')
    if n == 2 and lay == 'stack': return ('two', fa)
    if lay == 'wide': return ('wide', fa)
    unstable = sum(1 for x in S if len(x) >= 2 and spn(x) > 0.6 * cw) >= max(2, 0.2 * len(S))
    # 2 fete apropiate, incap in crop cu rezerva => crop fara zoom
    if spn(fa) <= cw * 0.6 and not unstable: return ('one', 'multi')
    # 2 oameni departati, clari si stabili => split sus/jos (fiecare pe jumatate de ecran); altfel cadru larg
    if n == 2 and lay == 'auto' and split_ok(S, fa, w, h): return ('two', fa)
    return ('wide', fa)
def split_ok(S, fa, w, h):
    """split doar cand e sigur: ambele fete in >=60% din cadre, destul de mari, nu se plimba mult si cele 2 crop-uri nu se suprapun"""
    fr = [x for x in S if len(x) == 2]
    if len(fr) < 3 or len(fr) < 0.6 * len(S): return False
    if min(float(np.mean([x[k][2] for x in fr])) for k in (0, 1)) < 0.05 * w: return False
    c = two_crops(fa, w, h); cw2 = c[0][0]
    for k in (0, 1):
        xs = np.array([x[k][0] for x in fr]); lo, hi = np.percentile(xs, [10, 90])
        if hi - lo > 0.3 * cw2: return False
    ov = max(0, min(c[0][2], c[1][2]) + cw2 - max(c[0][2], c[1][2]))
    return ov <= 0.25 * cw2 and abs(fa[0][0] - fa[1][0]) >= 0.5 * cw2
def two_crops(fa, w, h):
    ph = OH // 2; ar = OW / ph; ch = float(np.clip(np.mean([fc[3] for fc in fa]) * 4.6, 0.5 * h, h)); cw2 = ch * ar
    if cw2 > w: cw2 = w; ch = cw2 / ar
    return [(int(cw2) // 2 * 2, int(ch) // 2 * 2, int(np.clip(fc[0] - cw2 / 2, 0, w - cw2)) // 2 * 2, int(np.clip(fc[1] - 0.42 * ch, 0, h - ch)) // 2 * 2) for fc in fa[:2]]
def mouth_scores(f, x, y, fa, w, h):
    # miscare in zona gurii fiecarui om (10 fps) minus miscarea frunții (= mișcare de cap); returneaza (n_cadre-1, n_oameni)
    sw = 640; sh = int(h * sw / w) // 2 * 2; k = sw / w
    raw = sp.run(['ffmpeg', '-v', 'error', '-ss', f'{x:.3f}', '-t', f'{y - x:.3f}', '-i', f, '-vf', f'fps=10,scale={sw}:{sh},format=gray', '-f', 'rawvideo', '-'], capture_output=True).stdout
    nf = len(raw) // (sw * sh)
    if nf < 8: return None
    G = np.frombuffer(raw[:nf * sw * sh], np.uint8).reshape(nf, sh, sw).astype(np.float32); Dd = np.abs(np.diff(G, axis=0)); out = []
    cl = lambda v, hi: int(np.clip(round(v * k), 0, hi))
    for cx, cy, fw, fh, *_ in fa:
        x0, x1 = cl(cx - 0.40 * fw, sw), cl(cx + 0.40 * fw, sw)
        m0, m1 = cl(cy + 0.12 * fh, sh), cl(cy + 0.52 * fh, sh); c0, c1 = cl(cy - 0.50 * fh, sh), cl(cy - 0.12 * fh, sh)
        if x1 - x0 < 4 or m1 - m0 < 4 or c1 - c0 < 4: return None
        em = Dd[:, m0:m1, x0:x1].mean(axis=(1, 2)); ec = Dd[:, c0:c1, x0:x1].mean(axis=(1, 2))
        out.append(np.convolve(np.pad(np.maximum(0, em - 0.6 * ec - 0.3), 3, mode='edge'), np.ones(7) / 7, mode='valid'))
    return np.stack(out, axis=1)
def speaker_plan(f, x, y, fa, w, h, spans, E):
    # cine vorbeste in [x, y) (timp in fisierul f): [(t0, t1, idx_om)] sau None daca nu e clar (atunci ramane cadru larg)
    n = len(fa)
    if n < 2 or n > 4 or y - x < 3.0: return None
    Sc = mouth_scores(f, x, y, fa, w, h)
    if Sc is None: return None
    WN = 5; nw = Sc.shape[0] // WN; lab = []; sp_n = 0; kn = 0
    if nw < 4: return None
    for j in range(nw):
        a = x + j * 0.5; b = a + 0.5; cov = sum(max(0.0, min(b, q) - max(a, p)) for p, q in spans)
        if cov < 0.25: lab.append(-1); continue
        sp_n += 1; v = Sc[j * WN:(j + 1) * WN].mean(axis=0); o = np.argsort(-v)
        if v[o[0]] >= 0.25 and v[o[0]] >= 1.3 * v[o[1]] + 0.05: lab.append(int(o[0])); kn += 1
        else: lab.append(-2)
    if sp_n < 4 or kn / sp_n < 0.5: return None
    last = next((l for l in lab if l >= 0), None)
    for j in range(nw):
        if lab[j] >= 0: last = lab[j]
        else: lab[j] = last
    runs_ = []
    for j, l in enumerate(lab):
        if runs_ and runs_[-1][0] == l: runs_[-1][2] = j + 1
        else: runs_.append([l, j, j + 1])
    while len(runs_) > 1:
        sh_ = [r for r in runs_ if r[2] - r[1] < 3]
        if not sh_: break
        r = sh_[0]; i_ = runs_.index(r)
        if i_ == 0: runs_[1][1] = r[1]; runs_.pop(0)
        else: runs_[i_ - 1][2] = r[2]; runs_.pop(i_)
        mg = [runs_[0]]
        for r in runs_[1:]:
            if r[0] == mg[-1][0]: mg[-1][2] = r[2]
            else: mg.append(r)
        runs_ = mg
    out = []
    for r in runs_:
        a = x if not out else out[-1][1]
        b = y if r is runs_[-1] else quiet(E, x + r[2] * 0.5, 0.25, 0.25)
        out.append((a, max(a, b), r[0]))
    out = [o for o in out if o[1] - o[0] > 0.2]
    if not out: return None
    tt = {}
    for a, b, l in out: tt[l] = tt.get(l, 0) + (b - a)
    return {'segs': out, 'conf': kn / sp_n, 'spm': (len(out) - 1) * 60.0 / max(1.0, y - x), 'dom': max(tt.values()) / sum(tt.values())}
# REGIZOR: alege layout-ul pe scena cu 2+ oameni care nu incap intr-un crop 9:16
DIR = {'sq': 0.66, 'spm': 7.0}   # sq: pereche "apropiata" (span fete / inaltime) => 1:1; spm: schimbari de vorbitor/min peste care e dialog rapid => split
def director(f, x, y, fa, w, h, cw, spans, E):
    n = len(fa); lay = J.get('layout', 'auto')
    e0 = min(fc[0] - fc[2] / 2 for fc in fa); e1 = max(fc[0] + fc[2] / 2 for fc in fa); span = e1 - e0; gcx = (e0 + e1) / 2; gcy = float(np.mean([fc[1] for fc in fa]))
    def square():
        sd = int(np.clip(span * 1.5, 0.8 * h, h)) // 2 * 2; sx = int(np.clip(gcx - sd / 2, 0, w - sd)) // 2 * 2; sy = int(np.clip(gcy - 0.40 * sd, 0, h - sd)) // 2 * 2
        return [('md', x, y, ('square', (sd, sx, sy)))]
    if lay == 'square': return square(), 'patrat (fortat)'
    if n == 2 and span <= DIR['sq'] * h: return square(), f'patrat 1:1 (oameni apropiati, span {span / h:.2f}h)'
    info = speaker_plan(f, x, y, fa, w, h, spans, E); st = '' if not info else f" conf={info['conf']:.2f} schimbari/min={info['spm']:.1f} dominant={info['dom']:.2f}"
    if n == 2 and (not info or info['spm'] >= DIR['spm']): return [('md', x, y, ('two', fa))], ('split sus/jos (dialog rapid)' if info else 'split sus/jos (vorbitor neclar)') + st
    if info: return [('spk', a, b, i) for a, b, i in info['segs']], 'ecran plin pe vorbitor' + st
    return [('md', x, y, ('wide', fa))], 'cadru larg (vorbitor neclar)'
def xf2(TW, sb, w, h):
    """x-ul fiecarui crop din split, urmarit in timp (netezit); fara date = pozitia medie fixa"""
    fa = sb['mode'][1]; c = two_crops(fa, w, h); out = []
    for k in (0, 1):
        P_ = [(tt, x) for tt, x in TW.get(id(fa), [[], []])[k] if sb['a'] - 0.5 <= tt <= sb['b'] + 0.5]
        if len(P_) < 2: out.append(f'{c[k][2]}'); continue
        ys = np.array([x for _, x in P_]); kk = 7
        if len(ys) >= 3: ys = np.convolve(np.pad(ys, kk // 2, mode='edge'), np.ones(kk) / kk, mode='valid')
        pts = [(max(0.0, tt - sb['a']), float(y)) for (tt, _), y in zip(P_, ys)]
        out.append(xexpr(pts, f'{pts[0][1]:.1f}'))
    return out
def chain(i, sb, lab, w, h, cw, Z, X):
    tr = f"movie=seg{i}.mp4:seek_point={max(0, sb['a'] - 0.5):.3f}:streams=dv[m{lab}];[m{lab}]trim=start={sb['a']:.4f}:end={sb['b']:.4f},setpts=PTS-STARTPTS,"
    mode, par = sb['mode']
    if mode == 'two':
        c = two_crops(par, w, h)
        return tr + f"split=2[{lab}p][{lab}q];[{lab}p]crop={c[0][0]}:{c[0][1]}:'{X[0] if X else c[0][2]}':{c[0][3]},scale={OW}:{OH // 2}:flags=lanczos[{lab}t];[{lab}q]crop={c[1][0]}:{c[1][1]}:'{X[1] if X else c[1][2]}':{c[1][3]},scale={OW}:{OH // 2}:flags=lanczos[{lab}b];[{lab}t][{lab}b]vstack=inputs=2,setsar=1[{lab}];"
    if mode == 'square':
        sd, sx, sy = par; SQY = 400
        if J.get('blur', True):
            return tr + f"split=2[{lab}p][{lab}q];[{lab}p]scale=108:192:force_original_aspect_ratio=increase,crop=108:192,boxblur=6:2,scale={OW}:{OH}:flags=bicubic[{lab}g];[{lab}q]crop={sd}:{sd}:{sx}:{sy},scale={OW}:{OW}:flags=lanczos[{lab}f];[{lab}g][{lab}f]overlay=0:{SQY},setsar=1[{lab}];"
        return tr + f"crop={sd}:{sd}:{sx}:{sy},scale={OW}:{OW}:flags=lanczos,pad={OW}:{OH}:0:{SQY}:color=black,setsar=1[{lab}];"
    if mode == 'wide':
        if J.get('blur', True):
            return tr + f"split=2[{lab}p][{lab}q];[{lab}p]scale=108:192:force_original_aspect_ratio=increase,crop=108:192,boxblur=6:2,scale={OW}:{OH}:flags=bicubic[{lab}g];[{lab}q]scale={OW}:-2:flags=lanczos[{lab}f];[{lab}g][{lab}f]overlay=(W-w)/2:(H-h)/2,setsar=1[{lab}];"
        return tr + f"scale={OW}:-2:flags=lanczos,pad={OW}:{OH}:0:(oh-ih)/2:color=black,setsar=1[{lab}];"
    sc = f"scale=w='trunc({OW}*{Z}/2)*2':h='trunc({OH}*{Z}/2)*2':eval=frame:flags=lanczos,crop={OW}:{OH}:(iw-ow)/2:(ih-oh)*0.3" if Z else f'scale={OW}:{OH}:flags=lanczos'
    return tr + f"crop={cw}:{h}:'{X}':0,{sc},setsar=1[{lab}];"
def fgraph(i, K, plan, S0, w, h, cw, Zf, Xf):
    p = ''
    for k, (a, b) in enumerate(K):
        p += f"movie=seg{i}.mp4:seek_point={max(0, a - 0.5):.3f}:streams=da[ma{k}];[ma{k}]atrim=start={a:.4f}:end={b:.4f},asetpts=PTS-STARTPTS,afade=t=in:d=0.01,afade=t=out:st={b - a - 0.01:.4f}:d=0.01[a{k}];"
        m = len(plan[k])
        for j, sb in enumerate(plan[k]):
            off = S0[k] + sb['a'] - a; one = sb['mode'][0] == 'one'
            p += chain(i, sb, f'v{k}' if m == 1 else f'u{k}_{j}', w, h, cw, Zf(off, sb['b'] - sb['a']) if one and sb['mode'][1] != 'multi' else None, Xf(sb) if one or sb['mode'][0] == 'two' else None)
        if m > 1: p += ''.join(f'[u{k}_{j}]' for j in range(m)) + f'concat=n={m}:v=1:a=0[v{k}];'
    p += ''.join(f'[v{k}][a{k}]' for k in range(len(K))) + f'concat=n={len(K)}:v=1:a=1[vc][ac0];[ac0]loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000[ac];'
    return p + f"[vc]" + ("eq=contrast=1.05:saturation=1.1," if J.get('fx', True) else "") + f"unsharp=5:5:0.5,ass=c{i}.ass:fontsdir=fonts[vo]"

# 5. randare: ffmpeg (tracking, layout pe scene, taieri, zoom, subtitrari) multi-thread, clipuri in paralel
from concurrent.futures import ThreadPoolExecutor
import shutil, threading
done = [0]; lock = threading.Lock(); YU = None; CT = {}
if J.get('track', True):
    try:
        bb = requests.get('https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx', timeout=60).content
        if len(bb) > 100000: open('yunet.onnx', 'wb').write(bb); cv2.FaceDetectorYN.create('yunet.onnx', '', (320, 320), 0.6, 0.3, 5000); YU = 'yunet.onnx'
    except Exception as e: YU = None; print('YuNet indisponibil, folosesc Haar:', e)
PNET = None
if J.get('track', True):
    # detector de OAMENI (nu doar fete): vede si oameni din spate / din profil / cu fata in jos, unde detectorul de fete nu vede nimic
    for u_ in ('https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_nano.onnx',):
        try:
            bb = requests.get(u_, timeout=90).content
            if len(bb) > 1000000: open('yolox_nano.onnx', 'wb').write(bb); PNET = cv2.dnn.readNetFromONNX('yolox_nano.onnx'); break
        except Exception as e: PNET = None; print('detector de oameni indisponibil, merg doar pe fete:', e)
    print('detector oameni:', 'da' if PNET is not None else 'nu', flush=True)
SENS = {'low': 0.55, 'mid': 0.38, 'high': 0.25}
def sal_maps(f, a0, dur):
    sw, sh = 64, 36
    raw = sp.run(['ffmpeg', '-v', 'error', '-ss', str(a0), '-t', str(dur), '-i', f, '-vf', f'fps=3,scale={sw}:{sh},format=gray', '-f', 'rawvideo', '-'], capture_output=True).stdout
    n = len(raw) // (sw * sh); out = []
    for k in range(n):
        im = np.frombuffer(raw, np.uint8, sw * sh, k * sw * sh).reshape(sh, sw).astype(np.float32) / 255
        F = np.fft.fft2(im); L = np.log(np.abs(F) + 1e-6); R = L - cv2.blur(L, (3, 3))
        S = np.abs(np.fft.ifft2(np.exp(R + 1j * np.angle(F)))) ** 2
        out.append(cv2.GaussianBlur(S.astype(np.float32), (0, 0), 2))
    return out
def wide_needed(M, a0, x, y, tx, w, cw, thr):
    rs = []
    for j, S in enumerate(M):
        t = a0 + j / 3
        if not (x <= t < y): continue
        P = [q for q in tx if abs(q[0] - t) <= 0.5]
        cx = (min(P, key=lambda q: abs(q[0] - t))[1] + cw / 2) if P else w / 2
        c0 = int(round((cx - cw / 2) / w * S.shape[1])); c1 = int(round((cx + cw / 2) / w * S.shape[1]))
        ins = S[:, c0:c1]; outs = np.concatenate([S[:, :c0], S[:, c1:]], axis=1)
        if ins.size == 0 or outs.size == 0: continue
        rs.append(outs.mean() / (ins.mean() + 1e-9))
    if len(rs) < 3: return False
    return float(np.median(rs)) > thr and np.mean([r > thr for r in rs]) >= 0.6
def render(i, c):
    tR0 = time.time(); t0 = c['start']; s0 = max(0, t0 - 3); cf = f'ck{i}.txt'
    if os.path.exists(CK): shutil.copy(CK, cf)
    ok_ = False
    for cl_ in CL + [None]:
        for z in glob.glob(f'seg{i}.*'): os.remove(z)
        p = yt(['-f', f'bv*[height<={SRCQ}][vcodec!^=av01]+ba/bv*[height<={SRCQ}]+ba/b[height<={SRCQ}]', '--download-sections', f'*{s0:.2f}-{c["end"] + 1:.2f}', '--force-keyframes-at-cuts', '--downloader-args', 'ffmpeg_o:-preset ultrafast -crf 16', '--merge-output-format', 'mp4', '-o', f'seg{i}.%(ext)s'], cf, cl_)
        if p.returncode == 0 and os.path.exists(f'seg{i}.mp4'):
            if hok(f'seg{i}.mp4'): ok_ = True; break
            os.replace(f'seg{i}.mp4', f'low{i}.mp4')
    if not ok_ and os.path.exists(f'low{i}.mp4'): os.replace(f'low{i}.mp4', f'seg{i}.mp4')
    assert os.path.exists(f'seg{i}.mp4'), p.stderr[-200:]
    f = f'seg{i}.mp4'; tR1 = time.time()
    st = json.loads(sp.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate', '-of', 'json', f], capture_output=True, text=True).stdout)['streams'][0]
    w, h = st['width'], st['height']; SRC_H[i + 1] = h; fa_, fb_ = st['r_frame_rate'].split('/'); fps = float(fa_) / float(fb_)
    E = load_env(f); K = keeps(t0, c['end'], s0, fps, E); m, D, S0 = tmap(K)
    cw = min(w, int(h * 9 / 16) // 2 * 2); a0 = K[0][0]; b0 = K[-1][1]; sn = lambda t: round(t * fps) / fps
    smp = []; modes = [(a0, b0, ('one', None))]; tx = []
    if J.get('track', True):
        try:
            with ThreadPoolExecutor(2) as ex_: fsh_ = ex_.submit(shots, f, a0, b0 - a0); smp = faces_for(f, a0, b0 - a0, w, h); sh_ = fsh_.result()
            for j, fl in enumerate(smp):
                if fl: l_ = min(q[0] - q[2] / 2 for q in fl); r_ = max(q[0] + q[2] / 2 for q in fl); tx.append((a0 + j / 3, float(np.clip((l_ + r_) / 2 - cw / 2, 0, w - cw))))
            cuts = [x for x in sh_ if x - a0 >= 0.6 and b0 - x >= 0.6]; ed = [a0]
            for x in cuts:
                if x - ed[-1] >= 0.6: ed.append(x)
            ed.append(b0); ed2 = []
            for x, y in zip(ed, ed[1:]): ed2 += [x] + [z for z in runs(smp, a0, x, y) if z - x >= 0.6 and y - z >= 0.6]
            ed = ed2 + [b0]; modes = []
            for x, y in zip(ed, ed[1:]):
                S_ = [smp[j] for j in range(len(smp)) if x <= a0 + j / 3 < y]; md_ = decide(S_, w, h, cw); modes.append((x, y, md_))
                print(f'cadru clip {i + 1} [{x:.1f}-{y:.1f}s] fete/cadru med={np.median([len(q) for q in S_]) if S_ else 0:.0f} cu 2+={sum(len(q) >= 2 for q in S_)}/{len(S_)} -> {md_[0]}' + (f'/{md_[1]}' if isinstance(md_[1], str) else ''), flush=True)
        except Exception as e: print('layout esuat, folosesc crop simplu:', e, flush=True); modes = [(a0, b0, ('one', None))]
    TXS = {}
    if J.get('track', True) and J.get('layout', 'auto') == 'square' and w / h >= 1.3 and smp:
        try:
            spans = [(x_[1] - s0, x_[2] - s0) for x_ in W if not is_fill(x_[0])]; nm = []
            for x, y, md in modes:
                if not (md[0] == 'wide' and md[1] is not None): nm.append((x, y, md)); continue
                parts, why = director(f, x, y, md[1], w, h, cw, spans, E)
                print(f'regie clip {i + 1} [{x:.1f}-{y:.1f}s] {len(md[1])} oameni -> {why}', flush=True)
                for p_ in parts:
                    if p_[0] == 'md': nm.append((p_[1], p_[2], p_[3])); continue
                    _, ta_, tb_, ix = p_; key = (round(x, 2), ix); fx_, fy_ = md[1][ix][0], md[1][ix][1]; pts = []
                    for j, fl in enumerate(smp):
                        t_ = a0 + j / 3
                        if not (x - 0.5 <= t_ < y + 0.5) or not fl: continue
                        q = min(fl, key=lambda z: abs(z[0] - fx_) + abs(z[1] - fy_))
                        if abs(q[0] - fx_) < 0.12 * w: pts.append((t_, float(np.clip(q[0] - cw / 2, 0, w - cw))))
                    TXS[key] = pts or [(x, float(np.clip(fx_ - cw / 2, 0, w - cw)))]; nm.append((ta_, tb_, ('one', key)))
            modes = nm
        except Exception as e: print('regie esuata, raman cadru larg:', e, flush=True)
    if J.get('smart', True) and J.get('layout') not in ('crop', 'wide', 'square') and w / h >= 1.3:
        try:
            # plan apropiat = fata mare (>=9% din latime) in >=40% din cadre => 9:16 pe om; altfel (fete mici / aproape deloc fete) => cadru larg
            def closeup(x, y):
                S_ = [smp[j] for j in range(len(smp)) if x <= a0 + j / 3 < y]
                if not S_: return True
                wf = [max(q[4] for q in s_) for s_ in S_ if s_]
                return len(wf) >= 0.4 * len(S_) and float(np.median(wf)) >= 0.09
            modes = [(x, y, ('wide', None) if md[0] == 'one' and md[1] in (None, 'multi') and smp and not closeup(x, y) else md) for x, y, md in modes]
            for x, y, md in modes: print(f'cadru final clip {i + 1} [{x:.1f}-{y:.1f}s] -> {md[0]}' + (f'/{md[1]}' if isinstance(md[1], str) else ''), flush=True)
        except Exception as e: print('cadru inteligent esuat:', e, flush=True)
    TW = {}
    for x, y, md in modes:
        if md[0] == 'two' and md[1] is not None and smp:
            c2 = two_crops(md[1], w, h); tr = [[], []]
            for j, fl in enumerate(smp):
                t_ = a0 + j / 3
                if not (x - 0.5 <= t_ < y + 0.5) or not fl: continue
                for k in (0, 1):
                    q = min(fl, key=lambda z: abs(z[0] - md[1][k][0]))
                    if abs(q[0] - md[1][k][0]) < 0.5 * c2[0][0]: tr[k].append((t_, float(np.clip(q[0] - c2[0][0] / 2, 0, w - c2[0][0]))))
            TW[id(md[1])] = tr
    plan = []
    for (ka, kb) in K:
        ed = [ka] + [sn(x) for x, y, md in modes[1:] if ka + 0.3 < x < kb - 0.3] + [kb]; subs = []
        for x, y in zip(ed, ed[1:]):
            if y - x < 2 / fps: continue
            mid = (x + y) / 2; subs.append({'a': x, 'b': y, 'mode': next((md for p0, p1, md in modes if p0 <= mid < p1), modes[-1][2])})
        plan.append(subs or [{'a': ka, 'b': kb, 'mode': ('one', None)}])
    fx = J.get('fx', True)
    wr = [x for x in W if t0 - 0.15 <= x[1] and x[2] <= c['end'] + 0.2]; wr = drops(wr)[0] if J.get('cuts', True) else wr
    CW = [(x[0], m(x[1] - s0), m(x[2] - s0)) for x in wr]
    CW = [(u, a, b if b is not None else a + 0.2) for u, a, b in CW if a is not None]
    zp = []; em = []
    if fx:
        bs = beats(CW, S0, D); zp = [(bs[k], bs[k + 1]) for k in range(1, len(bs) - 1, 2)]
        em = [m(e - s0) for e in c.get('emph', []) if isinstance(e, (int, float))]
        em = [e for e in em if e is not None and 0.3 < e < D - 0.3 and all(abs(e - b) > 0.5 for b in bs)][:3]
    def Zf(off, ln):
        if not fx: return None
        tv = f'(t+{off:.3f})'; z = f'(1+0.02*{tv}/{D:.2f}'; zz = [(x, y) for x, y in zp if y > off and x < off + ln]; ee = [e for e in em if off - 0.5 < e < off + ln + 0.5]
        if zz: z += '+0.10*(' + '+'.join(f'between({tv},{x:.3f},{y:.3f})' for x, y in zz) + ')'
        if ee: z += '+0.06*(' + '+'.join(f'max(0,1-abs({tv}-{e:.2f})/0.5)' for e in ee) + ')'
        return z + ')'
    def Xf(sb):
        if sb['mode'][0] == 'two': return xf2(TW, sb, w, h)
        P_ = [(tt, x) for tt, x in TXS.get(sb['mode'][1], tx) if sb['a'] - 0.5 <= tt <= sb['b'] + 0.5]
        if not P_: return f'{(w - cw) / 2:.1f}'
        if sb['mode'][1] == 'multi': return f"{float(np.median([x for _, x in P_])):.1f}"  # 2 oameni: cadru fix, fara balans stanga-dreapta
        ys = np.array([x for _, x in P_]); k = 5
        if len(ys) >= 3: ys = np.convolve(np.pad(ys, k // 2, mode='edge'), np.ones(k) / k, mode='valid')
        pts = [(max(0.0, tt - sb['a']), float(y)) for (tt, _), y in zip(P_, ys)]
        return xexpr(pts, f'{pts[0][1]:.1f}')
    splits = []; off = 0
    for k, (a, b) in enumerate(K):
        for sb in plan[k]:
            o = S0[k] + sb['a'] - a
            if sb['mode'][0] == 'two': splits.append((o, o + sb['b'] - sb['a']))
    open(f'c{i}.ass', 'w').write(ass(c, CW, D, splits)); open(f'fg{i}.txt', 'w').write(fgraph(i, K, plan, S0, w, h, cw, Zf, Xf))
    tR2 = time.time()
    sp.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'anullsrc=d=0.1', '-filter_complex_script', f'fg{i}.txt', '-map', '[vo]', '-map', '[ac]', '-c:v', 'libx264', '-preset', 'veryfast', '-profile:v', 'high', '-crf', '19', '-maxrate', '9M', '-bufsize', '18M', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-movflags', '+faststart', '-c:a', 'aac', '-b:a', '160k', f'{OUT}/clip{i + 1}.mp4'], check=True)
    CT[i + 1] = {'download': round(tR1 - tR0), 'analiza': round(tR2 - tR1), 'ffmpeg': round(time.time() - tR2)}; print('timp clip', i + 1, CT[i + 1], flush=True)
    sp.run(['ffmpeg', '-y', '-v', 'error', '-ss', '1.0', '-i', f'{OUT}/clip{i + 1}.mp4', '-frames:v', '1', '-vf', 'scale=360:-2', '-q:v', '4', f'{OUT}/thumb{i + 1}.jpg'])
    with lock: done[0] += 1; prog(45 + int(52 * done[0] / len(cl)), f'{done[0]}/{len(cl)} clipuri gata')
    return D

def qc(i, D):
    """control calitate pe clipul randat: dimensiune, audio, durata, liniste, cadre negre. Intoarce (probleme_grave, avertismente)."""
    f = f'{OUT}/clip{i + 1}.mp4'; bad = []; warn = []
    try:
        pr = json.loads(sp.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height,duration', '-show_entries', 'format=duration', '-of', 'json', f], capture_output=True, text=True).stdout)
        v = [x for x in pr['streams'] if x.get('codec_type') == 'video']; au = [x for x in pr['streams'] if x.get('codec_type') == 'audio']
        if not v: return ['fara video'], []
        if (v[0].get('width'), v[0].get('height')) != (1080, 1920): bad.append(f"rezolutie {v[0].get('width')}x{v[0].get('height')}")
        if not au: bad.append('fara audio')
        fd = float(pr['format']['duration'])
        if abs(fd - D) > 2.0: bad.append(f'durata {fd:.1f}s fata de {D:.1f}s asteptat')
        if au:
            r = sp.run(['ffmpeg', '-v', 'info', '-i', f, '-vn', '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True).stderr
            m = re.search(r'mean_volume:\s*(-?[\d.]+) dB', r)
            if m and float(m.group(1)) < -45: bad.append(f'audio aproape mut ({m.group(1)} dB)')
        r = sp.run(['ffmpeg', '-v', 'info', '-i', f, '-an', '-vf', 'blackdetect=d=1.0:pix_th=0.10', '-f', 'null', '-'], capture_output=True, text=True).stderr
        bl = [float(x) for x in re.findall(r'black_duration:([\d.]+)', r)]
        if bl and max(bl) >= 1.0: warn.append(f'cadre negre {max(bl):.1f}s')
    except Exception as e: warn.append(f'qc indisponibil: {e}')
    return bad, warn
def job(a):
    i, c = a
    try:
        dd = render(i, c); bad, warn = qc(i, dd)
        if bad:
            print('clip', i + 1, 'QC esuat:', bad, '- reiau randarea o data', flush=True)
            dd = render(i, c); bad, warn = qc(i, dd)
            if bad: print('clip', i + 1, 'QC esuat si a doua oara, il scot:', bad, flush=True); return None
        if warn: print('clip', i + 1, 'avertisment QC:', warn, flush=True)
        return {'file': f'clip{i + 1}.mp4', 'hook': c.get('hook', ''), 'desc': c.get('desc', ''), 'reason': c.get('why') or c.get('reason', ''), 'score': round(c.get('final', c.get('jscore', c.get('score') or 0)), 1), 'sub': c.get('sub'), 'alts': c.get('alts', []), 'dur': round(dd, 1), 'src_h': SRC_H.get(i + 1), 'qc': warn}
    except Exception as e: print('clip', i + 1, 'esuat:', e); return None
T4 = time.time()
with ThreadPoolExecutor(3) as ex: meta = [m for m in ex.map(job, enumerate(cl)) if m]
mark('randare', T4); mark('total', T0)
prog(99, 'Salvez clipurile')
json.dump(meta, open(OUT + '/meta.json', 'w'), ensure_ascii=False)
json.dump({'ok': bool(meta), 'code': '' if meta else 'render', 'n': len(meta), 'timing': TM, 'clip_timing': CT}, open(OUT + '/result.json', 'w'))
