# Motion v3: grafica animata PESTE filmarea intreaga (fara decupare de fundal). Reguli in agents/*.md, B-roll in broll/.
import math, os, re, random, zlib, unicodedata, threading, urllib.request, subprocess as sp
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
W, H = 1080, 1920; LOCK = threading.Lock()
ICONS = {'money': r'ban|dolar|euro|lei|money|profit|castig|salar|pret|milio', 'clock': r'timp|ora|ore|ani|zi|minut|time|year', 'heart': r'iubi|inima|love|placut|pasiun',
         'ask': r'de ce|intreb|why|cum', 'book': r'carte|cart|invat|citi|scoala|learn|book', 'bulb': r'idee|ideea|idea|secret|truc|solut', 'chart': r'cresc|creste|afacer|business|grow|rezultat', 'phone': r'telefon|video|tiktok|insta|online'}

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


# accent, fundal, serif, tranzitii
TH = [((255,214,40),(16,14,36),False,('whip','zoom','flash','sweep','spin')), ((255,59,48),(12,12,14),False,('shutter','zoom','rgb','spin','sweep')),
      ((70,240,210),(4,26,34),True,('blinds','whip','zoom','sweep','spin')), ((190,255,60),(10,14,8),False,('rgb','shutter','flash','spin','sweep')),
      ((255,140,60),(34,14,6),True,('zoom','sweep','blinds','whip','spin')), ((120,170,255),(8,12,32),False,('sweep','flash','rgb','spin','blinds'))]
FX = ['marker', 'frame', 'card', 'ring', 'slam']

def cfg(n):
    try: t = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'agents', n + '.md'), encoding='utf-8').read()
    except OSError: return {}
    return {k: float(v) for k, v in re.findall(r'^(\w+):\s*([\d.]+)\s*$', t, re.M)}

def clamp(x): return min(1.0, max(0.0, x))
def ease(x): x = clamp(x); return 1.0 if x >= 1 else 1 - 2 ** (-10 * x)
def spring(x): return 0.0 if x <= 0 else 1 - math.exp(-7 * x) * math.cos(10 * x)

def library():
    d = 'broll'
    if not os.path.isdir(d): return []
    return [(set(re.split(r'[^a-z0-9]+', plain(os.path.splitext(f)[0]))) - {''}, os.path.join(d, f)) for f in sorted(os.listdir(d))
            if f.lower().endswith(('.mp4', '.mov', '.webm', '.jpg', '.jpeg', '.png', '.webp'))]

def plan(words, keys, D, idx=0):
    """Director: scene, efect si tranzitie. Tema se roteste cu indexul clipului."""
    d = cfg('director'); lo, hi = d.get('scena_min', 1.5), d.get('scena_max', 3.2)
    seed = zlib.crc32(' '.join(w[0] for w in words).encode()); rng = random.Random(seed + idx)
    groups = []; g = []
    for i, x in enumerate(words):
        g.append(x); n = words[i + 1] if i + 1 < len(words) else None; dur = x[2] - g[0][1]
        if not n or dur >= hi or (dur >= lo and (x[0][-1:] in '.?!,' or n[1] - x[2] > .25)): groups.append(g); g = []
    th = TH[idx % len(TH)]; order = rng.sample(FX, len(FX)); K = {plain(k).strip('.,!?') for k in keys if isinstance(k, str)}
    lib = library(); used = set(); left = cfg('broll').get('max_pe_clip', 4); out = []
    for i, g in enumerate(groups):
        said = {plain(x[0]).strip('.,!?;:"') for x in g}
        big = max(range(len(g)), key=lambda j: (any(c.isdigit() for c in g[j][0]), plain(g[j][0]).strip('.,!?') in K, len(g[j][0])))
        hit = next((p for k, p in lib if k & said and p not in used), None)
        if i == 0: kind = 'slam'
        elif hit and left > 0: kind = 'broll'; used.add(hit); left -= 1
        elif re.fullmatch(r'\D{0,2}\d{1,7}\D{0,2}', g[big][0]): kind = 'count'
        else:
            kind = order[i % len(order)]
            if kind == out[-1]['kind']: kind = order[(i + 1) % len(order)]
        out.append(dict(a=0 if not i else g[0][1], b=D if i == len(groups) - 1 else groups[i + 1][0][1], w=g, big=big, kind=kind, file=hit,
                        icon=icon_of(' '.join(x[0] for x in g)), tr=th[3][(i - 1) % len(th[3])] if i else None, th=th, side=1 if i % 2 else -1))
    import kinetic; kinetic.assign(out, idx)
    return out

