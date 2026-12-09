# KLIPRO studio: analiza (idei) -> pregatire (o idee) -> randare (clipul din editor)
# Moduri (campul "mode" din jobs/<id>.json): analyze | prepare | render
import os, re, sys, json, glob, time, base64, shutil, traceback, subprocess as sp, requests, cv2, numpy as np
JF, CF, CK, OUT = sys.argv[1:5]
J = json.load(open(JF)); C = json.load(open(CF)); MODE = J.get('mode', 'analyze')
for v in (C.get('groq'), C.get('gemini'), C.get('nvidia'), C.get('pexels')):
    if v: print('::add-mask::' + v)
URL = J.get('url', '')
LO = int(J.get('min', 30)); HI = int(J.get('max', 60)); N = int(J.get('n', 10))
OW = 1080; OH = 1920; SRCQ = 1440
os.makedirs(OUT, exist_ok=True)
T0 = time.time(); TM = {}
def mark(k, t): TM[k] = round(time.time() - t)
JOB = os.path.basename(JF)[:-5]
def prog(p, t, **ex):
    print(f'[{p}%] {t}', flush=True)
    try:
        u = f"https://api.github.com/repos/{os.environ.get('OWNER')}/klipro-storage/contents/progress/{JOB}.json"; h = {'Authorization': 'Bearer ' + os.environ.get('STORAGE_TOKEN', '')}
        g = requests.get(u, headers=h, timeout=20); sha = g.json().get('sha') if g.ok else None
        requests.put(u, headers=h, json={'message': 'p', 'content': base64.b64encode(json.dumps({'pct': p, 'text': t, **ex}).encode()).decode(), 'sha': sha}, timeout=20)
    except Exception as e: print('prog', e)
SOFT = False
def fail(code, msg=''):
    if SOFT: raise RuntimeError(f'{code}: {str(msg)[-200:]}')
    json.dump({'ok': False, 'code': code, 'msg': str(msg)[-300:]}, open(OUT + '/result.json', 'w')); sys.exit(1)
YU = None; PNET = None

# ---- yt-dlp
CL = ['tv_samsung,visionos,web', 'android_vr', 'default,mweb']
def yt(a, cf=CK, cl=None):
    c = ['--cookies', cf] if os.environ.get('USE_COOKIES', '0') == '1' and os.path.exists(cf) and os.path.getsize(cf) > 20 else []
    ex = ['--extractor-args', 'youtube:player_client=' + cl] if cl else []
    return sp.run(['yt-dlp', '--js-runtimes', 'node', '--no-playlist', '--no-warnings', '-4'] + c + ex + a + [URL], capture_output=True, text=True)
