# KLIPRO - viziune: fete (YuNet), oameni (YOLOX nano), scene, decizia de cadrare (plin / larg / split) si urmarirea.
import os, re, requests, subprocess as sp, cv2, numpy as np
from common import OW, OH
YU = None; PNET = None
def xexpr(pts, X0):
    if not pts: return X0
    X = f'{pts[-1][1]:.1f}'
    for (ta, xa), (tb, xb) in reversed(list(zip(pts, pts[1:]))):
        if tb - ta > 1e-3: X = f'if(lt(t,{tb:.3f}),{xa:.1f}+({xb - xa:.1f})*(t-{ta:.3f})/{tb - ta:.3f},{X})'
    return f'if(lt(t,{pts[0][0]:.3f}),{pts[0][1]:.1f},{X})'
def fill_faces(out):
    """o fata vazuta in cadrul dinainte SI in cel de dupa, dar ratata la mijloc, se pune la loc (detectorul clipeste); nu inventeaza fete la taieturi"""
    def near(p, q): return abs(p[0] - q[0]) < 0.6 * max(p[2], q[2]) and abs(p[1] - q[1]) < 0.6 * max(p[3], q[3])
    res = []
    for k, fl in enumerate(out):
        cur = list(fl)
        if 0 < k < len(out) - 1:
            for p in out[k - 1]:
                m = next((q for q in out[k + 1] if near(p, q)), None)
                if m is not None and not any(near(p, c) for c in cur): cur.append(tuple((a + b) / 2 for a, b in zip(p, m)))
        res.append(sorted(cur))
    return res
def persons(im, w, h, sw, sh):
    """YOLOX nano (clasa 'person'), intrare 416: intoarce casete (x, y, lat, inalt, scor) in coordonatele sursei"""
    if PNET is None: return []
    S = 416; r = min(S / sh, S / sw); nh, nw = int(sh * r), int(sw * r)
    pad = np.full((S, S, 3), 114, np.uint8); pad[:nh, :nw] = cv2.resize(im, (nw, nh))
    PNET.setInput(pad.astype(np.float32).transpose(2, 0, 1)[None]); o = PNET.forward()[0]
    gs = []; ss = []
    for st in (8, 16, 32):
        n = S // st; xv, yv = np.meshgrid(np.arange(n), np.arange(n)); gs.append(np.stack((xv, yv), 2).reshape(-1, 2)); ss.append(np.full((n * n, 1), st))
    g = np.concatenate(gs); st = np.concatenate(ss)
    if len(g) != len(o): return []
    xy = (o[:, :2] + g) * st; wh = np.exp(np.clip(o[:, 2:4], -10, 6)) * st; sc = o[:, 4] * o[:, 5]; k = sc > 0.35
    if not k.any(): return []
    bx = np.concatenate([xy[k] - wh[k] / 2, wh[k]], 1) / r; s_ = sc[k]
    idx = cv2.dnn.NMSBoxes(bx.tolist(), s_.tolist(), 0.35, 0.45)
    return [(float(bx[i][0] * w / sw), float(bx[i][1] * h / sh), float(bx[i][2] * w / sw), float(bx[i][3] * h / sh), float(s_[i])) for i in np.array(idx).flatten()]
def heads_from(faces, pers, w, h):
    """capuri = fete detectate + (pentru oamenii mari fara fata detectata) un cap estimat din casuta corpului. (cx, cy, lat, inalt, apropiere)"""
    out = [(q[0], q[1], q[2], q[3], q[2] / w) for q in faces]
    for (x, y, bw, bh, sc) in pers:
        if bh < 0.30 * h or sc < 0.40: continue
        if any(x - 0.1 * bw <= q[0] <= x + 1.1 * bw and y - 0.1 * bh <= q[1] <= y + 0.7 * bh for q in faces): continue
        fw = 0.18 * bh; out.append((x + bw / 2, y + 0.12 * bh, fw, 1.25 * fw, 0.18 * bh / h))
    return out
