# KLIPRO - subtitrari + hook in format ASS (stiluri, fonturi, animatii). Toate functiile primesc stilul `S` (dict), nu un global.
import os, re, requests

FONTS = {'impl': ('Montserrat', -1, 1.0), 'montserrat': ('Montserrat', -1, 1.0), 'poppins': ('Poppins', -1, 1.0), 'anton': ('Anton', 0, 1.1), 'bebas': ('Bebas Neue', 0, 1.3), 'bangers': ('Bangers', 0, 1.15), 'archivo': ('Archivo Black', 0, 0.95)}
def get_fonts():
    os.makedirs('fonts', exist_ok=True)
    for p in ('anton/Anton-Regular.ttf', 'bebasneue/BebasNeue-Regular.ttf', 'bangers/Bangers-Regular.ttf', 'archivoblack/ArchivoBlack-Regular.ttf', 'poppins/Poppins-Bold.ttf'):
        f = 'fonts/' + p.split('/')[1]
        if os.path.exists(f) and os.path.getsize(f) > 1000: continue
        try:
            r = requests.get('https://raw.githubusercontent.com/google/fonts/main/ofl/' + p, timeout=20)
            if r.status_code == 200 and len(r.content) > 5000 and r.content[:4] in (b'\x00\x01\x00\x00', b'OTTO', b'true'): open(f, 'wb').write(r.content)   # doar fisiere TTF reale
            else: print('font indisponibil', p, r.status_code, flush=True)
        except Exception as e: print('font esuat', p, repr(e)[:80], flush=True)
# sz = marime de baza, mw = cuvinte pe rand (implicit), up = MAJUSCULE implicit
CAPS = {
    'karaoke': dict(sz=62, mw=3, up=1), 'evid': dict(sz=62, mw=3, up=1), 'word': dict(sz=120, mw=1, up=1),
    'clasic': dict(sz=64, mw=3, up=1), 'colorat': dict(sz=64, mw=3, up=1), 'neon': dict(sz=64, mw=3, up=1),
    'cutie': dict(sz=60, mw=3, up=1), 'simplu': dict(sz=62, mw=1, up=0), 'fara': dict(sz=62, mw=3, up=0),
    'sublin': dict(sz=62, mw=3, up=1), 'fantoma': dict(sz=62, mw=3, up=1), 'creste': dict(sz=62, mw=3, up=1), 'umbra': dict(sz=62, mw=3, up=1),
    'sare': dict(sz=66, mw=3, up=1), 'tremur': dict(sz=66, mw=3, up=1), 'luminos': dict(sz=64, mw=3, up=1), 'invers': dict(sz=66, mw=3, up=1), 'aluneca': dict(sz=64, mw=3, up=1),
}
CAPN = {'hormozi': 'evid', 'pop': 'word', 'minimal': 'simplu'}
def bgr(h, dflt='FFE600'):
    h = (h or '').lstrip('#')
    if not re.fullmatch(r'[0-9a-fA-F]{6}', h): h = dflt
    return f'&H00{h[4:6]}{h[2:4]}{h[0:2]}&'.upper().replace('&H', '&H', 1)
def cfg(S):
    cap = CAPN.get(S.get('cap'), S.get('cap')); cap = cap if cap in CAPS else 'clasic'
    st = dict(CAPS[cap]); st['name'] = cap
    fn, bold, fk = FONTS.get(S.get('font'), FONTS['impl'])
    st['font'] = fn; st['b'] = bold
    st['sz'] = int(st['sz'] * {'mic': .85, 'mare': 1.25}.get(S.get('size'), 1.0) * fk)
    try: st['mw'] = max(1, min(5, int(S.get('wpl') or st['mw'])))
    except Exception: pass
    st['col'] = bgr(S.get('color'))
    lit = S.get('lit'); st['maj'] = True if lit == 'maj' else (False if lit == 'norm' else bool(st['up']))
    st['ol'] = {'fara': 0, 'sub': 3, 'norm': 6, 'gros': 10}.get(S.get('olw'), 6); st['olc'] = bgr(S.get('olc'), '000000')
    try: dy = int(max(-300, min(300, float(S.get('dy') or 0))))
    except Exception: dy = 0
    st['dy'] = dy; st['pop'] = bool(S.get('pop', True))
    pos = S.get('pos'); st['an'], st['mv'] = {'sus': (8, 520 - dy), 'mijloc': (5, 0)}.get(pos, (2, 640 + dy))
    return st