def events(sc):
    ev = []
    for s in sc:
        a = s['a']; h = max(a, s['w'][s['big']][1]); k = s['kind']
        if k in ('type', 'solid', 'grid'):
            if s['tr']: ev.append((a, 'whoosh'))
            if k == 'type': ev.append((h, 'swish' if s['n'] % 2 else 'pop'))
            elif k == 'solid': ev.append((h, 'ding'))
            else: ev += [(a, 'boom'), (h, 'swish')]
            continue
        if s['tr']: ev.append((a, {'rgb': 'glitch', 'shutter': 'shutter', 'tear': 'paper'}.get(s['tr'], 'whoosh')))
        if k == 'story':
            ev += [(a + .05, 'bubble'), (a + .3, {'bani': 'coin', 'timp': 'tick', 'idee': 'magic', 'succes': 'magic', 'crestere': 'rise', 'frica': 'thunder', 'iubire': 'heart'}.get(s['topic'], 'pop'))]
            if s['topic'] == 'bani': ev += [(a + .55, 'coin'), (a + .8, 'coin')]
        elif k == 'full': ev += [(w[1], 'type') for w in s['w'] if w[1] < s['b']] + [(h, 'swish')]
        elif k == 'slam': ev += [(max(0, h - .55), 'riser'), (h, 'boom')]
        elif k == 'count': ev += [(h + j * .09, 'tick') for j in range(8)] + [(h + .75, 'ding')]
        else: ev.append((h, {'marker': 'swish', 'ring': 'ding'}.get(k, 'pop')))
    return sorted(ev)

EXIT = 1.0; P = 50

def style(size, draw, col, glow=None, grad=False):
    """umbra + glow neon + culoare/gradient; se face o data si se tine in cache"""
    m = Image.new('L', size); draw(ImageDraw.Draw(m)); im = Image.new('RGBA', size)
    def layer(c, a): l = Image.new('RGBA', size, c + (0,)); l.putalpha(a); im.alpha_composite(l)
    sh = Image.new('L', size); sh.paste(m, (0, 8)); layer((0,0,0), sh.filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v*.75)))
    g = cfg_v.get('glow', 1.0) * (.45 if size[1] < 220 else 1)   # mai discret pe text mic
    if glow and g > 0:
        for r, k in ((24, 1.7), (8, 1.2)): layer(glow, m.filter(ImageFilter.GaussianBlur(r)).point(lambda v: min(255, int(v*k*g))))
    fill = Image.new('RGBA', size, col + (255,))
    if grad:
        box = m.getbbox() or (0, 0, 1, 1); q = np.clip((np.arange(size[1]) - box[1]) / max(1, box[3] - box[1]), 0, 1)[:, None]
        rows = 255*(1 - q) + np.array(col)*q; fill = Image.fromarray(np.repeat(rows[:, None], size[0], 1).astype(np.uint8)).convert('RGBA')
    fill.putalpha(m); im.alpha_composite(fill); return im

def text(t, size, col, serif=False, maxw=960, glow=None, grad=False):
    n = 'DMSerifDisplay-Italic.ttf' if serif else 'Anton-Regular.ttf'; t = t if serif else t.upper(); F = font(n, size)
    if F.getlength(t) > maxw: F = font(n, size * maxw / F.getlength(t))
    b = F.getbbox(t)
    return style((b[2]-b[0] + 2*P, b[3]-b[1] + 2*P), lambda d: d.text((P-b[0], P-b[1]), t, font=F, fill=255), col, glow, grad)

