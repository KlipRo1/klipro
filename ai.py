# KLIPRO - cele 4 AI-uri, fiecare cu rolul lui.
#
#  1. Groq Whisper (whisper-large-v3, romana)  -> DOAR transcrierea, cu timpi pe cuvant. Rezerva: subtitrarea automata YouTube.
#  2. NVIDIA NIM (Qwen 3.5, cel mai mare din /v1/models) -> AI-ul PRINCIPAL: citeste tot transcriptul si alege clipurile finale
#     (start/final exacte, scor, titlu, 3 hook-uri, cuvinte cheie).
#       Transcript foarte lung (> LONG_CHARS): intai Gemini (context mare). Ordine rezerva: NVIDIA -> Gemini -> GitHub Models.
#  3. Gemini -> al doilea AI: verifica alegerea fata de regulile campaniei si scrie descrierea postarii cu hashtag-uri.
#       Ordine rezerva: Gemini -> NVIDIA -> GitHub Models -> descriere locala.
#  4. GitHub Models (fara cheie: GITHUB_TOKEN + `permissions: models: read`) -> rezerva automata + sarcini mici
#     (interogari B-roll, completari). Limita: 8000 tokeni input/cerere (se imparte in bucati), ~150 cereri/zi (50 la modelele mari).
#
# Daca un AI pica sau isi depaseste limita, se trece singur la urmatorul. Cheile din Setari sunt optionale (fara chei: GitHub Models).
# Fiecare apel se numara (stats()) ca sa fie cat mai putine.
import os, re, json, time, datetime, threading, requests
from collections import Counter
from common import C, J, Fatal, sget, sput, mark, prog

LONG_CHARS = 150_000          # peste atat (~55k tokeni) mergem intai pe Gemini
GH_URL = 'https://models.github.ai/inference/chat/completions'
GH_CAT = 'https://models.github.ai/catalog/models'
GH_TOK = os.environ.get('GH_MODELS_TOKEN', '')
GH_IN = 7000                  # tokeni input per cerere GitHub Models (limita 8000, cu rezerva)
CH_PER_TOK = 2.8              # estimare prudenta pentru romana
GH_RUN_CAP = 40               # maxim cereri GitHub Models intr-o rulare
GH_LIMIT = {'low': 150, 'high': 50}
BUDGET = 300                  # secunde maxim pentru un apel AI cu toate reincercarile (altfel trecem la urmatorul AI)
CALLS = Counter(); DEAD = set(); LOCK = threading.Lock()
def stats(): return dict(CALLS)

def parse_json(t):
    t = re.sub(r'<think>.*?</think>', '', t or '', flags=re.S).strip()
    i = [x for x in (t.find('['), t.find('{')) if x >= 0]; j = max(t.rfind(']'), t.rfind('}'))
    if not i or j < 0: raise ValueError('fara JSON in raspuns')
    return json.loads(t[min(i):j + 1])

class Limit(Exception): pass      # limita/cheie: nu mai incerca acest AI in rularea asta

# ---------------- furnizori (fiecare: prompt -> text) ----------------
def gem_models():
    out = []
    try:
        r = requests.get('https://generativelanguage.googleapis.com/v1beta/models?pageSize=200', headers={'x-goog-api-key': C['gemini']}, timeout=30)
        for m in r.json().get('models', []):
            n = m['name'].split('/')[-1]
            if 'generateContent' in m.get('supportedGenerationMethods', []) and 'flash' in n and not any(x in n for x in ('image', 'tts', 'live', 'audio', 'embed', 'robotics')): out.append(n)
    except Exception as e: print('gemini models:', repr(e)[:80], flush=True)
    def key(n): v = re.findall(r'\d+(?:\.\d+)?', n); return (float(v[0]) if v else 0, 'lite' not in n, 'preview' not in n and 'exp' not in n)
    out = sorted(set(out), key=key, reverse=True)[:4]
    return out + [x for x in os.environ.get('GM', 'gemini-2.5-flash,gemini-2.0-flash').split(',') if x not in out]
