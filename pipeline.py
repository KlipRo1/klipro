import os, sys, json, glob, time, subprocess as sp, requests, cv2, numpy as np
JF, CF, CK, OUT = sys.argv[1:5]
J = json.load(open(JF)); C = json.load(open(CF))
for v in (C.get('groq'), C.get('gemini')):
    if v: print('::add-mask::' + v)
URL = J['url']; N = int(J.get('clips', 5)); LO = int(J.get('min', 40)); HI = int(J.get('max', 60))
Q = 720 if J.get('q') == '720' else 1080
OH = 1920 if Q == 1080 else 1280; OW = OH * 9 // 16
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
    try: return int(sp.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=height', '-of', 'csv=p=0', f], capture_output=True, text=True).stdout.strip() or 0) >= min(Q, 720)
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
                          data=[('model', 'whisper-large-v3'), ('language', 'ro'), ('response_format', 'verbose_json'), ('timestamp_granularities[]', 'word'), ('timestamp_granularities[]', 'segment')], timeout=300)
        if r.status_code != 429: break
        time.sleep(30)
    if r.status_code != 200: fail('groq', r.text)
    prog(15 + int(20 * (i + 1) / len(CH)), f'Transcriu partea {i + 1}/{len(CH)}')
    W += [(w['word'].strip(), w['start'] + i * 1200, w['end'] + i * 1200) for w in r.json().get('words', [])]
    SG += [(x['start'] + i * 1200, x['end'] + i * 1200, x['text'].strip()) for x in r.json().get('segments', []) if x.get('text', '').strip()]
if not W: fail('download', 'transcript gol')
mark('transcriere', T1)
T = '\n'.join(f'[{int(a)}] {t}' for a, b, t in SG) if SG else '\n'.join(f"[{int(W[i][1])}] " + ' '.join(x[0] for x in W[i:i + 14]) for i in range(0, len(W), 14))

# 3. Gemini alege momentele
P = f"""Ești editor expert de shorts (TikTok, Reels, YouTube Shorts). Mai jos e transcriptul în română, cu timp în secunde [t].
Alege cele mai bune {N} momente. Fiecare: între {LO} și {HI} secunde, începe la începutul unei replici [t] și se termină la sfârșitul unei replici (nu tăia în mijlocul ideii).
Criterii: 1) începe direct cu ideea (afirmație, întrebare sau conflict care prinde în 3 secunde; fără „salut", „deci", „ok" sau introduceri); 2) are sens singur, fără context; 3) ultima propoziție e concluzia sau punchline-ul, ca omul să reia clipul; 4) emoție, surpriză, opinie tăioasă sau cifră concretă; evită digresiuni și momente fără energie.
Reguli de campanie (clipul NU are voie să le încalce): {J.get('rules') or 'nu există'}
Răspunde DOAR cu JSON: [{{"start":sec,"end":sec,"hook":"max 8 cuvinte, română CU diacritice corecte, cea mai tare idee sau replică din clip, curiozitate sau afirmație îndrăzneață, adevărată, fără emoji","desc":"descriere de postare, 1-2 propoziții + 3-5 hashtaguri","reason":"scurt","score":1-10,"violates":true/false,"emph":[max 3 secunde absolute ale replicilor cele mai puternice],"keys":[max 6 cuvinte cheie din clip, exact cum apar în transcript]}}]
Transcript:
{T}"""
prog(38, 'AI alege cele mai bune momente'); T2 = time.time(); txt = None
for m in os.environ.get('GM', 'gemini-3.8-flash,gemini-3.6-flash,gemini-3.5-flash-lite').split(','):
    r = requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent', headers={'x-goog-api-key': C['gemini']},
                      json={'contents': [{'parts': [{'text': P}]}], 'generationConfig': {'responseMimeType': 'application/json'}}, timeout=300)
    if r.status_code == 200:
        try: txt = r.json()['candidates'][0]['content']['parts'][0]['text']; break
        except Exception: pass
mark('selectie_ai', T2)
if not txt: fail('gemini', r.text)
L = json.loads(txt[txt.find('['):txt.rfind(']') + 1])
ws = [x[0] for x in SG] or [w[1] for w in W]; we = [x[1] for x in SG] or [w[2] for w in W]; cl = []
for c in sorted(L, key=lambda c: -c.get('score', 0)):
    if c.get('violates'): continue
    s = min(ws, key=lambda x: abs(x - c['start'])); e = min(min(we, key=lambda x: abs(x - c['end'])), s + HI)
    if e - s < LO - 5 or any(s < b['end'] and e > b['start'] for b in cl): continue
    cl.append({**c, 'start': s, 'end': e})
