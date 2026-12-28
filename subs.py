# KLIPRO - subtitrari + hook in format ASS. Stilul de subtitrari e CUSTOM: il construiesti tu (font, culori, contur, umbra, cutie, stralucire, evidentierea cuvantului activ,
# animatii), il salvezi in biblioteca si il refolosesti. Aici se transforma stilul (dict) in ASS. Aceeasi schema ca DEF din js/substyle.js.
import os, re, requests

FONTS = {'montserrat': ('Montserrat', -1, 1.0), 'poppins': ('Poppins', -1, 1.0), 'anton': ('Anton', 0, 1.1), 'bebas': ('Bebas Neue', 0, 1.3), 'bangers': ('Bangers', 0, 1.15),
         'archivo': ('Archivo Black', 0, 0.95), 'lilita': ('Lilita One', 0, 1.0), 'righteous': ('Righteous', 0, 1.0)}
def get_fonts():
    os.makedirs('fonts', exist_ok=True)
    for p in ('anton/Anton-Regular.ttf', 'bebasneue/BebasNeue-Regular.ttf', 'bangers/Bangers-Regular.ttf', 'archivoblack/ArchivoBlack-Regular.ttf', 'poppins/Poppins-Bold.ttf', 'lilitaone/LilitaOne-Regular.ttf', 'righteous/Righteous-Regular.ttf'):
        f = 'fonts/' + p.split('/')[1]
        if os.path.exists(f) and os.path.getsize(f) > 1000: continue
        try:
            r = requests.get('https://raw.githubusercontent.com/google/fonts/main/ofl/' + p, timeout=20)
            if r.status_code == 200 and len(r.content) > 5000 and r.content[:4] in (b'\x00\x01\x00\x00', b'OTTO', b'true'): open(f, 'wb').write(r.content)   # doar fisiere TTF reale
            else: print('font indisponibil', p, r.status_code, flush=True)
        except Exception as e: print('font esuat', p, repr(e)[:80], flush=True)

# stilul implicit (alb, cuvant cu cuvant, fara efecte). Orice camp lipsa dintr-un stil salvat se completeaza de aici.
DEF = {'v': 2, 'font': 'montserrat', 'size': 62, 'color': '#FFFFFF', 'up': 0, 'wpl': 1, 'spc': 0, 'pos': 'jos', 'dy': 0,
       'ow': 0, 'oc': '#000000', 'sh': 3, 'shc': '#000000', 'box': 0, 'bc': '#000000', 'bo': 70, 'bp': 12, 'glow': 0, 'gc': '#E11D2E',
       'hl': 'none', 'hc': '#E11D2E', 'ia': 100, 'rev': 0, 'anim': 'none', 'lanim': 'none', 'kw': 0, 'kc': '#FFE600', 'hookd': 'cutie', 'hkc': '#FFE600'}
def norm(S):
    S = S or {}; st = dict(DEF)
    for k, d in DEF.items():
        v = S.get(k)
        if v is None: continue
        if isinstance(d, (int, float)) and not isinstance(d, bool):
            try: st[k] = type(d)(float(v)) if not isinstance(v, bool) else int(v)
            except Exception: pass
        else: st[k] = str(v)
    if st['font'] == 'impl': st['font'] = 'montserrat'
    if st['font'] not in FONTS: st['font'] = 'montserrat'
    st['size'] = int(max(24, min(160, st['size']))); st['wpl'] = int(max(1, min(5, st['wpl']))) if st['wpl'] else 3
    st['ow'] = max(0, min(24, st['ow'])); st['sh'] = max(0, min(24, st['sh'])); st['glow'] = max(0, min(40, st['glow'])); st['bp'] = max(2, min(40, st['bp'])); st['bo'] = max(0, min(100, st['bo'])); st['ia'] = max(10, min(100, st['ia']))
    st['dy'] = int(max(-400, min(400, st['dy']))); st['spc'] = max(-3, min(14, st['spc']))
    st['hl'] = st['hl'] if st['hl'] in ('none', 'color', 'box', 'under', 'glow') else 'none'
    st['anim'] = st['anim'] if st['anim'] in ('none', 'pop', 'bounce', 'shake', 'fade') else 'none'
    st['lanim'] = st['lanim'] if st['lanim'] in ('none', 'fade', 'slide', 'zoom') else 'none'
    st['pos'] = st['pos'] if st['pos'] in ('sus', 'mijloc', 'jos') else 'jos'
    return st

def bgr(h, dflt='FFFFFF'):
    h = (h or '').lstrip('#')
    if not re.fullmatch(r'[0-9a-fA-F]{6}', h): h = dflt
    return f'{h[4:6]}{h[2:4]}{h[0:2]}'.upper()