_GM = []
def call_gemini(p):
    if not _GM: _GM.extend(gem_models())
    last = None; end = time.time() + BUDGET
    for m in _GM[:5]:
        for _ in range(2):
            if time.time() > end: raise last or RuntimeError('gemini: timp depasit')
            try: r = requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent', headers={'x-goog-api-key': C['gemini']},
                              json={'contents': [{'parts': [{'text': p}]}], 'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.4}}, timeout=150)
            except requests.RequestException as e: last = RuntimeError(f'gemini {m} retea: {type(e).__name__}'); time.sleep(3); continue
            CALLS['gemini'] += 1
            if r.status_code == 200:
                try: return r.json()['candidates'][0]['content']['parts'][0]['text']
                except Exception: last = RuntimeError(f'gemini {m} raspuns gol'); break
            last = RuntimeError(f'gemini {m} {r.status_code} {r.text[:120]}')
            if r.status_code in (401, 403): raise Limit(str(last))
            if r.status_code in (500, 503): time.sleep(5); continue
            break
    raise last or RuntimeError('gemini')

def nim_pick(ids):
    """Qwen 3.5 cel mai mare disponibil (dupa marimea din nume: 397b > 122b > 35b...), apoi rezerve din acelasi cont"""
    def size(i): m = re.search(r'(\d+)b', i.split('/')[-1]); return int(m.group(1)) if m else 0
    q = sorted([i for i in ids if i.startswith('qwen/qwen3.5')], key=lambda i: (-size(i), i))
    dv = sorted([i for i in ids if i.startswith('deepseek-ai/deepseek-v4')], reverse=True)
    return q + dv + [i for i in ('meta/llama-3.3-70b-instruct', 'openai/gpt-oss-120b') if i in ids]
_NIM = []
def call_nim(p):
    h = {'Authorization': 'Bearer ' + C['nvidia']}
    if not _NIM:
        r = requests.get('https://integrate.api.nvidia.com/v1/models', headers=h, timeout=30)
        if r.status_code in (401, 403): raise Limit(f'nim cheie {r.status_code}')
        _NIM.extend(nim_pick([m['id'] for m in r.json().get('data', [])]))
        if not _NIM: raise Limit('nim: niciun model Qwen/DeepSeek/Llama in cont')
        print('NIM modele:', _NIM[:3], flush=True)
    last = None; end = time.time() + BUDGET
    for m in _NIM[:2]:
        for extra in ({'chat_template_kwargs': {'enable_thinking': False}}, {}):
            for att in range(2):
                if time.time() > end: raise last or RuntimeError('nim: timp depasit')
                try: r = requests.post('https://integrate.api.nvidia.com/v1/chat/completions', headers=h, json={'model': m, 'messages': [{'role': 'user', 'content': p}], 'temperature': 0.4, 'max_tokens': 8192, **extra}, timeout=150)
                except requests.RequestException as e: last = RuntimeError(f'nim {m} retea: {type(e).__name__}'); time.sleep(3); continue
                CALLS['nvidia'] += 1
                if r.status_code == 200:
                    try: return r.json()['choices'][0]['message']['content']
                    except Exception as e: last = e; break
                last = RuntimeError(f'nim {m} {r.status_code}')
                if r.status_code in (401, 403): raise Limit(str(last))
                if r.status_code == 429: time.sleep(8 * (att + 1)); continue
                break
            if r.status_code not in (400, 422): break
    raise last or RuntimeError('nim')

# ---- GitHub Models: cote pe zi (salvate in stocare) + ritm (15/10 cereri pe minut)
Q = {'day': '', 'low': 0, 'high': 0}; _QS = [None]; _GHM = []; _GH_T = [0.0]
def quota_load():
    d = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d')
    j, sha = sget('quota.json'); _QS[0] = sha
    Q.update(j if isinstance(j, dict) and j.get('day') == d else {'day': d, 'low': 0, 'high': 0})
def quota_save():
    if Q['day'] and (Q['low'] or Q['high']):
        n = sput('quota.json', Q, _QS[0])
        if n is None: _, sha = sget('quota.json'); sput('quota.json', {**Q}, sha)
def gh_models():
    if _GHM: return _GHM
    try:
        r = requests.get(GH_CAT, headers={'Authorization': 'Bearer ' + GH_TOK, 'Accept': 'application/vnd.github+json'}, timeout=20)
        cat = [m for m in r.json() if isinstance(m, dict) and 'text' in (m.get('supported_output_modalities') or ['text']) and m.get('rate_limit_tier') in ('low', 'high')
               and not any(x in m['id'].lower() for x in ('embed', 'whisper', 'tts', 'image'))]
    except Exception as e: print('gh catalog:', repr(e)[:80], flush=True); cat = []
    pref = ('openai/gpt-4.1', 'meta/llama-3.3-70b-instruct', 'openai/gpt-4o', 'deepseek/deepseek-v3', 'mistral-ai/mistral-medium', 'openai/gpt-4.1-mini', 'openai/gpt-4o-mini', 'meta/meta-llama-3.1-8b-instruct')
    by = {m['id'].lower(): m for m in cat}
    for i in pref:
        t = by[i]['rate_limit_tier'] if i in by else ('low' if 'mini' in i or '8b' in i else 'high')
        if not cat or i in by: _GHM.append((by[i]['id'] if i in by else i, t))
    _GHM.sort(key=lambda x: x[1] != 'low')   # intai modelele cu cota mare pe zi (low = 150/zi)
    return _GHM
def call_github(p):
    if not GH_TOK: raise Limit('fara GITHUB_TOKEN')
    last = None
    for mid, tier in gh_models():
        if Q[tier] >= GH_LIMIT[tier] - 3 or CALLS['github'] >= GH_RUN_CAP: last = last or Limit('cota GitHub Models'); continue
        wait = _GH_T[0] + (4.4 if tier == 'low' else 6.5) - time.time()
        if wait > 0: time.sleep(wait)
        _GH_T[0] = time.time()
        try: r = requests.post(GH_URL, headers={'Authorization': 'Bearer ' + GH_TOK, 'Accept': 'application/vnd.github+json', 'Content-Type': 'application/json'},
                               json={'model': mid, 'messages': [{'role': 'user', 'content': p}], 'temperature': 0.4, 'max_tokens': 3500}, timeout=120)
        except requests.RequestException as e: last = RuntimeError(f'github {mid} retea: {type(e).__name__}'); continue
        CALLS['github'] += 1; Q[tier] += 1
        if r.status_code == 200:
            try: return r.json()['choices'][0]['message']['content']
            except Exception as e: last = e; continue
        last = RuntimeError(f'github {mid} {r.status_code} {r.text[:100]}')
        if r.status_code in (401, 403): raise Limit(str(last))
        if r.status_code == 429:
            Q[tier] = GH_LIMIT[tier]    # cota atinsa: treci la alt model / alt AI
            continue
    raise last or Limit('github models')

PROV = {'nvidia': call_nim, 'gemini': call_gemini, 'github': call_github}
def has(k): return bool(C.get(k)) if k != 'github' else bool(GH_TOK)
def ask(prompt, order):
    """incearca AI-urile din `order` pe rand; unul care pica/si-a depasit limita e sarit si pentru restul rularii"""
    errs = []
    for k in order:
        if not has(k) or k in DEAD: continue
        try: return parse_json(PROV[k](prompt)), k
        except Limit as e: DEAD.add(k); errs.append(f'{k}: {str(e)[:80]}')
        except Exception as e: errs.append(f'{k}: {str(e)[:80]}')
        print('AI esuat ->', errs[-1], flush=True)
    raise RuntimeError('; '.join(errs) or 'niciun AI disponibil')

# ---------------- 1. Groq Whisper: transcriere ----------------
def whisper(path, base=0.0):
    last = None
    for i in range(4):
        try:
            with open(path, 'rb') as fh:
                r = requests.post('https://api.groq.com/openai/v1/audio/transcriptions', headers={'Authorization': 'Bearer ' + C['groq']}, files={'file': fh},
                                  data=[('model', 'whisper-large-v3'), ('language', 'ro'), ('prompt', 'Ăă, deci, păi... ăăă, adică, mmm, na, eee, hai să vedem, ăă, nu știu.'), ('response_format', 'verbose_json'), ('timestamp_granularities[]', 'word'), ('timestamp_granularities[]', 'segment')], timeout=300)
        except requests.RequestException as e:
            last = RuntimeError(f'groq retea: {type(e).__name__}'); time.sleep(4 * (i + 1)); continue
        CALLS['groq'] += 1
        if r.status_code == 200:
            j = r.json()
            return ([(w['word'].strip(), w['start'] + base, w['end'] + base) for w in j.get('words', [])],
                    [(x['start'] + base, x['end'] + base, x['text'].strip()) for x in j.get('segments', []) if x.get('text', '').strip()])
        last = RuntimeError(f'groq {r.status_code} {r.text[:120]}')
        if r.status_code in (401, 403): break
        if r.status_code == 429: time.sleep(min(90, float(r.headers.get('retry-after') or 30)))
        elif r.status_code >= 500: time.sleep(5)
        else: break
    raise last

# ---------------- 2. alegerea clipurilor (AI principal) ----------------
def prompt_select(n, tr, lo, hi, rules):
    return f"""Ești editor expert de shorts (TikTok, Reels, YouTube Shorts) pentru conținut românesc. Mai jos e transcriptul, cu intervalele [început-sfârșit] în secunde.
Alege cele mai bune momente, maximum {n}. CALITATEA bate numărul: dacă nu sunt {n} momente bune, întoarce mai puține. Fiecare clip durează între {lo} și {hi} secunde.

REGULI DE TĂIERE (cele mai importante):
1. START = începutul exact al replicii în care se rostește HOOK-ul real, exact ca în transcript. Primul cuvânt din clip trebuie să fie primul cuvânt al hook-ului. Nu începe înainte de el, nu începe cu context.
2. FINAL = sfârșitul exact al replicii care încheie ideea (payoff, concluzie, punchline). Clipul se oprește imediat după, nu mai târziu. Nu tăia o propoziție la jumătate.
3. Folosește numerele din transcript exact cum apar, fără rotunjiri.
4. HOOK în primele 3 secunde: afirmație tăioasă, întrebare, conflict, cifră concretă sau poveste începută direct în miezul ei. Dacă primele 3 secunde sunt slabe, mută START mai târziu.
5. MINI-ARC complet: hook, dezvoltare cu miză, final clar. Clipul trebuie să aibă sens singur, fără să știi restul videoclipului.

NU ALEGE: începuturi slabe (salut, „deci", „ok", „și", confirmări scurte, întrebări la care răspunsul lipsește), introduceri, reclame, „abonați-vă", mulțumiri, încheieri, digresiuni, pauze lungi, momente fără sens de sine stătătoare.
PODCAST / INTERVIU / VLOG: alege momente unde se înțelege singur cine și ce spune (întrebarea intră în clip doar dacă fără ea răspunsul nu are sens); preferă o poveste sau o opinie dusă până la capăt în locul schimburilor scurte de replici; la vlog preferă momentele cu emoție, surpriză sau o concluzie clară.
VARIETATE: fiecare clip alt subiect sau alt unghi. Fără clipuri care repetă aceeași idee. Fără suprapuneri.
METODĂ: găsește întâi de 3 ori mai multe momente decât trebuie, din tot videoclipul (nu doar început), notează fiecare pe hook, miză și payoff, apoi păstrează doar cele mai tari. „(voce ridicată)" = indiciu de râs sau surpriză.
Valoare reală: răspuns la o întrebare, opinie tăioasă, poveste, cifră concretă, moment amuzant sau emoționant, energie în voce.
Reguli de campanie (clipul NU are voie să le încalce, nici în hook): {rules or 'nu există'}

Scor (1-10): 9-10 = ar merge singur viral; 7-8 = bun; sub 6 nu-l include.
"violates": true DOAR dacă momentul încalcă CLAR regulile campaniei (în text sau în subiect); la îndoială false. Un moment cu violates=true nu va fi folosit, deci nu-l include dacă există alternative.
Răspunde DOAR cu JSON, fără text în plus, lista ordonată de la cel mai bun la cel mai slab:
[{{"start":sec,"end":sec,"score":1-10,"title":"4-8 cuvinte, ce se întâmplă în clip, fără emoji","hooks":["3 variante de text pentru ecran, max 8 cuvinte, română CU diacritice, fără emoji, fără ghilimele: 1) întrebare, 2) afirmație șoc / contra-intuitivă, 3) citat exact din clip"],"why":"o propoziție, de ce merge","keys":[max 8 cuvinte cheie din clip, exact cum apar în transcript, fără diacritice schimbate],\"violates\":false,\"desc\":\"descrierea postării: 1-2 propoziții scurte (max 180 caractere), română cu diacritice, naturală, fără emoji, fără clișee, fără spoilere la payoff; la final 3-5 hashtag-uri relevante, litere mici, fără diacritice\"}}]
Transcript:
{tr}"""
def chunk_text(lines, budget_chars):
    out = []; cur = []; n = 0
    for ln in lines:
        if cur and n + len(ln) > budget_chars: out.append('\n'.join(cur)); cur = cur[-2:]; n = sum(len(x) for x in cur)   # 2 linii de suprapunere
        cur.append(ln); n += len(ln) + 1
    if cur: out.append('\n'.join(cur))
    return out
def select(lines, n, lo, hi, rules, total_s):
    """-> lista de clipuri (dict) alese de AI. lines = ['[a-b] text', ...]"""
    tr = '\n'.join(lines); order = ('gemini', 'nvidia', 'github') if len(tr) > LONG_CHARS else ('nvidia', 'gemini', 'github')
    errs = []
    for k in order:
        if not has(k) or k in DEAD: continue
        if k == 'github': break
        try: return ask(prompt_select(n, tr, lo, hi, rules), (k,))[0], k
        except Exception as e: errs.append(str(e)[:120])
    if has('github') and 'github' not in DEAD:   # rezerva: bucati sub limita de 8000 tokeni, cate un apel pe bucata
        per = max(2, -(-n * 2 // max(1, len(chunk_text(lines, int((GH_IN - 900) * CH_PER_TOK))))))
        res = []
        for ch in chunk_text(lines, int((GH_IN - 900) * CH_PER_TOK)):
            try: res += ask(prompt_select(per, ch, lo, hi, rules), ('github',))[0]
            except Exception as e: errs.append(str(e)[:120]); break
        if res: return res, 'github'
    raise RuntimeError('; '.join(errs) or 'niciun AI disponibil')

# ---------------- 3. verificare reguli + descriere (Gemini) ----------------
def verify(clips, rules):
    """clips: [{title, text}] -> [{ok, why, desc}] (aceeasi ordine). Un singur apel pentru toate clipurile."""
    body = '\n'.join(f'#{i}: {c["title"]}\n{c["text"][:700]}' for i, c in enumerate(clips))
    p = f"""Ești editor pentru postări scurte (TikTok/Reels/Shorts) în română.
Pentru fiecare clip de mai jos:
1. "ok": false DOAR dacă încalcă CLAR regulile campaniei (în text sau în subiect); la îndoială, true. Reguli: {rules or 'nu există'}
2. "why": o propoziție scurtă dacă ok=false, altfel "".
3. "desc": descrierea postării. 1-2 propoziții scurte (maxim 180 de caractere), în română cu diacritice, naturală, fără emoji, fără clișee („nu o să-ți vină să crezi”), fără să dai spoilere la payoff. La final 3-5 hashtag-uri relevante, litere mici, fără diacritice.
Răspunde DOAR cu JSON: [{{"i":0,"ok":true,"why":"","desc":"..."}}]
Clipuri:
{body}"""
    out, who = ask(p, ('gemini', 'nvidia', 'github'))
    m = {int(x['i']): x for x in out if isinstance(x, dict) and isinstance(x.get('i'), (int, float))}
    return [m.get(i, {'ok': True, 'why': '', 'desc': ''}) for i in range(len(clips))], who

# ---------------- 4. sarcini mici (GitHub Models, rezerva Gemini/NVIDIA) ----------------
def broll_queries(clips):
    """interogari B-roll in engleza (doar daca exista cheia Pexels). Cereri mici, in bucati sub limita de tokeni."""
    out = {}; per = max(1, int(GH_IN * CH_PER_TOK * 0.6 / 450))
    for s in range(0, len(clips), per):
        part = clips[s:s + per]
        body = '\n'.join(f'#{s + i}: [{c["start"]:.0f}-{c["end"]:.0f}] {c["text"][:380]}' for i, c in enumerate(part))
        p = f"""Pentru fiecare clip, alege maxim 3 momente (timp absolut în secunde, în intervalul clipului) unde o imagine ilustrativă ajută: obiect, loc, acțiune concretă. Fără persoane celebre. Dacă nu e nimic concret, lista goală.
Răspunde DOAR cu JSON: [{{"i":0,"broll":[{{"at":sec,"q":"1-3 cuvinte ENGLEZĂ, ceva concret de filmat (stock footage)"}}]}}]
{body}"""
        try:
            for x in ask(p, ('github', 'gemini', 'nvidia'))[0]:
                if isinstance(x, dict) and isinstance(x.get('i'), (int, float)): out[int(x['i'])] = x.get('broll') or []
        except Exception as e: print('broll AI:', str(e)[:120], flush=True)
    return out