cl = cl[:N]
if not cl: fail('nomoments')
prog(45, f'{len(cl)} momente alese, încep randarea')

# 4. subtitrari + hook (ASS)
CAPS = {
    'simplu':  dict(sz=62, b=-1, prim='&H00FFFFFF', sec='&H00FFFFFF', oc='&H00000000', ol=0, sh=3, up=0, mw=1, mc=99, cur=None, pop=0, key=None),
    'clasic':  dict(sz=64, b=-1, prim='&H00FFFFFF', sec='&H00FFFFFF', oc='&H00000000', ol=6, sh=0, up=1, mw=3, mc=18, cur='&H00FFFF&', pop=118, key='&H5A5AFF&'),
    'hormozi': dict(sz=76, b=-1, prim='&H00FFFFFF', sec='&H00FFFFFF', oc='&H00000000', ol=9, sh=3, up=1, mw=2, mc=14, cur='&H00FF66&', pop=125, key='&H00D7FF&'),
    'pop':     dict(sz=108, b=-1, prim='&H00FFFFFF', sec='&H00FFFFFF', oc='&H00000000', ol=10, sh=0, up=1, mw=1, mc=99, cur='&H00FFFFFF&', pop=135, key='&H00E1FF&', mv=560),
    'karaoke': dict(sz=58, b=-1, prim='&H0000E1FF', sec='&H00FFFFFF', oc='&H00000000', ol=5, sh=0, up=1, mw=4, mc=26, cur=None, pop=0, key=None, kar=1),
    'minimal': dict(sz=56, b=0, prim='&H00FFFFFF', sec='&H00FFFFFF', oc='&H00000000', ol=0, sh=4, up=0, mw=5, mc=30, cur=None, pop=0, key=None),
    'neon':    dict(sz=62, b=-1, prim='&H00FFFFFF', sec='&H00FFFFFF', oc='&H00FFFF00', ol=3, sh=0, up=1, mw=3, mc=18, cur='&HFF50FF&', pop=0, key=None, glow=1),
}
def hdr(st):
    return ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
            f"Style: S,Montserrat,{st['sz']},{st['prim']},{st['sec']},{st['oc']},&H96000000,{st['b']},0,0,0,100,100,0,0,1,{st['ol']},{st['sh']},2,150,150,{st.get('mv', 640)},1\n"
            "Style: H,Montserrat,56,&H00FFFFFF,&H00FFFFFF,&H002E1DE1,&H00000000,-1,0,0,0,100,100,0,0,3,16,0,8,120,120,300,1\n"
            "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n")
def tm(t): return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"
def fm(j, x, k, fx, ks, st):
    u = x[0].upper() if st['up'] else x[0]
    if st['cur'] is None: return u
    if j == k: return '{\\c' + st['cur'] + ('\\fscx' + str(st['pop']) + '\\fscy' + str(st['pop']) + '\\t(0,140,\\fscx100\\fscy100)' if (fx and st['pop']) else '') + '}' + u + '{\\r}'
    return ('{\\c' + st['key'] + '}' + u + '{\\r}') if (fx and st['key'] and x[0].lower().strip('.,!?') in ks) else u
def groups(CW, st):
    G = []; cur = []
    for x in CW:
        if cur and (len(cur) >= st['mw'] or sum(len(z[0]) for z in cur) + len(x[0]) > st['mc']): G.append(cur); cur = []
        cur.append(x)
    if cur: G.append(cur)
    return G
def ass(c, CW, d):
    st = CAPS.get(J.get('cap'), CAPS['clasic']); fx = J.get('fx', True); ks = {k.lower().strip('.,!?') for k in c.get('keys', []) if isinstance(k, str)}; s = hdr(st)
    if J.get('hook', True) and c.get('hook'):
        s += f"Dialogue: 0,{tm(0)},{tm(3.1)},H,,0,0,0,,{{\\fad(100,300)" + ("\\fscx70\\fscy70\\t(0,200,\\fscx100\\fscy100)" if fx else "") + f"}}{c['hook'].upper()}\n"
    if J.get('subs', True):
        for G in groups(CW, st):
            if st.get('kar'):
                t = ''.join('{\\kf' + str(max(1, round(((G[k + 1][1] if k + 1 < len(G) else w[2]) - w[1]) * 100))) + '}' + (w[0].upper() if st['up'] else w[0]) + ' ' for k, w in enumerate(G)).strip()
                s += f"Dialogue: 0,{tm(G[0][1])},{tm(G[-1][2] + 0.1)},S,,0,0,0,,{t}\n"; continue
            for k, w in enumerate(G):
                b = G[k + 1][1] if k + 1 < len(G) else w[2]
                if st.get('glow'): s += f"Dialogue: 0,{tm(w[1])},{tm(b)},S,,0,0,0,,{{\\1a&HFF&\\3c&HFFFF00&\\bord9\\blur9}}{' '.join(x[0].upper() for x in G)}\n"
                s += f"Dialogue: 1,{tm(w[1])},{tm(b)},S,,0,0,0,,{' '.join(fm(j, x, k, fx, ks, st) for j, x in enumerate(G))}\n"
    return s