def C(h, d='FFFFFF'): return '&H' + bgr(h, d) + '&'
def A(op): return '&H%02X&' % int(round(255 * (1 - max(0, min(100, op)) / 100)))   # opacitate % -> alpha ASS
def lum(h):
    h = (h or '').lstrip('#')
    return (0.299 * int(h[0:2], 16) + 0.587 * int(h[2:4], 16) + 0.114 * int(h[4:6], 16)) if re.fullmatch(r'[0-9a-fA-F]{6}', h) else 0
def tm(t): return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"

def hdr(st, S):
    fn, bold, fk = FONTS[st['font']]; sz = int(st['size'] * fk); hd = st['hookd']; hc = bgr(st['hkc'], 'FFE600'); hf = FONTS[st['font']]
    row = lambda *a: 'Style: ' + ','.join(str(x) for x in a) + '\n'
    return ('[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n'
            + row('S', fn, sz, C(st['color']), C(st['color']), C(st['oc'], '000000'), C(st['shc'], '000000'), bold, 0, 0, 0, 100, 100, st['spc'], 0, 1, st['ow'], st['sh'], 5, 120, 120, 0, 1)
            + row('B', fn, sz, '&H00FFFFFF&', '&H00FFFFFF&', C(st['bc'], '000000'), '&H00000000', bold, 0, 0, 0, 100, 100, st['spc'], 0, 3, st['bp'], 0, 5, 120, 120, 0, 1)
            + row('H', hf[0], int(58 * hf[2]), '&H00FFFFFF', '&H00FFFFFF', '&H002E1DE1', '&H00000000', hf[1], 0, 0, 0, 100, 100, 0, 0, 3, 16, 0, 8, 120, 120, 300, 1)
            + row('G', hf[0], int(76 * hf[2]), '&H00FFFFFF' if hd == 'neon' else '&H00' + hc + '&', '&H00FFFFFF', '&H00000000' if hd != 'neon' else '&H00' + hc + '&', '&H00000000', hf[1], 0, 0, 0, 100, 100, 0, 0, 1, 8 if hd != 'neon' else 3, 0, 8, 100, 100, 300, 1)
            + '[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n')

WA = {'pop': '\\fscx118\\fscy118\\t(0,140,\\fscx100\\fscy100)', 'bounce': '\\fscx60\\fscy60\\t(0,90,\\fscx126\\fscy126)\\t(90,170,\\fscx100\\fscy100)',
      'shake': '\\frz-4\\t(0,60,\\frz4)\\t(60,120,\\frz-2)\\t(120,180,\\frz0)', 'fade': '\\alpha&HFF&\\t(0,150,\\alpha&H00&)'}   # animatia cuvantului activ

