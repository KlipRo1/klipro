# Motion v2: compozitie pe cadre (PIL/OpenCV). Silueta: Robust Video Matting mobilenetv3 (~15 MB, local, GPL-3.0).
import os, re, random, zlib, unicodedata, threading, urllib.request, subprocess as sp
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
W, H = 1080, 1920; LOCK = threading.Lock()
URL = 'https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx'
PAL = [((14,16,40),(72,52,190),(255,214,70)), ((245,240,232),(214,204,190),(232,92,42)), ((4,30,36),(0,128,132),(90,255,225)),
       ((40,6,14),(170,30,58),(255,196,160)), ((8,8,10),(46,46,56),(190,255,60)), ((236,240,250),(160,182,240),(36,70,235))]
ICONS = {'money': r'ban|dolar|euro|lei|money|profit|castig|salar|pret|milio', 'clock': r'timp|ora|ore|ani|zi|minut|time|year', 'heart': r'iubi|inima|love|placut|pasiun',
         'ask': r'de ce|intreb|why|cum', 'book': r'carte|cart|invat|citi|scoala|learn|book', 'bulb': r'idee|ideea|idea|secret|truc|solut', 'chart': r'cresc|creste|afacer|business|grow|rezultat', 'phone': r'telefon|video|tiktok|insta|online'}

def ease(x): x = min(1, max(0, x)); return 1 - (1 - x) ** 3
def back(x): x = min(1, max(0, x)) - 1; return 1 + 2.7 * x ** 3 + 1.7 * x ** 2
def plain(s): return unicodedata.normalize('NFKD', s.lower()).encode('ascii', 'ignore').decode()
def font(n, s): return ImageFont.truetype(os.path.join('fonts', n), int(s))
def icon_of(t):
    for k, r in ICONS.items():
        if re.search(rf'\b({r})', plain(t)): return k

def icon(kind, c):
    im = Image.new('RGBA', (400, 400)); d = ImageDraw.Draw(im); k = (20,20,26,255); w = (255,255,255,255); c = c + (255,)
    d.ellipse((10,10,390,390), fill=w); d.ellipse((30,30,370,370), fill=c)
    if kind == 'money':
        d.rounded_rectangle((75,135,325,265), 18, fill=w); d.ellipse((160,160,240,240), fill=c); d.text((200,200), '$', font=font('Anton-Regular.ttf', 66), fill=w, anchor='mm')
    elif kind == 'clock': d.ellipse((90,90,310,310), fill=w); d.line((200,200,200,120), fill=k, width=18); d.line((200,200,260,230), fill=k, width=18)
    elif kind == 'heart': d.ellipse((85,110,210,235), fill=w); d.ellipse((190,110,315,235), fill=w); d.polygon([(98,200),(302,200),(200,315)], fill=w)
    elif kind == 'ask': d.text((200,195), '?', font=font('Anton-Regular.ttf', 240), fill=w, anchor='mm')
    elif kind == 'book':
        d.polygon([(80,120),(192,150),(192,300),(80,270)], fill=w); d.polygon([(320,120),(208,150),(208,300),(320,270)], fill=w)
    elif kind == 'bulb': d.ellipse((125,75,275,230), fill=w); d.rectangle((165,215,235,275), fill=w); d.rounded_rectangle((165,285,235,320), 12, fill=k)
    elif kind == 'chart':
        for i, h in enumerate((70,120,185)): d.rounded_rectangle((95+i*80,305-h,145+i*80,305), 10, fill=w)
    else: d.rounded_rectangle((140,75,260,325), 26, fill=w); d.rounded_rectangle((153,100,247,290), 8, fill=k)
    return im

