# KLIPRO - randare: un clip = un singur ffmpeg (taiere + cadrare + subtitrari + B-roll + loudnorm), QC, miniatura.
# Folosit de `generate` (clipuri automate) si de `render` (clipul din editor).
import os, re, json, time, cv2, numpy as np, subprocess as sp
from common import OW, OH, OUT, Fatal
from vision import two_crops, xf2, xexpr
from subs import ass
import note as NT

QUAL = {  # calitate: toate 1080x1920; difera doar compresia si viteza
    'rapid': ['-preset', 'veryfast', '-crf', '21', '-maxrate', '8M', '-bufsize', '16M'],
    'inalt': ['-preset', 'veryfast', '-crf', '19', '-maxrate', '9M', '-bufsize', '18M'],
    'maxim': ['-preset', 'fast', '-crf', '17', '-maxrate', '12M', '-bufsize', '24M'],
}
BASE = {'blur': True, 'fx': True, 'subs': True, 'hook': True}

# ---------------- stilul „Reactie": camera (omul) + continutul aratat, fara benzi negre; cand omul vorbeste (continutul sta pe loc) = ecran plin pe el, cu pop-out ----------------
PW, PH = OW, OH // 2
PANELS = ('react',)

def ppl_plan(ppl, w, h, spec):
    """cum se taie panoul cu oameni (1080x960) din persoanele stabile ale clipului. Aceeasi matematica ca peopleRects() din js/editor.js.
    -> {'kind': 'one'|'two', 'crops': [{cw, ch, y, x, tr}]}; 'two' = doi oameni alaturi (cate 540x960 fiecare)"""
    z = float(np.clip(float(spec.get('pz') or 1.0), 0.5, 2.0)); px = spec.get('px'); py = spec.get('py'); ev = lambda v: int(v) // 2 * 2
    P_ = sorted([p for p in (ppl or []) if p.get('fh')], key=lambda p: -(p.get('sc', 1) * p.get('fw', 0.1)))[:2]
    if not P_: P_ = [{'cx': 0.5, 'cy': 0.38, 'fw': 0.1, 'fh': 0.14, 'tr': []}]
    def crop(p, ar, k, manual, minw=0.0):
        ch = float(np.clip(p['fh'] * h * k / z, 0.3 * h, h)); ch = max(ch, min(h, minw / ar)); cw = ch * ar
        if cw > w: cw = w; ch = cw / ar
        cxp = px if (manual and px is not None) else p['cx']; cyp = py if (manual and py is not None) else p['cy']
        y = float(np.clip(cyp * h - 0.42 * ch, 0, h - ch)); x = float(np.clip(cxp * w - cw / 2, 0, w - cw))
        tr = [] if (manual and px is not None) else [(t, float(np.clip(c * w - cw / 2, 0, w - cw))) for t, c in p.get('tr', [])]
        return {'cw': ev(cw), 'ch': ev(ch), 'y': ev(y), 'x': x, 'tr': tr}
    if len(P_) >= 2 and px is None and py is None:
        P2 = sorted(P_, key=lambda p: p['cx']); c = [crop(p, 0.5625, 6.0, False) for p in P2]
        if abs(P2[0]['cx'] - P2[1]['cx']) * w >= 0.8 * c[0]['cw']: return {'kind': 'two', 'crops': c}
        both = {'cx': (P2[0]['cx'] + P2[1]['cx']) / 2, 'cy': min(P2[0]['cy'], P2[1]['cy']), 'fh': max(P2[0]['fh'], P2[1]['fh']), 'tr': []}   # stau aproape: un singur cadru pentru amandoi
        return {'kind': 'one', 'crops': [crop(both, 1.125, 4.2, False, abs(P2[0]['cx'] - P2[1]['cx']) * w + 3.0 * max(P2[0]['fw'], P2[1]['fw']) * w)]}
    return {'kind': 'one', 'crops': [crop(P_[0], 1.125, 4.2, True)]}


