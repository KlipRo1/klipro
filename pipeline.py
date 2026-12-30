# KLIPRO - motorul. Moduri (campul "mode" din jobs/<id>.json):
#   generate : link YouTube -> AI alege momentele -> taie + randeaza clipuri finale 1080x1920, toate intr-o singura rulare, publicate pe masura ce sunt gata
#   render   : randeaza DOAR clipul trimis din editor (sursa = master.mp4 din stocare)
# Module: common (job/progres/YouTube) | ai (AI-urile) | moments (transcriere + alegere) | vision (fete/scene/camera/continut) | subs (ASS, stil custom) | render (ffmpeg) | store (git)
import os, sys, json, glob, time, shutil, traceback, threading, requests, numpy as np, subprocess as sp
from concurrent.futures import ThreadPoolExecutor
from common import *
import ai, moments, vision, render as R
from subs import get_fonts

PUBL = threading.Lock(); NPUB = [0]
def publish(*dirs):
    """scrie directoarele (fiecare cu dest.txt + kind.txt) in stocare, intr-un singur commit; 3 incercari (store.py mai face 10 in plus)"""
    with PUBL:
        for t in range(3):
            r = sp.run(['python3', 'store.py', 'pubmany', *dirs], capture_output=True, text=True)
            print((r.stdout + r.stderr)[-240:].strip(), flush=True)
            if r.returncode == 0: NPUB[0] += 1; return
            if r.returncode == 3: raise Fatal('full', 'stocarea GitHub e plină sau fișierul e prea mare')
            time.sleep(5 * (t + 1))
    raise Fatal('store', 'nu am putut scrie în stocare')
def unit(d, dest, kind): os.makedirs(d, exist_ok=True); open(d + '/dest.txt', 'w').write(dest); open(d + '/kind.txt', 'w').write(kind)

# ======================= pregatirea unui moment =======================
def pexels(q):
    if not C.get('pexels'): return []
    try:
        r = requests.get('https://api.pexels.com/videos/search', headers={'Authorization': C['pexels']}, params={'query': q, 'per_page': 6, 'orientation': 'portrait', 'size': 'medium'}, timeout=25)
        out = []
        for v in r.json().get('videos', []):
            fl = [f for f in v.get('video_files', []) if f.get('file_type') == 'video/mp4' and f.get('width') and 540 <= f['width'] <= 1080]
            if not fl: continue
            f = min(fl, key=lambda f: abs(f['width'] - 720)); out.append({'id': v['id'], 'th': v.get('image', ''), 'url': f['link'], 'd': v.get('duration', 0)})
            if len(out) >= 4: break
        return out
    except Exception as e: print('pexels', q, repr(e)[:80], flush=True); return []
def fa_of(S_):
    fr = [sorted(x, key=lambda q: q[0])[:2] for x in S_ if len(x) >= 2]
    if len(fr) < max(2, 0.2 * len(S_)): return None
    return [[float(np.mean([x[k][i] for x in fr])) for i in range(4)] for k in (0, 1)]
def thin(pts, step=0.5):
    out = []; last = -9
    for t, v in pts:
        if t - last >= step: out.append([round(t, 2), round(v, 4)]); last = t
    return out
