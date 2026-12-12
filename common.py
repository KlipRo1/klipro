# KLIPRO - parti comune: job + config, progres, YouTube, ffprobe, erori.
# Fiecare modul importa de aici; nimic greu nu se calculeaza la import.
import os, re, sys, json, glob, time, base64, threading, subprocess as sp, requests

JF, CF, CK, OUT = sys.argv[1:5]
J = json.load(open(JF)); C = json.load(open(CF)); MODE = J.get('mode', 'generate')
for _v in (C.get('groq'), C.get('gemini'), C.get('nvidia'), C.get('pexels')):
    if _v: print('::add-mask::' + _v)
URL = J.get('url', '')
OW, OH = 1080, 1920          # iesire: doar 1080x1920
SRCQ = 1080                  # sursa maxima descarcata (1080p: mai rapid, stocare mai mica; iesirea e tot 1080x1920)
JOB = os.path.basename(JF)[:-5]
OWNER = os.environ.get('OWNER', ''); TOK = os.environ.get('STORAGE_TOKEN', '')
os.makedirs(OUT, exist_ok=True)

class Fatal(Exception):
    """eroare cu cod: cookies | download | groq | ai | render | crash (UI-ul are mesaje in romana pentru fiecare)"""
    def __init__(self, code, msg=''):
        super().__init__(f'{code}: {str(msg)[-200:]}'); self.code = code; self.msg = str(msg)[-300:]

# ---- timpi
T0 = time.time(); TM = {}
def mark(k, t): TM[k] = round(time.time() - t); print(f'[timp] {k}: {TM[k]}s', flush=True)

# ---- retry simplu pentru retea
def retry(fn, tries=3, wait=2.0, what=''):
    last = None
    for i in range(tries):
        try: return fn()
        except Exception as e:
            last = e; print(f'retry {what} {i + 1}/{tries}: {repr(e)[:100]}', flush=True); time.sleep(wait * (i + 1))
    raise last

# ---- stocare privata prin API-ul GitHub (progres, cote)
_API = f'https://api.github.com/repos/{OWNER}/klipro-storage/contents/'
_HD = {'Authorization': 'Bearer ' + TOK, 'Accept': 'application/vnd.github+json'}
def sget(path):
    try:
        r = requests.get(_API + path, headers=_HD, timeout=20)
        if r.status_code == 200:
            j = r.json(); return json.loads(base64.b64decode(j['content'])), j['sha']
    except Exception as e: print('sget', path, repr(e)[:80], flush=True)
    return None, None
def sput(path, obj, sha=None):
    try:
        b = {'message': 'p', 'content': base64.b64encode(json.dumps(obj).encode()).decode()}
        if sha: b['sha'] = sha
        r = requests.put(_API + path, headers=_HD, json=b, timeout=20)
        if r.status_code in (200, 201): return r.json()['content']['sha']
    except Exception as e: print('sput', path, repr(e)[:80], flush=True)
    return None

# ---- progres: NU blocheaza pipeline-ul (fir separat, ultima valoare castiga)
_P = {'v': None, 'ev': threading.Event(), 'sha': None, 'sent': None, 'lk': threading.Lock()}
def _pump():
    while True:
        _P['ev'].wait(); _P['ev'].clear()
        with _P['lk']: v = _P['v']
        if v is None or v is _P['sent']: continue
        sha = _P['sha']
        if sha is None: _, sha = sget(f'progress/{JOB}.json')
        n = sput(f'progress/{JOB}.json', v, sha)
        if n is None:
            _, sha = sget(f'progress/{JOB}.json'); n = sput(f'progress/{JOB}.json', v, sha)
        _P['sha'] = n; _P['sent'] = v if n else None
        time.sleep(1.0)
threading.Thread(target=_pump, daemon=True).start()
def prog(p, t, **ex):
    print(f'[{p}%] {t}', flush=True)
    with _P['lk']: _P['v'] = {'pct': int(p), 'text': t, **ex}
    _P['ev'].set()