# ---------------- Reactie cu CAMERA EXACTA: camera (taiata fix pe dreptunghiul ei) sus, continutul jos, LIPITE, fara benzi negre ----------------
CAMR = (0.30, 0.44)   # cat din inaltime poate lua camera cand inaltimea e automata
FULLU = 3.4           # cat marim maxim camera cand omul trece pe ecran plin (peste, cadrul se lasa pe fundal blur ca sa nu se strice calitatea)
def _ev(v): return int(v) // 2 * 2
def _cl(v, a, b): return max(a, min(b, v))
def cam_plan(cam, cnt, ppl, w, h, spec):
    """geometria stilului Reactie cu camera detectata. Aceeasi matematica ca camPlan() din js/editor.js.
    cam = {x,y,w,h} relativ la sursa; cnt = dreptunghiul continutului (sau None = tot cadrul). -> {Hc, Hp, cam:(x,y,cw,ch), win:(x,y,vw,vh), dw, dh, exact, up, upc}"""
    bx, by, bw, bh = cam['x'] * w, cam['y'] * h, cam['w'] * w, cam['h'] * h
    rx, ry, rw, rh = (cnt['x'] * w, cnt['y'] * h, cnt['w'] * w, cnt['h'] * h) if cnt else (0.0, 0.0, float(w), float(h))
    chs = spec.get('ch')
    if chs: Hc = _ev(OH * _cl(float(chs), 0.22, 0.55))
    else: Hc = _ev(_cl(OH - _cl(PW * rh / rw, 0.56 * OH, 0.70 * OH), CAMR[0] * OH, CAMR[1] * OH))   # panoul de continut cat se potriveste formei continutului
    Hp = OH - Hc
    z = _cl(float(spec.get('pz') or 1.0), 1.0, 3.0); ar = PW / Hc; cw0, ch0 = bw / z, bh / z
    if cw0 / ch0 > ar: cw, chh = ch0 * ar, ch0
    else: cw, chh = cw0, cw0 / ar
    p = (ppl or [None])[0]; fcx = p['cx'] * w if p and bx <= p['cx'] * w <= bx + bw else bx + bw / 2; fcy = p['cy'] * h if p and by <= p['cy'] * h <= by + bh else by + bh / 2
    cx_ = _cl(fcx - cw / 2, bx, bx + bw - cw); cy_ = _cl(fcy - 0.45 * chh, by, by + bh - chh)
    cz = spec.get('cz'); cz = 1.0 if cz is None else _cl(float(cz), 0.0, 1.0)
    A = PW / Hp
    if rw / rh > A: cvh, cvw = rh, rh * A
    else: cvw, cvh = rw, rw / A
    vw = cvw + (rw - cvw) * (1 - cz); vh = cvh + (rh - cvh) * (1 - cz)
    sx = spec.get('sx'); sx = 0.5 if sx is None else _cl(float(sx), 0.0, 1.0); sy = spec.get('sy'); sy = 0.5 if sy is None else _cl(float(sy), 0.0, 1.0)
    vw, vh = _ev(vw), _ev(vh); wx = _ev(_cl(rx + (rw - vw) * sx, 0, w - vw)); wy = _ev(_cl(ry + (rh - vh) * sy, 0, h - vh))
    exact = abs(vw / vh - A) < 0.006; r = min(PW / vw, Hp / vh); dw, dh = (PW, Hp) if exact else (_ev(vw * r), _ev(vh * r))
    return {'Hc': Hc, 'Hp': Hp, 'cam': (_ev(cx_), _ev(cy_), _ev(cw), _ev(chh)), 'win': (wx, wy, vw, vh), 'dw': dw, 'dh': dh, 'exact': exact, 'up': PW / max(2, _ev(cw)), 'upc': PW / max(2, vw)}

def full_plan(cam, ppl, w, h):
    """omul de la camera pe ecran plin: taiem DOAR din dreptunghiul camerei (nu intra jocul/continutul). Aceeasi matematica ca fullPlan() din js/editor.js.
    -> {x, y, cw, ch, Hf, cover, up}: crop (x,y,cw,ch) din sursa, scalat la 1080 x Hf (Hf = 1920 = ecran plin; mai mic = banda pe fundal blur)"""
    bx, by, bw, bh = cam['x'] * w, cam['y'] * h, cam['w'] * w, cam['h'] * h; i_ = 0.012 * bh; bx += i_; by += i_; bw -= 2 * i_; bh -= 2 * i_   # 1,2% in interior: nicio urma de cadru decorativ
    p = (ppl or [None])[0]; fcx = p['cx'] * w if p and bx <= p['cx'] * w <= bx + bw else bx + bw / 2; fcy = p['cy'] * h if p and by <= p['cy'] * h <= by + bh else by + bh / 2
    U = min(FULLU, OH / bh); cwid = PW / U
    if cwid > bw: U = PW / bw; cwid = bw
    Hf = _ev(bh * U)
    if Hf >= OH - 4:   # ecran plin: taiere 9:16 in camera
        if bh * PW / OH <= bw: cw_, ch_ = bh * PW / OH, bh
        else: cw_, ch_ = bw, bw * OH / PW
        x = _cl(fcx - cw_ / 2, bx, bx + bw - cw_); y = _cl(fcy - 0.42 * ch_, by, by + bh - ch_)
        return {'x': _ev(x), 'y': _ev(y), 'cw': _ev(cw_), 'ch': _ev(ch_), 'Hf': OH, 'cover': True, 'up': OH / max(2, _ev(ch_))}
    x = _cl(fcx - cwid / 2, bx, bx + bw - cwid)
    return {'x': _ev(x), 'y': _ev(by), 'cw': _ev(cwid), 'ch': _ev(bh), 'Hf': Hf, 'cover': False, 'up': U}

