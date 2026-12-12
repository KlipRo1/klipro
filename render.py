# KLIPRO - randare: un clip = un singur ffmpeg (taiere + cadrare + subtitrari + B-roll + loudnorm), QC, miniatura.
# Folosit de `generate` (clipuri automate) si de `render` (clipul din editor).
import os, re, json, time, numpy as np, subprocess as sp
from common import OW, OH, OUT, Fatal
from vision import two_crops, xf2, xexpr
from subs import ass

QUAL = {  # calitate: toate 1080x1920; difera doar compresia si viteza
    'rapid': ['-preset', 'veryfast', '-crf', '21', '-maxrate', '8M', '-bufsize', '16M'],
    'inalt': ['-preset', 'veryfast', '-crf', '19', '-maxrate', '9M', '-bufsize', '18M'],
    'maxim': ['-preset', 'fast', '-crf', '17', '-maxrate', '12M', '-bufsize', '24M'],
}
BASE = {'blur': True, 'fx': True, 'subs': True, 'hook': True, 'kw': True, 'olw': 'norm', 'olc': '#000000', 'dy': 0, 'pop': True}

def norm_style(st):
    """stilul din UI (cap, color, wpl 'auto' ...) -> stilul folosit la randare"""
    s = {**BASE, **(st or {})}
    s['wpl'] = 0 if str(s.get('wpl', 'auto')) in ('auto', '0', 'None', '') else int(s['wpl'])
    return s

def chain(i, sb, lab, w, h, cw, X, S):
    """filtrele unei scene: crop (plin), wide (tot cadrul + blur) sau two (split sus/jos)"""
    tr = f"movie=seg{i}.mp4:seek_point={max(0, sb['a'] - 0.5):.3f}:streams=dv[m{lab}];[m{lab}]trim=start={sb['a']:.4f}:end={sb['b']:.4f},setpts=PTS-STARTPTS,"
    mode, par = sb['mode']
    if mode == 'two':
        c = two_crops(par, w, h)
        return tr + f"split=2[{lab}p][{lab}q];[{lab}p]crop={c[0][0]}:{c[0][1]}:'{X[0]}':{c[0][3]},scale={OW}:{OH // 2}:flags=lanczos[{lab}t];[{lab}q]crop={c[1][0]}:{c[1][1]}:'{X[1]}':{c[1][3]},scale={OW}:{OH // 2}:flags=lanczos[{lab}b];[{lab}t][{lab}b]vstack=inputs=2,setsar=1[{lab}];"
    if mode == 'wide':
        if S.get('blur', True):
            return tr + f"split=2[{lab}p][{lab}q];[{lab}p]scale=108:192:force_original_aspect_ratio=increase,crop=108:192,boxblur=6:2,scale={OW}:{OH}:flags=bicubic[{lab}g];[{lab}q]scale={OW}:-2:flags=lanczos[{lab}f];[{lab}g][{lab}f]overlay=(W-w)/2:(H-h)/2,setsar=1[{lab}];"
        return tr + f"scale={OW}:-2:flags=lanczos,pad={OW}:{OH}:0:(oh-ih)/2:color=black,setsar=1[{lab}];"
    return tr + f"crop={cw}:{h}:'{X}':0,scale={OW}:{OH}:flags=lanczos,setsar=1[{lab}];"