# pauze taiate (jump cuts) din timestamp-urile cuvintelor
GAP = 0.4; EDGE = 0.1
def keeps(t0, t1, s0, fps):
    ws = [w for w in W if w[1] >= t0 - 0.15 and w[2] <= t1 + 0.2]; K = []; a = t0 - 0.1
    if J.get('cuts', True):
        for p, q in zip(ws, ws[1:]):
            if q[1] - p[2] > GAP: K.append((a, p[2] + EDGE)); a = q[1] - EDGE
    K.append((a, t1 + 0.2)); sn = lambda t: round((t - s0) * fps) / fps
    return [(sn(a), sn(b)) for a, b in K if sn(b) - sn(a) >= 2 / fps]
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
def fgraph(K, X, Z, cw, h, i):
    n = len(K); p = ''
    for k, (a, b) in enumerate(K): p += f"movie=seg{i}.mp4:seek_point={max(0, a - 0.5):.3f}:streams=dv+da[mv{k}][ma{k}];[mv{k}]trim=start={a:.4f}:end={b:.4f},setpts=PTS-STARTPTS[v{k}];[ma{k}]atrim=start={a:.4f}:end={b:.4f},asetpts=PTS-STARTPTS,afade=t=in:d=0.01,afade=t=out:st={b - a - 0.01:.4f}:d=0.01[a{k}];"
    p += ''.join(f'[v{k}][a{k}]' for k in range(n)) + f'concat=n={n}:v=1:a=1[vc][ac0];[ac0]loudnorm=I=-14:TP=-1.5:LRA=9[ac];'
    sc = f"scale=w='trunc({OW}*{Z}/2)*2':h='trunc({OH}*{Z}/2)*2':eval=frame:flags=lanczos,crop={OW}:{OH}" if Z else f'scale={OW}:{OH}:flags=lanczos'
    return p + f"[vc]crop={cw}:{h}:'{X}':0,{sc},unsharp=5:5:0.5,ass=c{i}.ass[vo]"

# 5. randare: ffmpeg (tracking, taieri, zoom, subtitrari) multi-thread, clipuri in paralel
from concurrent.futures import ThreadPoolExecutor
import shutil, threading
done = [0]; lock = threading.Lock(); YU = None
if J.get('track', True):
    try:
        bb = requests.get('https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx', timeout=60).content
        if len(bb) > 100000: open('yunet.onnx', 'wb').write(bb); cv2.FaceDetectorYN.create('yunet.onnx', '', (320, 320), 0.6, 0.3, 5000); YU = 'yunet.onnx'
    except Exception as e: YU = None; print('YuNet indisponibil, folosesc Haar:', e)