def plan(words, keys, D):
    """propozitii -> scene de 1.4-3.5 s, fiecare cu alt aspect si alta tranzitie (seed din text)"""
    rng = random.Random(zlib.crc32(' '.join(w[0] for w in words).encode()))
    groups = []; g = []
    for i, x in enumerate(words):
        g.append(x); nxt = words[i + 1] if i + 1 < len(words) else None; d = x[2] - g[0][1]
        if not nxt or d > 3.2 or len(g) >= 7 or (d > 1.3 and (x[0][-1:] in '.?!,' or nxt[1] - x[2] > .3)): groups.append(g); g = []
    pals = rng.sample(PAL, 3); K = {plain(k).strip('.,!?') for k in keys}; out = []; lk = lt = None
    bag = {'look': [], 'tr': []}
    def draw(n, items, last):
        if not bag[n]: bag[n] = rng.sample(items, len(items))
        i = 0 if bag[n][0] != last or len(bag[n]) == 1 else 1
        return bag[n].pop(i)
    for i, g in enumerate(groups):
        lk = draw('look', ['punch','behind','color','outline','split'], lk) if i else 'punch'
        lt = draw('tr', ['flash','whip','zoom','glitch','wipe','circle'], lt)
        big = max(range(len(g)), key=lambda j: (plain(g[j][0]).strip('.,!?') in K, len(g[j][0])))
        out.append(dict(a=0 if not i else g[0][1], b=D if i == len(groups) - 1 else groups[i + 1][0][1], w=g, big=big, look=lk, tr=lt if i else None,
                        pal=rng.choice(pals), icon=icon_of(' '.join(x[0] for x in g)), side=rng.choice((-1, 1)), serif=rng.random() < .35))
    return out

def events(sc):
    return sorted([(s['a'], 'whoosh') for s in sc if s['tr']] + [(s['w'][s['big']][1], 'hit') for s in sc] + [(s['w'][s['big']][1] + .08, 'pop') for s in sc if s['icon']])

class Matte:
    def __init__(self):
        import onnxruntime as ort
        p = os.path.join(os.environ.get('MODELS', '.'), 'rvm.onnx')
        if not os.path.exists(p): urllib.request.urlretrieve(URL, p + '.part'); os.replace(p + '.part', p)
        o = ort.SessionOptions(); o.intra_op_num_threads = 4; self.s = ort.InferenceSession(p, o, providers=['CPUExecutionProvider']); self.reset()
    def reset(self): self.r = [np.zeros((1,1,1,1), np.float32)] * 4
    def __call__(self, f):
        x = cv2.resize(f, (540, 960), interpolation=cv2.INTER_AREA).astype(np.float32).transpose(2,0,1)[None] / 255
        o = self.s.run(None, {'src': x, 'r1i': self.r[0], 'r2i': self.r[1], 'r3i': self.r[2], 'r4i': self.r[3], 'downsample_ratio': np.array([.45], np.float32)})
        self.r = o[2:]; return cv2.resize(o[1][0,0], (W, H), interpolation=cv2.INTER_CUBIC).clip(0, 1)[..., None]

def zoom(f, z, dx=0, dy=0):   # subpixel: fara tremurat
    M = np.float32([[z, 0, W/2*(1-z) + dx], [0, z, H*.4*(1-z) + dy]]); return cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)

def bg(p, t, side):
    y, x = np.mgrid[0:H//8, 0:W//8].astype(np.float32)
    r = np.clip(1 - np.hypot(x - W/16 - side*25*np.sin(t*.9), y - H/28) / 150, 0, 1)[..., None]
    g = np.float32(p[0]) * (1 - r) + np.float32(p[1]) * r
    g[((x + t*6) % 16 < 1) | ((y + t*4) % 16 < 1)] *= .9
    return cv2.resize(g, (W, H), interpolation=cv2.INTER_CUBIC).astype(np.uint8)

def paste(f, im, cx, cy, s=1.0, alpha=1.0, rot=0):
    if s <= .02 or alpha <= .01: return
    if rot: im = im.rotate(rot, Image.BICUBIC, expand=True)
    a = np.asarray(im.resize((max(1, int(im.width*s)), max(1, int(im.height*s))), Image.LANCZOS))
    x, y = int(cx - a.shape[1]/2), int(cy - a.shape[0]/2); x0, y0 = max(0, x), max(0, y); x1, y1 = min(W, x + a.shape[1]), min(H, y + a.shape[0])
    if x1 <= x0 or y1 <= y0: return
    c = a[y0-y:y1-y, x0-x:x1-x]; m = c[..., 3:4].astype(np.float32) / 255 * alpha
    f[y0:y1, x0:x1] = (f[y0:y1, x0:x1] * (1 - m) + c[..., :3] * m).astype(np.uint8)

def text(t, size, col, serif=False, maxw=980):
    n = 'DMSerifDisplay-Italic.ttf' if serif else 'Anton-Regular.ttf'; t = t if serif else t.upper(); F = font(n, size)
    if F.getlength(t) > maxw: F = font(n, size * maxw / F.getlength(t))
    b = F.getbbox(t); im = Image.new('RGBA', (b[2] - b[0] + 60, b[3] - b[1] + 60)); o = (30 - b[0], 30 - b[1])
    sh = Image.new('RGBA', im.size); ImageDraw.Draw(sh).text((o[0], o[1] + 6), t, font=F, fill=(0,0,0,170)); im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(9)))
    ImageDraw.Draw(im).text(o, t, font=F, fill=col + (255,)); return im

