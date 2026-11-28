import os, sys, json, glob, time, subprocess as sp, requests, cv2, numpy as np
JF, CF, CK, OUT = sys.argv[1:5]
J = json.load(open(JF)); C = json.load(open(CF))
for v in C.values():
    if v: print('::add-mask::' + v)
URL = J['url']; N = int(J.get('clips', 5)); LO = int(J.get('min', 40)); HI = int(J.get('max', 60))
Q = 720 if J.get('q') == '720' else 1080
OH = 1920 if Q == 1080 else 1280; OW = OH * 9 // 16
os.makedirs(OUT, exist_ok=True)

def fail(code, msg=''):
    json.dump({'ok': False, 'code': code, 'msg': msg[-300:]}, open(OUT + '/result.json', 'w')); sys.exit(1)

ck = ['--cookies', CK] if os.path.exists(CK) and os.path.getsize(CK) > 20 else []
def yt(a): return sp.run(['yt-dlp', '--js-runtimes', 'node', '--no-playlist', '--no-warnings'] + ck + a + [URL], capture_output=True, text=True)

# 1. audio -> mono mp3 chunks of 20 min (Groq limit 25 MB)
p = yt(['-f', 'ba/b', '-o', 'a.%(ext)s'])
if p.returncode: fail('cookies' if ('Sign in' in p.stderr or 'not a bot' in p.stderr) else 'download', p.stderr)
sp.run(['ffmpeg', '-y', '-v', 'error', '-i', glob.glob('a.*')[0], '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'libmp3lame', '-b:a', '24k', '-f', 'segment', '-segment_time', '1200', 'c%03d.mp3'], check=True)

# 2. transcript with word timestamps (Groq Whisper, romana)
W = []
for i, f in enumerate(sorted(glob.glob('c*.mp3'))):
    for _ in range(4):
        r = requests.post('https://api.groq.com/openai/v1/audio/transcriptions', headers={'Authorization': 'Bearer ' + C['groq']}, files={'file': open(f, 'rb')},
                          data={'model': 'whisper-large-v3', 'language': 'ro', 'response_format': 'verbose_json', 'timestamp_granularities[]': 'word'}, timeout=300)
        if r.status_code != 429: break
        time.sleep(30)
    if r.status_code != 200: fail('groq', r.text)
    W += [(w['word'].strip(), w['start'] + i * 1200, w['end'] + i * 1200) for w in r.json().get('words', [])]
if not W: fail('download', 'transcript gol')
T = '\n'.join(f"[{int(W[i][1])}] " + ' '.join(x[0] for x in W[i:i + 14]) for i in range(0, len(W), 14))

# 3. Gemini alege momentele
P = f"""Esti editor de clipuri scurte. Mai jos e transcriptul in romana, cu timp in secunde [t].
Alege cele mai bune {N} momente. Fiecare: intre {LO} si {HI} secunde, incepe si se termina la limite de propozitie, are sens singur si un inceput puternic (fara introduceri sau incheieri).
Reguli de campanie (clipul NU are voie sa le incalce): {J.get('rules') or 'nu exista'}
Raspunde DOAR cu JSON: [{{"start":sec,"end":sec,"hook":"max 8 cuvinte, romana, fara emoji","reason":"scurt","score":1-10,"violates":true/false}}]
Transcript:
{T}"""
txt = None
for m in os.environ.get('GM', 'gemini-3.8-flash,gemini-3.6-flash,gemini-3.5-flash-lite').split(','):
    r = requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent', headers={'x-goog-api-key': C['gemini']},
                      json={'contents': [{'parts': [{'text': P}]}], 'generationConfig': {'responseMimeType': 'application/json'}}, timeout=300)
    if r.status_code == 200:
        try: txt = r.json()['candidates'][0]['content']['parts'][0]['text']; break
        except Exception: pass
if not txt: fail('gemini', r.text)
L = json.loads(txt[txt.find('['):txt.rfind(']') + 1])
ws = [w[1] for w in W]; we = [w[2] for w in W]; cl = []
for c in sorted(L, key=lambda c: -c.get('score', 0)):
    if c.get('violates'): continue
    s = min(ws, key=lambda x: abs(x - c['start'])); e = min(min(we, key=lambda x: abs(x - c['end'])), s + HI)
    if e - s < LO - 5 or any(s < b['end'] and e > b['start'] for b in cl): continue
    cl.append({**c, 'start': s, 'end': e})
cl = cl[:N]
if not cl: fail('nomoments')

# 4. subtitrari + hook (ASS)
HDR = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
       "Style: S,DejaVu Sans,78,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,6,0,2,60,60,520,1\n"
       "Style: H,DejaVu Sans,62,&H00FFFFFF,&H00FFFFFF,&H002E1DE1,&H00000000,-1,0,0,0,100,100,0,0,3,16,0,8,70,70,170,1\n"
       "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n")
