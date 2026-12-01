import os, sys, json, shutil, glob, time, subprocess as sp
OWN = os.environ.get('OWNER', ''); TOK = os.environ.get('STORAGE_TOKEN', ''); MODE = sys.argv[1]
URL = os.environ.get('STORE_URL') or f'https://x-access-token:{TOK}@github.com/{OWN}/klipro-storage.git'
REPO = f'{OWN}/klipro-storage'; KEEP = 48 * 3600
def git(*a, check=True, **k): return sp.run(['git', *a], cwd='cl', check=check, capture_output=True, text=True, **k)
shutil.rmtree('cl', ignore_errors=True)
if sp.run(['git', 'clone', '--depth', '1', '-b', 'clips', URL, 'cl'], capture_output=True).returncode != 0:
    shutil.rmtree('cl', ignore_errors=True); os.makedirs('cl'); sp.run(['git', 'init', '-q', 'cl'], check=True); git('checkout', '-q', '-b', 'clips'); git('remote', 'add', 'origin', URL)
git('config', 'user.name', 'klipro'); git('config', 'user.email', 'klipro@users.noreply.github.com'); git('config', 'http.postBuffer', '524288000')
ix = json.load(open('cl/index.json')) if os.path.exists('cl/index.json') else {'runs': []}
changed = False; now = time.time()
def blob(p): return sp.run(['git', 'hash-object', p], cwd='cl', capture_output=True, text=True).stdout.strip()
if MODE == 'publish':
    job, out = sys.argv[2], sys.argv[3]; d = f'cl/{job}'; os.makedirs(d, exist_ok=True)
    for f in glob.glob(f'{out}/*.mp4') + glob.glob(f'{out}/*.jpg'): shutil.copy(f, d)
    meta = json.load(open(f'{out}/meta.json'))
    for m in meta:
        m['sha'] = blob(f'{job}/{m["file"]}'); th = m['file'].replace('clip', 'thumb').replace('.mp4', '.jpg')
        if os.path.exists(f'{d}/{th}'): m['thumb'] = th; m['tsha'] = blob(f'{job}/{th}')
    ix['runs'].insert(0, {'id': job, 'ts': now, 'clips': meta}); changed = True
elif MODE == 'import':
    tags = json.loads(sp.run(['gh', 'release', 'list', '-R', REPO, '--json', 'tagName', '-L', '100'], capture_output=True, text=True).stdout or '[]')
    for t in tags:
        tag = t['tagName']; d = f'cl/{tag}'; os.makedirs(d, exist_ok=True)
        if sp.run(['gh', 'release', 'download', tag, '-R', REPO, '-D', d, '--clobber']).returncode != 0: continue
        try: meta = json.loads(json.loads(sp.run(['gh', 'release', 'view', tag, '-R', REPO, '--json', 'body'], capture_output=True, text=True).stdout)['body'])
        except Exception: meta = []
        for m in meta:
            if not os.path.exists(f'{d}/{m["file"]}'): continue
            m['sha'] = blob(f'{tag}/{m["file"]}'); th = m['file'].replace('clip', 'thumb').replace('.mp4', '.jpg')
            if os.path.exists(f'{d}/{th}'): m['thumb'] = th; m['tsha'] = blob(f'{tag}/{th}')
        meta = [m for m in meta if 'sha' in m]
        if meta: ix['runs'].append({'id': tag, 'ts': now, 'clips': meta}); changed = True; sp.run(['gh', 'release', 'delete', tag, '-R', REPO, '--cleanup-tag', '-y'])
        else: shutil.rmtree(d, ignore_errors=True)
keep = []
for r in ix['runs']:
    if MODE == 'all' or now - r['ts'] > KEEP: shutil.rmtree(f'cl/{r["id"]}', ignore_errors=True); changed = True
    else: keep.append(r)
ix['runs'] = keep
if not changed: print('nimic de schimbat'); sys.exit(0)
json.dump(ix, open('cl/index.json', 'w'), ensure_ascii=False)
git('checkout', '-q', '--orphan', 'sq'); git('add', '-A'); git('commit', '-q', '-m', 'clips', '--allow-empty'); git('push', '-q', '-f', 'origin', 'sq:clips')
print('ok', MODE, len(keep), 'rulari')