def smooth(v, k=5):
    v = np.array(v, float)
    return np.convolve(np.pad(v, k // 2, mode='edge'), np.ones(k) / k, mode='valid') if len(v) >= 3 else v
def tidy_scenes(scs, min_len=1.3):
    """regizorul „Auto": scenele prea scurte (clipirea detectorului) se lipesc de vecina mai lunga, apoi scenele vecine cu acelasi cadru se unesc (fara taieturi inutile)"""
    sc = [dict(x) for x in scs]
    def absorb(i, j):
        a_, b_ = sc[i], sc[j]; lo, hi = (a_, b_) if a_['a'] < b_['a'] else (b_, a_)
        keep = b_ if (b_['b'] - b_['a']) >= (a_['b'] - a_['a']) else a_
        m = dict(keep); m['a'] = lo['a']; m['b'] = hi['b']; m['tr'] = sorted((lo.get('tr') or []) + (hi.get('tr') or [])) if keep.get('tr') is not None else []
        return m
    ch = True
    while ch and len(sc) > 1:
        ch = False
        for i, x in enumerate(sc):
            if x['b'] - x['a'] < min_len:
                j = i - 1 if i > 0 and (i == len(sc) - 1 or (sc[i - 1]['b'] - sc[i - 1]['a']) >= (sc[i + 1]['b'] - sc[i + 1]['a'])) else i + 1
                m = absorb(i, j); lo = min(i, j); sc[lo:lo + 2] = [m]; ch = True; break
    out = []
    for x in sc:
        if out and out[-1]['mode'] == x['mode'] and x['mode'] != 'split' and out[-1].get('spk') == x.get('spk'):
            p = out[-1]; p['b'] = x['b']; p['tr'] = (p.get('tr') or []) + (x.get('tr') or []); p['cx'] = round(float(np.median([v for _, v in p['tr']])), 4) if p['tr'] else p.get('cx', 0.5)
        else: out.append(x)
    for x in out: x['tr'] = thin(sorted(x.get('tr') or []))
    return out
def person_tr(smp, a0, p, w, x, y):
    """traiectoria x (relativ) a unei persoane stabile in [x,y]: fata cea mai apropiata de pozitia ei, netezita"""
    tr = []
    for j, fl in enumerate(smp):
        t_ = a0 + j / 3
        if not (x - 0.3 <= t_ < y + 0.3) or not fl: continue
        q = min(fl, key=lambda z: abs(z[0] - p['cx'] * w))
        if abs(q[0] - p['cx'] * w) < 0.12 * w: tr.append((t_, q[0] / w))
    if len(tr) >= 3: v = smooth([v for _, v in tr], 5); tr = [(t, float(u)) for (t, _), u in zip(tr, v)]
    return thin(tr)
def apply_speaker(scenes, sp_, smp, a0, w, h):
    """scenele cu 2 oameni departati (cadru larg / split) -> cat timp vorbeste clar unul singur, cadru 9:16 pe el (taietura la schimbarea vorbitorului); cand vorbesc amandoi / neclar, ramane cadrul larg sau split"""
    segs = sp_['segs']; who = sp_['who']; out = []; used = 0
    for sc in scenes:
        if sc['mode'] not in ('wide', 'split') or sc.get('n', 0) != 2: out.append(sc); continue
        for sg in segs:
            x = max(sc['a'], sg['a']); y = min(sc['b'], sg['b'])
            if y - x < 0.3: continue
            n_ = dict(sc); n_['a'] = round(x, 2); n_['b'] = round(y, 2)
            if sg['spk'] is not None:
                p = who[sg['spk']]; tr = person_tr(smp, a0, p, w, x, y); n_.update({'mode': 'crop', 'spk': sg['spk'], 'cx': round(p['cx'], 4), 'tr': tr, 'fa': None, 'tr2': None}); used += 1
            out.append(n_)
    return out, used
MODELS = [False]
def prepare_clip(idea, words, out, pid, seg):
    """un moment -> master.mp4 (sursa pentru randari) + proxy.mp4 (editor) + scene/oameni + prep.json. `words` = cuvintele (absolute) din jurul momentului"""
    s0 = max(0.0, idea['start'] - 6); e0 = idea['end'] + 6; os.makedirs(out, exist_ok=True)
    if not os.path.exists(f'{seg}.mp4'): dl_segment(s0, e0, seg)
    w, h, fps, dur = probe(f'{seg}.mp4'); cw = min(w, int(h * 9 / 16) // 2 * 2); ph = min(540, h) // 2 * 2
    r = sp.run(['ffmpeg', '-y', '-v', 'error', '-i', f'{seg}.mp4', '-filter_complex', f'[0:v]split=2[a][b];[b]scale=-2:{ph}[p]',
                '-map', '[a]', '-map', '0:a?', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-maxrate', '7M', '-bufsize', '14M', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', f'{out}/master.mp4',
                '-map', '[p]', '-map', '0:a?', '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '29', '-g', '15', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '80k', '-movflags', '+faststart', f'{out}/proxy.mp4'], capture_output=True, text=True)
    if r.returncode: raise Fatal('render', 'master/proxy: ' + r.stderr[-200:])
    if not MODELS[0]: vision.load_models(); MODELS[0] = True
    f = f'{out}/master.mp4'; layout = J.get('layout', 'auto'); a0 = 0.0; b0 = dur
    with ThreadPoolExecutor(2) as ex_: fsh_ = ex_.submit(vision.shots, f, a0, b0 - a0); smp = vision.faces_for(f, a0, b0 - a0, w, h); sh_ = fsh_.result()
    cuts = [x for x in sh_ if x - a0 >= 0.6 and b0 - x >= 0.6]; ed = [a0]
    for x in cuts:
        if x - ed[-1] >= 0.6: ed.append(x)
    ed.append(b0); ed2 = []
    for x, y in zip(ed, ed[1:]): ed2 += [x] + [z for z in vision.runs(smp, a0, x, y) if z - x >= 0.6 and y - z >= 0.6]
    ed = ed2 + [b0]; scenes = []; lay = J.get('lay') if J.get('lay') in ('react', 'note') else 'auto'; ppl = vision.people(smp, a0, w, h); fa_g = fa_of(smp)
    T_c = time.time(); cam = vision.find_cam(f, dur, w, h, ppl); print('camera exactă:', cam if cam else 'negăsită (stilul Reacție taie după față)', f'[{time.time() - T_c:.1f}s]', flush=True)
    for x, y in zip(ed, ed[1:]):
        S_ = [smp[j] for j in range(len(smp)) if x <= a0 + j / 3 < y]; md = vision.decide(S_, w, h, cw, layout)
        mode = {'one': 'crop', 'wide': 'wide', 'two': 'split'}.get(md[0], 'crop')
        if mode == 'crop' and md[1] in (None, 'multi') and smp and w / h >= 1.3:
            wf = [max(q[4] for q in s_) for s_ in S_ if s_]
            if not (len(wf) >= 0.4 * len(S_) and float(np.median(wf)) >= 0.09) and S_: mode = 'wide'
        if w / h < 1.3: mode = 'crop'
        tr = []; tr2 = [[], []]; fa = fa_of(S_)
        for j in range(len(smp)):
            t_ = a0 + j / 3
            if not (x - 0.3 <= t_ < y + 0.3) or not smp[j]: continue
            l_ = min(q[0] - q[2] / 2 for q in smp[j]); r_ = max(q[0] + q[2] / 2 for q in smp[j]); tr.append((t_, (l_ + r_) / 2 / w))
            if fa:
                for k in (0, 1):
                    q = min(smp[j], key=lambda z: abs(z[0] - fa[k][0]))
                    if abs(q[0] - fa[k][0]) < 0.25 * w: tr2[k].append((t_, q[0] / w))
        if tr: v = smooth([v for _, v in tr], 5); tr = [(t, float(u)) for (t, _), u in zip(tr, v)]
        for k in (0, 1):
            if len(tr2[k]) >= 3: v = smooth([v for _, v in tr2[k]], 7); tr2[k] = [(t, float(u)) for (t, _), u in zip(tr2[k], v)]
        cx0 = float(np.median([v for _, v in tr])) if tr else 0.5
        scenes.append({'a': round(x, 2), 'b': round(y, 2), 'mode': mode, 'n': int(np.median([len(q) for q in S_])) if S_ else 0, 'cx': round(cx0, 4), 'tr': thin(tr), 'fa': fa, 'tr2': [thin(tr2[0]), thin(tr2[1])] if fa else None})
        print(f'scena [{x:.1f}-{y:.1f}s] oameni={scenes[-1]["n"]} -> {mode}', flush=True)
    if lay == 'auto' and J.get('spk', True) and w / h >= 1.3 and len(ppl) >= 2 and any(x['mode'] in ('wide', 'split') and x.get('n') == 2 for x in scenes):
        T_s = time.time(); spk = vision.spk_segments(f, a0, b0, ppl, [[x[0], x[1] - s0, x[2] - s0] for x in words if idea['start'] - 8 <= x[1] <= idea['end'] + 8], w, h)
        if spk:
            scenes, nu = apply_speaker(scenes, spk, smp, a0, w, h); print('vorbitor:', [(z['a'], z['b'], z['spk']) for z in spk['segs']], f'| crop pe vorbitor in {nu} bucati, raport gura/liniste {spk["rel"]} [{time.time() - T_s:.1f}s]', flush=True)
        else: print('vorbitor: nesigur, raman cadrul larg / split', flush=True)
    scenes = tidy_scenes(scenes)
    for sc in scenes: sc['am'] = sc['mode']   # ce a decis „Auto"; editorul se intoarce aici cand alegi din nou Auto
    cnt = None; rsegs = []
    if lay == 'react' and cam:   # Reactie: continutul aratat + cand omul vorbeste (continutul sta pe loc) trecem pe el, plin
        T_r = time.time(); scan = vision.react_scan(f, w, h, cam, ppl); cnt = vision.avoid_cam(scan['rect'], cam, w, h) if scan else None
        rsegs = vision.react_segs(scan, [[x[0], x[1] - s0, x[2] - s0] for x in words if idea['start'] - 8 <= x[1] <= idea['end'] + 8], idea['start'] - s0, idea['end'] - s0)
        print('continut:', cnt if cnt else 'negăsit', '| pauze clip:', (scan or {}).get('frz'), '| segmente:', [(x['m'][0], x['a'], x['b'], len(x['pop'])) for x in rsegs], f'[{time.time() - T_r:.1f}s]', flush=True)
    print(f'stil clip: {lay} | oameni stabili: {len(ppl)}', flush=True)
    br = [{'at': round(b['at'] - s0, 1), 'q': b['q'], 'c': pexels(b['q'])} for b in idea.get('broll', [])]
    wl = [[x[0], round(x[1] - s0, 2), round(x[2] - s0, 2)] for x in words if idea['start'] - 8 <= x[1] <= idea['end'] + 8 and x[1] - s0 < dur + 1]
    prep = {'v': 2, 'pid': pid, 'aid': JOB, 'idea': idea, 'w': w, 'h': h, 'fps': fps, 'dur': round(dur, 2), 't0': round(s0, 2), 'cw': cw, 'a': round(idea['start'] - s0, 2), 'b': round(idea['end'] - s0, 2), 'words': wl, 'scenes': scenes, 'broll': br, 'src_h': h, 'lay': lay, 'ppl': ppl, 'fa': fa_g, 'cam': cam, 'cnt': cnt, 'rsegs': rsegs}
    st = {**R.BASE, **(J.get('style') or {}), 'hook': bool(J.get('hook', True)), 'subs': bool(J.get('subs', True)), 'blur': bool(J.get('blur', True)), 'fx': bool(J.get('fx', True))}
    prep['spec'] = {'unv': idea.get('unv'), 'hook': idea['hooks'][0], 'style': st, 'lay': lay, 'swap': bool(J.get('swap')), 'pz': 1, 'rs': bool(J.get('rs', True)), 'rp': J.get('rp') if J.get('rp') in ('auto', 'ref', 'off') else 'auto'}   # 'always' (vechi) = auto   # exact ce s-a randat; editorul porneste de aici
    json.dump(prep, open(out + '/prep.json', 'w'), ensure_ascii=False); unit(out, pid, 'prep')
    return prep
def react_warn(prep):
    if prep['spec'].get('lay') != 'react': return []
    cam = prep.get('cam')
    if not cam: return ['Reacție: camera nu a fost găsită; reglează în Editor > Stil']
    if not prep.get('cnt'): return ['Reacție: conținutul nu a fost delimitat; verifică încadrarea']
    return []
def spec_of(prep):
    i = prep['idea']
    return {'unv': prep['spec'].get('unv'), 'a': prep['a'], 'b': prep['b'], 'scenes': prep['scenes'], 'words': prep['words'], 'hook': prep['spec']['hook'], 'keys': i.get('keys', []), 'style': prep['spec']['style'], 'broll': [],
            'lay': prep['spec'].get('lay', 'auto'), 'swap': prep['spec'].get('swap', False), 'pz': prep['spec'].get('pz', 1), 'ppl': prep.get('ppl') or [], 'cam': prep.get('cam'), 'cnt': prep.get('cnt'), 'rsegs': prep.get('rsegs') or [], 'rs': prep['spec'].get('rs', True), 'rp': prep['spec'].get('rp', 'auto')}

# ======================= GENERATE =======================
def generate():
    N = max(1, int(J.get('n', 5))); LO = int(J.get('min', 30)); HI = int(J.get('max', 60)); rules = (J.get('rules') or '').strip(); quality = J.get('quality', 'inalt')
    get_fonts(); ai.quota_load()
    prog(3, 'Descarc audiul din YouTube'); T = time.time()
    def get_title():
        try: q = yt(['--skip-download', '--print', '%(title)s'], timeout=90); return q.stdout.strip().split('\n')[0][:140] if q.returncode == 0 else ''
        except Exception: return ''
    with ThreadPoolExecutor(1) as ex_t:
        ft = ex_t.submit(get_title); audio = dl_audio(); vtitle = ft.result()   # titlul se ia in paralel cu audio
    mark('descarcare_audio', T)
    prog(12, 'Transcriu în română'); T = time.time(); W, SG = moments.transcribe(audio); mark('transcriere', T)
    if not W: raise Fatal('groq', 'transcript gol')
    prog(38, 'AI alege cele mai bune momente'); T = time.time(); cands, who = moments.choose(W, SG, N, LO, HI, rules, audio if J.get('lay') == 'react' else None)
    if not cands: raise Fatal('ai', 'AI-ul nu a găsit momente potrivite')
    prog(48, 'Verific regulile și scriu descrierile'); cands = moments.finalize(cands, N, rules)
    if C.get('pexels') and who != 'local':
        for i, b in ai.broll_queries(cands).items():
            if i < len(cands): cands[i]['broll'] = [{'at': round(float(x['at']), 1), 'q': str(x['q'])[:40]} for x in b if isinstance(x, dict) and isinstance(x.get('at'), (int, float)) and x.get('q') and cands[i]['start'] <= x['at'] <= cands[i]['end']][:3]
    mark('selectie_ai', T); ai.quota_save()
    Wc = [w for w in W if not moments.is_fill(w[0])]; n = len(cands)
    for k, c in enumerate(cands): c['k'] = k; c['dur'] = round(c['end'] - c['start']); c.setdefault('broll', []); c['start'] = round(c['start'], 2); c['end'] = round(c['end'], 2); c['text'] = c.get('text', '')[:240]
    ncpu = os.cpu_count() or 2; WK = 2 if ncpu >= 4 else 1; TH = max(2, -(-ncpu // WK))
    ready = [0]; prepared = [0]; failed = []; T5 = time.time(); lk = threading.Lock()
    def step(txt): prog(40 + int(58 * (prepared[0] + ready[0]) / (2 * n)), txt, ready=ready[0], total=n)
    def pre(k):
        if k >= n: return
        try: dl_segment(max(0.0, cands[k]['start'] - 6), cands[k]['end'] + 6, f'seg{k}')
        except BaseException as e: print('descărcare anticipată eșuată', k, repr(e)[:80], flush=True)
    def finish(i, bt, pdir, cdir, prep, c):
        ok = False
        try:
            ok, why, warn, secs = R.encode_clip(bt); print(f'clip {i + 1}: {"ok" if ok else "EȘUAT " + why[:80]} în {secs}s', flush=True)
            if ok:
                meta = [{'file': f'clip{i + 1}.mp4', 'pid': prep['pid'], 'title': c['title'], 'hook': prep['spec']['hook'], 'desc': c.get('desc', ''), 'reason': c.get('why', ''), 'score': c['score'], 'dur': round(bt['D'], 1), 'src_h': bt['h'], 'qc': ([c['unv']] if c.get('unv') else []) + react_warn(prep) + warn, 'video': vtitle}]
                json.dump(meta, open(cdir + '/meta.json', 'w'), ensure_ascii=False); unit(cdir, f'{JOB}_c{i}', 'clips'); publish(pdir, cdir)
                with lk: ready[0] += 1
            else:
                publish(pdir)   # momentul ramane editabil manual
                with lk: failed.append({'title': c['title'], 'why': why[:200]})
        except Exception as e:
            print(f'clip {i + 1} nepublicat:', repr(e)[:160], flush=True)
            with lk: failed.append({'title': c['title'], 'why': str(e)[:200]})
        finally:
            shutil.rmtree(pdir, ignore_errors=True); shutil.rmtree(cdir, ignore_errors=True)
            for z in glob.glob(f'seg{i}.*') + glob.glob(f'low_seg{i}.*') + [f'c{i}.ass', f'fg{i}.txt']:
                try: os.remove(z)
                except OSError: pass
            step(f'Clipul {i + 1}/{n} gata' if ok else f'Clipul {i + 1}/{n} nu s-a putut randa')
    ex_enc = ThreadPoolExecutor(WK); ex_dl = ThreadPoolExecutor(1); nxt = ex_dl.submit(pre, 0); futs = []
    for i, c in enumerate(cands):
        if time.time() - T5 > 140 * 60: print('timp depășit, opresc generarea', flush=True); break
        nxt.result(); nxt = ex_dl.submit(pre, i + 1); step(f'Pregătesc clipul {i + 1}/{n}: {c["title"][:40]}')
        pdir = f'{OUT}/p{i}'; cdir = f'{OUT}/c{i}'; os.makedirs(cdir, exist_ok=True)
        try:
            prep = prepare_clip(c, Wc, pdir, f'{JOB}_{i}', f'seg{i}'); prepared[0] += 1
            spec = spec_of(prep)
            bt = R.build_clip(i, spec, f'seg{i}.mp4', (prep['w'], prep['h'], prep['fps'], prep['dur']), TH, quality, None, out=cdir)
            futs.append(ex_enc.submit(finish, i, bt, pdir, cdir, prep, c))
        except Exception as e:
            print(f'clip {i + 1} nu s-a pregătit:', repr(e)[:200], flush=True); failed.append({'title': c['title'], 'why': str(e)[:200]})
            if isinstance(e, Fatal) and e.code in ('cookies', 'download', 'unavail', 'live', 'full') and not prepared[0] and not failed[:-1]: raise   # primul clip pica din cauza YouTube/stocare: oprim si anuntam clar (workflow-ul reia singur la cookies/download)
            shutil.rmtree(pdir, ignore_errors=True); shutil.rmtree(cdir, ignore_errors=True)
    for f in futs: f.result()
    ex_enc.shutdown(); ex_dl.shutdown(wait=False); mark('clipuri', T5)
    if not ready[0]:
        if any('stocarea' in x['why'] for x in failed): raise Fatal('full', failed[0]['why'])
        raise Fatal('render', '; '.join(x['why'] for x in failed)[:240] or 'nu s-a putut randa niciun clip')
    return {'n': ready[0], 'failed': failed, 'video': vtitle, 'workers': WK, 'cpu': ncpu}

# ======================= RENDER (clipul din editor) =======================
def render_mode():
    items = J.get('items') or [{'pid': J['pid'], 'spec': J['spec']}]; NI = len(items); quality = J.get('quality', 'inalt')
    ncpu = os.cpu_count() or 2; WK = 1 if NI == 1 else (2 if ncpu >= 4 else 1); TH = max(2, -(-ncpu // WK)); get_fonts()
    hd = {'Authorization': 'Bearer ' + TOK, 'Accept': 'application/vnd.github.raw+json'}
    prog(6, 'Iau sursa clipului'); T = time.time(); pids = sorted({it['pid'] for it in items}); MF = {}; PR = {}
    def dl(pid):
        fn = f'master_{pids.index(pid)}.mp4'; last = 0
        for t in range(3):
            try:
                r = requests.get(f'https://api.github.com/repos/{OWNER}/klipro-storage/contents/{pid}/master.mp4?ref=clips', headers=hd, stream=True, timeout=(15, 120)); last = r.status_code
                if r.status_code == 404: break
                if r.status_code != 200: time.sleep(2 + 3 * t); continue
                with open(fn, 'wb') as fo:
                    for ch in r.iter_content(1 << 20): fo.write(ch)
                return pid, fn, 200
            except Exception as e: last = repr(e)[:60]; time.sleep(2 + 3 * t)
        return pid, None, last
    with ThreadPoolExecutor(4) as ex:
        for pid, fn, st in ex.map(dl, pids):
            if fn: MF[pid] = fn; PR[pid] = probe(fn)
            else: print(f'sursa {pid} lipsa ({st})', flush=True)
    mark('sursa', T)
    def dlb(a):
        n, k, url = a; fn = f'b{n}_{k}.mp4'
        try:
            rr = requests.get(url, timeout=(10, 40), stream=True); assert rr.status_code == 200
            with open(fn, 'wb') as fo:
                for ch in rr.iter_content(1 << 20): fo.write(ch)
            assert 20000 < os.path.getsize(fn) < 60 * 1024 * 1024
            return (n, k), fn
        except Exception as e: print('b-roll', n, k, 'nu s-a putut lua:', repr(e)[:80], flush=True); return (n, k), None
    want = [(n, k, bi['url']) for n, it in enumerate(items) for k, bi in enumerate(it['spec'].get('broll', []))]; BR = {}
    if want:
        with ThreadPoolExecutor(6) as ex: BR = dict(ex.map(dlb, want))
    rd = f'{OUT}/r'; os.makedirs(rd, exist_ok=True); built = []; fails = []; T4 = time.time()
    for n, it in enumerate(items):
        spec = it['spec']; pid = it['pid']; ttl = spec.get('title') or f'clip {n + 1}'
        try:
            if pid not in MF: raise RuntimeError('sursa nu mai există (au trecut 48 h)')
            bt = R.build_clip(n, spec, MF[pid], PR[pid], TH, quality, {k: BR.get((n, k)) for k in range(len(spec.get('broll', [])))}, out=rd)
            built.append({**bt, 'pid': pid, 'spec': spec, 'ttl': ttl})
        except Exception as e: print(f'clip {n + 1} nu se poate pregăti: {e!r}', flush=True); fails.append({'title': ttl, 'why': str(e)[:140]})
    mark('pregatire', T4)
    if not built: raise Fatal('render', '; '.join(f['why'] for f in fails) or 'nimic de randat')
    prog(30, 'Randez clipul 1080x1920'); T5 = time.time(); ok = []; secs = {}; done = [0]
    def work(bt):
        good, why, warn, s_ = R.encode_clip(bt); done[0] += 1; prog(30 + int(65 * done[0] / len(built)), f'Randat {done[0]}/{len(built)}')
        return bt, good, why, warn, s_
    with ThreadPoolExecutor(WK) as ex:
        for bt, good, why, warn, s_ in ex.map(work, built):
            secs[bt['n'] + 1] = s_; print(f'clip {bt["n"] + 1}: {"ok" if good else "EȘUAT " + why[:80]} în {s_}s', flush=True)
            if good: ok.append((bt, warn))
            else: fails.append({'title': bt['ttl'], 'why': why[:200]})
    mark('randare', T5)
    if not ok: raise Fatal('render', 'control calitate: ' + '; '.join(f['why'] for f in fails)[:240])
    meta = [{'file': f'clip{bt["n"] + 1}.mp4', 'pid': bt['pid'], 'title': bt['spec'].get('title', ''), 'hook': bt['hook'], 'desc': bt['spec'].get('desc', ''), 'reason': bt['spec'].get('title', ''), 'score': bt['spec'].get('score', 0),  'dur': round(bt['D'], 1), 'src_h': bt['h'], 'qc': ([bt['spec']['unv']] if bt['spec'].get('unv') else []) + warn} for bt, warn in ok]
    json.dump(meta, open(rd + '/meta.json', 'w'), ensure_ascii=False); unit(rd, JOB, 'clips'); prog(97, 'Salvez în stocare'); publish(rd)
    return {'n': len(ok), 'failed': fails, 'workers': WK, 'cpu': ncpu, 'clip_s': secs}

# ======================= intrare =======================
def main():
    try:
        extra = {'generate': generate, 'render': render_mode}[MODE]()
        mark('total', T0); res = {'ok': True, 'code': '', 'timing': TM, 'ai': ai.stats(), **extra}
        print('timpi:', TM, '| apeluri AI:', ai.stats(), flush=True)
    except Fatal as e:
        traceback.print_exc(); res = {'ok': False, 'code': e.code, 'msg': e.msg, 'retry': NPUB[0] == 0 and e.code in ('cookies', 'download'), 'ai': ai.stats()}
    except Exception as e:
        traceback.print_exc(); res = {'ok': False, 'code': MODE if MODE == 'render' else 'crash', 'msg': repr(e)[-300:], 'ai': ai.stats()}
    json.dump(res, open(OUT + '/result.json', 'w'), ensure_ascii=False); prog_flush(); sys.exit(0 if res['ok'] else 1)
main()
