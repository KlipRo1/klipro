# Stocare KLIPRO pe branch-ul orfan "clips" din repo-ul privat klipro-storage.
# Moduri: publish <job> <out> | old (sterge >48 h) | all (sterge clipurile finale) | work (sterge ideile + fisierele de lucru)
import os, sys, json, shutil, time, random, subprocess as sp
OWN = os.environ.get('OWNER', ''); TOK = os.environ.get('STORAGE_TOKEN', ''); MODE = sys.argv[1]
URL = os.environ.get('STORE_URL') or f'https://x-access-token:{TOK}@github.com/{OWN}/klipro-storage.git'
KEEP = 48 * 3600
SKIP = {'result.json', 'dest.txt', 'kind.txt'}
def git(*a, check=True): return sp.run(['git', *a], cwd='cl', check=check, capture_output=True, text=True)
def blob(p): return sp.run(['git', 'hash-object', p], cwd='cl', capture_output=True, text=True).stdout.strip()
def attempt():
    shutil.rmtree('cl', ignore_errors=True); base = None
    if sp.run(['git', 'clone', '--depth', '1', '-b', 'clips', URL, 'cl'], capture_output=True).returncode == 0:
        base = git('rev-parse', 'HEAD').stdout.strip()
    else:
        os.makedirs('cl'); sp.run(['git', 'init', '-q', 'cl'], check=True); git('checkout', '-q', '-b', 'clips'); git('remote', 'add', 'origin', URL)
    git('config', 'user.name', 'klipro'); git('config', 'user.email', 'klipro@users.noreply.github.com'); git('config', 'http.postBuffer', '524288000')
    ix = json.load(open('cl/index.json')) if os.path.exists('cl/index.json') else {}
    ix.setdefault('runs', []); ix.setdefault('work', []); changed = False; now = time.time()
    if MODE == 'publish':
        job, out = sys.argv[2], sys.argv[3]
        dest = open(f'{out}/dest.txt').read().strip() if os.path.exists(f'{out}/dest.txt') else job
        kind = open(f'{out}/kind.txt').read().strip() if os.path.exists(f'{out}/kind.txt') else 'clips'
        d = f'cl/{dest}'; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        files = {}
        for f in sorted(os.listdir(out)):
            if f in SKIP or not os.path.isfile(f'{out}/{f}'): continue
            shutil.copy(f'{out}/{f}', d); files[f] = blob(f'{dest}/{f}')
        if kind == 'clips':
            meta = json.load(open(f'{out}/meta.json'))
            for m in meta:
                m['sha'] = files.get(m['file']); th = m['file'].replace('clip', 'thumb').replace('.mp4', '.jpg')
                if th in files: m['thumb'] = th; m['tsha'] = files[th]
            meta = [m for m in meta if m.get('sha')]
            ix['runs'] = [r for r in ix['runs'] if r['id'] != dest]; ix['runs'].insert(0, {'id': dest, 'ts': now, 'clips': meta})
        else:
            title = ''; meta_w = {}
            try:
                j = json.load(open(f'{out}/ideas.json' if kind == 'ideas' else f'{out}/prep.json'))
                title = j.get('title') or (j.get('idea') or {}).get('title', '')
                if kind == 'prep': meta_w = {'aid': j.get('aid'), 'k': (j.get('idea') or {}).get('k')}
            except Exception: pass
            for w in ix['work']:
                if w['id'] != dest and kind == 'prep' and w.get('kind') == 'prep' and meta_w.get('aid') and w.get('aid') == meta_w['aid'] and w.get('k') == meta_w.get('k'): shutil.rmtree(f'cl/{w["id"]}', ignore_errors=True)
            ix['work'] = [w for w in ix['work'] if w['id'] != dest and not (kind == 'prep' and w.get('kind') == 'prep' and meta_w.get('aid') and w.get('aid') == meta_w['aid'] and w.get('k') == meta_w.get('k'))]; ix['work'].insert(0, {'id': dest, 'kind': kind, 'ts': now, 'files': files, 'title': title, **meta_w})
        changed = True
    keep_r = []; keep_w = []
    for r in ix['runs']:
        if MODE == 'all' or now - r['ts'] > KEEP: shutil.rmtree(f'cl/{r["id"]}', ignore_errors=True); changed = True
        else: keep_r.append(r)
    for w in ix['work']:
        if MODE == 'work' or now - w['ts'] > KEEP: shutil.rmtree(f'cl/{w["id"]}', ignore_errors=True); changed = True
        else: keep_w.append(w)
    ix['runs'] = keep_r; ix['work'] = keep_w
    if not changed: print('nimic de schimbat'); return True
    json.dump(ix, open('cl/index.json', 'w'), ensure_ascii=False)
    git('checkout', '-q', '--orphan', 'sq'); git('add', '-A'); git('commit', '-q', '-m', 'clips', '--allow-empty')
    lease = f'--force-with-lease=clips:{base or ""}'
    r = git('push', '-q', lease, 'origin', 'sq:clips', check=False)
    if r.returncode != 0: print('push refuzat (altcineva a scris intre timp):', r.stderr[-160:]); return False
    print('ok', MODE, len(keep_r), 'clipuri,', len(keep_w), 'fisiere de lucru'); return True
for i in range(10):
    if attempt(): break
    time.sleep(random.uniform(3, 9))
else: sys.exit(1)
