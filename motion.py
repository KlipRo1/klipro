# Audio pentru stilul Motion: scoate muzica (Demucs), curata zgomotul, pune SFX sintetizate. Video-ul nu se re-encodeaza.
import os, re, sys, wave, threading, subprocess as sp
import numpy as np
SR = 48000; LOCK = threading.Lock(); M = None

def run(c, **k): return sp.run(c, check=True, capture_output=True, timeout=900, **k).stdout
def pip(*a): run([sys.executable, '-m', 'pip', 'install', '-q', *a])

def vocals(x):
    global M
    try: import demucs, torch
    except ImportError:
        pip('torch==2.5.1', 'torchaudio==2.5.1', '--index-url', 'https://download.pytorch.org/whl/cpu'); pip('demucs==4.0.1')
    import torch
    from demucs.pretrained import get_model
    from demucs.apply import apply_model
    M = M or get_model('htdemucs')
    t = torch.from_numpy(x.T.copy())
    if M.samplerate != SR:
        import julius; t = julius.resample_frac(t, SR, M.samplerate)
    ref = t.mean(0); mu, sd = ref.mean(), ref.std() + 1e-8
    with torch.no_grad(): o = apply_model(M, ((t - mu) / sd)[None], split=True, overlap=0.25, device='cpu')[0]
    v = o[M.sources.index('vocals')] * sd + mu
    if M.samplerate != SR: v = julius.resample_frac(v, M.samplerate, SR)
    return v.numpy().T

def env(n, a): return np.minimum(1, np.arange(n) / (a * SR)) * np.linspace(1, 0, n) ** 2
def noise(d, seed, k):   # zgomot filtrat (medie alunecatoare)
    n = int(d * SR); z = np.random.default_rng(seed).standard_normal(n + k); c = np.cumsum(z); return (c[k:] - c[:-k]) / k ** .5
def whoosh(seed, d=.36):
    n = int(d * SR); q = np.linspace(0, 1, n); s = np.sin(np.pi * q) ** 2
    return (noise(d, seed, 60) * (1 - s) + noise(d, seed, 9) * s * .7) * s * .2
def tone(f0, f1, d, g):
    n = int(d * SR); f = f1 + (f0 - f1) * np.exp(-np.arange(n) / (n / 6))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, .003) * g

def sfx(total, ev):
    y = np.zeros(total); r = np.random.default_rng(len(ev) * 7 + int(sum(t for t, _ in ev) * 100))
    try: vol = float(re.search(r'^volum:\s*([\d.]+)', open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'agents', 'sfx.md')).read(), re.M).group(1))
    except Exception: vol = 1.0
    click = noise(.02, 5, 2) * env(int(.02 * SR), .001)
    boom = tone(150, 38, .6, .4); boom[:len(click)] += click * .15
    g = noise(.2, 8, 3) * (np.sin(np.arange(int(.2 * SR)) * 2 * np.pi * 22 / SR) > 0) * .08
    S = {'boom': (boom, 0), 'pop': (tone(900, 420, .1, .15), 0), 'tick': (tone(2200, 1800, .03, .09), 0),
         'ding': (tone(1320, 1320, .5, .08) + tone(1980, 1980, .5, .04), 0), 'swish': (whoosh(3, .22), -.04),
         'riser': (noise(.55, 4, 6) * np.linspace(0, 1, int(.55 * SR)) ** 3 * .12, 0), 'glitch': (g, -.05),
         'shutter': (np.concatenate([click * .3, np.zeros(2400), click * .2]), -.03)}
    rng = np.random.default_rng(11)
    def sil(d): return np.zeros(int(d * SR))
    coin = np.concatenate([tone(1975, 1975, .07, .09), tone(2637, 2637, .3, .09)])
    magic = sil(.65)
    for j, hz in enumerate((1047, 1319, 1568, 2093)):
        i = int(j * .08 * SR); n_ = tone(hz, hz, .35, .06); magic[i:i + len(n_)] += n_
    n = int(.34 * SR); paper = noise(.34, 21, 2) * (rng.random(n) > .55) * np.sin(np.linspace(0, np.pi, n)) * .2
    heart = sil(.45)
    for i in (0, int(.2 * SR)): b = tone(95, 45, .18, .35); heart[i:i + len(b)] += b
    S.update(coin=(coin, 0), magic=(magic, 0), paper=(paper, -.12), heart=(heart, 0), bubble=(tone(320, 960, .13, .16), 0),
             type=(noise(.025, 31, 3) * env(int(.025 * SR), .001) * .12, 0), rise=(tone(1400, 260, .7, .08), 0),
             thunder=(noise(.9, 41, 400) * env(int(.9 * SR), .02) * .16, 0))
    try: V = {k: float(v) for k, v in re.findall(r'^(\w+):\s*([\d.]+)\s*$', open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'agents', 'sfx.md'), encoding='utf-8').read(), re.M)}
    except OSError: V = {}
    for t, k in ev:
        snd, off = S[k] if k in S else (whoosh(int(r.integers(1000)), float(r.uniform(.3, .42))), -.18)
        i = max(0, int((t + off) * SR)); j = min(total, i + len(snd))
        if j > i: y[i:j] += snd[:j - i] * vol * V.get(k, 1.0) * r.uniform(.85, 1.1)
    return y

def audio(f, ev):
    """-> lista de avertismente"""
    warn = []; raw = run(['ffmpeg', '-v', 'error', '-i', f, '-vn', '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'])
    x = np.frombuffer(raw, np.float32).reshape(-1, 2)
    try:
        with LOCK: x = vocals(x)
    except Exception as e:
        print('Demucs a picat:', repr(e)[:200], flush=True); warn.append('muzica NU a fost scoasă (doar zgomotul redus)')
    wav = f + '.wav'; tmp = f + '.tmp.mp4'
    try:
        fx = sfx(len(x), ev)[:, None]
        run(['ffmpeg', '-y', '-v', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-af', 'highpass=f=70,afftdn=nr=10:nf=-45:tn=1,loudnorm=I=-15:TP=-2:LRA=9', '-ar', str(SR), wav], input=x[:len(fx)].astype(np.float32).tobytes())
        with wave.open(f + '.sfx.wav', 'wb') as o:
            o.setnchannels(1); o.setsampwidth(2); o.setframerate(SR); o.writeframes((np.clip(fx, -1, 1) * 32767).astype(np.int16).tobytes())
        run(['ffmpeg', '-y', '-v', 'error', '-i', f, '-i', wav, '-i', f + '.sfx.wav', '-filter_complex', '[1:a][2:a]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.9:level=false[a]', '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', str(SR), '-movflags', '+faststart', tmp])
        os.replace(tmp, f)
    except Exception as e:
        print('audio Motion esuat:', repr(e)[:200], flush=True); warn.append('audio Motion nereușit, sunetul original')
    for z in (wav, f + '.sfx.wav', tmp):
        if os.path.exists(z): os.remove(z)
    return warn