def scene(f, m, s, t, C):
    u = t - s['a']; p = s['pal']; acc = p[2]; L = s['look']; wb = s['w'][s['big']]; tb = t - wb[1]
    z = 1.04 + .07 * ease(u / (s['b'] - s['a'] + .01)) + (.09 * ease(tb / .25) if L == 'punch' and tb > 0 else 0)
    f = zoom(f, z)
    big = C.setdefault('big', text(wb[0].strip('.,!?'), 330 if L in ('behind','color') else 170, acc, s['serif']))
    if m is not None:
        m = zoom(m, z)[..., None]; fg = f.copy()
        if L in ('color', 'outline', 'split'):
            back_ = bg(p, t, s['side'])
            if L == 'split': back_[:, :] = back_; base = cv2.cvtColor(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB); back_ = cv2.addWeighted(base, .35, back_, .65, 0)
        else: back_ = (f * .6).astype(np.uint8)
        if L in ('behind', 'color'): paste(back_, big, W/2, H*.2 + 160*(1 - ease(tb/.35)), .85 + .15*back(tb/.4), ease(tb/.18))
        if L in ('color', 'outline'):
            a = (m[..., 0] * 255).astype(np.uint8); sm = cv2.resize(a, (270, 480))
            ring = cv2.dilate(sm, np.ones((7,7), np.uint8)); glow = cv2.GaussianBlur(ring, (0,0), 9)
            gl = cv2.resize(np.maximum(ring, glow), (W, H))[..., None] / 255 * ease(u/.4)
            back_ = (back_ * (1 - gl) + np.float32(acc) * gl).astype(np.uint8)
        f = (fg * m + back_ * (1 - m)).astype(np.uint8)
    if L not in ('behind', 'color') and tb > 0: paste(f, big, W/2, H*.66, .6 + .4*back(tb/.3), ease(tb/.12))
    words = [w for w in s['w']]; line = []; lines = [[]]
    for i, w in enumerate(words):
        if len(' '.join([x[1][0] for x in lines[-1]] + [w[0]])) > 22: lines.append([])
        lines[-1].append((i, w))
    now = next((n for n, l in enumerate(lines) if t < l[-1][1][2] + .15), len(lines) - 1)
    ims = C.setdefault(('l', now), [text(w[0], 76, acc if i == s['big'] else (255,255,255), maxw=600) for i, w in lines[now]])
    tw = sum(i.width - 38 for i in ims); k = min(1, 1000 / tw); x = W/2 - tw*k/2
    for (i, w), im in zip(lines[now], ims):
        q = (t - w[1]) / .16; paste(f, im, x + (im.width - 38)*k/2, H*.76 + 28*(1 - ease(q)), k, ease(q)); x += (im.width - 38)*k
    if s['icon'] and tb > .08:
        paste(f, C.setdefault('ic', icon(s['icon'], p[1])), W/2 + s['side']*330, H*.43 + 14*np.sin(tb*4), .72*back((tb - .08)/.4), 1, -s['side']*(10 + 25*(1 - ease(tb/.5))))
    return f