def fgraph(i, a, b, subs, w, h, cw, Xf, S, lvl=0):
    p = f"movie=seg{i}.mp4:seek_point={max(0, a - 0.5):.3f}:streams=da[ma];[ma]atrim=start={a:.4f}:end={b:.4f},asetpts=PTS-STARTPTS,afade=t=in:d=0.01,afade=t=out:st={b - a - 0.01:.4f}:d=0.01[a0];"
    m = len(subs)
    for j, sb in enumerate(subs):
        p += chain(i, sb, 'v0' if m == 1 else f'u{j}', w, h, cw, Xf(sb) if sb['mode'][0] in ('one', 'two') else None, S)
    if m > 1: p += ''.join(f'[u{j}]' for j in range(m)) + f'concat=n={m}:v=1:a=0[v0];'
    p += '[v0][a0]concat=n=1:v=1:a=1[vc][ac0];[ac0]' + ('loudnorm=I=-14:TP=-1.5:LRA=9,' if lvl == 0 else '') + 'aresample=48000[ac];'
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
        if au:
            r = sp.run(['ffmpeg', '-v', 'info', '-i', f, '-vn', '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True).stderr
            m = re.search(r'mean_volume:\s*(-?[\d.]+) dB', r)
            if m and float(m.group(1)) < -45: bad.append(f'audio aproape mut ({m.group(1)} dB)')
        r = sp.run(['ffmpeg', '-v', 'info', '-i', f, '-an', '-vf', 'scale=108:-2,blackdetect=d=1.0:pix_th=0.10', '-f', 'null', '-'], capture_output=True, text=True).stderr
        bl = [float(x) for x in re.findall(r'black_duration:([\d.]+)', r)]
        if bl and max(bl) >= 1.0: warn.append(f'cadre negre {max(bl):.1f}s')
    except Exception as e: warn.append(f'qc indisponibil: {e}')
    return bad, warn

def build_clip(n, spec, src, pr, threads, quality='inalt', brolls=None, out=OUT):
    """pregateste comanda ffmpeg pentru un clip. spec = {a,b,scenes,words,hook,keys,style,broll}; src = fisierul sursa (segment sau master);
    pr = (w,h,fps,dur). Nu ruleaza nimic; intoarce dict-ul `bt` cu comanda. Nu foloseste variabile globale (poate rula in paralel)."""
    S = norm_style(spec.get('style')); w, h, fps, dur = pr; cw = min(w, int(h * 9 / 16) // 2 * 2)
    if os.path.lexists(f'seg{n}.mp4') and os.path.abspath(f'seg{n}.mp4') != os.path.abspath(src): os.remove(f'seg{n}.mp4')
    if not os.path.exists(f'seg{n}.mp4'): os.symlink(os.path.abspath(src), f'seg{n}.mp4')
    sn = lambda t: round(t * fps) / fps
    a = sn(max(0.0, float(spec['a']))); b = sn(min(dur, float(spec['b']))); D = b - a
    if D < 3: raise RuntimeError('clip prea scurt')
    sc = sorted(spec.get('scenes') or [{'a': 0, 'b': dur, 'mode': 'crop'}], key=lambda s: s['a'])
    bounds = sorted({a, b, *[sn(s['a']) for s in sc if a + 0.3 < s['a'] < b - 0.3]}); subs = []; TW = {}; TXS = {}
    for x, y in zip(bounds, bounds[1:]):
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
    if not subs: subs = [{'a': a, 'b': b, 'mode': ('one', None)}]
    def Xf(sb):
        if sb['mode'][0] == 'two': return xf2(TW, sb, w, h)
        P_ = [(tt, x) for tt, x in TXS.get(sb['mode'][1], []) if sb['a'] - 0.5 <= tt <= sb['b'] + 0.5]
        if not P_: return f'{(w - cw) / 2:.1f}'
        if len(P_) == 1: return f'{P_[0][1]:.1f}'
        pts = [(max(0.0, tt - sb['a']), float(y)) for tt, y in P_]
        return xexpr(pts, f'{pts[0][1]:.1f}')
    words = [x for x in spec.get('words', []) if a - 0.15 <= x[1] and x[2] <= b + 0.2]
    CW = [(u, max(0.0, s - a), min(D, e - a)) for u, s, e in words]; CW = [(u, s, e if e > s else s + 0.2) for u, s, e in CW]
    splits = [(sb['a'] - a, sb['b'] - a) for sb in subs if sb['mode'][0] == 'two']
    hook = (spec.get('hook') or '').strip(); S['hook'] = bool(hook) and S.get('hook', True)
    open(f'c{n}.ass', 'w').write(ass({'hook': hook, 'keys': spec.get('keys', [])}, CW, D, splits, S))
    ins = []; extra = ''; nb = 0; last = 'vb0'
    for k, bi in enumerate(spec.get('broll', [])):
        ra = max(0.0, float(bi['a']) - a); rb = min(D, float(bi['b']) - a); fn = (brolls or {}).get(k)
        if rb - ra < 0.5 or not fn: continue
        nb += 1; ins += ['-i', fn]
        extra += f"[{nb}:v]fps=30,trim=duration={rb - ra:.3f},setpts=PTS-STARTPTS+{ra:.3f}/TB,scale={OW}:{OH}:force_original_aspect_ratio=increase,crop={OW}:{OH},setsar=1[bk{nb}];[{last}][bk{nb}]overlay=enable='between(t,{ra:.3f},{rb:.3f})':eof_action=pass[vb{nb}];"; last = f'vb{nb}'
    def mk(lvl):
        """lvl 0 = complet | 1 = filtre simple (fara eq/unsharp/loudnorm, 2 fire) | 2 = ca 1, dar fara scene multiple/B-roll/subtitrari arse (ultima sansa)"""
        sbs = subs if lvl < 2 else [{'a': a, 'b': b, 'mode': subs[0]['mode'] if subs[0]['mode'][0] != 'two' else ('wide', None)}]
        fg = fgraph(n, a, b, sbs, w, h, cw, Xf, S, min(lvl, 1))
        lv = last if lvl < 2 else 'vb0'
        fg += '[vb0];' + (extra if lvl < 2 else '') + '[' + lv + ']' + (f'ass=c{n}.ass:fontsdir=fonts' if lvl < 2 else 'null') + '[vo]'
        open(f'fg{n}.txt', 'w').write(fg)
        q = QUAL.get(quality, QUAL['inalt']) if lvl == 0 else QUAL['rapid']
        return ['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'anullsrc=d=0.1', *(ins if lvl < 2 else []), '-filter_complex_script', f'fg{n}.txt', '-map', '[vo]', '-map', '[ac]', '-c:v', 'libx264', *q,
                '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-threads', str(threads if lvl == 0 else 2), '-movflags', '+faststart', '-c:a', 'aac', '-b:a', '160k', f'{out}/clip{n + 1}.mp4']
    return {'n': n, 'D': D, 'h': h, 'cmd': mk(0), 'mk': mk, 'hook': hook, 'out': out}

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
                return True, '', warn, round(time.time() - t)
        print(f'clip {n + 1}: încercarea {lvl + 1} a picat ({why[:90]}), {"reîncerc cu setări mai simple" if lvl < 2 else "renunț"}', flush=True)
        for z in (f, f'{o}/thumb{n + 1}.jpg'):
            try: os.remove(z)
            except OSError: pass
    return False, why, [], round(time.time() - t)
