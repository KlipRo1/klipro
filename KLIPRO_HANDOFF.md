# KLIPRO v3 — document de predare (pentru un chat nou)
**Versiune:** 2026-12-10 (klipro30). Încarcă acest fișier + zip-ul și spune: „Citește KLIPRO_HANDOFF.md și continuă proiectul de aici.”

## 1. Utilizatorul
Român, scrie informal, iPhone 12 + laptop foarte slab (nimic greu local). Vrea răspunsuri scurte în română, pași clari de instalare, cost zero, fără emoji/SFX/„AI slop”, doar 1080p, fără cookies YouTube (doar rezervă). Face clipping pentru campanii cu reguli. Decide detaliile mărunte singur (anunță pe scurt ce a ales). Nu lăsa tokenul/cheile să ajungă în chat. Testează înainte să livrezi și spune ce n-ai putut verifica.

## 2. Flux (nou în klipro30)
1. **Generare** (`mode: generate`): lipești linkul, un tap, un job GitHub Actions. Pașii: audio YouTube → transcriere Groq → AI alege momentele → Gemini verifică regulile + scrie descrierile → pentru fiecare clip: descarcă DOAR momentul (±6 s), `master.mp4` + `proxy.mp4`, scene/oameni, apoi randare finală 1080x1920 cu stilul ales → publicare în Stocare imediat ce e gata (descărcarea clipului următor merge în paralel cu randarea celui curent).
2. **Stocare**: listă de clipuri finite (previzualizare, titlu, descriere, „Editează”). Ștergere automată după 48 h, „Șterge tot”.
3. **Editor** (`js/editor.js`, neschimbat ca funcții): se deschide pe clipul ales, pornește de la exact ce s-a randat (`prep.json` → `spec`). „Randează” = `mode: render`, DOAR clipul acela; noul clip înlocuiește varianta veche (același `pid`, fără dubluri).
4. Joburile merg pe server: poți ieși din aplicație. La întoarcere: tabul și editorul deschis se refac (`L.tab`, `L.ed`), joburile active se reiau din `localStorage`.

## 3. Cele 4 AI-uri (`ai.py`, totul comentat în capul fișierului)
| AI | Rol | Rezervă |
|---|---|---|
| Groq Whisper `whisper-large-v3` | doar transcrierea (română, timpi pe cuvânt, 3 bucăți în paralel) | subtitrările YouTube (json3), fără cheie |
| NVIDIA NIM (Qwen 3.5 cel mai mare din `/v1/models`) | AI principal: alege clipurile (start/final exacte, scor, titlu, 3 hook-uri, cuvinte cheie) | Gemini → GitHub Models |
| Gemini | verifică regulile campaniei + descriere cu hashtag-uri (1 apel pentru toate clipurile); intră PRIMUL doar pe transcripturi > 150.000 caractere | NVIDIA → GitHub Models → fără descriere |
| GitHub Models (`GITHUB_TOKEN`, `permissions: models: read`) | rezervă automată + interogări B-roll (doar cu cheie Pexels) | — |
- GitHub Models: max ~7000 tokeni input/cerere (se împarte transcriptul în bucăți, estimare 2,8 caractere/token), model ales din `/catalog/models` (întâi `low` = 150/zi, apoi `high` = 50/zi), ritm 15/10 cereri pe minut, maxim 40 cereri/rulare, cota pe zi în `quota.json` din repo-ul privat.
- Dacă un AI pică sau depășește limita, se trece singur la următorul (ținut minte pentru restul rulării). Dacă pică toți: alegere locală (scor local), clipurile se fac oricum.
- Numărul de apeluri apare în `result.json` (`ai`) și în log.
- Cheile din Setări sunt opționale, în afară de Groq (transcriere; fără ea merg subtitrările YouTube, mai slabe).

## 4. Fișiere (repo public `klipro`)
`index.html` (markup) · `app.css` · `js/github.js` (API GitHub, joburi, blob-uri) · `js/editor.js` (editor) · `js/app.js` (taburi, Generare, Stocare, Setări) · `sw.js` (cache `klipro30`) · manifest + icoane · `clip.yml`, `clean.yml` (în `.github/workflows/`) · `requirements.txt`
Python (în rădăcina repo-ului): `pipeline.py` (intrare: generate | render) · `common.py` (job, progres neblocant, yt-dlp) · `ai.py` · `moments.py` (transcriere, scor local, alegere, verificare) · `vision.py` (fețe/oameni/scene/cadrare) · `subs.py` (ASS) · `render.py` (ffmpeg, QC) · `store.py` (branch `clips`: `pubmany`, `old`, `all`).
Config în `config.json` (repo privat): `groq`, `gemini`, `nvidia`, `pexels`, `opts` (opțiunile din Generare).