def trans(f, prev, kind, u):
    q = ease(u / .3)
    if u >= .3 or prev is None: return f
    if kind == 'flash': return np.clip(f + 255*(1 - q)**2, 0, 255).astype(np.uint8)
    if kind == 'zoom': return cv2.addWeighted(zoom(f, 1 + .35*(1 - q)), min(1, q*1.6), prev, max(0, 1 - q*1.6), 0)
    if kind == 'whip':
        d = int(W*q); o = np.concatenate([prev, f], 1)[:, d:d + W]; return cv2.blur(o, (1 + int(150*np.sin(np.pi*min(1, u/.3))), 1))
    if kind == 'glitch':
        o = (f if q > .5 else prev).copy(); r = random.Random(int(u*1000))
        for _ in range(12): y = r.randrange(H - 120); h = r.randrange(20, 120); o[y:y+h] = np.roll(o[y:y+h], int(r.randrange(-140, 140)*(1 - q)), 1)
        o[..., 0] = np.roll(o[..., 0], int(30*(1 - q)), 1); return o
    mask = np.zeros((H, W), np.uint8)
    if kind == 'circle': cv2.circle(mask, (W//2, int(H*.4)), int(1500*q), 255, -1, cv2.LINE_AA)
    else: e = int((W + 500)*q); cv2.fillPoly(mask, [np.array([[0,0],[e,0],[e - 500,H],[0,H]])], 255, cv2.LINE_AA)
    return np.where(mask[..., None] > 127, f, prev)

def video(path, words, keys):
    """rescrie path cu efectele; intoarce evenimentele pentru SFX"""
    words = [w for w in words if w[0].strip()]
    if not words: return []
    pr = sp.run(['ffprobe','-v','error','-select_streams','v','-show_entries','stream=r_frame_rate:format=duration','-of','csv=p=0',path], capture_output=True, text=True, check=True).stdout.split()
    a, b = pr[0].split('/'); fps = int(a)/int(b); sc = plan(words, keys, float(pr[1])); tmp = path + '.fx.mp4'
    with LOCK:
        M = Matte()
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        vig = (1 - .28*np.clip(np.hypot((xx - W/2)/W, (yy - H/2)/H)*1.6 - .35, 0, 1))[..., None].astype(np.float32)
        leak = (np.exp(-((xx - W)**2 + (yy - H*.15)**2) / 450**2)[..., None] * np.float32((120, 60, 15))).astype(np.float32)
        noise = [np.random.default_rng(i).normal(0, 3.5, (H//2, W//2)).astype(np.float32) for i in range(6)]
        rd = sp.Popen(['ffmpeg','-v','error','-i',path,'-vf',f'scale={W}:{H}','-f','rawvideo','-pix_fmt','rgb24','-'], stdout=sp.PIPE)
        wr = sp.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',pr[0],'-i','-','-i',path,'-map','0:v','-map','1:a?','-c:v','libx264','-preset','medium','-crf','19','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',tmp], stdin=sp.PIPE)
        n = i = 0; C = {}; prev = last = None
        while True:
            raw = rd.stdout.read(W*H*3)
            if len(raw) < W*H*3: break
            f = np.frombuffer(raw, np.uint8).reshape(H, W, 3); t = n/fps; n += 1
            while i < len(sc) - 1 and t >= sc[i]['b']: i += 1; C = {}; prev = last; M.reset()
            s = sc[i]; m = M(f) if s['look'] != 'punch' else None
            o = scene(f, m, s, t, C)
            if s['tr']: o = trans(o, prev, s['tr'], t - s['a'])
            last = o
            tb = t - s['w'][s['big']][1]
            if 0 < tb < .3 and s['look'] == 'punch': k = (1 - tb/.3)**2; o = zoom(o, 1.03, 14*k*np.sin(tb*90), 9*k*np.cos(tb*77))
            g = o.astype(np.float32)*vig + cv2.resize(noise[n % 6], (W, H))[..., None]
            if i % 3 == 1: g += leak * float(np.sin(np.pi*min(1, (t - s['a'])/(s['b'] - s['a'] + .01))))
            wr.stdin.write(np.clip(g, 0, 255).astype(np.uint8).tobytes())
        wr.stdin.close()
        if wr.wait() or rd.wait(): raise RuntimeError('ffmpeg fx')
    os.replace(tmp, path); return events(sc)