def prog_flush(timeout=12):
    end = time.time() + timeout
    while time.time() < end and _P['v'] is not _P['sent']: _P['ev'].set(); time.sleep(0.3)

# ---- yt-dlp
CL = ['tv_samsung,visionos,web', 'android_vr', 'default,mweb']   # clienti YouTube incercati pe rand (fara cookies)
def yt(a, cl=None, timeout=900):
    """yt-dlp cu timeout (un YouTube care nu raspunde nu mai blocheaza rularea) si reincercari de retea"""
    c = ['--cookies', CK] if os.environ.get('USE_COOKIES', '0') == '1' and os.path.exists(CK) and os.path.getsize(CK) > 20 else []
    ex = ['--extractor-args', 'youtube:player_client=' + cl] if cl else []
    try:
        return sp.run(['yt-dlp', '--js-runtimes', 'node', '--no-playlist', '--no-warnings', '-4', '--socket-timeout', '30', '--retries', '5', '--fragment-retries', '5'] + c + ex + a + [URL], capture_output=True, text=True, timeout=timeout)
    except sp.TimeoutExpired:
        print(f'yt-dlp: timp depasit ({timeout}s)', flush=True)
        return sp.CompletedProcess(['yt-dlp'], 124, '', 'timeout: YouTube nu raspunde')
def blocked(p): return bool(p) and ('Sign in' in p.stderr or 'not a bot' in p.stderr)
def yt_fail(p):
    """stderr yt-dlp -> Fatal cu cod clar: cookies | unavail | live | download"""
    e = (p.stderr if p else '') or ''; low = e.lower()
    if blocked(p): return Fatal('cookies', e)
    if any(x in low for x in ('private video', 'video unavailable', 'has been removed', 'members-only', 'join this channel', 'not available in your country', 'blocked it', 'copyright', 'account associated')): return Fatal('unavail', e)
    if any(x in low for x in ('live event will begin', 'premieres in', 'is live', 'this live event')): return Fatal('live', e)
    return Fatal('download', e)
def probe(f):
    st = json.loads(sp.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate:format=duration', '-of', 'json', f], capture_output=True, text=True, timeout=60).stdout)
    s = st['streams'][0]; a, b = s['r_frame_rate'].split('/')
    return s['width'], s['height'], float(a) / float(b), float(st['format']['duration'])
def hok(f):
    try: return probe(f)[1] >= 1080
    except Exception: return False
def dl_audio():
    p = None
    for cl in CL + [None]:
        p = yt(['-f', 'ba/b', '-o', 'a.%(ext)s'], cl, 1200)
        if p.returncode != 0 and yt_fail(p).code in ('unavail', 'live'): break   # nu are rost sa mai incercam alti clienti
        if p.returncode == 0 and glob.glob('a.*'): return glob.glob('a.*')[0]
    raise yt_fail(p)
def dl_segment(s0, e0, name):
    """descarca DOAR momentul [s0,e0]; prefera >=1080p; scrie {name}.mp4"""
    p = None; good = False
    for cl in CL + [None]:
        for z in glob.glob(f'{name}.*'): os.remove(z)
        p = yt(['-f', f'bv*[height<={SRCQ}][vcodec!^=av01]+ba/bv*[height<={SRCQ}]+ba/b[height<={SRCQ}]', '--download-sections', f'*{s0:.2f}-{e0:.2f}', '--force-keyframes-at-cuts',
                '--downloader-args', 'ffmpeg_o:-preset ultrafast -crf 16', '--merge-output-format', 'mp4', '-o', f'{name}.%(ext)s'], cl, 600)
        if p.returncode != 0 and yt_fail(p).code in ('unavail', 'live'): break
        if p.returncode == 0 and os.path.exists(f'{name}.mp4'):
            if hok(f'{name}.mp4'): good = True; break
            os.replace(f'{name}.mp4', f'low_{name}.mp4')
    if not good and os.path.exists(f'low_{name}.mp4'): os.replace(f'low_{name}.mp4', f'{name}.mp4')
    if not os.path.exists(f'{name}.mp4'): raise yt_fail(p)