def faces_for(f, a0, dur, w, h):
    sw = 640 if w / h >= 1.3 else 480; sh = int(h * sw / w) // 2 * 2  # cadre largi: fetele sunt mici, deci rezolutie mai mare
    raw = sp.run(['ffmpeg', '-v', 'error', '-ss', str(a0), '-t', str(dur), '-i', f, '-vf', f'fps=3,scale={sw}:{sh}', '-pix_fmt', 'bgr24', '-f', 'rawvideo', '-'], capture_output=True).stdout
    fs = sw * sh * 3; n = len(raw) // fs
    det = cv2.FaceDetectorYN.create(YU, '', (sw, sh), 0.5, 0.3, 5000) if YU else cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    nof = (not YU) and det.empty()
    out = []; wide = w / h >= 1.3
    for k in range(n):
        im = np.frombuffer(raw, np.uint8, fs, k * fs).reshape(sh, sw, 3); r = []
        if not nof:
            if YU: r = det.detect(im)[1]; r = [] if r is None else r
            else: r = det.detectMultiScale(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), 1.15, 4, minSize=(16, 16))
        fc = sorted(((q[0] + q[2] / 2) * w / sw, (q[1] + q[3] / 2) * h / sh, q[2] * w / sw, q[3] * h / sh) for q in r if q[2] * w / sw >= 0.03 * w)
        try: pr = persons(im, w, h, sw, sh) if (wide and PNET is not None) else []
        except Exception as e: pr = []
        out.append(sorted(heads_from(fc, pr, w, h)))
    return fill_faces(out)
def shots(f, a0, dur):
    try:
        r = sp.run(['ffmpeg', '-v', 'info', '-ss', str(a0), '-t', str(dur), '-i', f, '-vf', "scale=320:-2,select='gt(scene,0.30)',showinfo", '-an', '-f', 'null', '-'], capture_output=True, text=True)
        return sorted(float(x) + a0 for x in re.findall(r'pts_time:([0-9.]+)', r.stderr))
    except Exception: return []
def runs(smp, a0, x, y):
    idx = [j for j in range(len(smp)) if x <= a0 + j / 3 < y]
    if len(idx) < 7: return []
    c = [len(smp[j]) for j in idx]; mf = [int(np.median(c[max(0, k - 1):k + 2])) for k in range(len(c))]; out = []; last = 0
    for k in range(3, len(mf) - 2):
        if mf[k] != mf[k - 1] and len(set(mf[k:k + 3])) == 1 and k - last >= 3 and len(mf) - k >= 3: out.append(a0 + idx[k] / 3); last = k
    return out
def spn(fs): return max(q[0] + q[2] / 2 for q in fs) - min(q[0] - q[2] / 2 for q in fs)
def decide(S, w, h, cw, layout='auto'):
    """1 om = ecran plin 9:16 pe el. 2+ oameni = cadru larg (toti se vad). Doua fete care incap in crop primesc ('one','multi'): crop FARA zoom."""
    cnt = [len(x) for x in S]; n = int(np.median(cnt)) if S else 0
    # 2+ oameni daca cel putin 25% din cadre ii vad (detectorul rateaza fete in profil / care se uita in jos)
    if len(cnt) >= 3:
        n2 = max([c for c in set(cnt) if sum(k >= c for k in cnt) >= 0.25 * len(cnt)] or [0])
        if n2 > n and sum(k >= n2 for k in cnt) >= 2: n = n2
    if layout == 'crop' or n == 0 or w / h < 1.3: return ('one', None)
    if n == 1:
        # chiar daca mediana e 1: daca in destule cadre se vad 2 fete departate, nu mai taiem pe unul
        far = sum(1 for x in S if len(x) >= 2 and spn(x) > 0.6 * cw)
        if far < max(2, 0.2 * len(S)): return ('one', None)
        n = 2
    fr = [x for x in S if len(x) == n] or [x[:n] for x in S if len(x) >= n]
    fa = np.mean([[list(fc) for fc in x] for x in fr], axis=0) if fr else None
    if fa is None: return ('wide', None)
    lay = layout
    if n == 2 and lay == 'stack': return ('two', fa)
    if lay == 'wide': return ('wide', fa)
    unstable = sum(1 for x in S if len(x) >= 2 and spn(x) > 0.6 * cw) >= max(2, 0.2 * len(S))
    # 2 fete apropiate, incap in crop cu rezerva => crop fara zoom
    if spn(fa) <= cw * 0.6 and not unstable: return ('one', 'multi')
    # 2 oameni departati, clari si stabili => split sus/jos (fiecare pe jumatate de ecran); altfel cadru larg
    if n == 2 and lay == 'auto' and split_ok(S, fa, w, h): return ('two', fa)
    return ('wide', fa)