def render(i, c):
    t0 = c['start']; s0 = max(0, t0 - 3); pad = t0 - s0; cf = f'ck{i}.txt'
    if os.path.exists(CK): shutil.copy(CK, cf)
    ok_ = False
    for cl in CL + [None]:
        for z in glob.glob(f'seg{i}.*'): os.remove(z)
        p = yt(['-f', f'bv*[height<={Q}]+ba/b[height<={Q}]', '--download-sections', f'*{s0:.2f}-{c["end"] + 1:.2f}', '--force-keyframes-at-cuts', '--merge-output-format', 'mp4', '-o', f'seg{i}.%(ext)s'], cf, cl)
        if p.returncode == 0 and os.path.exists(f'seg{i}.mp4'):
            if hok(f'seg{i}.mp4'): ok_ = True; break
            os.replace(f'seg{i}.mp4', f'low{i}.mp4')
    if not ok_ and os.path.exists(f'low{i}.mp4'): os.replace(f'low{i}.mp4', f'seg{i}.mp4')
    assert os.path.exists(f'seg{i}.mp4'), p.stderr[-200:]
    f = f'seg{i}.mp4'
    st = json.loads(sp.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate', '-of', 'json', f], capture_output=True, text=True).stdout)['streams'][0]
    w, h = st['width'], st['height']; fa, fb = st['r_frame_rate'].split('/'); fps = float(fa) / float(fb)
    K = keeps(t0, c['end'], s0, fps); m, D, S0 = tmap(K)
    cw = min(w, int(h * 9 / 16) // 2 * 2); mx = w - cw; pts = []
    if J.get('track', True):
        sw = 480; sh = int(h * sw / w) // 2 * 2
        raw = sp.run(['ffmpeg', '-v', 'error', '-ss', str(pad), '-t', str(c['end'] - t0), '-i', f, '-vf', f'fps=3,scale={sw}:{sh}', '-pix_fmt', 'bgr24', '-f', 'rawvideo', '-'], capture_output=True).stdout
        fs = sw * sh * 3; xs = []
        det = cv2.FaceDetectorYN.create(YU, '', (sw, sh), 0.6, 0.3, 5000) if YU else cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        if not YU and det.empty(): det = None
        for k in range(len(raw) // fs if det is not None else 0):
            im = np.frombuffer(raw, np.uint8, fs, k * fs).reshape(sh, sw, 3)
            if YU: r = det.detect(im)[1]; r = [] if r is None else r
            else: r = det.detectMultiScale(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), 1.2, 5, minSize=(14, 14))
            if len(r): q = max(r, key=lambda z: z[2]); xs.append((q[0] + q[2] / 2) * w / sw)
            else: xs.append(None)
        if any(x is not None for x in xs):
            last = next(x for x in xs if x is not None); y = []
            for x in xs: last = last if x is None else x; y.append(last)
            k = 7; y = np.convolve(np.pad(np.array(y), k // 2, mode='edge'), np.ones(k) / k, mode='valid')
            y = np.clip(y - cw / 2, 0, mx)[::2]
            pts = [(m(pad + 2 * j / 3), float(y[j])) for j in range(len(y))]; pts = [q for q in pts if q[0] is not None]
    X = xexpr(pts, f'{mx / 2:.1f}'); fx = J.get('fx', True)
    CW = [(x[0], m(x[1] - s0), m(x[2] - s0)) for x in W if t0 - 0.15 <= x[1] and x[2] <= c['end'] + 0.2]
    CW = [(u, a, b if b is not None else a + 0.2) for u, a, b in CW if a is not None]
    Z = None
    if fx:
        bs = beats(CW, S0, D); zs = [f'between(t,{bs[k]:.3f},{bs[k + 1]:.3f})' for k in range(1, len(bs) - 1, 2)]
        em = [m(e - s0) for e in c.get('emph', []) if isinstance(e, (int, float))]
        em = [e for e in em if e is not None and 0.3 < e < D - 0.3 and all(abs(e - b) > 0.5 for b in bs)][:3]
        pl = '+'.join(f'max(0,1-abs(t-{e:.2f})/0.5)' for e in em)
        Z = f'(1+0.02*t/{D:.2f}' + (f'+0.05*({"+".join(zs)})' if zs else '') + (f'+0.05*({pl})' if em else '') + ')'
    open(f'c{i}.ass', 'w').write(ass(c, CW, D)); open(f'fg{i}.txt', 'w').write(fgraph(K, X, Z, cw, h, i))
    sp.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'anullsrc=d=0.1', '-filter_complex_script', f'fg{i}.txt', '-map', '[vo]', '-map', '[ac]', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-maxrate', '7M', '-bufsize', '14M', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-c:a', 'aac', '-b:a', '128k', f'{OUT}/clip{i + 1}.mp4'], check=True)
    sp.run(['ffmpeg', '-y', '-v', 'error', '-ss', '1.0', '-i', f'{OUT}/clip{i + 1}.mp4', '-frames:v', '1', '-vf', 'scale=360:-2', '-q:v', '4', f'{OUT}/thumb{i + 1}.jpg'])
    with lock: done[0] += 1; prog(45 + int(52 * done[0] / len(cl)), f'{done[0]}/{len(cl)} clipuri gata')
    return D

def job(a):
    i, c = a
    try: dd = render(i, c); return {'file': f'clip{i + 1}.mp4', 'hook': c.get('hook', ''), 'desc': c.get('desc', ''), 'reason': c.get('reason', ''), 'score': c.get('score'), 'dur': round(dd, 1)}
    except Exception as e: print('clip', i + 1, 'esuat:', e); return None
T4 = time.time()
with ThreadPoolExecutor(3) as ex: meta = [m for m in ex.map(job, enumerate(cl)) if m]
mark('randare', T4); mark('total', T0)
prog(99, 'Salvez clipurile')
json.dump(meta, open(OUT + '/meta.json', 'w'), ensure_ascii=False)
json.dump({'ok': bool(meta), 'code': '' if meta else 'render', 'n': len(meta), 'timing': TM}, open(OUT + '/result.json', 'w'))
