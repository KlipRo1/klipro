# Stilul "Notite": fundal deschis, omul intr-un card, text kinetic sus (cuvant cheie serif italic + marker mov)
import os, requests
from subs import tm
BG = '0xF7F5F8'; X, Y, W, H = 60, 800, 960, 1000

def font():
    f = 'fonts/DMSerifDisplay-Italic.ttf'
    if os.path.exists(f): return
    os.makedirs('fonts', exist_ok=True)
    try:
        r = requests.get('https://raw.githubusercontent.com/google/fonts/main/ofl/dmserifdisplay/DMSerifDisplay-Italic.ttf', timeout=20)
        if r.ok: open(f, 'wb').write(r.content)
    except Exception as e: print('font esuat', repr(e)[:80])

def vf(src, out, cx, w, h):
    if cx is None: f = f'scale={W}:{H}:force_original_aspect_ratio=decrease:force_divisible_by=2'
    else:
        cw = min(w, int(h * W / H) // 2 * 2); x = int(max(0, min(w - cw, cx * w - cw / 2))); f = f'crop={cw}:{h}:{x}:0,scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}'
    return f'[{src}]{f},setsar=1,pad=1080:1920:{X}+({W}-iw)/2:{Y}+({H}-ih)/2:color={BG}[{out}];'

def ass(CW, D, keys, hook):
    font()
    st = lambda n, f, s, c, i: f'Style: {n},{f},{s},{c},{c},&H0,&H0,{-1 if not i else 0},{i},0,0,100,100,-2,0,1,0,0,5,40,40,0,1\n'
    out = ('[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n[V4+ Styles]\n'
           'Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n'
           + st('S', 'Montserrat', 96, '&H00111111', 0) + st('K', 'DM Serif Display', 190, '&H00111111', 1)
           + '[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n')
    ev = lambda l, a, b, s, t: f'Dialogue: {l},{tm(a)},{tm(b)},{s},,0,0,0,,{t}\n'
    r = 44; k = 24   # colturi rotunjite peste card
    for px, py, sx, sy in ((X, Y, 1, 1), (X + W, Y, -1, 1), (X, Y + H, 1, -1), (X + W, Y + H, -1, -1)):
        p = f'm {px} {py} l {px + sx * r} {py} b {px + sx * k} {py} {px} {py + sy * k} {px} {py + sy * r}'
        out += ev(1, 0, D, 'S', f'{{\\an7\\pos(0,0)\\1c&HF8F5F7&\\p1}}{p}')
    out += ev(5, 0, D, 'S', f'{{\\an7\\pos(60,1850)\\1c&HA30C3A&\\fscx0\\t(0,{int(D * 1000)},\\fscx100)\\p1}}m 0 0 l 960 0 960 10 0 10')
    if hook: out += ev(2, 0, min(3, D), 'S', f'{{\\pos(540,150)\\fs46\\1c&HA30C3A&\\fad(120,150)}}{clean(hook)}')
    ch = []; cur = []
    for wd in CW:
        if cur and (len(cur) >= 3 or wd[1] - cur[-1][2] > 0.5 or cur[-1][0][-1:] in '.?!,' or wd[2] - cur[0][1] > 1.6): ch.append(cur); cur = []
        cur.append(wd)
    if cur: ch.append(cur)
    low = lambda u: u.lower().strip('.,!?;:"')
    ks = {low(x) for x in keys if isinstance(x, str)}
    for i, c in enumerate(ch):
        a = c[0][1]; b = min(D, ch[i + 1][0][1] if i + 1 < len(ch) and ch[i + 1][0][1] - c[-1][2] < 0.6 else c[-1][2] + 0.3)
        big = max(c, key=lambda x: (low(x[0]) in ks, len(low(x[0]))))
        if low(big[0]) not in ks and len(low(big[0])) < 7: big = None
        def rev(x): t = max(0, int((x[1] - a) * 1000)); return f'{{\\alpha&HFF&\\blur8\\t({t},{t + 140},\\alpha&H00&\\blur0)}}{clean(x[0])}'
        small = ' '.join(rev(x) for x in c if x is not big)
        if small: out += ev(3, a, b, 'S', f'{{\\move(540,{350 if big else 470},540,{320 if big else 440},0,160)' + (f'\\fs88' if big else f'\\fs{int(min(96, 1500 / max(1, sum(len(x[0]) + 1 for x in c))))}') + f'}}{small}')
        if big:
            t = big[0].strip('.,!?;:"'); fs = int(min(200, 2000 / max(4, len(t)))); bw = int(len(t) * fs * 0.42); t0 = max(a, big[1])
            if t0 < b:
                out += ev(2, t0, b, 'S', f'{{\\an7\\pos({540 - bw // 2 - 20},{485})\\1c&HF0BECB&\\frz3\\fscx0\\t(0,220,\\fscx100)\\p1}}m 0 0 l {int(bw * .6)} 0 {int(bw * .6)} {fs // 3} 0 {fs // 3}')
                out += ev(4, t0, b, 'K', f'{{\\pos(540,470)\\fs{fs}\\fscx70\\fscy70\\t(0,120,\\fscx106\\fscy106)\\t(120,200,\\fscx100\\fscy100)}}{clean(t)}')
                rays = ' '.join(f'm {x1} {y1} l {x2} {y2} {x2 + 9} {y2 + 9} {x1 + 9} {y1 + 9}' for x1, y1, x2, y2 in ((90, 90, 30, 40), (80, 170, 10, 180), (990, 90, 1050, 40), (1000, 170, 1070, 180)))
                if i % 3 == 1: out += ev(3, t0, min(b, t0 + .5), 'S', f'{{\\an7\\pos(0,380)\\1c&HA30C3A&\\fad(0,200)\\p1}}{rays}')
                if i % 3 != 1: out += ev(3, t0, b, 'S', '{\\an5\\1c&HA30C3A&\\move(540,230,540,200,0,250)\\fad(120,80)\\p1}m 30 0 l 90 0 120 30 60 95 0 30')
    return out

def clean(s): return str(s).replace('{', '').replace('}', '').replace('\\', '').replace('\n', ' ')
