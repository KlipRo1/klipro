# KLIPRO v3 — document de predare (pentru un chat nou)
**Versiune:** 2026-12-21 (klipro37). Încarcă acest fișier + zip-ul și spune: „Citește KLIPRO_HANDOFF.md și continuă proiectul de aici.”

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


## klipro32 (stiluri de clip noi)
**Stil clip** (campul `lay` din job/spec; in Generare si in Editor, tab nou „Stil"): `auto` (ca inainte) | `full` (9:16 pe om) | `wide` (tot cadrul + blur) | `split` (2 oameni sus/jos) | `react` (om mărit pe un panou + tot cadrul sursei pe celalalt) | `illus` (desene AI pe un panou + oamenii pe celalalt: 1 om = panou plin, 2 oameni = alaturi 540x960 fiecare). `swap` inverseaza ordinea. `react` si `illus` = 2 panouri 1080x960 FIXE tot clipul, hook sus, subtitrari pe cusatura (ca la split).
- `prep.json` are acum `lay`, `ppl` (persoane stabile, `vision.people()`: fata care sta pe loc in >=25% din cadre; cele din continut se ignora), `fa` (2 oameni global), iar fiecare scena are `am` (ce a decis Auto). `full/wide/split` fortate rescriu `scenes[].mode` (in prepare_clip si in editor `setLay`).
- `render.py`: `ppl_plan` (matematica taierii; oglindita in `pplPlan` din editor.js), `people_vf`, `screen_vf`, `ill_vf` (zoompan lent alternat), `ill_segments`; `build_clip(..., ills={fisier: cale})`. Daca lipsesc ilustratiile, clipul se randeaza normal si primeste avertisment in `qc`.
- Spec nou (editor → render): `lay, swap, pz (zoom om 0.5-2), px, py (pozitie manuala), ppl, ill:[{a,b,f}], ill_id`.
- **Ilustratii** (`illus.py`): `plan_many` = AI de text (NIM Qwen → Gemini → GitHub Models) scrie 4-9 scene/clip in engleza (1 cerere la cateva clipuri; rezerva locala fara AI); `draw` = FLUX.1-schnell prin `ai.api.nvidia.com/v1/genai/black-forest-labs/flux.1-schnell` (aceeasi cheie nvapi, 1152x1024, ~35 cereri/min, 401/402/403 → oprit), rezerva Pollinations anonim (1 cerere/16 s, max 10, se opreste dupa 2 esecuri). Stiluri desen: `ist` = toon | comic | flat | real. Imaginile se pastreaza ca unitate separata in stocare `<pid>_ill` (kind `ill`: `ill0.jpg…` + `ill.json`), 48 h ca restul.
- Job nou `mode: illus` (din editor, butonul „Genereaza ilustratiile"): pipeline.illus_mode; workflow-ul il trateaza ca `render` (fara yt-dlp/docker). In `generate` cu `lay=illus`, desenele se fac in fundal cat se pregatesc clipurile.
- Slujbele AI acum: Groq Whisper = transcriere | NVIDIA Qwen = momente + hook-uri + scene de ilustratii | NVIDIA FLUX = desene | Gemini = reguli + descrieri (+ rezerva) | GitHub Models = rezerva | CPU local = fete/oameni/scene/cadrare.
- Fisiere schimbate: illus.py (nou), vision.py, render.py, subs.py (`hooktop`), pipeline.py, clip.yml, js/github.js, js/editor.js, js/app.js, index.html, app.css, sw.js (cache klipro32).
**Testat in sandbox:** randare react/illus (1 si 2 oameni, swap, fara blur, ilustratii lipsa), generare completa cu `lay=illus` (2 clipuri, imagini in fundal, unitati publicate in git local), job `illus`, job `render` cu descarcare de ilustratii, vision.people pe date sintetice, UI Playwright (selector, editor, tab Stil, preview react/illus).
**NETESTAT:** FLUX real pe cheia ta (format documentat, nu apelat), Pollinations real, fete reale in `people()` (YuNet/YOLOX nu s-au putut incarca in sandbox), calitatea desenelor/scenelor AI, cat consuma creditele gratuite NVIDIA, iPhone real.


## klipro33 (camera exacta + subtitrari animate)
**Reactie cu camera exacta** (`lay=react`): `vision.find_cam` cauta camera (facecam) ca dreptunghi STATIC: marginile persistente (muchii tari in >=75% din ~10 cadre la 960 px latime) pornind de la fata stabila `ppl[0]`; alege dreptunghiul cu marginile cele mai continue (min 2 laturi reale, restul pot fi marginea cadrului), coboara 2-4 px peste un cadru decorativ si lasa 2 px in interior. Rezultat in `prep.json` -> `cam {x,y,w,h,conf}` (relativ la sursa) sau `null` (atunci Reactie taie dupa fata, ca inainte).
Geometrie: `render.cam_plan` (oglindita in `camPlan` din editor.js, verificat identic pe 80 de cazuri): camera sus, taiata EXACT pe dreptunghi (inaltimea panoului = aspectul camerei, intre 30% si 44% din 1920, sau `ch`); ecranul jos = `Hp = 1920 - Hc`, fereastra aleasa cu `cz` (0 = tot cadrul pe blur, 1 = umple panoul; implicit 0.7) si `sx` (implicit putin spre partea fara camera). Camera marita >1.5x primeste `hqdn3d` inainte si `unsharp` dupa. Cusatura subtitrarilor e la `S['seam']` (nu mereu 960); hook-ul sta sus (`hookcam`).
Spec nou (editor -> render): `cam` (suprascriere manuala), `ch`, `cz`, `sx`, `pz` (zoom pe camera 1-3). Editor, tab Stil la Reactie: previzualizare cu chenar rosu, 3 slidere pentru camera, inaltime, zoom camera, zoom/pozitie ecran, buton „Revino la camera automata”, „Incadreaza camera manual” cand nu e gasita.
**Subtitrari noi** (subs.py + editor.js): `sare` (alb, cuvantul activ rosu cu pop, apar pe rand), `tremur`, `luminos`, `invers`, `aluneca`; `evid` are acum text negru pe culori deschise, alb pe culori inchise. 8 sabloane noi la sfarsitul listei TPL (Alb·Roșu Pop, Roșu Box, Invers, Tremur, Strălucire, Alunecă, Cuvânt alb, Cuvânt roșu), animatii CSS in previzualizare (`kpop`, `ksh`, `kfade`).
Alte: QC dintr-o singura decodare (sunet + cadre negre), master mai curat (crf 22, maxrate 7M) ca sursa pentru randarile din editor, sw cache `klipro33`.
**Testat in sandbox:** find_cam pe video sintetic cu camera (eroare cativa px, fara urme de joc), randare react (camera, swap, cz=1 exact, ch, zoom, fara camera = vechiul mod), toate stilurile noi de subtitrari (ASS), paritate camPlan JS/Python, UI Playwright (sabloane, editor cu tab Stil si slidere).
**NETESTAT:** find_cam pe filmari reale de streameri (fata s-a dat manual in test: YuNet nu s-a putut descarca in sandbox), timpi pe GitHub, calitatea camerei marite de la 1080p, iPhone real.

- klipro34: vision.find_cam stricter (face must be >=16% of cam width, cam <=50% width / 30% area, prefers tight rect around face) so big static layout frames are no longer taken as the camera.


## klipro35 (Reactie fara benzi + ecran plin pe om + subtitrari custom; fara ilustratii)
- **Stiluri clip: doar Auto si Reactie** (`lay`). Plin/Larg/Split nu mai sunt stiluri; „Auto" le alege singur scena cu scena (`tidy_scenes` lipeste scenele < 1,3 s si unesc scenele vecine identice). Ilustratiile au fost scoase complet (illus.py, mode `illus`, FLUX, UI).
- **Reactie**: camera sus (taiata exact), continutul LIPIT dedesubt, fara benzi negre. `vision.react_scan` (4 cadre/s) gaseste dreptunghiul continutului (zona care se misca, in afara camerei) -> `prep.cnt`; `render.cam_plan` face panoul de continut sa umple (cover) forma continutului; `Hc` se alege dupa forma continutului (30-44%).
- **Ecran plin pe om**: cand continutul sta pe loc >= 1,2 s SI se vorbeste (>= 3 cuvinte) -> segment `full` (`vision.react_segs` -> `prep.rsegs`: {a,b,m:'stack'|'full',pop,pa}). `render.full_plan`: crop 9:16 din dreptunghiul camerei; daca ar fi marit > 3,4x, banda pe fundal blur (calitate). **Pop-out**: pe segmentul full, cand omul zice cuvinte de referinta (uite, asta, aia, clipul, zice, a spus...) apare jos clipul intr-un card rotunjit cu chenar rosu (`pop_plan`, PNG-uri `pop_files`, alphamerge+overlay); subtitrarea se muta deasupra cardului (`S['yov']`). Spec: `rs` (trecere pe ecran plin), `rp` auto|always|off, `cz` (acum 1 = umple), `sx`,`sy` (pozitia ferestrei in dreptunghiul continutului). `camPlan/fullPlan/popPlan` din editor.js oglindesc render.py.
- **Subtitrari custom** (`subs.py` + `js/substyle.js`, aceeasi schema `DEF`): font, marime, culoare, MAJ, cuvinte/rand, spatiere, pozitie, contur, umbra, cutie, glow, evidentierea cuvantului activ (culoare/cutie/subliniat/glow), vizibilitate celelalte, cuvinte apar pe rand, animatii cuvant (pop/saritura/tremur/apare) si linie (apare/urca/zoom), cuvinte cheie. Toate stilurile vechi (Karaoke, Neon etc.) si sabloanele au fost scoase; stil implicit „Simplu" (alb, cuvant cu cuvant). Biblioteca: `localStorage.styles` + `config.json.styles` (sync). Constructor = foaie jos (Generare si Editor). Job-ul trimite stilul complet in `style`.
- **API-uri mai putine**: alegerea (NIM) intoarce acum si descrierea + `violates` => verificarea Gemini nu se mai apeleaza (0 apeluri extra); transcript > 60.000 caractere => doar ferestre preselectate local (n*4). Gemini ramane rezerva/descrieri cand AI-ul principal pica.
- Site: camPlan memorat (nu se recalculeaza la fiecare cadru), panou de stiluri mult mai usor (fara 20 de previzualizari), cache sw `klipro35`.
**Testat in sandbox:** react_scan + react_segs pe video sintetic (dreptunghi exact, 2 pauze gasite), randare react (stack/full/pop-out/swap/fara cam/auto), 7 stiluri de subtitrari prin ASS, UI Playwright (Generare, constructor, editor: stack/full/pop, taburi Stil/Subtitrari, payload publish).
**NETESTAT:** pe stream-uri reale (detectia continutului/pauzelor/camerei), YuNet, timpi pe GitHub, iPhone real, fonturile Lilita/Righteous (descarcate in runner).


## klipro36 (Auto: cadrul urmareste vorbitorul | Reactie: camera nu mai apare in continut)
- **Auto, podcast / interviu cu 2 oameni departati** (scene `wide`/`split` cu `n==2`): `vision.spk_segments` urmareste cine vorbeste = miscarea gurii (patrat 64x64 pe fiecare fata, 10 cadre/s, miscarea frunții scazuta) + cuvintele din transcript (doar cand se vorbeste); vot pe 0,9 s, minim 1,8 s pe vorbitor, taietura pe primul cuvant al noului vorbitor (-0,12 s), replici foarte rapide (3+ sub 2,6 s) sau neclar = ramane cadrul larg / split. Cand vorbeste clar unul: scena `crop` 9:16 pe el (`spk`, `tr` = traiectoria lui). Verificare de incredere: miscarea gurii trebuie sa creasca in timpul vorbirii (raport >= 1,2), altfel nu se foloseste (comportamentul vechi). Dezactivare: `spk: false` in job. `pipeline.apply_speaker`, `person_tr`; `tidy_scenes` nu mai uneste scene cu `spk` diferit.
- **Reactie**: `vision.avoid_cam` - daca dreptunghiul continutului cuprinde camera (camera in colt peste joc), continutul se taie la cea mai mare portiune fara camera (stanga/dreapta/sus/jos de ea). Se aplica si pop-out-ului (foloseste acelasi `cnt`). Nu s-a schimbat nimic in editor.js (citeste `cnt` din prep.json).
- `ai.py`: promptul de alegere are reguli noi pentru podcast / interviu / vlog.
- Fisiere schimbate: vision.py, pipeline.py, ai.py, KLIPRO_HANDOFF.md.
**Testat in sandbox:** spk_segments pe video sintetic (2 fete, gura care se misca pe rand: taieturi la 9,08 s si 17,08 s, corecte), avoid_cam (camera in colt jos-stanga si dreapta-sus), apply_speaker + tidy_scenes, randare cu scene `crop` pe vorbitor (1080x1920, fiecare cadru pe omul care vorbeste).
**NETESTAT:** pe podcasturi reale (miscarea gurii la fete mici / profil / mana la gura), pe stream-uri reale, pe GitHub. Pop-out ramane mereu jos. Fara comutator in UI pentru vorbitor.


## klipro37 (Reactie: ecran plin pe om DOAR cand clipul e oprit de tot + pop-out animat)
- **Problema:** miscare mica in clip era luata drept „pauza", deci omul aparea pe ecran plin cat clipul inca mergea. Acum `vision.react_scan` mai decodeaza si la 8 cadre/s si `_frozen_runs` gaseste doar pauzele REALE (cadru identic): sub ~0,1% din pixeli se schimba (prag adaptiv la zgomot, max 0,15%), diferenta medie < 0,2; clipiri scurte (buton/cursor) nu rup pauza daca cadrele de dinainte/dupa sunt la fel; fiecare bucata >= 1 s trebuie sa aiba primul si ultimul cadru la fel. Minim `FRZ_MIN = 1.4 s`. Rezultat in `scan['frz']`; `react_segs` face segment `full` doar cand pauza are si >= 3 cuvinte (omul vorbeste). Prep-urile vechi (fara `frz`) se comporta ca inainte. Daca detectia nu gaseste nicio pauza, ramane `stack` (esec sigur).
- **Pop-out:** `rp` = `auto` (clipul oprit sta jos in card pe tot segmentul; intra la +0,15 s) | `ref` (doar cand spune uite/asta/clipul) | `off`. `always` (vechi) = `auto`. Card = clipul (cadrul oprit) cu chenar rosu + umbra moale, un singur RGBA (`pop_files` -> `pm_*.png` masca, `pb_*.png` cadru cu umbra). Animatie: intra 0,30 s de la 80% cu revenire usoara + urca 44 px + aparitie 0,2 s; iese 0,22 s micsorandu-se 12% + coborand 34 px + dispare 0,2 s (`render.pop_anim` = `popAnim` din editor.js; ffmpeg `scale eval=frame` + `overlay` cu centru fix).
- Fisiere schimbate: vision.py, render.py, pipeline.py (print + rp), js/editor.js, js/app.js, sw.js (cache klipro37), KLIPRO_HANDOFF.md.
**Testat in sandbox:** video sintetic (miscare mare / miscare lenta 40 px/s / 2 pauze, una cu un buton care clipeste 0,3 s), cu si fara zgomot (sigma 1,5 si 3, x264): doar pauzele reale = `frz`, miscarea lenta NU; randare react cu 2 treceri pe ecran plin si pop-out animat (verificat cadru cu cadru: intrare, stat, iesire); sintaxa JS/Python.
**NETESTAT:** stream-uri reale (pragul de pauza pe zgomot real de captura, playere cu overlay mare la pauza), GitHub real, iPhone real, previzualizarea animatiei in editor pe Safari.


## klipro38 (2026-12-28): nume Klips, stilul Auto se afiseaza "Clipping" (valoare interna tot auto), tutorial in Setari (js/tutorial.js), cache sw klipro38. Netestat pe iPhone. Urmeaza: optimizare Clipping + Reactie; apoi versiune de vandut (fiecare cu repo-urile si cheile lui).


## klips39 (2026-12-28): finaluri de clip, hook-uri, avertismente
- `moments.end_sentence`: finalul merge pana la capat de fraza (punctuatie sau pauza >= GAP_END 1,2 s) in limita lungimii max; altfel inapoi la ultima fraza incheiata. TAIL 0,45 s, fara sa intre in cuvantul urmator. Se aplica si pe scorul local. Inainte `min(e, s+hi)` putea taia un cuvant.
- `moments.good_hooks`: scoate hook-uri > 10 cuvinte / 70 caractere, formule goale, copie a primei replici; MAJUSCULE -> normal.
- Reguli neverificate (AI + verificare indisponibile) -> avertisment in `qc`. Campul `qc` se afiseaza acum in Stocare (inainte nu). Se pierde la re-randare din editor.
- Versiune in Setari, cache klipro39.
- Teste: moments.choose cu AI simulat si scor local; sintaxa py/js. Netestat: GitHub, iPhone, video real.
- Ramas (patch 40): reactie, cadrare, subtitrari, viteza, editor, tutorial, stabilitate, butonul de raport.


## klips40 (2026-12-28)
- Reactie: `moments.loud` marcheaza in transcript replicile cu voce ridicata (percentila 90 si 1,5x mediana) pentru AI. Avertismente `react_warn` in `qc` (camera / continut negasit).
- `js/extra.js`: atingi subtitrarea in editor = corectezi cuvintele (acelasi numar; salvat in `spec.fix`); buton raport fara chei in Setari.
- NEVERIFICAT se pastreaza si la re-randare (`spec.unv`).
- Ramas: detectia camerei/pauzelor, pop-out sus, cadrare Clipping, viteza, timpi limita/reincercari, editor, tutorial, pregatire vanzare.

## klips41 (2026-12-28): pauze taiate, randare 60 fps mai usoara
- `render.pause_cuts`: in Clipping (nu Reactie, nu cu B-roll) taie pauzele doar unde nu sunt cuvinte (gol > 0,7 s) SI silencedetect (-32 dB) confirma liniste. Subtitrarile/scenele se muta corect. Dezactivare: `spec.tight=false` (fara buton in UI). Editorul arata in previzualizare si pauzele; in clipul randat dispar.
- Sursa > 31 fps iese la jumatate (60 -> 30), exceptie calitate `maxim`. Sunet: highpass 70 Hz + loudnorm -14, AAC 192k. Hook-ul de la Reactie coborat de la y=60 la 140 (nu intra sub butoanele aplicatiei). Cache sw klipro41.
- Testat: video sintetic (auto/scene/fara taiere/reactie, si fallback). Netestat: GitHub, video real, iPhone.


## klips42 (2026-12-30)
- Stil nou lay=note "Notite" (note.py): fundal deschis, om in card, text kinetic; stilul de subtitrari ales nu se aplica aici; editorul NU are inca previzualizare.
- Silero VAD (silero_vad.onnx + onnxruntime): pauzele nu se taie unde e voce.
- Netestat: GitHub, iPhone, video real cu oameni.

## klips43
- Notițe -> Motion (id intern 'note'). motion.py: Demucs (instalat la prima randare Motion) + afftdn + SFX sintetizate, după QC.
- find_cam încearcă 4 fețe; scor local în ordonarea momentelor; 'voce ridicată' și la Clipping.
- NETESTAT: Demucs, GitHub real, filmări reale.

## klips44
- note.py rescris: Motion = om 9:16 + scene big/card/cerc/X (paleta si ordinea difera pe clip), zoom+vigneta+granulatie (NT.post); SFX cu ton diferit pe clip.
- Ramas: interfata tip aplicatie, editor fara lag, previzualizare Motion in editor, eventual HyperFrames (Apache-2.0) pentru scene mai bogate.

## klipro45 (30 dec)
Motion video = fx.py (cadre PIL/OpenCV + decupare RVM mobilenetv3 local, rvm.onnx din release GitHub). SFX = motion.py. NT/note.py nu mai e folosit la randare. SFX cerute de utilizator. De facut: interfata tip aplicatie, editor tip CapCut cu previzualizare Motion.


## klips46 (31 dec)
Doar interfata: glass.css (alb-negru, liquid glass; blur numai pe antet si bara), js/ui.js (indicator animat pe bara/optiuni, reguli+calitate mutate in 'Mai multe optiuni'), accente rosii -> alb in app.css, sw klips46. Testat: Chromium ecran iPhone, fara date reale. Netestat: iPhone, GitHub. Ramas: reorganizare editor (unelte), previzualizare Motion, carduri Stocare.


## klips47
Generare in 3 carduri (js/ui.js), slider 1-20 clipuri, previzualizari animate de stil, culori (glass.css). clip.yml timeout 350 (de mutat in .github/workflows). Netestat: iPhone, run real cu 20 clipuri (timp, stocare ~40 MB/clip).


## klips48
Tema: negru-alb liquid glass, butoane rosii, umbre rosii subtile (utilizatorul nu a vrut culorile din klips47).

## klips49 (31 dec) Motion v3
- Scoasa decuparea fundalului (RVM). Grafica peste filmarea intreaga: slam, marker, frame, card, ring, count, broll; 6 teme rotite dupa indexul clipului; 5 tranzitii; motion blur; hook animat.
- `agents/*.md` = 5 specialisti (module de cod, NU AI-uri separate); fx/motion citesc liniile din "Setari". `broll/` = fisierele utilizatorului, potrivite dupa nume.
- Urca si folderele agents/ si broll/. clip.yml neschimbat.
- Netestat: GitHub, video real, iPhone, Demucs. Ramas: previzualizare Motion in editor.

## klips50 (31 dec) Motion: glow si fluiditate
- fx.py: glow neon + gradient pe cuvantul mare, litera cu litera (ring/card), iesire lina la final de scena, particule, tranzitii noi sweep/spin. Setari: agents/vfx.md (glow, particule).
- Testat doar pe video sintetic in sandbox. NETESTAT: GitHub, video real, iPhone, timpul de randare in plus.

## klips51 (31 dec) Motion: poveste cartoon + colaj
- story.py (nou): carduri cartoon animate pe 13 teme (cuvinte cheie RO/EN, fara API), card jos pe piept; scene full-screen grid/paper/cream/navy (la 2 din 3 clipuri); tranzitie hartie rupta; SFX noi in motion.py, volume in agents/sfx.md.
- Agenti noi (fisiere de reguli, nu AI separate): storyboard (are setari), personaj, decor, colaj, tranzitii.
- Referinta: clip before/after marksoy (stil colaj). Scenele cu om decupat nu se fac (utilizatorul nu vrea decupare).
- Testat pe video sintetic. NETESTAT: GitHub, video real (pozitia cardului fata de fata), iPhone, sunetul ascultat.

## klips52 (31 dec) Motion kinetic (dupa referintele utilizatorului)
- kinetic.py inlocuieste cardurile cartoon (story.py ramane, nefolosit): tipografie Poppins + DM Serif italic, ecrane pline (crem/cerc/accent), scena cu grila, tranzitii blur/flash. 3 palete dupa index. Setari: agents/kinetic.md.
- Font nou fonts/Poppins-Bold.ttf (OFL). clip.yml neschimbat.
- Colajele cu poze decupate/bani/obiecte din referinte NU se pot fara fisiere proprii (broll/) sau API.
- Testat doar pe video sintetic/referinta in sandbox. NETESTAT: GitHub real, timp de randare.