def hok(f):
    try: return int(sp.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=height', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.strip() or 0) >= 1080
    except Exception: return False

# 1. audio -> mono mp3 chunks of 20 min (Groq limit 25 MB)

# ---- ezitari
FILL = re.compile(r'^(?:ă+h*|e{2,}h*|î{2,}|m{2,}|hm+|mhm|uh+m?|um+|a{3,}|h+m+)$')
STUT = {'că', 'și', 'să', 'de', 'la', 'în', 'o', 'un', 'nu', 'se', 'ce', 'cu', 'pe', 'am', 'era', 'este', 'mai', 'dar', 'care', 'deci', 'adică', 'el', 'ea', 'sunt'}
def nrm(x): return re.sub(r'[^a-zăâîșț]', '', x.lower().replace('ş', 'ș').replace('ţ', 'ț'))
def is_fill(x): return bool(FILL.match(nrm(x)))
def clean_txt(t): return re.sub(r'\s+', ' ', ' '.join(x for x in t.split() if not is_fill(x))).strip()

# ---- AI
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
    pref = sorted([i for i in ids if i.startswith('qwen/qwen3.5')], key=lambda i: ('397b' not in i, i)) + sorted([i for i in ids if i.startswith('deepseek-ai/deepseek-v4-flash')], reverse=True) + sorted([i for i in ids if i.startswith('deepseek-ai/deepseek-v4-pro')], reverse=True) + [i for i in ('meta/llama-3.3-70b-instruct', 'openai/gpt-oss-120b') if i in ids]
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

# ---- limite
OPW = {'și', 'dar', 'deci', 'păi', 'ok', 'bun', 'da', 'exact', 'aha', 'mhm', 'sigur', 'corect', 'bine', 'hai', 'nu', 'salut', 'așa', 'mersi', 'mulțumesc', 'ei'}
def refine_bounds(c):
    sg = [x for x in SG if x[0] >= c['start'] - 0.3 and x[1] <= c['end'] + 0.3]
    weak = lambda x: len(x[2].split()) <= 5 and x[1] - x[0] <= 2.6 and nrm(x[2].split()[0]) in OPW
    n0 = 0
    while len(sg) > 2 and n0 < 2 and weak(sg[0]) and sg[-1][1] - sg[1][0] >= LO - 5: sg = sg[1:]; n0 += 1
    n1 = 0
    while len(sg) > 2 and n1 < 2 and weak(sg[-1]) and sg[-2][1] - sg[0][0] >= LO - 5: sg = sg[:-1]; n1 += 1
    if n0 or n1: c['start'], c['end'] = sg[0][0], sg[-1][1]; c['trim'] = (n0, n1)

# ---- subtitrari ASS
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
    'sublin': dict(sz=62, mw=3, up=1), 'fantoma': dict(sz=62, mw=3, up=1), 'creste': dict(sz=62, mw=3, up=1), 'umbra': dict(sz=62, mw=3, up=1),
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
    st['ol'] = {'fara': 0, 'sub': 3, 'norm': 6, 'gros': 10}.get(J.get('olw'), 6); st['olc'] = bgr(J.get('olc'), '000000')
    try: dy = int(max(-300, min(300, float(J.get('dy') or 0))))
    except Exception: dy = 0
    st['dy'] = dy; st['pop'] = bool(J.get('pop', True))
    pos = J.get('pos'); st['an'], st['mv'] = {'sus': (8, 520 - dy), 'mijloc': (5, 0)}.get(pos, (2, 640 + dy))
    return st
def hdr(st):
    c = st['col']; n = st['name']; sz = st['sz']
    bs, ol, sh, oc, pr, bc = 1, st['ol'], 0, st['olc'], '&H00FFFFFF&', '&H96000000'
    if n == 'umbra': ol, sh, bc = int(st['ol'] * .6), 8, c
    if n == 'simplu': ol, sh = 0, 3
    elif n == 'cutie': bs, ol, oc = 3, 14, '&H00000000&'
    elif n == 'neon': ol, oc = 2, c
    elif n == 'word': pr = c
    elif n == 'colorat': pr = c
    hd = J.get('hookd', 'cutie'); hf = FONTS.get(J.get('font'), FONTS['impl'])
    hbox = '&H002E1DE1'
    S = lambda *a: 'Style: ' + ','.join(str(x) for x in a) + '\n'
    return ('[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n'
            + S('S', st['font'], sz, pr, pr, oc, bc, st['b'], 0, 0, 0, 100, 100, 0, 0, bs, ol, sh, st['an'], 150, 150, st['mv'], 1)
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
    dy = st['dy']; Y0 = 960 - dy
    pt = lambda ts: '{\\an5\\pos(540,960)}' if any(a <= ts < b for a, b in splits) else ('{\\an5\\pos(540,%d)}' % Y0 if (J.get('pos') == 'mijloc' and dy) else '')
    POP = '\\fscx118\\fscy118\\t(0,140,\\fscx100\\fscy100)' if st['pop'] else ''
    WPOP = '\\fscx80\\fscy80\\t(0,110,\\fscx108\\fscy108)\\t(110,200,\\fscx100\\fscy100)' if st['pop'] else ''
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
            if n == 'word': s += f"Dialogue: 1,{head},S,,0,0,0,,{pt(w[1])}{{\\an5\\pos(540,{Y0}){WPOP}}}{tx(w[0])}\n"; continue
            plain = ' '.join(kc(x[0]) for x in G)
            if n == 'karaoke': t = ' '.join(('{\\c' + col + POP + '}' + tx(x[0]) + '{\\r}') if j == k else tx(x[0]) for j, x in enumerate(G))
            elif n == 'evid':
                s += f"Dialogue: 0,{head},B,,0,0,0,,{pt(w[1])}" + ' '.join(('{\\alpha&H00&}' if j == k else '{\\alpha&HFF&}') + tx(x[0]) for j, x in enumerate(G)) + '\n'
                t = plain
            elif n == 'neon':
                s += f"Dialogue: 0,{head},S,,0,0,0,,{pt(w[1])}{{\\1a&HFF&\\3c{col}\\bord10\\blur10}}{plain}\n"; t = plain
            elif n == 'sublin': t = ' '.join(('{\\c' + col + '\\u1' + POP + '}' + tx(x[0]) + '{\\r}') if j == k else tx(x[0]) for j, x in enumerate(G))
            elif n == 'fantoma': t = ' '.join(('{\\alpha&H00&}' if j == k else '{\\alpha&H99&}') + tx(x[0]) for j, x in enumerate(G))
            elif n == 'creste': t = ' '.join((('{\\alpha&H00&\\c' + (col if j == k else '&HFFFFFF&') + '}') if j <= k else '{\\alpha&HFF&}') + tx(x[0]) for j, x in enumerate(G))
            elif n == 'clasic': t = plain
            else: t = plain
            s += f"Dialogue: 1,{head},S,,0,0,0,,{pt(w[1])}{t}\n"
    return s


# ---- scene / fete / crop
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

# ---- QC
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
        r = sp.run(['ffmpeg', '-v', 'info', '-i', f, '-an', '-vf', 'scale=108:-2,blackdetect=d=1.0:pix_th=0.10', '-f', 'null', '-'], capture_output=True, text=True).stderr
        bl = [float(x) for x in re.findall(r'black_duration:([\d.]+)', r)]
        if bl and max(bl) >= 1.0: warn.append(f'cadre negre {max(bl):.1f}s')
    except Exception as e: warn.append(f'qc indisponibil: {e}')
    return bad, warn

# ======================= COMUNE =======================
def probe(f):
    st = json.loads(sp.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate:format=duration', '-of', 'json', f], capture_output=True, text=True).stdout)
    s = st['streams'][0]; a, b = s['r_frame_rate'].split('/')
    return s['width'], s['height'], float(a) / float(b), float(st['format']['duration'])
def load_models():
    global YU, PNET
    try:
        bb = requests.get('https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx', timeout=60).content
        if len(bb) > 100000: open('yunet.onnx', 'wb').write(bb); cv2.FaceDetectorYN.create('yunet.onnx', '', (320, 320), 0.6, 0.3, 5000); YU = 'yunet.onnx'
    except Exception as e: YU = None; print('YuNet indisponibil, folosesc Haar:', e)
    try:
        bb = requests.get('https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_nano.onnx', timeout=90).content
        if len(bb) > 1000000: open('yolox_nano.onnx', 'wb').write(bb); PNET = cv2.dnn.readNetFromONNX('yolox_nano.onnx')
    except Exception as e: PNET = None; print('detector de oameni indisponibil:', e)
    print('detectoare: fete =', 'YuNet' if YU else 'Haar', '| oameni =', 'da' if PNET is not None else 'nu', flush=True)
def done_ok(extra=None, kind='clips'):
    open(OUT + '/kind.txt', 'w').write(kind); mark('total', T0)
    json.dump({'ok': True, 'code': '', 'kind': kind, 'timing': TM, **(extra or {})}, open(OUT + '/result.json', 'w'))
def dl_segment(s0, e0, name='seg0'):
    p = None; ok_ = False
    for cl_ in CL + [None]:
        for z in glob.glob(f'{name}.*'): os.remove(z)
        p = yt(['-f', f'bv*[height<={SRCQ}][vcodec!^=av01]+ba/bv*[height<={SRCQ}]+ba/b[height<={SRCQ}]', '--download-sections', f'*{s0:.2f}-{e0:.2f}', '--force-keyframes-at-cuts', '--downloader-args', 'ffmpeg_o:-preset ultrafast -crf 16', '--merge-output-format', 'mp4', '-o', f'{name}.%(ext)s'], CK, cl_)
        if p.returncode == 0 and os.path.exists(f'{name}.mp4'):
            if hok(f'{name}.mp4'): ok_ = True; break
            os.replace(f'{name}.mp4', f'low_{name}.mp4')
    if not ok_ and os.path.exists(f'low_{name}.mp4'): os.replace(f'low_{name}.mp4', f'{name}.mp4')
    if not os.path.exists(f'{name}.mp4'): fail('cookies' if p and ('Sign in' in p.stderr or 'not a bot' in p.stderr) else 'download', p.stderr if p else '')

# ======================= 1. ANALIZA: idei =======================
W = []; SG = []
def transcribe():
    global W, SG
    CH = sorted(glob.glob('c*.mp3'))
    for i, f in enumerate(CH):
        for _ in range(4):
            r = requests.post('https://api.groq.com/openai/v1/audio/transcriptions', headers={'Authorization': 'Bearer ' + C['groq']}, files={'file': open(f, 'rb')},
                              data=[('model', 'whisper-large-v3'), ('language', 'ro'), ('prompt', 'Ăă, deci, păi... ăăă, adică, mmm, na, eee, hai să vedem, ăă, nu știu.'), ('response_format', 'verbose_json'), ('timestamp_granularities[]', 'word'), ('timestamp_granularities[]', 'segment')], timeout=300)
            if r.status_code != 429: break
            time.sleep(30)
        if r.status_code != 200: fail('groq', r.text)
        prog(12 + int(23 * (i + 1) / len(CH)), f'Transcriu partea {i + 1}/{len(CH)}')
        W += [(w['word'].strip(), w['start'] + i * 1200, w['end'] + i * 1200) for w in r.json().get('words', [])]
        SG += [(x['start'] + i * 1200, x['end'] + i * 1200, x['text'].strip()) for x in r.json().get('segments', []) if x.get('text', '').strip()]
    SG = [(a, b, clean_txt(t)) for a, b, t in SG]; SG = [x for x in SG if x[2]]
def iprompt(n, tr):
    return f"""Ești editor expert de shorts (TikTok, Reels, YouTube Shorts) pentru conținut românesc. Mai jos e transcriptul, cu timp în secunde [t].
Alege cele mai bune {n} IDEI de clipuri. Fiecare: între {LO} și {HI} secunde, începe la începutul unei replici [t] și se termină la sfârșitul unei replici (nu tăia ideea).
Un clip bun are un MINI-ARC complet: HOOK în primele 3 secunde (afirmație tăioasă, întrebare, conflict, cifră sau poveste începută in medias res), dezvoltare cu miză, FINAL clar (concluzie, punchline sau întorsătură).
Criterii: începe direct cu ideea (nu cu „salut", „deci", „ok", „și", răspuns scurt de confirmare sau context lipsă); are sens complet singur; valoare reală (răspunde la o întrebare, opinie tăioasă, poveste, cifră concretă, moment amuzant sau emoționant); energie.
EVITĂ: introduceri, reclame, „abonați-vă", mulțumiri și încheieri, digresiuni, pauze lungi, clipuri care repetă același subiect. Ideile să nu se suprapună.
Reguli de campanie (clipul NU are voie să le încalce): {J.get('rules') or 'nu există'}
Răspunde DOAR cu JSON: [{{"start":sec,"end":sec,"score":1-10,"title":"4-8 cuvinte, ce se întâmplă în clip","hooks":["3 variante de text pentru ecran, max 8 cuvinte, română CU diacritice: una întrebare, una șoc/contra-intuitivă, una citat exact din clip"],"why":"scurt, de ce merge","desc":"descriere de postare, 1-2 propoziții + 3-5 hashtaguri","violates":true/false,"keys":[max 10 cuvinte cheie din clip, exact cum apar în transcript],"broll":[{{"at":sec absolut,"q":"1-3 cuvinte ENGLEZĂ, ceva concret de filmat (stock footage)"}}]}}]
broll: maxim 3 momente per clip unde o imagine ilustrativă ajută (obiect, loc, acțiune concretă); fără persoane celebre. Dacă nu e nimic concret, lista goală.
Transcript:
{tr}"""
def tr_text(a_=None, b_=None):
    if SG: return '\n'.join(f'[{int(a)}] {t}' for a, b, t in SG if (a_ is None or a_ <= a < b_))
    return '\n'.join(f"[{int(W[i][1])}] " + ' '.join(x[0] for x in W[i:i + 14]) for i in range(0, len(W), 14) if (a_ is None or a_ <= W[i][1] < b_))
HOOKW = re.compile(r'\b(secret\w*|greșeal\w*|greșit\w*|nimeni|niciodat[ăa]|adev[ăa]r\w*|problem\w*|de ce|banii|bani|mili\w+|euro|lei|dolari|prost\w*|pericol\w*|incredibil|fals\w*|minciun\w*|trebuie)\b', re.I)
def lscore(a, b):
    sg = [x for x in SG if x[0] >= a - .3 and x[1] <= b + .3]
    if not sg: return 0
    txt = ' '.join(x[2] for x in sg); d = max(1, sg[-1][1] - sg[0][0]); rate = len(txt.split()) / d
    gaps = sum(1 for p, q in zip(sg, sg[1:]) if q[0] - p[1] > 1.5)
    s = 3 + min(2.5, max(0, rate - 1.6) * 1.6) + min(1.5, txt.count('?') * .5 + txt.count('!') * .4) + min(1.2, len(HOOKW.findall(txt)) * .3) + min(.8, len(re.findall(r'\d+', txt)) * .2) - gaps * .6
    f = sg[0][2].split()
    if f and nrm(f[0]) in OPW: s -= 1.5
    return max(1, min(10, s))
def local_ideas(n):
    cand = []
    for i, x in enumerate(SG):
        for tgt in (LO + 8, (LO + HI) / 2):
            e = None
            for y in SG[i:]:
                if y[1] - x[0] >= tgt: e = y[1]; break
            if e and e - x[0] <= HI: cand.append((lscore(x[0], e), x[0], e))
    cand.sort(reverse=True); out = []
    for sc, a_, e in cand:
        if any(min(e, o['end']) - max(a_, o['start']) > 0 for o in out): continue
        t = SG[min(range(len(SG)), key=lambda j: abs(SG[j][0] - a_))][2].split()
        out.append({'start': a_, 'end': e, 'score': round(sc, 1), 'title': ' '.join(t[:7]), 'hooks': [' '.join(t[:8])], 'why': 'ales local: ritm, întrebări, cifre', 'desc': '', 'keys': [], 'broll': []})
        if len(out) >= n: break
    return out
def cand_tr(m): return '\n--\n'.join(tr_text(c['start'] - 15, c['end'] + 8) for c in local_ideas(m))
def gen_ideas(n):
    # un singur apel AI: pe episoade lungi trimite doar ferestrele candidate alese local (mai putine apeluri, mai putine token-uri)
    tot = W[-1][2]; lg = tot > float(J.get('chunk_s', 2400)) * 1.8
    for od, tr in ((('nvidia', 'gemini'), cand_tr(n * 3) if lg else tr_text()), (('groq',), cand_tr(n * 2))):
        try: return llm(iprompt(n, tr), od)
        except Exception as e: print('llm esuat:', str(e)[:160], flush=True)
    print('fara AI: selectie locala', flush=True); return local_ideas(n)
def analyze():
    prog(3, 'Descarc audiul din YouTube'); T3 = time.time(); p = None
    for cl in CL + [None]:
        p = yt(['-f', 'ba/b', '-o', 'a.%(ext)s'], CK, cl)
        if p.returncode == 0: break
    if p.returncode: fail('cookies' if ('Sign in' in p.stderr or 'not a bot' in p.stderr) else 'download', p.stderr)
    mark('descarcare_audio', T3); title = ''
    try:
        q = yt(['--skip-download', '--print', '%(title)s'], CK, None); title = q.stdout.strip().split('\n')[0][:140] if q.returncode == 0 else ''
    except Exception: pass
    sp.run(['ffmpeg', '-y', '-v', 'error', '-i', glob.glob('a.*')[0], '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'libmp3lame', '-b:a', '24k', '-f', 'segment', '-segment_time', '1200', 'c%03d.mp3'], check=True)
    prog(12, 'Transcriu în română'); T1 = time.time(); transcribe(); mark('transcriere', T1)
    if not W: fail('groq', 'transcript gol')
    prog(38, 'AI caută cele mai bune momente'); T2 = time.time()
    L = gen_ideas(N + 3); mark('selectie_ai', T2)
    ws = [x[0] for x in SG] or [w[1] for w in W]; we = [x[1] for x in SG] or [w[2] for w in W]; cands = []
    for c in sorted([x for x in L if isinstance(x, dict) and isinstance(x.get('start'), (int, float)) and isinstance(x.get('end'), (int, float))], key=lambda c: -float(c.get('score') or 0)):
        if c.get('violates'): continue
        s = min(ws, key=lambda x: abs(x - c['start'])); e = min(min(we, key=lambda x: abs(x - c['end'])), s + HI)
        if e - s < LO - 5: continue
        c = {**c, 'start': s, 'end': e}
        try: refine_bounds(c)
        except Exception as e_: print('limite:', e_, flush=True)
        if any(min(c['end'], d['end']) - max(c['start'], d['start']) > 0.3 * min(c['end'] - c['start'], d['end'] - d['start']) for d in cands): continue
        cands.append(c)
    cands = cands[:N]
    if not cands: fail('gemini', 'AI-ul nu a găsit momente potrivite')
    Wc = [w for w in W if not is_fill(w[0])]; ideas = []
    for k, c in enumerate(cands):
        words = [[w[0], round(w[1], 2), round(w[2], 2)] for w in Wc if c['start'] - 8 <= w[1] <= c['end'] + 8]
        txt = ' '.join(w[0] for w in Wc if c['start'] <= w[1] <= c['end'])
        hooks = [h for h in (c.get('hooks') or ([c['hook']] if c.get('hook') else [])) if isinstance(h, str) and h.strip()][:3] or [str(c.get('title') or '')[:60]]
        br = [{'at': round(float(b['at']), 1), 'q': str(b['q'])[:40]} for b in (c.get('broll') or []) if isinstance(b, dict) and isinstance(b.get('at'), (int, float)) and b.get('q') and c['start'] <= b['at'] <= c['end']][:3]
        ideas.append({'k': k, 'start': round(c['start'], 2), 'end': round(c['end'], 2), 'dur': round(c['end'] - c['start']), 'score': round(float(c.get('score') or 0), 1), 'title': str(c.get('title') or hooks[0])[:90],
                      'hooks': hooks, 'why': str(c.get('why') or c.get('reason') or '')[:200], 'desc': str(c.get('desc') or '')[:300], 'keys': [x for x in (c.get('keys') or []) if isinstance(x, str)][:10], 'broll': br, 'text': txt[:240], 'words': words})
    json.dump({'v': 1, 'url': URL, 'title': title, 'dur': round(W[-1][2]), 'ideas': ideas}, open(OUT + '/ideas.json', 'w'), ensure_ascii=False)
    open(OUT + '/dest.txt', 'w').write(JOB); auto = bool(J.get('auto')); done_ok({'n': len(ideas), 'auto': auto}, 'ideas')
    if auto: auto_prepare(ideas)

def pub(d):
    r = sp.run(['python3', 'store.py', 'publish', open(d + '/dest.txt').read().strip(), d], capture_output=True, text=True)
    print((r.stdout + r.stderr)[-300:], flush=True); return r.returncode == 0

def auto_prepare(ideas):
    global SOFT
    n = len(ideas); T = time.time()
    prog(36, 'Salvez ideile'); ok_ = False
    for _ in range(3):
        if pub(OUT): ok_ = True; break
        time.sleep(5)
    if not ok_: return  # lasa publicarea normala din workflow sa incerce din nou
    os.remove(OUT + '/kind.txt')  # deja publicat; workflow-ul nu mai republica
    ready = 0; prog(40, 'Idei salvate. Pregătesc momentele…', ideas=1, ready=0); SOFT = True
    from concurrent.futures import ThreadPoolExecutor
    def pre(k):
        if k >= n: return
        try: dl_segment(max(0.0, ideas[k]['start'] - 6), ideas[k]['end'] + 6, f'seg{k}')
        except BaseException as e: print('descarcare anticipata esuata', k, e, flush=True); [os.remove(z) for z in glob.glob(f'seg{k}.*')]
    ex = ThreadPoolExecutor(1); nxt = ex.submit(pre, 0)
    for i, idea in enumerate(ideas):
        if time.time() - T > 110 * 60: print('timp depasit, opresc pregatirea automata', flush=True); break
        od = f'auto/{i}'; shutil.rmtree(od, ignore_errors=True); nxt.result(); nxt = ex.submit(pre, i + 1)
        def pg(p, t, i=i): prog(int(40 + (i + p / 100) / n * 58), f'{i + 1}/{n}: {t}', ideas=1, ready=ready)
        try:
            prepare_one(idea, od, f'{JOB}_{i}', JOB, pg, True, f'seg{i}')
            if pub(od): ready += 1
        except Exception as e: print('ideea', i, 'nu s-a pregatit:', e, flush=True)
        shutil.rmtree(od, ignore_errors=True)
        for z in glob.glob(f'seg{i}.*') + glob.glob(f'low_seg{i}.*'): os.remove(z)
        prog(int(40 + (i + 1) / n * 58), f'{i + 1}/{n} gata', ideas=1, ready=ready)
    try: nxt.result()
    except BaseException: pass
    ex.shutdown(wait=False)
    SOFT = False; prog(99, 'Gata', ideas=1, ready=ready)

# ======================= 2. PREGATIRE: o idee -> proxy + master + scene =======================
def pexels(q):
    if not C.get('pexels'): return []
    try:
        r = requests.get('https://api.pexels.com/videos/search', headers={'Authorization': C['pexels']}, params={'query': q, 'per_page': 6, 'orientation': 'portrait', 'size': 'medium'}, timeout=25)
        out = []
        for v in r.json().get('videos', []):
            fl = [f for f in v.get('video_files', []) if f.get('file_type') == 'video/mp4' and f.get('width') and 540 <= f['width'] <= 1080]
            if not fl: continue
            f = min(fl, key=lambda f: abs(f['width'] - 720))
            out.append({'id': v['id'], 'th': v.get('image', ''), 'url': f['link'], 'd': v.get('duration', 0)})
            if len(out) >= 4: break
        return out
    except Exception as e: print('pexels', q, e, flush=True); return []
def fa_of(S_):
    fr = [sorted(x, key=lambda q: q[0])[:2] for x in S_ if len(x) >= 2]
    if len(fr) < max(2, 0.2 * len(S_)): return None
    return [[float(np.mean([x[k][i] for x in fr])) for i in range(4)] for k in (0, 1)]
def thin(pts, step=0.5):
    out = []; last = -9
    for t, v in pts:
        if t - last >= step: out.append([round(t, 2), round(v, 4)]); last = t
    return out
def smooth(v, k=5):
    v = np.array(v, float)
    return np.convolve(np.pad(v, k // 2, mode='edge'), np.ones(k) / k, mode='valid') if len(v) >= 3 else v
MODELS = False
def prepare_one(idea, out, pid, aid, pg=None, auto=False, seg='seg0'):
    global MODELS
    prog_ = pg or prog; os.makedirs(out, exist_ok=True)
    s0 = max(0.0, idea['start'] - 6); e0 = idea['end'] + 6
    T3 = time.time()
    if not os.path.exists(f'{seg}.mp4'): prog_(5, 'Descarc momentul din YouTube'); dl_segment(s0, e0, seg)
    mark('descarcare', T3)
    w, h, fps, dur = probe(f'{seg}.mp4'); cw = min(w, int(h * 9 / 16) // 2 * 2)
    prog_(35, 'Fac previzualizarea pentru editor')
    ph = min(540, h) // 2 * 2; rt = ['-crf', '25', '-maxrate', '4M', '-bufsize', '8M'] if auto else ['-crf', '23', '-maxrate', '6M', '-bufsize', '12M']
    sp.run(['ffmpeg', '-y', '-v', 'error', '-i', f'{seg}.mp4', '-filter_complex', f'[0:v]split=2[a][b];[b]scale=-2:{ph}[p]',
            '-map', '[a]', '-map', '0:a?', '-c:v', 'libx264', '-preset', 'veryfast', *rt, '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', f'{out}/master.mp4',
            '-map', '[p]', '-map', '0:a?', '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '29', '-g', '15', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '80k', '-movflags', '+faststart', f'{out}/proxy.mp4'], check=True)
    prog_(55, 'Detectez scenele și oamenii'); T4 = time.time()
    if not MODELS: load_models(); MODELS = True
    from concurrent.futures import ThreadPoolExecutor
    f = f'{out}/master.mp4'; J.setdefault('layout', 'auto'); a0 = 0.0; b0 = dur
    with ThreadPoolExecutor(2) as ex_: fsh_ = ex_.submit(shots, f, a0, b0 - a0); smp = faces_for(f, a0, b0 - a0, w, h); sh_ = fsh_.result()
    cuts = [x for x in sh_ if x - a0 >= 0.6 and b0 - x >= 0.6]; ed = [a0]
    for x in cuts:
        if x - ed[-1] >= 0.6: ed.append(x)
    ed.append(b0); ed2 = []
    for x, y in zip(ed, ed[1:]): ed2 += [x] + [z for z in runs(smp, a0, x, y) if z - x >= 0.6 and y - z >= 0.6]
    ed = ed2 + [b0]; scenes = []
    for x, y in zip(ed, ed[1:]):
        S_ = [smp[j] for j in range(len(smp)) if x <= a0 + j / 3 < y]; md = decide(S_, w, h, cw)
        mode = {'one': 'crop', 'wide': 'wide', 'two': 'split'}.get(md[0], 'crop')
        if mode == 'crop' and md[1] in (None, 'multi') and smp and w / h >= 1.3:
            wf = [max(q[4] for q in s_) for s_ in S_ if s_]
            if not (len(wf) >= 0.4 * len(S_) and float(np.median(wf)) >= 0.09) and S_: mode = 'wide'
        if w / h < 1.3: mode = 'crop'
        tr = []; tr2 = [[], []]; fa = fa_of(S_)
        for j in range(len(smp)):
            t_ = a0 + j / 3
            if not (x - 0.3 <= t_ < y + 0.3) or not smp[j]: continue
            l_ = min(q[0] - q[2] / 2 for q in smp[j]); r_ = max(q[0] + q[2] / 2 for q in smp[j]); tr.append((t_, (l_ + r_) / 2 / w))
            if fa:
                for k in (0, 1):
                    q = min(smp[j], key=lambda z: abs(z[0] - fa[k][0]))
                    if abs(q[0] - fa[k][0]) < 0.25 * w: tr2[k].append((t_, q[0] / w))
        if tr: v = smooth([v for _, v in tr], 5); tr = [(t, float(u)) for (t, _), u in zip(tr, v)]
        for k in (0, 1):
            if len(tr2[k]) >= 3: v = smooth([v for _, v in tr2[k]], 7); tr2[k] = [(t, float(u)) for (t, _), u in zip(tr2[k], v)]
        cx0 = float(np.median([v for _, v in tr])) if tr else 0.5
        scenes.append({'a': round(x, 2), 'b': round(y, 2), 'mode': mode, 'n': int(np.median([len(q) for q in S_])) if S_ else 0, 'cx': round(cx0, 4), 'tr': thin(tr), 'fa': fa, 'tr2': [thin(tr2[0]), thin(tr2[1])] if fa else None})
        print(f'scena [{x:.1f}-{y:.1f}s] oameni={scenes[-1]["n"]} -> {mode}', flush=True)
    mark('analiza', T4); prog_(85, 'Caut imagini B-roll'); br = []
    for b in idea.get('broll', []): br.append({'at': round(b['at'] - s0, 1), 'q': b['q'], 'c': pexels(b['q'])})
    json.dump({'v': 1, 'pid': pid, 'aid': aid, 'idea': {k: idea[k] for k in idea if k != 'words'}, 'w': w, 'h': h, 'fps': fps, 'dur': round(dur, 2), 't0': round(s0, 2), 'cw': cw,
               'a': round(idea['start'] - s0, 2), 'b': round(idea['end'] - s0, 2), 'words': [[x[0], round(x[1] - s0, 2), round(x[2] - s0, 2)] for x in idea['words']], 'scenes': scenes, 'broll': br, 'src_h': h}, open(out + '/prep.json', 'w'), ensure_ascii=False)
    open(out + '/dest.txt', 'w').write(pid); open(out + '/kind.txt', 'w').write('prep')

def prepare():
    prepare_one(J['idea'], OUT, JOB, J.get('aid'))
    done_ok({}, 'prep')

# ======================= 3. RANDARE: clipul din editor =======================
def render():
    """Randare in LOT: items = [{pid, spec}, ...] (sau vechiul {pid, spec}). Un singur job = o singura instalare,
    sursele se iau in paralel, clipurile se randeaza cate W odata, un singur publish la sfarsit."""
    global SOFT
    from concurrent.futures import ThreadPoolExecutor, as_completed
    items = J.get('items') or [{'pid': J['pid'], 'spec': J['spec']}]
    BASE = dict(J); NI = len(items); ncpu = os.cpu_count() or 2
    W = 1 if NI == 1 else (3 if ncpu >= 4 else 2 if ncpu >= 2 else 1); W = min(W, NI); TH = max(2, -(-ncpu // W))
    own = os.environ.get('OWNER'); hd = {'Authorization': 'Bearer ' + os.environ.get('STORAGE_TOKEN', ''), 'Accept': 'application/vnd.github.raw+json'}
    prog(6, f'Iau sursele ({NI} clip{"uri" if NI != 1 else ""})'); T3 = time.time()
    pids = sorted({it['pid'] for it in items}); MF = {}; PR = {}
    def dl(pid):
        fn = f'master_{pids.index(pid)}.mp4'; last = 0
        for t in range(3):
            try:
                r = requests.get(f'https://api.github.com/repos/{own}/klipro-storage/contents/{pid}/master.mp4?ref=clips', headers=hd, stream=True, timeout=(15, 120))
                last = r.status_code
                if r.status_code == 404: break
                if r.status_code != 200: time.sleep(2 + 3 * t); continue
                with open(fn, 'wb') as fo:
                    for ch in r.iter_content(1 << 20): fo.write(ch)
                return pid, fn, 200
            except Exception as e: last = repr(e)[:60]; time.sleep(2 + 3 * t)
        return pid, None, last
    with ThreadPoolExecutor(max_workers=4) as ex:
        for pid, fn, st in ex.map(dl, pids):
            if fn: MF[pid] = fn; PR[pid] = probe(fn)
            else: print(f'sursa {pid} lipsa ({st})', flush=True)
    mark('sursa', T3)
    # B-roll prefetch in paralel
    BR = {}
    def dlb(a):
        n, k, url = a; fn = f'b{n}_{k}.mp4'
        try:
            rr = requests.get(url, timeout=(10, 40), stream=True); assert rr.status_code == 200
            with open(fn, 'wb') as fo:
                for ch in rr.iter_content(1 << 20): fo.write(ch)
            assert 20000 < os.path.getsize(fn) < 60 * 1024 * 1024
            return (n, k), fn
        except Exception as e: print('b-roll', n, k, 'nu s-a putut lua:', repr(e)[:80], flush=True); return (n, k), None
    want = [(n, k, bi['url']) for n, it in enumerate(items) for k, bi in enumerate(it['spec'].get('broll', []))]
    if want:
        with ThreadPoolExecutor(max_workers=6) as ex: BR = dict(ex.map(dlb, want))
    get_fonts(); SOFT = True; T4 = time.time(); built = []; fails = []
    for n, it in enumerate(items):
        spec = it['spec']; pid = it['pid']; ttl = spec.get('title') or f'clip {n + 1}'
        try:
            if pid not in MF: raise RuntimeError('sursa nu mai există (au trecut 48 h)')
            J.clear(); J.update(BASE); style = spec.get('style', {}); J.update(style)
            f0 = MF[pid]; w, h, fps, dur = PR[pid]; cw = min(w, int(h * 9 / 16) // 2 * 2)
            try: os.remove(f'seg{n}.mp4')
            except OSError: pass
            os.symlink(os.path.abspath(f0), f'seg{n}.mp4')
            a = max(0.0, float(spec['a'])); b = min(dur, float(spec['b'])); sn = lambda t: round(t * fps) / fps; a = sn(a); b = sn(b); D = b - a
            if D < 3: raise RuntimeError('clip prea scurt')
            sc = sorted(spec.get('scenes') or [{'a': 0, 'b': dur, 'mode': 'crop'}], key=lambda s: s['a'])
            bounds = sorted({a, b, *[sn(s['a']) for s in sc if a + 0.3 < s['a'] < b - 0.3]}); subs = []; TW = {}; TXS = {}
            for x, y in zip(bounds, bounds[1:]):
                if y - x < 2 / fps: continue
                mid = (x + y) / 2; s_ = next((s for s in sc if s['a'] <= mid < s['b']), sc[-1]); mode = s_.get('mode', 'crop')
                if mode == 'split' and not s_.get('fa'): mode = 'wide'
                if mode == 'split':
                    fa = [list(q) for q in s_['fa']]; c2 = two_crops(fa, w, h); tr = [[], []]
                    for k in (0, 1):
                        for t_, cx in (s_.get('tr2') or [[], []])[k]: tr[k].append((t_, float(np.clip(cx * w - c2[0][0] / 2, 0, w - c2[0][0]))))
                    TW[id(fa)] = tr; md = ('two', fa)
                elif mode == 'wide': md = ('wide', None)
                else:
                    key = ('s', id(s_)); md = ('one', key)
                    if s_.get('mx') is not None: TXS[key] = [(x, float(np.clip(s_['mx'] * w - cw / 2, 0, w - cw)))]
                    else: TXS[key] = [(t_, float(np.clip(cx * w - cw / 2, 0, w - cw))) for t_, cx in (s_.get('tr') or [])] or [(x, float(np.clip(s_.get('cx', 0.5) * w - cw / 2, 0, w - cw)))]
                subs.append({'a': x, 'b': y, 'mode': md})
                print(f'clip {n + 1}: scena [{x:.1f}-{y:.1f}s] -> {mode}', flush=True)
            if not subs: subs = [{'a': a, 'b': b, 'mode': ('one', None)}]
            def Xf(sb):
                if sb['mode'][0] == 'two': return xf2(TW, sb, w, h)
                P_ = [(tt, x) for tt, x in TXS.get(sb['mode'][1], []) if sb['a'] - 0.5 <= tt <= sb['b'] + 0.5]
                if not P_: return f'{(w - cw) / 2:.1f}'
                if len(P_) == 1 or J.get('fix'): return f'{float(np.median([x for _, x in P_])):.1f}'
                pts = [(max(0.0, tt - sb['a']), float(y)) for tt, y in P_]
                return xexpr(pts, f'{pts[0][1]:.1f}')
            words = [x for x in spec.get('words', []) if a - 0.15 <= x[1] and x[2] <= b + 0.2]
            CW = [(u, max(0.0, s - a), min(D, e - a)) for u, s, e in words]; CW = [(u, s, e if e > s else s + 0.2) for u, s, e in CW]
            splits = [(sb['a'] - a, sb['b'] - a) for sb in subs if sb['mode'][0] == 'two']
            hook = (spec.get('hook') or '').strip(); c = {'hook': hook, 'keys': spec.get('keys', [])}
            J['hook'] = bool(hook) and style.get('hook', True)
            open(f'c{n}.ass', 'w').write(ass(c, CW, D, splits))
            fg = fgraph(n, [(a, b)], [subs], [0.0], w, h, cw, lambda off, ln: None, Xf)
            tail = f',ass=c{n}.ass:fontsdir=fonts[vo]'; assert fg.endswith(tail)
            ins = []; extra = ''; n_b = 0; last = 'vb0'
            for k, bi in enumerate(spec.get('broll', [])):
                ra = max(0.0, float(bi['a']) - a); rb = min(D, float(bi['b']) - a); fn = BR.get((n, k))
                if rb - ra < 0.5 or not fn: continue
                n_b += 1; ins += ['-i', fn]; ix = n_b
                extra += f"[{ix}:v]fps=30,trim=duration={rb - ra:.3f},setpts=PTS-STARTPTS+{ra:.3f}/TB,scale={OW}:{OH}:force_original_aspect_ratio=increase,crop={OW}:{OH},setsar=1[bk{ix}];[{last}][bk{ix}]overlay=enable='between(t,{ra:.3f},{rb:.3f})':eof_action=pass[vb{ix}];"; last = f'vb{ix}'
            fg = fg[:-len(tail)] + '[vb0];' + extra + f'[{last}]ass=c{n}.ass:fontsdir=fonts[vo]'
            open(f'fg{n}.txt', 'w').write(fg)
            cmd = ['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'anullsrc=d=0.1', *ins, '-filter_complex_script', f'fg{n}.txt', '-map', '[vo]', '-map', '[ac]', '-c:v', 'libx264', '-preset', 'veryfast', '-profile:v', 'high', '-crf', '19', '-maxrate', '9M', '-bufsize', '18M', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-threads', str(TH), '-movflags', '+faststart', '-c:a', 'aac', '-b:a', '160k', f'{OUT}/clip{n + 1}.mp4']
            built.append({'n': n, 'D': D, 'h': h, 'cmd': cmd, 'hook': hook, 'spec': spec, 'ttl': ttl})
        except Exception as e:
            print(f'clip {n + 1} nu se poate pregăti: {e!r}', flush=True); fails.append({'title': ttl, 'why': str(e)[:140]})
    SOFT = False; mark('pregatire', T4)
    if not built: fail('render', '; '.join(f['why'] for f in fails) or 'nimic de randat')
    def work(bt):
        t = time.time(); n = bt['n']; r = sp.run(bt['cmd'], capture_output=True, text=True)
        if r.returncode != 0: return bt, False, 'ffmpeg: ' + (r.stderr or '')[-240:], [], round(time.time() - t)
        sp.run(['ffmpeg', '-y', '-v', 'error', '-ss', '1.0', '-i', f'{OUT}/clip{n + 1}.mp4', '-frames:v', '1', '-vf', 'scale=360:-2', '-q:v', '4', f'{OUT}/thumb{n + 1}.jpg'])
        bad, warn = qc(n, bt['D'])
        return bt, not bad, '; '.join(bad), warn, round(time.time() - t)
    prog(30, f'Randez {len(built)} clip{"uri" if len(built) != 1 else ""} 1080x1920 ({W} odată)'); T5 = time.time(); ok = []; secs = {}; done = 0
    with ThreadPoolExecutor(max_workers=W) as ex:
        for fu in as_completed([ex.submit(work, bt) for bt in built]):
            bt, good, why, warn, s_ = fu.result(); done += 1; secs[bt['n'] + 1] = s_
            if good: ok.append((bt, warn))
            else:
                fails.append({'title': bt['ttl'], 'why': why[:200]})
                for fx in (f'{OUT}/clip{bt["n"] + 1}.mp4', f'{OUT}/thumb{bt["n"] + 1}.jpg'):
                    try: os.remove(fx)
                    except OSError: pass
            print(f'clip {bt["n"] + 1}: {"ok" if good else "EȘUAT " + why[:80]} în {s_}s', flush=True)
            prog(30 + int(65 * done / len(built)), f'Randat {done}/{len(built)}')
    mark('randare', T5)
    if not ok: fail('render', 'control calitate: ' + '; '.join(f['why'] for f in fails)[:240])
    ok.sort(key=lambda z: z[0]['n'])
    meta = [{'file': f'clip{bt["n"] + 1}.mp4', 'hook': bt['hook'], 'desc': bt['spec'].get('desc', ''), 'reason': bt['spec'].get('title', ''), 'score': bt['spec'].get('score', 0), 'dur': round(bt['D'], 1), 'src_h': bt['h'], 'qc': warn} for bt, warn in ok]
    json.dump(meta, open(OUT + '/meta.json', 'w'), ensure_ascii=False); open(OUT + '/dest.txt', 'w').write(JOB)
    done_ok({'n': len(ok), 'failed': fails, 'workers': W, 'cpu': ncpu, 'clip_s': secs}, 'clips')

try:
    {'analyze': analyze, 'prepare': prepare, 'render': render}[MODE]()
except SystemExit: raise
except Exception as e:
    traceback.print_exc(); fail('render' if MODE == 'render' else 'crash', repr(e))