def split_ok(S, fa, w, h):
    """split doar cand e sigur: ambele fete in >=60% din cadre, destul de mari, nu se plimba mult si cele 2 crop-uri nu se suprapun"""
    fr = [x for x in S if len(x) == 2]
    if len(fr) < 3 or len(fr) < 0.6 * len(S): return False
    if min(float(np.mean([x[k][2] for x in fr])) for k in (0, 1)) < 0.05 * w: return False
    c = two_crops(fa, w, h); cw2 = c[0][0]
    for k in (0, 1):
        xs = np.array([x[k][0] for x in fr]); lo, hi = np.percentile(xs, [10, 90])
        if hi - lo > 0.3 * cw2: return False
    ov = max(0, min(c[0][2], c[1][2]) + cw2 - max(c[0][2], c[1][2]))
    return ov <= 0.25 * cw2 and abs(fa[0][0] - fa[1][0]) >= 0.5 * cw2
def two_crops(fa, w, h):
    ph = OH // 2; ar = OW / ph; ch = float(np.clip(np.mean([fc[3] for fc in fa]) * 4.6, 0.5 * h, h)); cw2 = ch * ar
    if cw2 > w: cw2 = w; ch = cw2 / ar
    return [(int(cw2) // 2 * 2, int(ch) // 2 * 2, int(np.clip(fc[0] - cw2 / 2, 0, w - cw2)) // 2 * 2, int(np.clip(fc[1] - 0.42 * ch, 0, h - ch)) // 2 * 2) for fc in fa[:2]]

def xf2(TW, sb, w, h):
    """x-ul fiecarui crop din split, urmarit in timp (netezit); fara date = pozitia medie fixa"""
    fa = sb['mode'][1]; c = two_crops(fa, w, h); out = []
    for k in (0, 1):
        P_ = [(tt, x) for tt, x in TW.get(id(fa), [[], []])[k] if sb['a'] - 0.5 <= tt <= sb['b'] + 0.5]
        if len(P_) < 2: out.append(f'{c[k][2]}'); continue
        ys = np.array([x for _, x in P_]); kk = 7
        if len(ys) >= 3: ys = np.convolve(np.pad(ys, kk // 2, mode='edge'), np.ones(kk) / kk, mode='valid')
        pts = [(max(0.0, tt - sb['a']), float(y)) for (tt, _), y in zip(P_, ys)]
        out.append(xexpr(pts, f'{pts[0][1]:.1f}'))
    return out
def people(smp, a0, w, h):
    """persoane STABILE din clip (max 2) pentru panourile „Reactie" si „Ilustratii". O persoana = o fata care apare in aceeasi zona in >=25% din cadre
    (fetele din continutul aratat se misca sau dispar; fata de la camera sta pe loc). -> [{cx, cy, fw, fh, sc, tr: [[t, cx]]}] relativ la (w, h), cea mai sigura prima"""
    n = len(smp); out = []
    pool = [(j, q) for j, hs in enumerate(smp) for q in hs]
    if n < 3: return out
    for _ in range(2):
        if not pool: break
        cells = {}
        for j, q in pool: cells.setdefault((int(q[0] / w * 10), int(q[1] / h * 6.67)), []).append(q)
        k = max(cells, key=lambda c: len(cells[c]))
        cxm = float(np.median([q[0] for q in cells[k]])); cym = float(np.median([q[1] for q in cells[k]])); mem = {}
        for j, q in pool:
            if abs(q[0] - cxm) < 0.1 * w and abs(q[1] - cym) < 0.15 * h:
                d = abs(q[0] - cxm) / w + abs(q[1] - cym) / h
                if j not in mem or d < mem[j][0]: mem[j] = (d, q)
        if len(mem) < max(2, 0.25 * n): break
        qs = [v[1] for v in mem.values()]; js = sorted(mem)
        xs = np.array([mem[j][1][0] / w for j in js])
        if len(xs) >= 3: xs = np.convolve(np.pad(xs, 2, mode='edge'), np.ones(5) / 5, mode='valid')
        tr = []; last = -9
        for j, x in zip(js, xs):
            t = a0 + j / 3
            if t - last >= 0.5: tr.append([round(t, 2), round(float(x), 4)]); last = t
        out.append({'cx': round(float(np.median([q[0] for q in qs])) / w, 4), 'cy': round(float(np.median([q[1] for q in qs])) / h, 4), 'fw': round(float(np.median([q[2] for q in qs])) / w, 4),
                    'fh': round(float(np.median([q[3] for q in qs])) / h, 4), 'sc': round(len(mem) / n, 3), 'tr': tr})
        used = {(j, id(mem[j][1])) for j in mem}
        pool = [(j, q) for j, q in pool if (j, id(q)) not in used]
    return out
def load_models():
    global YU, PNET
    try:   # modelele se pastreaza intre rulari (actions/cache); se descarca doar daca lipsesc
        if not (os.path.exists('yunet.onnx') and os.path.getsize('yunet.onnx') > 100000):
            bb = requests.get('https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx', timeout=60).content
            if len(bb) > 100000: open('yunet.onnx', 'wb').write(bb)
        cv2.FaceDetectorYN.create('yunet.onnx', '', (320, 320), 0.6, 0.3, 5000); YU = 'yunet.onnx'
    except Exception as e: YU = None; print('YuNet indisponibil, folosesc Haar:', e)
    try:
        if not (os.path.exists('yolox_nano.onnx') and os.path.getsize('yolox_nano.onnx') > 1000000):
            bb = requests.get('https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_nano.onnx', timeout=90).content
            if len(bb) > 1000000: open('yolox_nano.onnx', 'wb').write(bb)
        PNET = cv2.dnn.readNetFromONNX('yolox_nano.onnx')
    except Exception as e: PNET = None; print('detector de oameni indisponibil:', e)
    print('detectoare: fete =', 'YuNet' if YU else 'Haar', '| oameni =', 'da' if PNET is not None else 'nu', flush=True)

# ---------------- facecam: dreptunghiul EXACT al camerei (overlay static peste joc) ----------------
def _runs_peaks(fr, lo, hi, thr, seed, k=8):
    """pozitiile (in [lo,hi)) cu fractie >= thr, grupate (o margine groasa = o singura candidata); cele mai bune k + cele mai apropiate 4 de fata"""
    grp = []; i = lo
    while i < hi:
        if fr[i] >= thr:
            j = i; best = i
            while j + 1 < hi and fr[j + 1] >= thr - 0.1: j += 1; best = j if fr[j] > fr[best] else best
            grp.append((float(fr[best]), best)); i = j + 1
        else: i += 1
    top = [p for _, p in sorted(grp, reverse=True)[:k]]; near = [p for _, p in sorted(grp, key=lambda g: abs(g[1] - seed))[:4]]
    return list(dict.fromkeys(top + near))
def find_cam(f, dur, w, h, ppl):
    """Gaseste camera (facecam) ca dreptunghi static: marginile ei raman la fel in tot clipul, jocul din jur se schimba.
    Pornim de la fata stabila (ppl[0]) si cautam in 4 directii liniile statice lungi; alegem dreptunghiul cu marginile cele mai continue.
    -> {x, y, w, h, conf} relativ la (w, h) sau None (atunci se foloseste taierea dupa fata)"""
    if not ppl or w / h < 1.3 or dur < 4: return None
    try:
        sw = 960; sh = int(h * sw / w) // 2 * 2; n = 10; step = max(1.5, (dur - 1) / (n + 1))
        raw = sp.run(['ffmpeg', '-v', 'error', '-ss', '0.5', '-i', f, '-vf', f'fps=1/{step:.3f},scale={sw}:{sh}:flags=area,format=gray', '-frames:v', str(n), '-f', 'rawvideo', '-'], capture_output=True, timeout=240).stdout
        fs = sw * sh; N = len(raw) // fs
        if N < 5: return None
        Fr = np.frombuffer(raw, np.uint8, N * fs).reshape(N, sh, sw)
        gx = np.empty((N, sh, sw), np.float32); gy = np.empty_like(gx)
        for i in range(N):
            b = cv2.GaussianBlur(Fr[i], (3, 3), 0); gx[i] = np.abs(cv2.Sobel(b, cv2.CV_32F, 1, 0, ksize=3)); gy[i] = np.abs(cv2.Sobel(b, cv2.CV_32F, 0, 1, ksize=3))
        k = max(1, N // 4); Ex = np.partition(gx, k, axis=0)[k]; Ey = np.partition(gy, k, axis=0)[k]; del gx, gy   # muchie PERSISTENTA: tare in >=75% din cadre
        Bx = cv2.dilate((Ex > 28).astype(np.uint8), np.ones((1, 3), np.uint8)).astype(np.float32); By = cv2.dilate((Ey > 28).astype(np.uint8), np.ones((3, 1), np.uint8)).astype(np.float32)
        p = ppl[0]; fx = p['cx'] * sw; fy = p['cy'] * sh; fw = max(8.0, p['fw'] * sw); fh = max(8.0, p['fh'] * sh)
        ya, yb = int(max(0, fy - 0.75 * fh)), int(min(sh, fy + 0.75 * fh)); xa, xb = int(max(0, fx - 0.75 * fw)), int(min(sw, fx + 0.75 * fw))
        if yb - ya < 4 or xb - xa < 4: return None
        colp = Bx[ya:yb].mean(0); rowp = By[:, xa:xb].mean(1)
        L = _runs_peaks(colp, 2, int(fx - 0.6 * fw), 0.55, fx) + [0]; Rr = _runs_peaks(colp, int(fx + 0.6 * fw), sw - 2, 0.55, fx) + [sw]
        T = _runs_peaks(rowp, 2, int(fy - 0.6 * fh), 0.55, fy) + [0]; Bt = _runs_peaks(rowp, int(fy + 0.6 * fh), sh - 2, 0.55, fy) + [sh]
        def fl(x, y0, y1): return float(Bx[y0:y1, min(sw - 1, x)].mean()) if y1 > y0 else 0.0
        def fh_(y, x0, x1): return float(By[min(sh - 1, y), x0:x1].mean()) if x1 > x0 else 0.0
        best = None
        for x0 in L:
            for x1 in Rr:
                bw = x1 - x0
                if not (0.10 * sw <= bw <= 0.50 * sw) or not (fw / bw >= 0.16 and fw / bw <= 0.75): continue   # fata trebuie sa umple o parte rezonabila din camera (altfel e un cadru mare de layout, nu camera)
                for y0 in T:
                    for y1 in Bt:
                        bh = y1 - y0
                        if not (0.10 * sh <= bh <= 0.60 * sh) or not (0.55 <= bw / bh <= 2.6) or fh / bh < 0.16 or bw * bh > 0.30 * sw * sh: continue
                        if not (x0 < fx - fw / 2 and fx + fw / 2 < x1 and y0 < fy - fh / 2 and fy + fh / 2 < y1): continue
                        s = []
                        if x0 > 1: s.append(fl(x0, y0, y1))
                        if x1 < sw - 1: s.append(fl(x1, y0, y1))
                        if y0 > 1: s.append(fh_(y0, x0, x1))
                        if y1 < sh - 1: s.append(fh_(y1, x0, x1))
                        if len(s) < 2 or min(s) < 0.4: continue
                        sc = float(np.mean(s)) + 0.10 * min(0.45, fw / bw) / 0.45 - 0.06 * abs((fx - (x0 + x1) / 2) / bw)   # preferam dreptunghiul STRANS in jurul fetei, nu pe cel mare
                        if best is None or sc > best[0]: best = (sc, x0, y0, x1, y1, float(np.mean(s)))
        if best is None or best[5] < 0.6: return None
        _, x0, y0, x1, y1, cf = best
        def inn(pos, prof, d, lim):   # cadru decorativ gros: coboram la linia cea mai din interior (max 6 px)
            for dd in range(4, 1, -1):
                q = pos + d * dd
                if 0 <= q < lim and prof(q) >= 0.85: return q
            return pos
        if x0 > 1: x0 = inn(x0, lambda q: fl(q, y0, y1), 1, sw)
        if x1 < sw - 1: x1 = inn(x1, lambda q: fl(q, y0, y1), -1, sw)
        if y0 > 1: y0 = inn(y0, lambda q: fh_(q, x0, x1), 1, sh)
        if y1 < sh - 1: y1 = inn(y1, lambda q: fh_(q, x0, x1), -1, sh)
        m = 2   # 2 px (la 960) in interior: nicio urma de joc la margine
        x0 = x0 + (m if x0 > 1 else 0); x1 = x1 - (m if x1 < sw - 1 else 0); y0 = y0 + (m if y0 > 1 else 0); y1 = y1 - (m if y1 < sh - 1 else 0)
        return {'x': round(x0 / sw, 4), 'y': round(y0 / sh, 4), 'w': round((x1 - x0) / sw, 4), 'h': round((y1 - y0) / sh, 4), 'conf': round(cf, 2)}
    except Exception as e:
        print('find_cam esuat:', repr(e)[:120], flush=True); return None

# ---------------- Reactie: continutul (reactia) si momentele cand omul de la camera vorbeste (continutul sta pe loc) ----------------
_FOLD = str.maketrans({'ă': 'a', 'â': 'a', 'î': 'i', 'ș': 's', 'ş': 's', 'ț': 't', 'ţ': 't'})
def fold(x): return re.sub(r'[^a-z]', '', x.lower().translate(_FOLD))
REFW = {'uite', 'uitati', 'vezi', 'vedeti', 'asta', 'aia', 'aceea', 'acolo', 'clipul', 'clip', 'video', 'videoclipul', 'filmul', 'filmuletul', 'tipa', 'tipul', 'doamna', 'domnul', 'femeia', 'barbatul', 'zice', 'zis', 'spus', 'spune', 'zicea', 'imaginea', 'poza', 'ecranul'}

def react_scan(f, w, h, cam, ppl):
    """Scaneaza clipul (4 cadre/s, mic) si gaseste: (1) dreptunghiul continutului aratat (zona care se misca, in afara camerei) si (2) pentru fiecare moment daca continutul ruleaza sau sta pe loc.
    -> {'rect': {x,y,w,h} relativ | None, 'fps': 4, 'play': [bool,...]} sau None daca nu se poate analiza"""
    if w / h < 1.3: return None
    try:
        sw = 320; sh = int(h * sw / w) // 2 * 2; R = 4
        raw = sp.run(['ffmpeg', '-v', 'error', '-i', f, '-vf', f'fps={R},scale={sw}:{sh}:flags=area,format=gray', '-f', 'rawvideo', '-'], capture_output=True, timeout=300).stdout
        fs = sw * sh; N = len(raw) // fs
        if N < 12: return None
        Fr = np.frombuffer(raw, np.uint8, N * fs).reshape(N, sh, sw).astype(np.int16)
        M = (np.abs(Fr[1:] - Fr[:-1]) > 12); del Fr
        live = np.ones((sh, sw), bool)
        if cam:   # camera exclusa (cu 2% margine): ce se misca acolo e omul, nu continutul
            x0 = int(max(0, (cam['x'] - 0.02) * sw)); x1 = int(min(sw, (cam['x'] + cam['w'] + 0.02) * sw)); y0 = int(max(0, (cam['y'] - 0.02) * sh)); y1 = int(min(sh, (cam['y'] + cam['h'] + 0.02) * sh))
            live[y0:y1, x0:x1] = False
        if live.sum() < 0.2 * sw * sh: return None
        M &= live[None]
        c = M.reshape(len(M), -1).sum(1) / float(live.sum())     # fractia de pixeli care s-au schimbat, pe cadru
        if np.percentile(c, 90) < 0.012: return {'rect': None, 'fps': R, 'play': [True] * (N)}
        play = c > max(0.02, 0.2 * np.percentile(c, 90))
        if play.sum() < 6: return {'rect': None, 'fps': R, 'play': [True] * N}
        A = M[play].mean(0) > 0.30
        k = max(3, int(sw * 0.07)) | 1
        A = cv2.copyMakeBorder(A.astype(np.uint8), k, k, k, k, cv2.BORDER_CONSTANT, value=0)   # cu margine goala: inchiderea nu mai intinde continutul pana la marginea cadrului
        A = cv2.morphologyEx(A, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (k, k)))
        A = cv2.morphologyEx(A, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))[k:-k, k:-k]
        n, lab, st, _ = cv2.connectedComponentsWithStats(A, connectivity=8)
        rect = None
        if n > 1:
            i = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])); x, y, bw, bh = [int(v) for v in st[i, :4]]
            if bw * bh >= 0.10 * sw * sh and bw >= 0.18 * sw and bh >= 0.25 * sh:
                rect = {'x': round(x / sw, 4), 'y': round(y / sh, 4), 'w': round(bw / sw, 4), 'h': round(bh / sh, 4)}
        if rect is None: return {'rect': None, 'fps': R, 'play': [True] * N}
        x0 = int(rect['x'] * sw); y0 = int(rect['y'] * sh); x1 = x0 + max(1, int(rect['w'] * sw)); y1 = y0 + max(1, int(rect['h'] * sh))
        pf = M[:, y0:y1, x0:x1].reshape(len(M), -1).mean(1); base = np.percentile(pf, 85); thr = max(0.004, 0.18 * base)
        pl = pf >= thr
        pl = np.array([np.median(pl[max(0, i - 1):i + 2]) > 0.5 for i in range(len(pl))])   # netezire: un cadru izolat nu conteaza
        return {'rect': rect, 'fps': R, 'play': [bool(v) for v in pl] + [bool(pl[-1])], 'base': round(float(base), 4)}
    except Exception as e:
        print('react_scan esuat:', repr(e)[:120], flush=True); return None

