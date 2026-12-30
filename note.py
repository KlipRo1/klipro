# Stilul "Motion": om pe tot ecranul + scene animate (cuvant urias, card color, cerc, X), diferit la fiecare clip
import os, random, zlib, requests
from subs import tm
FONTS = {'DMSerifDisplay-Italic': 'dmserifdisplay', 'Anton-Regular': 'anton'}
PAL = [('1A1AD6', '00D4FF', '14004A'), ('00C8FF', 'FFFFFF', '101010'), ('FF5A1F', '3CF0FF', '3A1200'), ('3BB54A', '7CFFF4', '0C2A08')]  # BGR: accent, al doilea, fundal
STOP = set('pentru trebuie despre pentru când cand acest aceasta care dintr printre pentru foarte atunci acolo'.split())
NEG = {'nu', 'niciodată', 'niciodata', 'fără', 'fara', 'nimic', 'zero', 'no', 'never'}

def font():
    os.makedirs('fonts', exist_ok=True)
    for f, d in FONTS.items():
        p = f'fonts/{f}.ttf'
        if os.path.exists(p): continue
        try:
            r = requests.get(f'https://raw.githubusercontent.com/google/fonts/main/ofl/{d}/{f}.ttf', timeout=20)
            if r.ok: open(p, 'wb').write(r.content)
        except Exception as e: print('font esuat', repr(e)[:80])