def hdr(st, S):
    c = st['col']; n = st['name']; sz = st['sz']
    bs, ol, sh, oc, pr, bc = 1, st['ol'], 0, st['olc'], '&H00FFFFFF&', '&H96000000'
    if n == 'umbra': ol, sh, bc = int(st['ol'] * .6), 8, c
    if n == 'simplu': ol, sh = 0, 3
    elif n == 'cutie': bs, ol, oc = 3, 14, '&H00000000&'
    elif n == 'neon': ol, oc = 2, c
    elif n == 'invers': ol, oc = 9, c
    elif n == 'word': pr = c
    elif n == 'colorat': pr = c
    hd = S.get('hookd', 'cutie'); hf = FONTS.get(S.get('font'), FONTS['impl'])
    hbox = '&H002E1DE1'
    S = lambda *a: 'Style: ' + ','.join(str(x) for x in a) + '\n'
    return ('[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n'
            + S('S', st['font'], sz, pr, pr, oc, bc, st['b'], 0, 0, 0, 100, 100, 0, 0, bs, ol, sh, st['an'], 150, 150, st['mv'], 1)
            + S('B', st['font'], sz, '&H00FFFFFF&', '&H00FFFFFF&', c, '&H00000000', st['b'], 0, 0, 0, 100, 100, 0, 0, 3, 12, 0, st['an'], 150, 150, st['mv'], 1)
            + S('H', hf[0], int(58 * hf[2]), '&H00FFFFFF', '&H00FFFFFF', hbox, '&H00000000', hf[1], 0, 0, 0, 100, 100, 0, 0, 3, 16, 0, 8, 120, 120, 300, 1)
            + S('G', hf[0], int(76 * hf[2]), '&H00FFFFFF' if hd == 'neon' else c, '&H00FFFFFF', '&H00000000' if hd != 'neon' else c, '&H00000000', hf[1], 0, 0, 0, 100, 100, 0, 0, 1, 8 if hd != 'neon' else 3, 0, 8, 100, 100, 300, 1)
            + '[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n')