def letters(f, word, size, col, serif, cy, u, C):
    """litera cu litera, cu arc decalat (ca text animator-ul din AE)"""
    if 'lt' not in C:
        n = 'DMSerifDisplay-Italic.ttf' if serif else 'Anton-Regular.ttf'; w = word if serif else word.upper(); F = font(n, size)
        if F.getlength(w) > 900: size = int(size*900/F.getlength(w)); F = font(n, size)
        C['lt'] = []; x0 = (W - F.getlength(w))/2
        for i, ch in enumerate(w):
            a = F.getlength(ch); im = style((int(a) + 2*P, int(size*1.4) + 2*P), lambda d: d.text((P, P+size), ch, font=F, fill=255, anchor='ls'), (255,255,255), col, True)
            C['lt'].append((x0 + F.getlength(w[:i]) + a/2, im))
    for i, (x, im) in enumerate(C['lt']):
        paste(f, im, lambda v, x=x: (x, cy + 110*(1 - spring(v)), .4 + .6*spring(v), clamp(v*9)), u - i*.035, 3)

def sparks(f, tb, u, col, n):
    if n <= 0: return f
    L = np.zeros((480, 270, 3), np.uint8); r = random.Random(7)
    for i in range(n):   # praf luminos care urca
        x, y, v = r.random()*270, r.random()*480, 8 + 22*r.random()
        cv2.circle(L, (int(x), int((y - u*v) % 480)), 1 + i % 2, tuple(int(c*.45) for c in col), -1, cv2.LINE_AA)
    if 0 < tb < .7:      # explozie pe cuvantul mare
        for i in range(n):
            a = r.random()*6.283; d = (50 + 170*r.random())*ease(tb/.7); c, si = math.cos(a), math.sin(a)
            cv2.line(L, (int(135 + c*d), int(90 + si*d)), (int(135 + c*(d+12*(1-tb))), int(90 + si*(d+12*(1-tb)))), tuple(int(v*(1 - tb/.7)) for v in col), 2, cv2.LINE_AA)
    L = cv2.add(L, cv2.GaussianBlur(L, (0, 0), 5))
    return cv2.add(f, cv2.resize(L, (W, H)))

def paste(f, im, pose, u, n=1):
    """pose(u) -> (cx, cy, scara, alfa). Motion blur real: media mai multor momente."""
    p, q = pose(u), pose(u - 1/60)
    if abs(p[0]-q[0]) + abs(p[1]-q[1]) + abs(p[2]-q[2]) * im.width < 6: n = 1
    st = []
    for k in range(n):
        cx, cy, s, al = pose(u - k / (n * 40)); al *= EXIT; s *= .85 + .15*EXIT
        if s > .02 and al > .01:
            a = np.asarray(im.resize((max(1, int(im.width*s)), max(1, int(im.height*s))), Image.BILINEAR))
            st.append((a, int(cx - a.shape[1]/2), int(cy - a.shape[0]/2), al))
    if not st: return
    x0 = max(0, min(x for _, x, y, _ in st)); y0 = max(0, min(y for _, x, y, _ in st))
    x1 = min(W, max(x + a.shape[1] for a, x, y, _ in st)); y1 = min(H, max(y + a.shape[0] for a, x, y, _ in st))
    if x1 <= x0 or y1 <= y0: return
    acc = np.zeros((y1-y0, x1-x0, 3), np.float32); am = np.zeros((y1-y0, x1-x0, 1), np.float32)
    for a, x, y, al in st:
        l, t_, r, b = max(x, x0), max(y, y0), min(x + a.shape[1], x1), min(y + a.shape[0], y1)
        if r <= l or b <= t_: continue
        c = a[t_-y:b-y, l-x:r-x]; m = c[..., 3:4] * (al / 255 / n)
        acc[t_-y0:b-y0, l-x0:r-x0] += c[..., :3] * m; am[t_-y0:b-y0, l-x0:r-x0] += m
    f[y0:y1, x0:x1] = (f[y0:y1, x0:x1] * (1 - am) + acc).astype(np.uint8)

def rounded(rgb, rad, border):
    im = Image.fromarray(rgb).convert('RGBA'); m = Image.new('L', im.size); d = ImageDraw.Draw(m); d.rounded_rectangle((0, 0, im.width-1, im.height-1), rad, fill=255); im.putalpha(m)
    ImageDraw.Draw(im).rounded_rectangle((3, 3, im.width-4, im.height-4), rad-3, outline=border + (255,), width=7); return im