def ass(c, CW, d, splits, S):
    st = norm(S); fn, bold, fk = FONTS[st['font']]; sz = int(st['size'] * fk); s = hdr(st, S); fx = S.get('fx', True)
    ks = {k.lower().strip('.,!?;:"') for k in c.get('keys', []) if isinstance(k, str)}
    tx = lambda x: x.upper() if st['up'] else x
    dy = st['dy']; pos = st['pos']
    Y0 = {'sus': 520 - dy + int(0.55 * sz), 'mijloc': 960 - dy, 'jos': 1280 - dy - int(0.55 * sz)}[pos]
    SY = int(S.get('seam') or 960); yov = S.get('yov') or []
    def ypos(ts):   # unde sta linia la momentul ts: peste o pop-out > cusatura panourilor (split / Reactie) > pozitia din stil
        for a_, b_, y_ in yov:
            if a_ - 0.01 <= ts < b_: return y_
        if any(a_ <= ts < b_ for a_, b_ in splits): return SY
        return Y0
    if S.get('hook', True) and c.get('hook'):
        h = c['hook'].upper(); hd = st['hookd']; hc = bgr(st['hkc'], 'FFE600'); a = '{\\fad(120,300)\\move(540,345,540,300,0,260)\\fscx55\\fscy55\\t(0,200,\\fscx112\\fscy112)\\t(200,360,\\fscx100\\fscy100)}'
        if S.get('hookcam'): a = '{\\an8\\pos(540,140)\\fad(120,300)\\fscx55\\fscy55\\t(0,200,\\fscx112\\fscy112)\\t(200,360,\\fscx100\\fscy100)}'   # sus, deasupra camerei: nu acopera fata
        elif not S.get('hooktop') and any(p_ <= 0.2 < q_ for p_, q_ in splits): a = '{\\an2\\pos(540,900)\\fad(120,300)\\fscx55\\fscy55\\t(0,200,\\fscx112\\fscy112)\\t(200,360,\\fscx100\\fscy100)}'
        if hd == 'neon': s += f"Dialogue: 8,{tm(0)},{tm(3.4)},G,,0,0,0,,{a[:-1]}\\1a&HFF&\\3c&H{hc}&\\bord10\\blur10}}{h}\n"
        s += f"Dialogue: 9,{tm(0)},{tm(3.4)},{'H' if hd == 'cutie' else 'G'},,0,0,0,,{a}{h}\n"
    if fx: s += f"Dialogue: 9,{tm(0)},{tm(d)},S,,0,0,0,,{{\\an7\\pos(0,1906)\\bord0\\shad0\\1c&H002E1DE1&\\fscx1\\p1\\t(0,{int(d * 1000)},\\fscx100)}}m 0 0 l 1080 0 l 1080 8 l 0 8\n"
    if not S.get('subs', True): return s
    G_, cur = [], []
    for x in CW:
        if cur and (len(cur) >= st['wpl'] or sum(len(z[0]) for z in cur) + len(x[0]) > 24): G_.append(cur); cur = []
        cur.append(x)
    if cur: G_.append(cur)
    hlc = C(st['hc'], 'E11D2E'); hl = st['hl']; boxtxt = '&H000000&' if lum(st['hc']) > 150 else '&HFFFFFF&'; ia = A(st['ia']); kc = C(st['kc'], 'FFE600'); gcol = C(st['gc'], 'E11D2E'); gl = max(2, st['glow'])
    for G in G_:
        for k, w in enumerate(G):
            b = G[k + 1][1] if k + 1 < len(G) else w[2]; head = f"{tm(w[1])},{tm(b)}"; y = ypos(w[1])
            lt = ''
            if k == 0:   # animatia liniei: doar la primul cuvant (la urmatoarele linia e deja la locul ei)
                if st['lanim'] == 'fade': lt = '\\fad(130,0)'
                elif st['lanim'] == 'zoom': lt = '\\fscx70\\fscy70\\t(0,150,\\fscx100\\fscy100)'
                elif st['lanim'] == 'slide': lt = f'\\move(540,{y + 44},540,{y},0,150)'
            base = f'\\an5\\pos(540,{y})' if not (k == 0 and st['lanim'] == 'slide') else '\\an5'
            hidden = lambda j: bool(st['rev']) and j > k
            def line(fn_):
                return ' '.join(fn_(j, tx(x[0]), x[0]) for j, x in enumerate(G))
            def main(j, t, raw):
                if hidden(j): return '{\\alpha&HFF&}' + t + '{\\r}'
                if j == k:
                    tg = {'color': '\\1c' + hlc, 'box': '\\1c' + boxtxt, 'under': '\\1c' + hlc + '\\u1', 'glow': '\\1c' + hlc}.get(hl, '') + WA.get(st['anim'], '')
                    return ('{' + tg + '}' + t + '{\\r}') if tg else t
                tg = ('\\alpha' + ia if st['ia'] < 100 else '') + ('\\1c' + kc if (st['kw'] and raw.lower().strip('.,!?;:"') in ks) else '')
                return ('{' + tg + '}' + t + '{\\r}') if tg else t
            if st['box']:   # cutia in spatele liniei (BorderStyle 3: cutia = culoarea conturului)
                s += f"Dialogue: 3,{head},B,,0,0,0,,{{{base}\\bord{st['bp']}\\3c{C(st['bc'], '000000')}\\3a{A(st['bo'])}\\1a&HFF&\\4a&HFF&}}" + line(lambda j, t, r: t) + '\n'
            if st['glow'] and hl != 'glow':
                s += f"Dialogue: 3,{head},S,,0,0,0,,{{{base}\\1a&HFF&\\3c{gcol}\\bord{max(2, int(st['glow'] * 0.5))}\\blur{gl}\\4a&HFF&}}" + line(lambda j, t, r: ('{\\alpha&HFF&}' + t + '{\\r}') if hidden(j) else t) + '\n'
            if hl == 'box':   # cutia DOAR in spatele cuvantului activ (restul liniei ascuns in acest strat, spatiile la fel)
                s += f"Dialogue: 4,{head},B,,0,0,0,,{{{base}\\1a&HFF&\\4a&HFF&\\alpha&HFF&}}" + ' '.join(('{\\alpha&H00&\\1a&HFF&\\3c%s\\3a&H00&\\bord%d}' % (hlc, st['bp'] // 2 + 4) + tx(x[0]) + '{\\alpha&HFF&}') if j == k else tx(x[0]) for j, x in enumerate(G)) + '\n'
            if hl == 'glow':   # stralucire doar pe cuvantul activ
                gb = max(3, int(st['glow'] * 0.9) if st['glow'] else 6)
                s += f"Dialogue: 4,{head},S,,0,0,0,,{{{base}\\1a&HFF&\\4a&HFF&\\alpha&HFF&}}" + ' '.join(('{\\alpha&H00&\\1a&HFF&\\3c%s\\bord%d\\blur%d}' % (hlc, gb, max(4, gb * 2 if not st['glow'] else st['glow'])) + tx(x[0]) + '{\\alpha&HFF&}') if j == k else tx(x[0]) for j, x in enumerate(G)) + '\n'
            s += f"Dialogue: 5,{head},S,,0,0,0,,{{{base}{lt}}}" + line(main) + '\n'
    return s
