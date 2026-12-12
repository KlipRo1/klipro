# KLIPRO - stocare pe branch-ul orfan "clips" din repo-ul privat klipro-storage (un singur commit squash, fara istoric).
# Moduri: pubmany <dir>...  (fiecare dir are dest.txt + kind.txt: clips | prep)
#         old               (sterge tot ce e mai vechi de 48 h)
#         all               (sterge tot: clipuri + surse de editare)
# index.json = {runs: [{id, ts, clips: [...]}], work: [{id, kind:'prep', ts, files, title}]}
import os, sys, json, shutil, time, random, subprocess as sp
OWN = os.environ.get('OWNER', ''); TOK = os.environ.get('STORAGE_TOKEN', ''); MODE = sys.argv[1]; DIRS = sys.argv[2:]
URL = os.environ.get('STORE_URL') or f'https://x-access-token:{TOK}@github.com/{OWN}/klipro-storage.git'
KEEP = 48 * 3600
SKIP = {'result.json', 'dest.txt', 'kind.txt'}
def git(*a, check=True): return sp.run(['git', *a], cwd='cl', check=check, capture_output=True, text=True)
def blob(p): return sp.run(['git', 'hash-object', p], cwd='cl', capture_output=True, text=True).stdout.strip()
def rm(p):
    try: os.remove(p)
    except OSError: pass

def put_unit(ix, out, now):
    dest = open(f'{out}/dest.txt').read().strip(); kind = open(f'{out}/kind.txt').read().strip()
    d = f'cl/{dest}'; shutil.rmtree(d, ignore_errors=True); os.makedirs(d); files = {}
    for f in sorted(os.listdir(out)):
        if f in SKIP or not os.path.isfile(f'{out}/{f}'): continue
        shutil.copy(f'{out}/{f}', d); files[f] = blob(f'{dest}/{f}')
    if kind == 'clips':
        meta = json.load(open(f'{out}/meta.json'))
        for m in meta:
            m['sha'] = files.get(m['file']); th = m['file'].replace('clip', 'thumb').replace('.mp4', '.jpg')
            if th in files: m['thumb'] = th; m['tsha'] = files[th]
        meta = [m for m in meta if m.get('sha')]
        new = {m['pid'] for m in meta if m.get('pid')}
        for r in ix['runs']:   # o randare noua inlocuieste versiunea veche a aceluiasi clip (fara dubluri)
            if r['id'] == dest: continue
            for m in [m for m in r['clips'] if m.get('pid') in new]:
                rm(f'cl/{r["id"]}/{m["file"]}'); rm(f'cl/{r["id"]}/{m.get("thumb", "")}')
            r['clips'] = [m for m in r['clips'] if m.get('pid') not in new]
        for r in ix['runs']:
            if not r['clips']: shutil.rmtree(f'cl/{r["id"]}', ignore_errors=True)
        ix['runs'] = [r for r in ix['runs'] if r['id'] != dest and r['clips']]; ix['runs'].insert(0, {'id': dest, 'ts': now, 'clips': meta})
    else:
        title = ''; extra = {}
        try:
            j = json.load(open(f'{out}/prep.json')); title = (j.get('idea') or {}).get('title', ''); extra = {'aid': j.get('aid'), 'k': (j.get('idea') or {}).get('k')}
        except Exception: pass
        ix['work'] = [w for w in ix['work'] if w['id'] != dest]; ix['work'].insert(0, {'id': dest, 'kind': kind, 'ts': now, 'files': files, 'title': title, **extra})

def sync():
    """copia locala a branch-ului `clips`. Prima data clona; la publicarile urmatoare din aceeasi rulare doar `fetch` (descarca numai ce e nou,
    nu mai aduce din nou toate clipurile la fiecare publicare). -> sha-ul de baza (None daca branch-ul nu exista inca)"""
    if os.path.isdir('cl/.git'):
        if git('fetch', '-q', '--depth', '1', 'origin', 'clips', check=False).returncode == 0:
            if git('checkout', '-q', '-f', '-B', 'work', 'FETCH_HEAD', check=False).returncode == 0:
                git('branch', '-D', 'sq', check=False)   # dupa checkout (nu poti sterge branch-ul curent)
                git('clean', '-fdq', check=False); return git('rev-parse', 'HEAD').stdout.strip()
    shutil.rmtree('cl', ignore_errors=True)
    if sp.run(['git', 'clone', '--depth', '1', '-b', 'clips', URL, 'cl'], capture_output=True).returncode == 0: base = git('rev-parse', 'HEAD').stdout.strip()
    else:
        base = None; os.makedirs('cl'); sp.run(['git', 'init', '-q', 'cl'], check=True); git('checkout', '-q', '-b', 'clips'); git('remote', 'add', 'origin', URL)
    git('config', 'user.name', 'klipro'); git('config', 'user.email', 'klipro@users.noreply.github.com'); git('config', 'http.postBuffer', '524288000')
    return base

FULL = ('exceeds', 'too large', 'quota', 'no space', 'gh001', 'gh002', 'pack exceeds', 'disk full')
def attempt():
    base = sync()
    ix = json.load(open('cl/index.json')) if os.path.exists('cl/index.json') else {}
    ix.setdefault('runs', []); ix.setdefault('work', []); changed = False; now = time.time()
    if MODE == 'pubmany':
        for out in DIRS: put_unit(ix, out, now)
        changed = True
    keep_r = []; keep_w = []
    for r in ix['runs']:
        if MODE == 'all' or now - r['ts'] > KEEP: shutil.rmtree(f'cl/{r["id"]}', ignore_errors=True); changed = True
        else: keep_r.append(r)
    for w in ix['work']:
        if MODE == 'all' or now - w['ts'] > KEEP: shutil.rmtree(f'cl/{w["id"]}', ignore_errors=True); changed = True
        else: keep_w.append(w)
    ix['runs'] = keep_r; ix['work'] = keep_w
    if not changed: print('nimic de schimbat'); return True
    json.dump(ix, open('cl/index.json', 'w'), ensure_ascii=False)
    git('checkout', '-q', '--orphan', 'sq'); git('add', '-A'); git('commit', '-q', '-m', 'clips', '--allow-empty')
    r = git('push', '-q', f'--force-with-lease=clips:{base or ""}', 'origin', 'sq:clips', check=False)
    if r.returncode != 0:
        if any(x in r.stderr.lower() for x in FULL): print('STORAGE_FULL', r.stderr[-200:]); sys.exit(3)
        print('push refuzat (altcineva a scris intre timp):', r.stderr[-160:]); return False
    print('ok', MODE, len(keep_r), 'randari,', len(keep_w), 'surse'); return True
for i in range(10):
    try:
        if attempt(): break
    except sp.CalledProcessError as e: print('git a esuat:', (e.stderr or str(e))[-200:]); shutil.rmtree('cl', ignore_errors=True)   # copia locala stricata: o refacem
    time.sleep(random.uniform(3, 9))
else: sys.exit(1)
