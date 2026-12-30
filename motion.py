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
def whoosh():
    n = int(.32 * SR); z = np.random.default_rng(1).standard_normal(n); y = np.zeros(n); l = h = 0.0
    for i in range(n):
        k = .02 + .3 * np.sin(np.pi * i / n) ** 2; l += k * (z[i] - l); h += .02 * (l - h); y[i] = l - h
    return y * np.sin(np.pi * np.arange(n) / n) ** 2 * .22
def tone(f0, f1, d, g):
    n = int(d * SR); f = f1 + (f0 - f1) * np.exp(-np.arange(n) / (n / 6))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, .003) * g

def sfx(total, ass):
    txt = open(ass, encoding='utf-8').read(); k = .8 + (sum(txt.encode()) % 9) / 20
    y = np.zeros(total); W = whoosh(); P = tone(900 * k, 420 * k, .11, .16); H = tone(110 * k, 48 * k, .28, .28); T = tone(2600 * k, 2200 * k, .06, .07); last = -9
    for l, h, m, s in re.findall(r'^Dialogue: ([34]),(\d+):(\d+):([\d.]+),', txt, re.M):
        t = int(h) * 3600 + int(m) * 60 + float(s)
        for snd, off in (((H, 0), (P, 0), (W, -.16)) if l == '4' else ((T, 0),)):
            if l == '4' and t - last < 1.2 and snd is not P: continue
            i = max(0, int((t + off) * SR)); j = min(total, i + len(snd))
            if j > i: y[i:j] += snd[:j - i]
        if l == '4': last = t
    return y

def audio(f, ass):
    """-> lista de avertismente"""
    warn = []; raw = run(['ffmpeg', '-v', 'error', '-i', f, '-vn', '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'])
    x = np.frombuffer(raw, np.float32).reshape(-1, 2)
    try:
        with LOCK: x = vocals(x)
    except Exception as e:
        print('Demucs a picat:', repr(e)[:200], flush=True); warn.append('muzica NU a fost scoasă (doar zgomotul redus)')
    wav = f + '.wav'; tmp = f + '.tmp.mp4'
    try:
        fx = sfx(len(x), ass)[:, None]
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