POPM = 130; POPB = 6; POPR = 28    # pop-out: margine de jos, grosimea chenarului rosu, rotunjirea colturilor
def pop_plan(cnt, w, h):
    """cardul cu clipul care apare jos peste omul pe ecran plin (forma = forma continutului). -> {x, y, cw, ch, win:(x,y,vw,vh)} sau None"""
    if not cnt: return None
    rx, ry, rw, rh = cnt['x'] * w, cnt['y'] * h, cnt['w'] * w, cnt['h'] * h; ca = rw / rh
    if ca >= 1: CW = 900; CH = _ev(900 / ca)
    else: CH = 640; CW = _ev(max(360, 640 * ca))
    return {'x': (PW - CW) // 2 // 2 * 2, 'y': OH - POPM - CH, 'cw': CW, 'ch': CH, 'win': (_ev(rx), _ev(ry), _ev(rw), _ev(rh))}

POPD = 40    # margine in jurul cardului pentru umbra moale
def pop_files(tag, pp):
    """masca rotunjita (alpha pentru card) + cadrul cardului (umbra moale + chenar rosu rotunjit) ca PNG-uri, desenate anti-aliasat.
    Cadrul e cu POPD + POPB px mai mare decat cardul pe fiecare latura; cardul se pune in el la (POPD + POPB, POPD + POPB)"""
    def rr(wd, ht, r):
        k = 4; m = np.zeros((ht * k, wd * k), np.uint8); R = r * k
        cv2.rectangle(m, (R, 0), (wd * k - R - 1, ht * k - 1), 255, -1); cv2.rectangle(m, (0, R), (wd * k - 1, ht * k - R - 1), 255, -1)
        for cx_, cy_ in ((R, R), (wd * k - R - 1, R), (R, ht * k - R - 1), (wd * k - R - 1, ht * k - R - 1)): cv2.circle(m, (cx_, cy_), R, 255, -1)
        return cv2.resize(m, (wd, ht), interpolation=cv2.INTER_AREA)
    CW, CH = pp['cw'], pp['ch']; mk = rr(CW, CH, POPR); cv2.imwrite(f'pm_{tag}.png', mk)
    BW, BH = CW + 2 * POPB, CH + 2 * POPB; FW, FH = BW + 2 * POPD, BH + 2 * POPD
    red = np.zeros((FH, FW), np.float32); red[POPD:POPD + BH, POPD:POPD + BW] = rr(BW, BH, POPR + POPB) / 255.0
    sh = np.zeros((FH, FW), np.float32); sh[POPD + 12:POPD + 12 + BH, POPD:POPD + BW] = rr(BW, BH, POPR + POPB) / 255.0
    sh = cv2.GaussianBlur(sh, (0, 0), 15) * 0.55
    al = red + sh * (1 - red); fr = np.zeros((FH, FW, 4), np.uint8)
    fr[..., 2] = 225; fr[..., 1] = 29; fr[..., 0] = 46     # chenar rosu (BGR); unde e doar umbra, culoarea nu conteaza (alpha mic + negru)
    for c in range(3): fr[..., c] = (fr[..., c].astype(np.float32) * np.where(red > 0.002, red / np.maximum(al, 1e-4), 0)).astype(np.uint8)
    fr[..., 3] = np.clip(al * 255, 0, 255).astype(np.uint8); cv2.imwrite(f'pb_{tag}.png', fr)
    return f'pm_{tag}.png', f'pb_{tag}.png', FW, FH

POP_TI, POP_TO = 0.30, 0.22    # cat dureaza intrarea / iesirea cardului (secunde). Aceleasi valori in popAnim() din js/editor.js
def pop_anim(p0, p1):
    """expresii ffmpeg (timp t al blocului) pentru scara si deplasarea pe verticala a cardului: intra cu revenire usoara (de la 80%, urca 44 px), iese micsorandu-se (12%) si coborand 34 px"""
    u = f"clip((t-{p0:.3f})/{POP_TI},0,1)"; e = f"(1+2*({u}-1)*({u}-1)*({u}-1)+({u}-1)*({u}-1))"
    v = f"clip((t-{p1 - POP_TO:.3f})/{POP_TO},0,1)"
    return f"((0.80+0.20*{e})*(1-0.12*{v}*{v}))", f"((1-{e})*44+34*{v}*{v})"

def cam_vf(src, out, cp):
    """camera: taiere exacta + (daca e marita mult) usoara curatare de zgomot inainte de marire si claritate dupa"""
    x, y, cw, ch = cp['cam']; up = cp['up']
    return (f"[{src}]crop={cw}:{ch}:{x}:{y}" + (',hqdn3d=1.2:1.2:5:5' if up > 1.5 else '') + f",scale={PW}:{cp['Hc']}:flags=lanczos" + (',unsharp=3:3:0.7' if up > 1.3 else '') + f",setsar=1[{out}];")

def content_vf(src, out, cp, S):
    """continutul: fereastra aleasa din sursa umple panoul (fara benzi). Doar cand il largesti manual (nu mai umple) intra pe fundal blur"""
    x, y, vw, vh = cp['win']; Hp = cp['Hp']; up = (',unsharp=3:3:0.5' if cp.get('upc', 1) > 1.3 else '')
    if cp['exact']: return f"[{src}]crop={vw}:{vh}:{x}:{y},scale={PW}:{Hp}:flags=lanczos{up},setsar=1[{out}];"
    if S.get('blur', True):
        return (f"[{src}]crop={vw}:{vh}:{x}:{y},split=2[{out}p][{out}q];[{out}p]scale=108:{max(2, Hp // 10)}:force_original_aspect_ratio=increase,crop=108:{max(2, Hp // 10)},boxblur=6:2,scale={PW}:{Hp}:flags=bicubic[{out}g];"
                f"[{out}q]scale={cp['dw']}:{cp['dh']}:flags=lanczos[{out}f];[{out}g][{out}f]overlay=(W-w)/2:(H-h)/2,setsar=1[{out}];")
    return f"[{src}]crop={vw}:{vh}:{x}:{y},scale={cp['dw']}:{cp['dh']}:flags=lanczos,pad={PW}:{Hp}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1[{out}];"

def full_vf(src, out, fp):
    """omul de la camera pe ecran plin (crop din camera; daca nu ajunge calitatea, banda pe fundal blur facut din aceeasi camera)"""
    x, y, cw, ch = fp['x'], fp['y'], fp['cw'], fp['ch']; fx = (',hqdn3d=1.2:1.2:5:5' if fp['up'] > 1.5 else ''); sh = (',unsharp=3:3:0.7' if fp['up'] > 1.3 else '')
    if fp['cover']: return f"[{src}]crop={cw}:{ch}:{x}:{y}{fx},scale={PW}:{OH}:flags=lanczos{sh},setsar=1[{out}];"
    return (f"[{src}]crop={cw}:{ch}:{x}:{y}{fx},split=2[{out}p][{out}q];[{out}p]scale=108:192:force_original_aspect_ratio=increase,crop=108:192,boxblur=6:2,scale={PW}:{OH}:flags=bicubic[{out}g];"
            f"[{out}q]scale={PW}:{fp['Hf']}:flags=lanczos{sh}[{out}f];[{out}g][{out}f]overlay=(W-w)/2:(H-h)/2,setsar=1[{out}];")

def people_vf(src, out, pl, a, b):
    """panoul cu oameni: eticheta `src` (sursa, deja taiata in timp) -> `out` 1080x960"""
    def X(c):
        P_ = [(max(0.0, tt - a), x) for tt, x in c['tr'] if a - 0.5 <= tt <= b + 0.5]
        return xexpr(P_, f'{P_[0][1]:.1f}') if len(P_) >= 2 else f"{c['x']:.1f}"
    cr = pl['crops']
    if pl['kind'] == 'one':
        c = cr[0]; return f"[{src}]crop={c['cw']}:{c['ch']}:'{X(c)}':{c['y']},scale={PW}:{PH}:flags=lanczos,setsar=1[{out}];"
    c1, c2 = cr
    return (f"[{src}]split=2[{out}a][{out}b];[{out}a]crop={c1['cw']}:{c1['ch']}:'{X(c1)}':{c1['y']},scale={PW // 2}:{PH}:flags=lanczos[{out}l];"
            f"[{out}b]crop={c2['cw']}:{c2['ch']}:'{X(c2)}':{c2['y']},scale={PW // 2}:{PH}:flags=lanczos[{out}r];[{out}l][{out}r]hstack=inputs=2,setsar=1[{out}];")

def screen_vf(src, out, S):
    """panoul „ecran": tot cadrul sursei, centrat, cu fundal blur (sau negru) in 1080x960"""
    if S.get('blur', True):
        return (f"[{src}]split=2[{out}p][{out}q];[{out}p]scale=108:96:force_original_aspect_ratio=increase,crop=108:96,boxblur=6:2,scale={PW}:{PH}:flags=bicubic[{out}g];"
                f"[{out}q]scale={PW}:{PH}:force_original_aspect_ratio=decrease:flags=lanczos[{out}f];[{out}g][{out}f]overlay=(W-w)/2:(H-h)/2,setsar=1[{out}];")
    return f"[{src}]scale={PW}:{PH}:force_original_aspect_ratio=decrease:flags=lanczos,pad={PW}:{PH}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1[{out}];"

def norm_style(st):
    """stilul din UI -> stilul folosit la randare (subs.py il normalizeaza mai departe)"""
    return {**BASE, **(st or {})}

def chain(i, sb, lab, w, h, cw, X, S):
    """filtrele unei scene: crop (plin), wide (tot cadrul + blur) sau two (split sus/jos)"""
    tr = f"movie=seg{i}.mp4:seek_point={max(0, sb['a'] - 0.5):.3f}:streams=dv[m{lab}];[m{lab}]trim=start={sb['a']:.4f}:end={sb['b']:.4f},setpts=PTS-STARTPTS," + (f"fps={S['ofps']:.5f}," if S.get('ofps') else '')
    mode, par = sb['mode']
    if mode == 'note': return tr + 'null[' + lab + 'x];' + NT.vf(f'{lab}x', lab, par, w, h)
    if mode == 'camfull':   # omul de la camera pe ecran plin; optional clipul apare jos ca pop-out (card rotunjit cu chenar rosu)
        fp, pops, pp = par['fp'], par.get('pops') or [], par.get('pp')
        s = tr + 'null[' + lab + 'x];'
        if not pops: return s + full_vf(f'{lab}x', lab, fp)
        K = len(pops); s += f"[{lab}x]split={K + 1}[{lab}y]" + ''.join(f'[{lab}z{k}]' for k in range(K)) + ';' + full_vf(f'{lab}y', f'{lab}c0', fp); cur = f'{lab}c0'
        wx, wy, vw, vh = pp['win']; OFF = POPD + POPB
        for k, pv in enumerate(pops):
            p0, p1 = pv['a'], pv['b']; F, DY = pop_anim(p0, p1); FW, FH = pv['fw'], pv['fh']; cxm = PW / 2; cym = pp['y'] + pp['ch'] / 2
            s += (f"[{lab}z{k}]crop={vw}:{vh}:{wx}:{wy},scale={pp['cw']}:{pp['ch']}:flags=lanczos,format=yuva420p[{lab}k{k}];[{pv['mi']}:v]format=gray[{lab}m{k}];[{lab}k{k}][{lab}m{k}]alphamerge[{lab}d{k}];"
                  f"[{pv['bi']}:v]format=rgba[{lab}e{k}];[{lab}e{k}][{lab}d{k}]overlay=x={OFF}:y={OFF}:format=auto:eof_action=pass,format=rgba,"
                  f"fade=t=in:st={p0:.3f}:d=0.20:alpha=1,fade=t=out:st={p1 - 0.20:.3f}:d=0.20:alpha=1,"
                  f"scale=w='2*trunc({FW}*{F}/2)':h='2*trunc({FH}*{F}/2)':eval=frame:flags=bicubic[{lab}c{k}];"
                  f"[{cur}][{lab}c{k}]overlay=x='{cxm:.1f}-w/2':y='{cym:.1f}-h/2+{DY}':enable='between(t,{p0:.3f},{p1:.3f})':eof_action=pass[{lab}g{k}];")
            cur = f'{lab}g{k}'
        return s + f'[{cur}]null[{lab}];'
    if mode == 'panel':
        s = tr + f"null[{lab}x];"
        if par.get('cp'):
            cp = par['cp']; s += f"[{lab}x]split=2[{lab}y][{lab}z];" + cam_vf(f'{lab}y', f'{lab}p', cp) + content_vf(f'{lab}z', f'{lab}s', cp, S)
            top, bot = (f'{lab}s', f'{lab}p') if par['swap'] else (f'{lab}p', f'{lab}s')
        else:   # camera negasita: omul (taiat dupa fata) + tot cadrul sursei
            s += f"[{lab}x]split=2[{lab}y][{lab}z];" + people_vf(f'{lab}y', f'{lab}p', par['pl'], sb['a'], sb['b']) + screen_vf(f'{lab}z', f'{lab}s', S)
            top, bot = (f'{lab}s', f'{lab}p') if par['swap'] else (f'{lab}p', f'{lab}s')
        return s + f"[{top}][{bot}]vstack=inputs=2,setsar=1[{lab}];"
    if mode == 'two':
        c = two_crops(par, w, h)
        return tr + f"split=2[{lab}p][{lab}q];[{lab}p]crop={c[0][0]}:{c[0][1]}:'{X[0]}':{c[0][3]},scale={OW}:{OH // 2}:flags=lanczos[{lab}t];[{lab}q]crop={c[1][0]}:{c[1][1]}:'{X[1]}':{c[1][3]},scale={OW}:{OH // 2}:flags=lanczos[{lab}b];[{lab}t][{lab}b]vstack=inputs=2,setsar=1[{lab}];"
    if mode == 'wide':
        if S.get('blur', True):
            return tr + f"split=2[{lab}p][{lab}q];[{lab}p]scale=108:192:force_original_aspect_ratio=increase,crop=108:192,boxblur=6:2,scale={OW}:{OH}:flags=bicubic[{lab}g];[{lab}q]scale={OW}:-2:flags=lanczos[{lab}f];[{lab}g][{lab}f]overlay=(W-w)/2:(H-h)/2,setsar=1[{lab}];"
        return tr + f"scale={OW}:-2:flags=lanczos,pad={OW}:{OH}:0:(oh-ih)/2:color=black,setsar=1[{lab}];"
    return tr + f"crop={cw}:{h}:'{X}':0,scale={OW}:{OH}:flags=lanczos,setsar=1[{lab}];"

def speech(src, a, b):
    """Silero VAD (MIT, ~2 MB, pe CPU, zero credite): [(timp, probabilitate voce)]; lista goala daca nu merge"""
    try:
        import onnxruntime as ort
        o = ort.SessionOptions(); o.intra_op_num_threads = 1
        m = ort.InferenceSession(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'silero_vad.onnx'), o, providers=['CPUExecutionProvider'])
        raw = sp.run(['ffmpeg', '-v', 'error', '-ss', f'{a:.3f}', '-t', f'{b - a:.3f}', '-i', src, '-vn', '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True, timeout=120).stdout
        x = np.frombuffer(raw, np.float32); st = np.zeros((2, 1, 128), np.float32); ctx = np.zeros(64, np.float32); out = []
        for i in range(0, len(x) - 511, 512):
            c = np.concatenate([ctx, x[i:i + 512]])[None]; p, st = m.run(None, {'input': c, 'state': st, 'sr': np.array(16000, np.int64)}); ctx = c[0, -64:]; out.append((a + i / 16000, float(p[0, 0])))
        return out
    except Exception as e:
        print('VAD indisponibil', repr(e)[:80], flush=True); return []

def pause_cuts(src, a, b, words):
    """pauze de taiat in [a,b]: doar unde NU se vorbeste (gol > 0,7 s intre cuvinte) SI sunetul chiar e liniste (rasul/reactiile/muzica raman)"""
    ws = sorted((s, e) for _, s, e in words if e > a and s < b)
    if len(ws) < 5: return []
    try: log = sp.run(['ffmpeg', '-v', 'info', '-ss', f'{a:.3f}', '-t', f'{b - a:.3f}', '-i', src, '-vn', '-af', 'silencedetect=noise=-32dB:d=0.6', '-f', 'null', '-'], capture_output=True, text=True, timeout=120).stderr
    except Exception: return []
    st = [float(x) + a for x in re.findall(r'silence_start: (-?[\d.]+)', log)]; en = [float(x) + a for x in re.findall(r'silence_end: (-?[\d.]+)', log)]
    cuts = []; vp = speech(src, a, b)
    for (_, e0), (s1, _) in zip(ws, ws[1:]):
        if s1 - e0 < 0.7: continue
        for qs, qe in zip(st, en):
            x = max(e0, qs) + 0.15; y = min(s1, qe) - 0.12
            if y - x >= 0.35 and not any(p > 0.5 for t, p in vp if x <= t <= y): cuts.append((x, y))
    return cuts

def fgraph(i, a, b, subs, w, h, cw, Xf, S, lvl=0, keep=None):
    p = ''; keep = keep or [(a, b)]
    for k, (x, y) in enumerate(keep):
        p += f"movie=seg{i}.mp4:seek_point={max(0, x - 0.5):.3f}:streams=da[ma{k}];[ma{k}]atrim=start={x:.4f}:end={y:.4f},asetpts=PTS-STARTPTS,afade=t=in:d=0.012,afade=t=out:st={y - x - 0.012:.4f}:d=0.012[ak{k}];"
    p += ''.join(f'[ak{k}]' for k in range(len(keep))) + (f'concat=n={len(keep)}:v=0:a=1[a0];' if len(keep) > 1 else 'anull[a0];')
    m = len(subs)
    for j, sb in enumerate(subs):
        p += chain(i, sb, 'v0' if m == 1 else f'u{j}', w, h, cw, Xf(sb) if sb['mode'][0] in ('one', 'two') else None, S)
    if m > 1: p += ''.join(f'[u{j}]' for j in range(m)) + f'concat=n={m}:v=1:a=0[v0];'
    p += '[v0][a0]concat=n=1:v=1:a=1[vc][ac0];[ac0]' + ('highpass=f=70,loudnorm=I=-14:TP=-1.5:LRA=9,' if lvl == 0 else '') + 'aresample=48000[ac];'
    return p + '[vc]' + (('eq=contrast=1.05:saturation=1.1,' if S.get('fx', True) else '') + 'unsharp=5:5:0.5' if lvl == 0 else 'null')

def qc(f, D):
    """control calitate pe clipul randat: dimensiune, audio, durata, liniste, cadre negre. -> (probleme_grave, avertismente)"""
    bad = []; warn = []
    try:
        pr = json.loads(sp.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height,duration', '-show_entries', 'format=duration', '-of', 'json', f], capture_output=True, text=True).stdout)
        v = [x for x in pr['streams'] if x.get('codec_type') == 'video']; au = [x for x in pr['streams'] if x.get('codec_type') == 'audio']
        if not v: return ['fara video'], []
        if (v[0].get('width'), v[0].get('height')) != (1080, 1920): bad.append(f"rezolutie {v[0].get('width')}x{v[0].get('height')}")
        if not au: bad.append('fara audio')
        if abs(float(pr['format']['duration']) - D) > 2.0: bad.append(f"durata {float(pr['format']['duration']):.1f}s fata de {D:.1f}s asteptat")
        r = sp.run(['ffmpeg', '-v', 'info', '-i', f, '-vf', 'scale=108:-2,blackdetect=d=1.0:pix_th=0.10', '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True).stderr   # o singura decodare: sunet + cadre negre
        if au:
            m = re.search(r'mean_volume:\s*(-?[\d.]+) dB', r)
            if m and float(m.group(1)) < -45: bad.append(f'audio aproape mut ({m.group(1)} dB)')
        bl = [float(x) for x in re.findall(r'black_duration:([\d.]+)', r)]
        if bl and max(bl) >= 1.0: warn.append(f'cadre negre {max(bl):.1f}s')
    except Exception as e: warn.append(f'qc indisponibil: {e}')
    return bad, warn

def build_clip(n, spec, src, pr, threads, quality='inalt', brolls=None, out=OUT):
    """pregateste comanda ffmpeg pentru un clip. spec = {a,b,scenes,words,hook,keys,style,broll,lay,swap,pz,ch,cz,sx,sy,ppl,cam,cnt,rsegs,rs,rp}; src = fisierul sursa (segment sau master);
    pr = (w,h,fps,dur). Nu ruleaza nimic; intoarce dict-ul `bt` cu comanda. Nu foloseste variabile globale (poate rula in paralel)."""
    S = norm_style(spec.get('style')); w, h, fps, dur = pr; cw = min(w, int(h * 9 / 16) // 2 * 2)
    if os.path.lexists(f'seg{n}.mp4') and os.path.abspath(f'seg{n}.mp4') != os.path.abspath(src): os.remove(f'seg{n}.mp4')
    if not os.path.exists(f'seg{n}.mp4'): os.symlink(os.path.abspath(src), f'seg{n}.mp4')
    ofps = fps / 2 if fps > 31 and quality != 'maxim' else fps; S['ofps'] = ofps if ofps != fps else 0
    sn = lambda t: round(t * ofps) / ofps
    a = sn(max(0.0, float(spec['a']))); b = sn(min(dur, float(spec['b']))); D = b - a
    if D < 3: raise RuntimeError('clip prea scurt')
    pan = None; note = []; lay = spec.get('lay') if spec.get('lay') in ('react', 'note') else 'auto'; blocks = None; yov = []; ins = []; nin = 1
    if lay == 'react':   # „Reactie": camera + continut lipite; cand omul vorbeste (continutul sta pe loc) = ecran plin pe el (+ pop-out)
        pan = {'kind': 'react', 'swap': bool(spec.get('swap')), 'pl': ppl_plan(spec.get('ppl'), w, h, spec), 'fps': fps}
        if spec.get('cam') and w / h >= 1.3:
            cnt = spec.get('cnt'); cp = cam_plan(spec['cam'], cnt, spec.get('ppl'), w, h, spec); pan['cp'] = cp; S['seam'] = cp['Hp'] if pan['swap'] else cp['Hc']; S['hookcam'] = True
            note.append(f"cameră exactă {cp['cam'][2]}x{cp['cam'][3]} px" + (f", conținut {cp['win'][2]}x{cp['win'][3]} px" if cnt else ', conținut = tot cadrul (nu l-am găsit)'))
            rsegs = [x for x in (spec.get('rsegs') or []) if x['b'] > a + 0.05 and x['a'] < b - 0.05] if (spec.get('rs', True) and cnt) else []
            if any(x['m'] == 'full' for x in rsegs):
                fp = full_plan(spec['cam'], spec.get('ppl'), w, h); pp = pop_plan(cnt, w, h); rp = spec.get('rp') or 'auto'; blocks = []
                for x in rsegs:
                    x0 = sn(max(a, x['a'])); x1 = sn(min(b, x['b']))
                    if x1 - x0 < 2 / fps: continue
                    if x['m'] != 'full': blocks.append({'a': x0, 'b': x1, 'mode': ('panel', pan)}); continue
                    pops = []
                    for p0, p1 in ([] if rp == 'off' or not pp else (x.get('pop') if rp == 'ref' else x.get('pa')) or []):
                        p0 = max(p0, x0) - x0; p1 = min(p1, x1) - x0
                        if p1 - p0 < 0.8: continue
                        mf, bf, pfw, pfh = pop_files(f'{n}_{len(pops)}', pp); ins += ['-loop', '1', '-framerate', f'{fps:g}', '-t', f'{x1 - x0 + 0.5:.3f}', '-i', mf, '-loop', '1', '-framerate', f'{fps:g}', '-t', f'{x1 - x0 + 0.5:.3f}', '-i', bf]
                        pops.append({'a': p0, 'b': p1, 'mi': nin, 'bi': nin + 1, 'fw': pfw, 'fh': pfh}); nin += 2; yov.append((x0 - a + p0, x0 - a + p1, pp['y'] - 90))
                    blocks.append({'a': x0, 'b': x1, 'mode': ('camfull', {'fp': fp, 'pops': pops, 'pp': pp})})
                if len(blocks) < 2 and blocks[0]['mode'][0] == 'panel': blocks = None
                else: note.append(f"{sum(1 for z in blocks if z['mode'][0] == 'camfull')} treceri pe ecran plin" + (f", {len(yov)} pop-out" if yov else ''))
    if pan: S['hooktop'] = True; S['yov'] = yov
    sc = sorted(spec.get('scenes') or [{'a': 0, 'b': dur, 'mode': 'crop'}], key=lambda s: s['a'])
    bounds = sorted({a, b, *[sn(s['a']) for s in sc if a + 0.3 < s['a'] < b - 0.3]}); subs = []; TW = {}; TXS = {}
    for x, y in (zip(bounds, bounds[1:]) if not pan else ()):
        if y - x < 2 / fps: continue
        mid = (x + y) / 2; s_ = next((s for s in sc if s['a'] <= mid < s['b']), sc[-1]); mode = s_.get('mode', 'crop')
        if mode == 'split' and not s_.get('fa'): mode = 'wide'
        if mode == 'split':
            fa = [list(q) for q in s_['fa']]; c2 = two_crops(fa, w, h); tr = [[], []]
            for k in (0, 1):
                for t_, cx in (s_.get('tr2') or [[], []])[k]: tr[k].append((t_, float(np.clip(cx * w - c2[0][0] / 2, 0, w - c2[0][0]))))
            TW[id(fa)] = tr; md = ('two', fa)
        elif mode == 'wide': md = ('wide', None)
        else:
            key = ('s', id(s_)); md = ('one', key)
            if s_.get('mx') is not None: TXS[key] = [(x, float(np.clip(s_['mx'] * w - cw / 2, 0, w - cw)))]
            else: TXS[key] = [(t_, float(np.clip(cx * w - cw / 2, 0, w - cw))) for t_, cx in (s_.get('tr') or [])] or [(x, float(np.clip(s_.get('cx', 0.5) * w - cw / 2, 0, w - cw)))]
        subs.append({'a': x, 'b': y, 'mode': md})
        print(f'clip {n + 1}: scena [{x:.1f}-{y:.1f}s] -> {mode}', flush=True)
    if pan: subs = blocks or [{'a': a, 'b': b, 'mode': ('panel', pan)}]
    if not subs: subs = [{'a': a, 'b': b, 'mode': ('one', None)}]
    def Xf(sb):
        if sb['mode'][0] == 'two': return xf2(TW, sb, w, h)
        P_ = [(tt, x) for tt, x in TXS.get(sb['mode'][1], []) if sb['a'] - 0.5 <= tt <= sb['b'] + 0.5]
        if not P_: return f'{(w - cw) / 2:.1f}'
        if len(P_) == 1: return f'{P_[0][1]:.1f}'
        pts = [(max(0.0, tt - sb['a']), float(y)) for tt, y in P_]
        return xexpr(pts, f'{pts[0][1]:.1f}')
    if lay == 'note':
        def ncx(sb):
            if sb['mode'][0] != 'one': return None
            v = [x for _, x in TXS.get(sb['mode'][1], [])]
            return (sorted(v)[len(v) // 2] + cw / 2) / w if v else 0.5
        subs = [{**sb, 'mode': ('note', ncx(sb))} for sb in subs]
    keep = [(a, b)]
    if lay in ('auto', 'note') and not spec.get('broll') and spec.get('tight', True):
        for x, y in pause_cuts(src, a, b, spec.get('words', [])):
            x, y = sn(x), sn(y); l0, l1 = keep[-1]
            if x - l0 >= 0.5 and l1 - y >= 0.5: keep[-1:] = [(l0, x), (y, l1)]
    def T(t):   # timp in sursa (relativ la a) -> timp in clipul final, fara pauze
        return sum(max(0.0, min(t + a, y) - x) for x, y in keep)
    if len(keep) > 1:
        D = sum(y - x for x, y in keep); note.append(f'{len(keep) - 1} pauze scurtate ({b - a - D:.1f} s)')
        subs = [{**sb, 'a': max(sb['a'], x), 'b': min(sb['b'], y)} for x, y in keep for sb in subs if min(sb['b'], y) - max(sb['a'], x) >= 1.5 / ofps]
    words = [x for x in spec.get('words', []) if a - 0.15 <= x[1] and x[2] <= b + 0.2]
    CW = [(u, max(0.0, s - a), min(D, e - a)) for u, s, e in words]; CW = [(u, T(s), T(e)) for u, s, e in CW]; CW = [(u, s, e if e > s else s + 0.2) for u, s, e in CW]
    splits = [(T(sb['a'] - a), T(sb['b'] - a)) for sb in subs if sb['mode'][0] in ('two', 'panel')]
    hook = (spec.get('hook') or '').strip(); S['hook'] = bool(hook) and S.get('hook', True)
    open(f'c{n}.ass', 'w').write(NT.ass(CW, D, spec.get('keys', []), hook if S['hook'] else '') if lay == 'note' else ass({'hook': hook, 'keys': spec.get('keys', [])}, CW, D, splits, S))
    extra = ''; nb = 0; last = 'vb0'
    for k, bi in enumerate([] if pan else spec.get('broll', [])):
        ra = max(0.0, float(bi['a']) - a); rb = min(D, float(bi['b']) - a); fn = (brolls or {}).get(k)
        if rb - ra < 0.5 or not fn: continue
        nb += 1; ins += ['-i', fn]
        extra += f"[{nb}:v]fps=30,trim=duration={rb - ra:.3f},setpts=PTS-STARTPTS+{ra:.3f}/TB,scale={OW}:{OH}:force_original_aspect_ratio=increase,crop={OW}:{OH},setsar=1[bk{nb}];[{last}][bk{nb}]overlay=enable='between(t,{ra:.3f},{rb:.3f})':eof_action=pass[vb{nb}];"; last = f'vb{nb}'
    def mk(lvl):
        """lvl 0 = complet | 1 = filtre simple (fara eq/unsharp/loudnorm, 2 fire) | 2 = ca 1, dar fara scene multiple/B-roll/subtitrari arse (ultima sansa)"""
        sbs = subs if lvl < 2 else [{'a': x, 'b': y, 'mode': subs[0]['mode'] if subs[0]['mode'][0] not in ('two', 'panel', 'camfull') else ('wide', None)} for x, y in keep]
        fg = fgraph(n, a, b, sbs, w, h, cw, Xf, S, min(lvl, 1), keep)
        lv = last if lvl < 2 else 'vb0'
        fg += '[vb0];' + (extra if lvl < 2 else '') + '[' + lv + ']' + ((NT.post(CW, D, spec.get('keys', [])) if lay == 'note' else '') + f'ass=c{n}.ass:fontsdir=fonts' if lvl < 2 else 'null') + '[vo]'
        open(f'fg{n}.txt', 'w').write(fg)
        q = QUAL.get(quality, QUAL['inalt']) if lvl == 0 else QUAL['rapid']
        return ['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'anullsrc=d=0.1', *(ins if lvl < 2 else []), '-filter_complex_script', f'fg{n}.txt', '-map', '[vo]', '-map', '[ac]', '-c:v', 'libx264', *q,
                '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-threads', str(threads if lvl == 0 else 2), '-movflags', '+faststart', '-c:a', 'aac', '-b:a', '192k', f'{out}/clip{n + 1}.mp4']
    return {'n': n, 'D': D, 'h': h, 'cmd': mk(0), 'mk': mk, 'hook': hook, 'out': out, 'note': note, 'motion': lay == 'note'}

def _run(cmd, timeout=1200):
    try: return sp.run(cmd, capture_output=True, text=True, timeout=timeout)
    except sp.TimeoutExpired: return sp.CompletedProcess(cmd, 124, '', 'timeout ffmpeg')

def encode_clip(bt):
    """ruleaza ffmpeg + miniatura + QC. Daca pica (ffmpeg sau control calitate) reincearca cu setari mai simple (max 3 incercari).
    -> (ok, motiv_esec, avertismente, secunde)"""
    t = time.time(); n = bt['n']; o = bt['out']; f = f'{o}/clip{n + 1}.mp4'; why = ''; warn = []
    for lvl in range(3):
        cmd = bt['cmd'] if lvl == 0 else bt['mk'](lvl)
        r = _run(cmd)
        if r.returncode != 0: why = 'ffmpeg: ' + (r.stderr or '')[-240:]
        else:
            bad, warn = qc(f, bt['D']); why = '; '.join(bad)
            if not bad:
                _run(['ffmpeg', '-y', '-v', 'error', '-ss', '1.0', '-i', f, '-frames:v', '1', '-vf', 'scale=360:-2', '-q:v', '4', f'{o}/thumb{n + 1}.jpg'], 60)
                if lvl: warn = warn + [f'randat cu setari simple (încercarea {lvl + 1})']
                if bt.get('motion'):
                    import motion; warn = warn + motion.audio(f, f'c{n}.ass')
                return True, '', warn + bt.get('note', []), round(time.time() - t)
        print(f'clip {n + 1}: încercarea {lvl + 1} a picat ({why[:90]}), {"reîncerc cu setări mai simple" if lvl < 2 else "renunț"}', flush=True)
        for z in (f, f'{o}/thumb{n + 1}.jpg'):
            try: os.remove(z)
            except OSError: pass
    return False, why, [], round(time.time() - t)