def media(path, u, C):
    if path.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
        if 'img' not in C: C['img'] = cv2.imread(path)
        g = C['img']
    else:
        if 'cap' not in C: C['cap'] = cv2.VideoCapture(path); C['fps'] = C['cap'].get(5) or 30; C['n'] = -1; C['img'] = None
        while C['n'] < int(u * C['fps']):
            ok, g = C['cap'].read(); C['n'] += 1
            if ok: C['img'] = g
            else: break
        g = C['img']
    if g is None: return None
    k = max(900 / g.shape[1], 520 / g.shape[0]) * (1 + .03*u)
    g = cv2.resize(g, (math.ceil(g.shape[1]*k), math.ceil(g.shape[0]*k))); x, y = (g.shape[1]-900)//2, (g.shape[0]-520)//2
    return cv2.cvtColor(g[y:y+520, x:x+900], cv2.COLOR_BGR2RGB)

def zoom(f, z, dx=0, dy=0):
    M = np.float32([[z, 0, W/2*(1-z) + dx], [0, z, H*.4*(1-z) + dy]]); return cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

def scene(f, s, t, C):
    global EXIT
    EXIT = ease((s['b'] - t)/.2)   # iesire lina inainte de scena urmatoare
    V = cfg_v; u = t - s['a']; acc, dark, serif, _ = s['th']; k = s['kind']; w = s['w'][s['big']]; tb = t - max(s['a'], w[1]); n = int(V.get('blur_esantioane', 5))
    word = w[0].strip('.,!?;:"…'); ts = C['ts']
    if k in ('type', 'solid', 'grid'):
        import kinetic; return kinetic.scene(f, s, t, C)
    if k == 'full':
        import story; return story.full(s, t, C)
    z = 1.01 + V.get('zoom', .06) * clamp(u / (s['b'] - s['a'] + .01))
    sh = max(0, 1 - tb/.3)**2 * 18 * V.get('shake', 1) if k == 'slam' and tb > 0 else 0
    f = zoom(f, z + sh/400, sh*math.sin(tb*85), sh*math.cos(tb*70))
    big = C.get('big') or C.setdefault('big', text(word, ts.get('marime_mare', 250), acc if k != 'marker' else dark, serif, glow=None if k == 'marker' else acc, grad=k != 'marker'))
    f = sparks(f, tb, u, acc, int(V.get('particule', 28)))
    if k == 'frame':
        q = ease(u/.45); bg = cv2.resize(cv2.resize(f, (54, 96)), (W, H), interpolation=cv2.INTER_CUBIC)
        bg = (bg * .3 + np.float32(dark) * .7).astype(np.uint8); sc = 1 - .22*q
        card = rounded(cv2.resize(f, (int(W*sc), int(H*sc)), interpolation=cv2.INTER_AREA), int(70*q) + 4, acc)
        f = bg; paste(f, card, lambda v: (W/2, H/2 + 150*ease(v/.45), 1, 1), u)
    if k == 'broll':
        g = media(s['file'], u, C)
        if g is not None: paste(f, rounded(g, 40, acc), lambda v: (W/2 + s['side']*W*(1 - spring(v)), 340, 1, 1), u, n)
    if k == 'story':
        import story
        im = story.card(s['topic'], s['said'], u, s['topic'].upper(), len(s['w'])*7 + int(s['a']*10))
        paste(f, im, lambda v: (W/2 + s['side']*W*(1 - spring(v)), 1130 + 9*math.sin(v*2.2), .76, 1), u, 3)
    if k == 'card' or (k == 'frame' and s['icon']):
        ic = C.get('ic') or C.setdefault('ic', icon(s['icon'] or 'bulb', acc))
        paste(f, ic, lambda v: (W/2 + s['side']*310, 560 + 14*math.sin(v*4), .7*spring(v), clamp(v*9)), tb, n)
    if k == 'ring' and tb > 0:
        d = ImageDraw.Draw(im := Image.new('RGBA', (900, 340))); d.arc((20, 20, 880, 320), -100, -100 + 390*ease(tb/.55), fill=acc + (255,), width=14)
        paste(f, im, lambda v: (W/2, 350, 1, 1), tb)
    if tb > -.02 and k != 'story':
        if k == 'slam':
            if 0 < tb < .4:
                r = random.Random(3)
                for _ in range(26):
                    a = r.random()*6.283; d0 = 420 + 900*tb; c, si = math.cos(a), math.sin(a)
                    cv2.line(f, (int(W/2 + c*d0), int(350 + si*d0)), (int(W/2 + c*(d0+260)), int(350 + si*(d0+260))), acc, 5, cv2.LINE_AA)
            paste(f, big, lambda v: (W/2, 350, 1 + 1.6*(1 - ease(v/.28)), clamp(v*12)), tb, n)
        elif k == 'marker':
            bw = int((big.width + 30) * ease(tb/.3) * EXIT)
            if bw > 2: cv2.rectangle(f, ((W - big.width - 30)//2, 350 - big.height//2 + 20), ((W - big.width - 30)//2 + bw, 350 + big.height//2 - 20), acc, -1)
            paste(f, big, lambda v: (W/2, 350 + 70*(1 - spring(v)), 1, clamp(v*8)), tb - .08, n)
        elif k == 'count':
            num = re.search(r'\d+', word).group(); val = str(int(int(num) * ease(tb/.8)))
            paste(f, C.get(('n', val)) or C.setdefault(('n', val), text(word.replace(num, val), 380, acc, glow=acc, grad=True)), lambda v: (W/2, 380, 1 + .15*math.exp(-v*6), 1), tb)
        elif k in ('ring', 'card'): letters(f, word, 230 if k == 'ring' else 210, acc, serif, 350 if k == 'ring' else H*.63, tb, C)
        elif k == 'frame': paste(f, big, lambda v: (W/2, 300, .75*spring(v), clamp(v*9)), tb, n)
        else: paste(f, big, lambda v: (W/2, H*.63, spring(v)*.8, clamp(v*9)), tb, n)
    # subtitrari: pana la 3 cuvinte, cel rostit in accent
    EXIT = 1.0
    i = max([j for j, x in enumerate(s['w']) if x[1] <= t] or [0]); c0 = i - i % 3; row = s['w'][c0:c0+3]
    ims = [C.get((c0+j, c0+j == i)) or C.setdefault((c0+j, c0+j == i), text(x[0], ts.get('marime_subtitrare', 84), acc if c0+j == i else (255,255,255), maxw=420, glow=acc if c0+j == i else None)) for j, x in enumerate(row)]
    tw = sum(m.width - 2*P + 24 for m in ims); sc = min(1, 1000/tw); x = W/2 - tw*sc/2
    for j, (wd, m) in enumerate(zip(row, ims)):
        cx = x + (m.width - 2*P + 24)*sc/2; x += (m.width - 2*P + 24)*sc
        paste(f, m, lambda v, cx=cx: (cx, H*.76 + 40*(1 - spring(v)), sc, clamp(v*10)), t - wd[1])
    return f

def trans(f, prev, kind, u, col):
    D = .28
    if u >= D or prev is None: return f
    q = u / D; e = 3*q*q - 2*q*q*q
    if kind == 'tear':   # hartia rupta trece peste ecran
        y = np.arange(0, H + 40, 40); r = np.random.default_rng(3); edge = (-200 + e*(W + 400) + r.integers(-45, 45, len(y))).astype(int)
        pts = np.array([(0, 0)] + list(zip(edge, y)) + [(0, H)], np.int32); m = cv2.fillPoly(np.zeros((H, W), np.uint8), [pts], 1)[..., None]
        o = np.where(m, f, prev).astype(np.uint8); cv2.polylines(o, [pts[1:-1]], False, (245, 242, 232), 34, cv2.LINE_AA); return o
    if kind == 'blur':
        o = f if q > .5 else prev; b = 1 + int(90*math.sin(math.pi*q)); return cv2.blur(zoom(o, 1 + .15*math.sin(math.pi*q)), (b, b))
    if kind == 'flash': return np.clip(f + 255*(1 - q)**3, 0, 255).astype(np.uint8)
    if kind == 'sweep':   # fascicul de lumina colorat
        Y, X = np.mgrid[0:480, 0:270].astype(np.float32); d = X + Y*.35 - (-120 + 680*e)
        L = np.exp(-(d/55)**2)[..., None]*np.float32(col) + np.exp(-(d/16)**2)[..., None]*255
        return cv2.add(f if q > .5 else prev, cv2.resize(np.clip(L, 0, 255).astype(np.uint8), (W, H)))
    if kind == 'spin':
        def rot(im, a, z): return cv2.warpAffine(im, cv2.getRotationMatrix2D((W/2, H/2), a, z), (W, H), borderMode=cv2.BORDER_REFLECT)
        return cv2.addWeighted(rot(f, -14*(1-e), 1 + .35*(1-e)), e, rot(prev, 14*e, 1 + .35*e), 1 - e, 0)
    if kind == 'zoom': return cv2.addWeighted(zoom(f, 1 + .4*(1-e)), e, zoom(prev, 1 + .5*e), 1 - e, 0)
    if kind == 'whip':
        d = int(W*e); o = np.concatenate([prev, f], 1)[:, d:d + W]; return cv2.blur(o, (1 + int(170*math.sin(math.pi*q)), 1))
    if kind == 'rgb':
        o = (f if q > .5 else prev).copy(); d = int(60*math.sin(math.pi*q)); o[..., 0] = np.roll(o[..., 0], d, 1); o[..., 2] = np.roll(o[..., 2], -d, 1); return o
    o = (f if q > .5 else prev).copy(); c = math.sin(math.pi*q)
    for i in range(6):
        if kind == 'blinds': h = int(H/6*c) + (2 if c > .95 else 0); o[i*H//6:i*H//6 + h] = col
        else:
            w = int(W*min(1, c*1.5 - i*.04))
            if w > 0: o[i*H//6:(i+1)*H//6, (0 if q < .5 else W - w):(w if q < .5 else W)] = col
    return o

def video(path, words, keys, idx=0, hook=''):
    """rescrie path cu efectele; intoarce evenimentele pentru SFX"""
    global cfg_v
    words = [w for w in words if w[0].strip()]
    if not words: return []
    pr = sp.run(['ffprobe','-v','error','-select_streams','v','-show_entries','stream=r_frame_rate:format=duration','-of','csv=p=0',path], capture_output=True, text=True, check=True).stdout.split()
    a, b = pr[0].split('/'); fps = int(a)/int(b); sc = plan(words, keys, float(pr[1]), idx); tmp = path + '.fx.mp4'
    with LOCK:
        cfg_v = cfg('vfx'); ts = cfg('tipograf')
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        vig = (1 - .25*np.clip(np.hypot((xx - W/2)/W, (yy - H/2)/H)*1.6 - .35, 0, 1))[..., None].astype(np.float32)
        g_ = cfg_v.get('granulatie', 3)
        noise = [np.random.default_rng(i).normal(0, g_, (H//2, W//2)).astype(np.float32) for i in range(6)]
        hk = text(hook, 72, (255,255,255), maxw=940) if hook else None
        rd = sp.Popen(['ffmpeg','-v','error','-i',path,'-vf',f'scale={W}:{H}','-f','rawvideo','-pix_fmt','rgb24','-'], stdout=sp.PIPE)
        wr = sp.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',pr[0],'-i','-','-i',path,'-map','0:v','-map','1:a?','-c:v','libx264','-preset','medium','-crf','19','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',tmp], stdin=sp.PIPE)
        n = i = 0; C = {'ts': ts}; prev = last = None
        while True:
            raw = rd.stdout.read(W*H*3)
            if len(raw) < W*H*3: break
            f = np.frombuffer(raw, np.uint8).reshape(H, W, 3); t = n/fps; n += 1
            while i < len(sc) - 1 and t >= sc[i]['b']: i += 1; C = {'ts': ts}; prev = last
            s = sc[i]; o = scene(f, s, t, C)
            if s['tr']: o = trans(o, prev, s['tr'], t - s['a'], s['th'][0])
            last = o
            o = np.clip(o*vig + cv2.resize(noise[n % 6], (W, H))[..., None], 0, 255).astype(np.uint8)
            if hk and t < 2.4: paste(o, hk, lambda v: (W/2, 150 - 260*(1 - spring(v)) - 300*ease((v - 2.1)/.4)*(v > 2.1), 1, 1), t)
            wr.stdin.write(o.tobytes())
        wr.stdin.close()
        if wr.wait() or rd.wait(): raise RuntimeError('ffmpeg fx')
    os.replace(tmp, path); return events(sc)