def vf(src, out, cx, w, h):
    if cx is None:
        return (f'[{src}]split[na][nb];[na]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,boxblur=10,eq=brightness=-0.2,scale=1080:1920[nc];'
                f'[nb]scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2[nd];[nc][nd]overlay=(W-w)/2:(H-h)/2,setsar=1[{out}];')
    cw = min(w, int(h * 9 / 16) // 2 * 2); x = int(max(0, min(w - cw, cx * w - cw / 2)))
    return f'[{src}]crop={cw}:{h}:{x}:0,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1[{out}];'

low = lambda u: u.lower().strip('.,!?;:"…')
def clean(s): return str(s).replace('{', '').replace('}', '').replace('\\', '').replace('\n', ' ')

def plan(CW, D, keys):
    """grupe de 1-3 cuvinte + tipul scenei; acelasi clip = acelasi rezultat"""
    r = random.Random(zlib.crc32(' '.join(w[0] for w in CW).encode()))
    ch = []; cur = []
    for wd in CW:
        if cur and (len(cur) >= 3 or wd[1] - cur[-1][2] > 0.5 or cur[-1][0][-1:] in '.?!,'): ch.append(cur); cur = []
        cur.append(wd)
    if cur: ch.append(cur)
    ks = {low(k) for k in keys if isinstance(k, str)}
    kinds = ['card', 'big', 'circle', 'big']; r.shuffle(kinds); pal = PAL[r.randrange(len(PAL))]
    out = []; last = 0.0; j = 0
    for i, c in enumerate(ch):
        a = c[0][1]; nxt = ch[i + 1][0][1] if i + 1 < len(ch) else D
        b = min(D, nxt if nxt - c[-1][2] < 0.6 else c[-1][2] + 0.3)
        key = max(c, key=lambda x: (low(x[0]) in ks, low(x[0]) not in STOP, len(low(x[0]))))
        k = 'plain'
        if i and a - last >= 1.6 and b - a >= 0.45 and (low(key[0]) in ks or len(low(key[0])) >= 6 and low(key[0]) not in STOP or any(low(x[0]) in NEG for x in c)):
            k = 'x' if any(low(x[0]) in NEG for x in c) else kinds[j % 4]; j += k != 'x'; last = a
        out.append((k, a, b, c, key))
    return out, pal

def post(CW, D, keys):
    """zoom scurt pe scenele cu cuvant mare + vigneta + granulatie"""
    z = [f'between(t,{a:.3f},{b:.3f})*(0.07+0.05*min(1,(t-{a:.3f})*6))' for k, a, b, *_ in plan(CW, D, keys)[0] if k in ('big', 'x')]
    s = '+'.join(z[:40]) or '0'
    return f"scale=w='trunc(540*(1+{s}))*2':h='trunc(960*(1+{s}))*2':eval=frame,crop=1080:1920:(iw-1080)/2:(ih-1920)*0.35,vignette=PI/5,noise=alls=6:allf=t,"

def ass(CW, D, keys, hook):
    font(); scenes, (A, B, G) = plan(CW, D, keys)
    st = lambda n, f, i: f'Style: {n},{f},100,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,{0 if i or n == "I" else -1},{i},0,0,100,100,0,0,1,0,4,5,40,40,0,1\n'
    out = ('[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 2\n[V4+ Styles]\n'
           'Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n'
           + st('S', 'Montserrat', 0) + st('K', 'DM Serif Display', 1) + st('I', 'Anton', 0)
           + '[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n')
    ev = lambda l, a, b, s, t: f'Dialogue: {l},{tm(a)},{tm(b)},{s},,0,0,0,,{t}\n'
    fit = lambda t, m, wd=960: int(min(m, wd / (max(1, len(t)) * 0.34)))
    pop = '\\fscx60\\fscy60\\t(0,110,\\fscx108\\fscy108)\\t(110,190,\\fscx100\\fscy100)'
    shape = lambda col, al='00': f'{{\\an7\\pos(0,0)\\shad0\\1c&H{col}&\\1a&H{al}&\\p1}}'
    rect = 'm 0 0 l 1080 0 1080 1920 0 1920'
    if hook: out += ev(2, 0, min(2.5, D), 'S', f'{{\\an8\\q0\\pos(540,210)\\fs70\\bord14\\3c&H{G}&\\fad(120,150)}}{clean(hook)}')
    for k, a, b, c, key in scenes:
        txt = clean(' '.join(x[0] for x in c)); big = clean(key[0].strip('.,!?;:"')).upper()
        rest = clean(' '.join(x[0] for x in c if x is not key))
        if k == 'plain':
            out += ev(3 if len(c) > 1 else 1, a, b, 'S', f'{{\\pos(540,1420)\\fs{fit(txt, 96)}\\fad(80,0)}}{txt}')
        elif k in ('big', 'x'):
            out += ev(4, a, b, 'I', f'{{\\pos(540,1330)\\fs{fit(big, 440)}\\1c&H{A if k == "x" else B}&{pop}}}{big}')
            if rest: out += ev(2, a, b, 'K', f'{{\\move(540,1160,540,1125,0,200)\\fs{fit(rest, 100)}\\fad(100,0)}}{rest}')
            if k == 'x': out += ev(5, a + 0.15, b, 'S', f'{{\\an5\\pos(540,1330)\\shad0\\1c&H{A}&\\fscx0\\t(0,140,\\fscx100)\\p1}}m 0 120 l 700 0 700 36 0 156')
        elif k == 'card':
            out += ev(1, a, b, 'S', shape(G) + rect)
            out += ev(1, a, b, 'S', f'{{\\an5\\pos(540,960)\\shad0\\1c&H{A}&\\1a&H50&\\blur120\\p1}}m 0 500 b 0 -170 800 -170 800 500 800 1170 0 1170 0 500')
            out += ev(1, a, b, 'I', f'{{\\pos(540,960)\\fs{fit(big, 900, 1500)}\\1a&HC8&\\shad0\\t(\\fscx118\\fscy118)}}{big}')
            out += ev(4, a, b, 'I', f'{{\\pos(540,960)\\fs{fit(big, 500)}{pop}}}{big}')
            if rest: out += ev(2, a, b, 'K', f'{{\\move(540,1300,540,1240,0,220)\\fs{fit(rest, 110)}\\1c&H{B}&\\fad(120,0)}}{rest}')
        else:  # cerc: fundal deschis cu gaura prin care se vede omul
            hole = 'm 540 320 b 358 320 210 468 210 650 210 832 358 980 540 980 722 980 870 832 870 650 870 468 722 320 540 320'
            out += ev(1, a, b, 'S', shape('E8EEF2') + rect + ' ' + hole)
            out += ev(2, a, b, 'K', f'{{\\pos(540,1200)\\shad0\\1c&H{G}&\\fs{fit(rest or txt, 110)}\\fad(100,0)}}{rest or ""}')
            out += ev(4, a, b, 'I', f'{{\\pos(540,1420)\\shad0\\1c&H{A if A != "FFFFFF" else G}&\\fs{fit(big, 400)}{pop}}}{big}')
    return out