def tm(t): return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"
def ass(c, t0, d):
    s = HDR
    if J.get('hook', True) and c.get('hook'): s += f"Dialogue: 0,{tm(.2)},{tm(3.2)},H,,0,0,0,,{{\\fad(200,300)}}{c['hook'].upper()}\n"
    if J.get('subs', True):
        cw = [w for w in W if t0 <= w[1] < t0 + d]
        for g in range(0, len(cw), 3):
            G = cw[g:g + 3]
            for k, w in enumerate(G):
                a = w[1] - t0; b = (G[k + 1][1] if k + 1 < len(G) else w[2]) - t0
                tx = ' '.join(('{\\c&H00FFFF&}' + x[0].upper() + '{\\c&HFFFFFF&}') if j == k else x[0].upper() for j, x in enumerate(G))
                s += f"Dialogue: 0,{tm(a)},{tm(b)},S,,0,0,0,,{tx}\n"
    return s

# 5. randare: doar secventa clipului, crop 9:16 cu tracking neted
def render(i, c):
    t0 = c['start']; d = c['end'] - t0; s0 = max(0, t0 - 3); pad = t0 - s0
    p = yt(['-f', f'bv*[height<={Q}]+ba/b[height<={Q}]', '--download-sections', f'*{s0:.2f}-{c["end"] + 1:.2f}', '--force-keyframes-at-cuts', '--merge-output-format', 'mp4', '-o', f'seg{i}.%(ext)s'])
    assert p.returncode == 0, p.stderr[-200:]
    cap = cv2.VideoCapture(f'seg{i}.mp4'); fps = cap.get(5) or 30; w = int(cap.get(3)); h = int(cap.get(4))
    cw = min(w, int(h * 9 / 16) // 2 * 2); sk = int(pad * fps); n = int(d * fps); xs = np.full(n, w / 2)
    if J.get('track', True):
        fc = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'); pts = []
        for f in range(sk + n):
            if not cap.grab(): break
            if f >= sk and (f - sk) % 6 == 0:
                _, fr = cap.retrieve(); g = cv2.cvtColor(cv2.resize(fr, (w // 2, h // 2)), cv2.COLOR_BGR2GRAY)
                r = fc.detectMultiScale(g, 1.2, 5, minSize=(30, 30))
                if len(r): x, y, ww, hh = max(r, key=lambda q: q[2]); pts.append((f - sk, (x + ww / 2) * 2))
        if pts:
            xs = np.interp(range(n), [q[0] for q in pts], [q[1] for q in pts]); k = int(fps * 1.5) | 1
            xs = np.convolve(np.pad(xs, k // 2, mode='edge'), np.ones(k) / k, mode='valid')
        cap.release(); cap = cv2.VideoCapture(f'seg{i}.mp4')
    for _ in range(sk): cap.grab()
    open(f'c{i}.ass', 'w').write(ass(c, t0, d))
    pr = sp.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{OW}x{OH}', '-framerate', str(fps), '-i', '-', '-ss', str(pad), '-t', str(d), '-i', f'seg{i}.mp4',
                   '-map', '0:v', '-map', '1:a?', '-vf', f'unsharp=5:5:0.5,ass=c{i}.ass', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-shortest', f'{OUT}/clip{i + 1}.mp4'], stdin=sp.PIPE)
    for j in range(n):
        ok, fr = cap.read()
        if not ok: break
        x = int(min(max(xs[j] - cw / 2, 0), w - cw))
        pr.stdin.write(cv2.resize(fr[:, x:x + cw], (OW, OH), interpolation=cv2.INTER_LANCZOS4).tobytes())
    pr.stdin.close(); pr.wait()

meta = []
for i, c in enumerate(cl):
    try:
        render(i, c); meta.append({'file': f'clip{i + 1}.mp4', 'hook': c.get('hook', ''), 'reason': c.get('reason', ''), 'score': c.get('score')})
    except Exception as e: print('clip', i + 1, 'esuat:', e)
json.dump(meta, open(OUT + '/meta.json', 'w'), ensure_ascii=False)
json.dump({'ok': bool(meta), 'code': '' if meta else 'render', 'n': len(meta)}, open(OUT + '/result.json', 'w'))