def tm(t): return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"
def ass(c, CW, d, splits, S):
    st = cfg(S); n = st['name']; col = '&H' + st['col'][4:]; fx = S.get('fx', True); s = hdr(st, S)
    ks = {k.lower().strip('.,!?;:"') for k in c.get('keys', []) if isinstance(k, str)}
    tx = lambda x: x.upper() if st['maj'] else x
    kwon = bool(S.get('kw', True)) and fx and n in ('evid', 'clasic', 'cutie')
    kc = lambda x: ('{\\c' + col + '}' + tx(x) + '{\\r}') if (kwon and x.lower().strip('.,!?;:"') in ks) else tx(x)
    dy = st['dy']; Y0 = 960 - dy; SY = int(S.get('seam') or 960)   # SY = unde e cusatura intre panouri (Reactie cu camera: nu e mereu la mijloc)
    pt = lambda ts: ('{\\an5\\pos(540,%d)}' % SY) if any(a <= ts < b for a, b in splits) else ('{\\an5\\pos(540,%d)}' % Y0 if (S.get('pos') == 'mijloc' and dy) else '')
    POP = '\\fscx118\\fscy118\\t(0,140,\\fscx100\\fscy100)' if st['pop'] else ''
    SPOP = '\\fscx50\\fscy50\\t(0,90,\\fscx128\\fscy128)\\t(90,170,\\fscx100\\fscy100)' if st['pop'] else ''
    hx = re.sub(r'[^0-9a-fA-F]', '', str(S.get('color') or ''))[:6]; lum = (0.299 * int(hx[0:2], 16) + 0.587 * int(hx[2:4], 16) + 0.114 * int(hx[4:6], 16)) if len(hx) == 6 else 0
    TXC = '&H000000&' if lum > 150 else '&HFFFFFF&'   # text pe cutia „evidentiat": negru pe culori deschise, alb pe culori inchise
    WPOP = '\\fscx80\\fscy80\\t(0,110,\\fscx108\\fscy108)\\t(110,200,\\fscx100\\fscy100)' if st['pop'] else ''
    if S.get('hook', True) and c.get('hook'):
        h = c['hook'].upper(); hd = S.get('hookd', 'cutie'); a = '{\\fad(120,300)\\move(540,345,540,300,0,260)\\fscx55\\fscy55\\t(0,200,\\fscx112\\fscy112)\\t(200,360,\\fscx100\\fscy100)}'
        if S.get('hookcam'): a = '{\\an8\\pos(540,60)\\fad(120,300)\\fscx55\\fscy55\\t(0,200,\\fscx112\\fscy112)\\t(200,360,\\fscx100\\fscy100)}'   # sus, deasupra camerei: nu acopera fata
        elif not S.get('hooktop') and any(p_ <= 0.2 < q_ for p_, q_ in splits): a = '{\\an2\\pos(540,900)\\fad(120,300)\\fscx55\\fscy55\\t(0,200,\\fscx112\\fscy112)\\t(200,360,\\fscx100\\fscy100)}'  # split: hook deasupra cusaturii, nu peste fata de sus
        if hd == 'neon': s += f"Dialogue: 0,{tm(0)},{tm(3.4)},G,,0,0,0,,{a[:-1]}\\1a&HFF&\\3c{col}\\bord10\\blur10}}{h}\n"
        s += f"Dialogue: 1,{tm(0)},{tm(3.4)},{'H' if hd == 'cutie' else 'G'},,0,0,0,,{a}{h}\n"
    if fx: s += f"Dialogue: 2,{tm(0)},{tm(d)},S,,0,0,0,,{{\\an7\\pos(0,1906)\\bord0\\shad0\\1c&H002E1DE1&\\fscx1\\p1\\t(0,{int(d * 1000)},\\fscx100)}}m 0 0 l 1080 0 l 1080 8 l 0 8\n"
    if not S.get('subs', True) or n == 'fara': return s
    G_, cur = [], []
    for x in CW:
        if cur and (len(cur) >= st['mw'] or sum(len(z[0]) for z in cur) + len(x[0]) > 24): G_.append(cur); cur = []
        cur.append(x)
    if cur: G_.append(cur)
    for G in G_:
        for k, w in enumerate(G):
            b = G[k + 1][1] if k + 1 < len(G) else w[2]; head = f"{tm(w[1])},{tm(b)}"
            if n == 'word': s += f"Dialogue: 1,{head},S,,0,0,0,,{pt(w[1])}{{\\an5\\pos(540,{Y0}){WPOP}}}{tx(w[0])}\n"; continue
            plain = ' '.join(kc(x[0]) for x in G)
            if n == 'karaoke': t = ' '.join(('{\\c' + col + POP + '}' + tx(x[0]) + '{\\r}') if j == k else tx(x[0]) for j, x in enumerate(G))
            elif n == 'evid':
                s += f"Dialogue: 0,{head},B,,0,0,0,,{pt(w[1])}" + ' '.join(('{\\alpha&H00&\\1c' + TXC + '}' if j == k else '{\\alpha&HFF&}') + tx(x[0]) for j, x in enumerate(G)) + '\n'
                t = plain
            elif n == 'neon':
                s += f"Dialogue: 0,{head},S,,0,0,0,,{pt(w[1])}{{\\1a&HFF&\\3c{col}\\bord10\\blur10}}{plain}\n"; t = plain
            elif n == 'sublin': t = ' '.join(('{\\c' + col + '\\u1' + POP + '}' + tx(x[0]) + '{\\r}') if j == k else tx(x[0]) for j, x in enumerate(G))
            elif n == 'fantoma': t = ' '.join(('{\\alpha&H00&}' if j == k else '{\\alpha&H99&}') + tx(x[0]) for j, x in enumerate(G))
            elif n == 'creste': t = ' '.join((('{\\alpha&H00&\\c' + (col if j == k else '&HFFFFFF&') + '}') if j <= k else '{\\alpha&HFF&}') + tx(x[0]) for j, x in enumerate(G))
            elif n == 'sare': t = ' '.join((('{\\alpha&H00&\\1c' + col + (SPOP if k == j else '') + '}') if j == k else ('{\\alpha&H00&\\1c&HFFFFFF&}' if j < k else '{\\alpha&HFF&}')) + tx(x[0]) for j, x in enumerate(G))
            elif n == 'tremur':
                sh_ = '{\\frz0\\t(0,50,\\frz2.5)\\t(50,110,\\frz-2.5)\\t(110,160,\\frz1.5)\\t(160,210,\\frz0)}' if st['pop'] else ''
                t = sh_ + ' '.join(('{\\1c' + col + '\\fscx112\\fscy112}' if j == k else '{\\1c&HFFFFFF&\\fscx100\\fscy100}') + tx(x[0]) for j, x in enumerate(G))
            elif n == 'luminos':
                s += f"Dialogue: 0,{head},S,,0,0,0,,{pt(w[1])}{{\\1a&HFF&\\3c{col}\\bord12\\blur14" + ('\\t(0,200,\\blur8)' if st['pop'] else '') + f"}}{plain}\n"
                t = ' '.join(('{\\1c&HFFFFFF&' + POP + '}') + tx(x[0]) if j == k else '{\\1c&HFFFFFF&}' + tx(x[0]) for j, x in enumerate(G))
            elif n == 'invers': t = ' '.join(('{\\1c' + col + '\\3c&HFFFFFF&' + POP + '}') + tx(x[0]) + '{\\r}' if j == k else tx(x[0]) for j, x in enumerate(G))
            elif n == 'aluneca': t = ' '.join((('{\\alpha&HFF&\\1c' + col + '\\blur5\\fscx88\\fscy88\\t(0,130,\\alpha&H00&\\blur0\\fscx100\\fscy100)\\t(130,420,\\1c&HFFFFFF&)}') if j == k else ('{\\alpha&H00&\\1c&HFFFFFF&}' if j < k else '{\\alpha&HFF&}')) + tx(x[0]) for j, x in enumerate(G))
            elif n == 'clasic': t = plain
            else: t = plain
            s += f"Dialogue: 1,{head},S,,0,0,0,,{pt(w[1])}{t}\n"
    return s