def react_segs(scan, words, a, b):
    """[a,b] (timp master) -> segmente alternante {a,b,m:'stack'|'full', pop:[[a,b]]}. 'full' = continutul sta pe loc >=1.2 s SI se vorbeste (omul de la camera);
    'pop' = pe acel segment, momentele in care spune ceva de referinta (uite, asta, clipul...) -> clipul apare jos ca pop-out."""
    if not scan or not scan.get('rect'): return []
    R = scan['fps']; pl = scan['play']; n = len(pl)
    runs = []; i = 0
    while i < n:
        j = i
        while j + 1 < n and pl[j + 1] == pl[i]: j += 1
        runs.append([i / R, (j + 1) / R, pl[i]]); i = j + 1
    st = [r for r in runs if (not r[2]) and r[1] - r[0] >= 1.2]    # pauze reale
    ws = [x for x in words if not (len(x[0]) < 1)]
    full = []
    for r in st:
        t0 = max(a, r[0] + 0.1); t1 = min(b, r[1] - 0.05)
        if t1 - t0 < 1.2: continue
        nw = sum(1 for x in ws if x[1] >= t0 - 0.1 and x[2] <= t1 + 0.2)
        if nw < 3: continue          # liniste: nu e omul care vorbeste
        full.append([t0, t1])
    mg = []
    for s in full:     # pauze apropiate (< 0.7 s) se unesc
        if mg and s[0] - mg[-1][1] < 0.7: mg[-1][1] = s[1]
        else: mg.append(list(s))
    out = []; t = a
    for s in mg:
        if s[0] - t >= 1.0: out.append({'a': round(t, 2), 'b': round(s[0], 2), 'm': 'stack', 'pop': []}); t0 = s[0]
        else: t0 = t     # golul dintre doua full-uri e prea mic: full-ul se lipeste de cel de dinainte
        out.append({'a': round(t0, 2), 'b': round(s[1], 2), 'm': 'full', 'pop': []}); t = s[1]
    if not out: return []
    if b - t >= 1.0: out.append({'a': round(t, 2), 'b': round(b, 2), 'm': 'stack', 'pop': []})
    else: out[-1]['b'] = round(b, 2)
    for sg in out:
        if sg['m'] != 'full': continue
        sg['pa'] = [[round(sg['a'] + 0.5, 2), sg['b']]] if sg['b'] - sg['a'] >= 1.8 else []   # „mereu": clipul ramane jos pe tot segmentul
        sp_ = []
        for x in ws:
            if sg['a'] <= x[1] <= sg['b'] and fold(x[0]) in REFW:
                p0 = max(sg['a'] + 0.2, x[1] - 0.3); p1 = min(sg['b'], x[1] + 2.4)
                if sp_ and p0 <= sp_[-1][1] + 0.4: sp_[-1][1] = max(sp_[-1][1], p1)
                else: sp_.append([p0, p1])
        sg['pop'] = [[round(p0, 2), round(p1, 2)] for p0, p1 in sp_ if p1 - p0 >= 1.2]
    return out