## 5. Viteză
O singură trecere ffmpeg per clip (tăiere+cadrare+subtitrări+loudnorm), 2 randări în paralel pe 4 vCPU, descărcarea următorului moment în paralel, `master`+`proxy` dintr-o decodare, cache pip + cache modele/fonturi (`actions/cache`), progres trimis din fir separat (nu mai blochează). Timpii pe etape sunt în `result.json` (`timing`).
Reluare: dacă YouTube blochează ÎNAINTE de primul clip publicat, workflow-ul reia (fără cookies → WARP → cookies). Un clip care pică nu oprește restul (`failed` în rezultat).

## 6. Testat / netestat
**Testat în sandbox:** generare completă cu yt-dlp fals + Groq/NIM/Gemini simulate + git local (2 clipuri, publicate pe rând, verificare reguli scoate un clip, 1080x1920 cu hook și subtitrări), randare din editor (înlocuiește clipul vechi), lanț de rezervă AI (NIM pică → Gemini pică → GitHub Models pe 9 bucăți sub 7000 tokeni, cotă salvată), UI cu Playwright (taburi, opțiuni, 3 tap-uri = 1 job, Stocare, Editează → editor, Randează = 1 job doar pentru clip, reload revine pe tab), sintaxă JS/Python/YAML.
**NETESTAT pe GitHub real:** run complet (timpi, 4 vCPU), YouTube real, Groq/NIM/Gemini reale (ID-ul exact Qwen 3.5 se alege din `/v1/models`), GitHub Models real (`GITHUB_TOKEN` + `models: read`, formatul `/catalog/models`), subtitrările YouTube ca rezervă, YuNet/YOLOX pe filmări reale, B-roll Pexels, mărimea stocării (~40 MB/clip: master+proxy+clip), iPhone real (redarea proxy-ului, derulare timeline).

## 7. TODO
1. După primele rulări reale: `timing` și `ai` din `results/<job>.json`; calitatea alegerii; dacă stocarea crește prea mult, coboară `-crf` master (în `prepare_clip`).
2. Dacă prepare e lent: `SRCQ = 1080` în `common.py`.
3. Posibil: tăiere automată de pauze, thumbnails de scene, mutare manuală a splitului.


## klipro31 (stabilitate, viteza, finisare; fara functii noi)
Schimbari: common.py (timeout la yt-dlp/ffprobe, SRCQ=1080, clasificare erori: cookies/unavail/live/download), ai.py (buget 300 s per apel AI, erori de retea nu mai opresc lantul, prompturi noi pentru alegere si verificare, NIM max 2 modele), moments.py (scor minim 5.5, scoate clipuri repetitive, ffmpeg audio cu timeout), render.py (QC pica -> reincearca 3 trepte: complet / filtre simple / fara subtitrari arse), store.py (clona o data, apoi doar fetch; cod 3 = stocare plina), pipeline.py (titlu in paralel cu audio, esec YouTube la primul clip opreste rapid), subs.py (fonturi validate), js/github.js (retea cazuta, limita GitHub, polling 6/12/30 s, mesaj cand pasul nu avanseaza, buton Reincearca, index in cache local, cache pe disc pentru prep/proxy/miniaturi), js/app.js (pornire din cache, retea in paralel, Stocare fara clipire, stare goala, duplicate dupa id video), index.html/app.css (fonturi non-blocante, banner fara internet, campuri 16px = fara zoom iOS, schelet), sw.js (cache klipro31, nu sterge cache-ul de blob-uri).
Coduri de eroare noi: unavail, live, full. Cache blob-uri: Cache API `klipro-b`, curatat dupa fiecare refresh de index.
Testat in sandbox (servicii simulate): generare completa 2 clipuri 1080x1920; randare din editor care inlocuieste clipul vechi; lant AI NIM->Gemini->GitHub; Groq cazut -> subtitrari YouTube; YouTube blocat/indisponibil/live; yt-dlp agatat (timeout); stocare plina; cursa la push (reincercare); QC cu reincercare pe 3 trepte; UI Playwright iPhone (3 tap-uri = 1 job, reload, editor revine din cache, banner offline, limita GitHub, stare goala).
NETESTAT pe GitHub real: workflow-urile Actions, yt-dlp real pe runner, formatul real Groq/NIM/Gemini/GitHub Models, detectoarele YuNet/YOLOX (in sandbox au rulat pe Haar), push real in klipro-storage, Safari/iPhone real (testat doar Chromium cu ecran iPhone).
TODO: randare pe iPhone, polling prin webhook nu exista (ramane polling).
