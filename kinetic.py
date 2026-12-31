# Motion "kinetic": tipografie mixta (sans + serif italic), ecrane pline de culoare, hartie cu grila. Reguli: agents/kinetic.md
from PIL import Image, ImageDraw, ImageFilter
import numpy as np, fx

W, H = fx.W, fx.H
# (accent, fundal deschis, fundal inchis, grila)
PAL = [((214,24,48),(216,217,201),(146,26,44),(36,122,66)), ((255,196,30),(236,232,220),(18,18,22),(30,70,150)),
       ((255,90,30),(240,234,222),(20,52,44),(150,40,40))]
SOLID = ('cream', 'circle', 'accent')

def assign(sc, idx):
    c = fx.cfg('kinetic'); gap = max(2, int(c.get('ecran_plin_la', 3))); n = idx; grid = False
    for i, s in enumerate(sc):
        s['pal'] = PAL[idx % len(PAL)]; s['n'] = i + idx
        if s['kind'] == 'broll': continue
        dur = s['b'] - s['a']; num = any(ch.isdigit() for w in s['w'] for ch in w[0])
        if i and not grid and c.get('grila', 1) and (num or i == 4): s['kind'] = 'grid'; grid = True
        elif i and i % gap == gap - 1 and dur <= 3.5: s['kind'] = 'solid'; s['look'] = SOLID[n % 3]; n += 1
        else: s['kind'] = 'type'
        s['tr'] = None if not i else 'flash' if s['kind'] == 'grid' else 'blur' if s['kind'] == 'solid' or sc[i-1]['kind'] in ('solid', 'grid') else None

def word(txt, size, col, serif, shadow):
    F = fx.font('DMSerifDisplay-Italic.ttf' if serif else 'Poppins-Bold.ttf', size)
    if F.getlength(txt) > 960: F = fx.font(F.path.split('/')[-1], size*960/F.getlength(txt))
    b = F.getbbox(txt); im = Image.new('RGBA', (b[2]-b[0]+60, b[3]-b[1]+60))
    d = ImageDraw.Draw(im); xy = (30-b[0], 30-b[1])
    if shadow:
        d.text((xy[0], xy[1]+6), txt, font=F, fill=(0,0,0,190)); im = im.filter(ImageFilter.GaussianBlur(9)); d = ImageDraw.Draw(im)
    d.text(xy, txt, font=F, fill=col + (255,)); return im

def layout(s, ink, hi, scale, cy, shadow):
    """randuri: cuvinte mici sans; cuvantul cheie mare, serif italic, colorat"""
    rows = [[]]
    for j, w in enumerate(s['w']):
        key = j == s['big']
        if rows[-1] and (key or len(rows[-1]) >= 3 or rows[-1][-1][3]): rows.append([])
        t = w[0].strip('.,!?;:"…').lower()
        rows[-1].append((t, word(t, int((190 if key and not t.isdigit() else 460 if key else 76)*scale), hi if key else ink, key, shadow), w[1], key))
    rows = rows[-4:]; hs = [max(x[1].height for x in r) - 62 for r in rows]; y = cy - sum(hs)/2; out = []
    for k, (r, h) in enumerate(zip(rows, hs)):
        tw = sum(x[1].width - 40 for x in r); x = (W - tw)/2 + (0 if any(e[3] for e in r) else (-70, 70)[(k + s['n']) % 2])
        for _, im, at, _k in r: out.append((im, x + (im.width-40)/2, y + h/2, at)); x += im.width - 40
        y += h
    return out

def backdrop(s, u):
    acc, light, dark, green = s['pal']
    if s['kind'] == 'grid':
        im = Image.new('RGB', (W, H), green); d = ImageDraw.Draw(im); o = int(u*24) % 90
        line = tuple(min(255, v+45) for v in green)
        for x in range(o - 90, W, 90): d.line((x, 0, x, H), fill=line, width=3)
        for y in range(o - 90, H, 90): d.line((0, y, W, y), fill=line, width=3)
    else:
        im = Image.new('RGB', (W, H), dark if s['look'] == 'accent' else light)
        if s['look'] == 'circle':
            r = int(230*fx.spring(u)); ImageDraw.Draw(im).ellipse((W/2-r, H/2-r, W/2+r, H/2+r), fill=dark)
    return np.array(im)

def scene(f, s, t, C):
    u = t - s['a']; p = u/(s['b'] - s['a'] + .01); acc, light, dark, _ = s['pal']; k = s['kind']
    if k == 'type':
        f = fx.zoom(f, (1.0, 1.12, 1.05)[s['n'] % 3] + .04*p)   # punch-in diferit pe fiecare scena
        ink, hi, cy, sh, sz = (255,255,255), acc, H*.68, True, 1.0
    else:
        f = backdrop(s, u); sh = False; sz = 1.15; cy = H*.5
        ink = (255,255,255) if k == 'grid' or s['look'] != 'cream' else (24,20,22)
        hi = acc if k == 'solid' and s['look'] == 'cream' else (255,248,230)
        if k == 'solid' and s['look'] == 'circle': ink = (40,28,30)
        if k == 'solid': sz = 1.0
    if 'lay' not in C: C['lay'] = layout(s, ink, hi, sz, cy, sh)
    items = C['lay']
    if k == 'solid' and s['look'] == 'circle':   # un singur cuvant in cerc
        t_ = s['w'][s['big']][0].strip('.,!?;:"…').lower()
        items = [(C.get('one') or C.setdefault('one', word(t_, int(min(130, 760/max(4, len(t_)))), (255,248,230), True, False)), W/2, H/2, s['a'] + .08)]
    ex = fx.clamp((s['b'] - t)/.15)
    for im, x, y, at in items:
        v = t - at
        if v < 0: continue
        q = fx.ease(v/.3)
        if q < .98: im = im.filter(ImageFilter.GaussianBlur(14*(1-q)))
        fx.paste(f, im, lambda a, x=x, y=y, q=q: (x, y + 55*(1-q), .9 + .1*q, fx.clamp(a*7)*ex), v)
    return f
