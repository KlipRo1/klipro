# KLIPRO — document de predare (pentru un chat nou)

**Versiune:** 2026-12-06 (după: subtitrări noi 9 stiluri + culoare/font/poziție/mărime/litere/cuvinte pe rând, hook animat în 3 design-uri, bară de progres, zoom mai vizibil).

Încarcă acest fișier + `klipro-public.zip` în chatul nou și spune-i lui Claude: „Citește KLIPRO_HANDOFF.md și continuă proiectul de aici."

## 1. Utilizatorul și cum vrea să se lucreze
- Vorbește română, informal. Vrea răspunsuri **scurte, pe pași**, pe telefon (iPhone 12). Laptopul e foarte slab (Core 2 Duo, 8 GB, fără GPU), deci **nimic greu local**.
- Face clipping pentru campanii cu reguli (ce are voie / nu are voie în clip). Vrea clipuri curate, fără „AI slop", cu hook, subtitrări simple și tracking bun.
- **Cost zero.** Maxim 2 chei obligatorii (Groq + Gemini); cheia NVIDIA NIM e opțională.
- Când zice „gata", vrea cod complet + instrucțiuni pas cu pas. Preferă să construiască cu Claude, nu cu Copilot.
- Nu trebuie lăsat să trimită token/chei/cookies în chat (a făcut-o de câteva ori; tokenul a fost revocat).
- Dacă primește ceva stricat se enervează: **testează înainte să livrezi** și spune clar ce n-ai putut verifica.

## 2. Ce e proiectul
O unealtă pentru telefon: lipești un link YouTube + regulile campaniei → obții mai multe clipuri verticale (9:16) alese de AI, cu crop pe față, subtitrări, hook text, pauze tăiate, audio la -14 LUFS. Totul rulează gratis pe GitHub.

## 3. Arhitectură (nu se schimbă numele de mai jos, aplicația depinde de ele)
- **Repo public** `KlipRo1/klipro` (GitHub Pages: `https://klipro1.github.io/klipro/`):
  `index.html` (PWA într-un singur fișier, JS simplu), `sw.js`, `manifest.webmanifest`, icoane, `prev/*.mp4` (previzualizări stiluri subtitrări), `pipeline.py`, `store.py`, `.github/workflows/clip.yml` (input `job`), `.github/workflows/clean.yml` (input `mode`: old | all | import; cron la 6 h).
- **Repo privat** `KlipRo1/klipro-storage`: `config.json` (chei groq/gemini/nvidia + opțiuni UI salvate), `cookies.txt` (opțional, rezervă), `jobs/<id>.json`, `progress/<id>.json`, `results/<id>.json`, branch `clips` (clipurile gata + `index.json`).
- **Secret** `STORAGE_TOKEN` în repo-ul public = același token fine-grained ca în aplicație (ambele repo-uri, Actions + Contents: Read and write).
- **Flux:** PWA scrie `jobs/<id>.json` (Contents API) → pornește `clip.yml` cu input `job` → runner-ul face checkout la ambele repo-uri → `pipeline.py` → progres în `progress/<id>.json` (PWA citește la 5 s) → `store.py publish` pune clipurile pe branch `clips` → `results/<id>.json`.
- **Setări în PWA:** un singur buton **Salvează** (retry la 409, mesaje clare), „Schimbă" pe fiecare cheie, card „Stare", QR pentru conectarea telefonului (link `#c=<base64 url-safe>`, hash-ul se șterge după import). Biblioteca QR (qrcode-generator) se încarcă de pe CDN; dacă nu merge, apare linkul.

## 4. Pipeline (`pipeline.py`) — ce face și DE CE
1. **Descărcare:** întâi doar audio, apoi doar secvențele alese ≤1080p. `yt-dlp` cu lanț de clienți FĂRĂ cookies: `tv_samsung,visionos,web` → `android_vr` → `default,mweb`, `--js-runtimes node`, `-4`, bgutil PO-token (docker, în fundal). Workflow: 1) anonim, 2) anonim prin Cloudflare WARP (`viperadnan-git/setup-warp`), 3) cookies doar dacă sunt salvate. Motiv: YouTube blochează IP-urile GitHub; cookies pot chiar strica alegerea clientului.
2. **Transcriere:** Groq `whisper-large-v3`, limba `ro`, cuvinte + segmente, audio mono 16 kHz tăiat în bucăți de 20 min (limita de 25 MB).
3. **AI în 3 pași** (`llm()` încearcă furnizorii pe rând; unul căzut e marcat „mort" pentru restul rulării):
   - candidați (2× numărul cerut, max 16): Gemini → NVIDIA → **Groq pe ferestre de 8 min** (rezervă, nu cere cheie nouă);
   - judecător (note 1–10 + `violates`): NVIDIA → Gemini → Groq;
   - hook-uri (3 variante, alege una, `alts`, descriere + hashtag-uri): NVIDIA → Gemini → Groq. „Stil hook": auto/întrebare/șoc/citat.
   - Gemini: modelele se descoperă din API (`/v1beta/models`), cu lista veche ca rezervă. NIM: lista `/v1/models` → `deepseek-ai/deepseek-v4-flash*` (cel mai nou), apoi `v4-pro`, `llama-3.3-70b`, `gpt-oss-120b`; `chat_template_kwargs: {thinking: false}`. ID-urile se schimbă des (v4-flash a fost înlocuit de `-0731`).
4. **Limite de clip:** capetele se potrivesc pe marginile segmentelor Whisper (replici întregi).
5. **Tăieturi pe liniște reală:** pauze > 0,4 s se scurtează la ~0,25 s. Fiecare punct de tăiere cade în cel mai liniștit punct din audio (energie la 10 ms) lângă cuvânt; ~0,22 s lead-in, ~0,3 s tail. Fade 10 ms la fiecare tăietură.
6. **Scene și layout:** detectare scene cu ffmpeg (`select='gt(scene,0.30)'`), în plus schimbare de layout când numărul de fețe se schimbă stabil ≥1 s. Pe fiecare scenă: 1 față (sau toate încap într-un crop 9:16) → crop urmărit; 2 fețe departe → **stivuit sus/jos** (subtitrarea pe mijloc, `\an5\pos(540,960)`); 3+ → **cadru larg cu fundal blurat**. Opțiune „Doar crop". Detector: YuNet (OpenCV, model descărcat) cu Haar ca rezervă. Fețele mai mici de 3,5% din lățime se ignoră.
7. **Randare:** un singur `filter_complex` per clip, cu surse `movie=` per segment (un graf cu `trim`+`concat` pe o singură intrare a folosit ~4 GB RAM; `movie=` ~0,6 GB). Zoom prin `scale eval=frame` (pași la ~3 s, pulsuri pe replici cheie, creep lent), `unsharp`, subtitrări ASS, `loudnorm -14 LUFS`. Encodare x264 `veryfast`, `crf 22 maxrate 7M` (fișiere mici: GitHub refuză >100 MB, iPhone eșuează la descărcări uriașe). 3 clipuri în paralel.
8. **Stiluri subtitrări** (ASS; opțiuni în job: `cap` karaoke|evid|word|clasic|colorat|neon|cutie|simplu|fara, `color` #hex, `font` impl|montserrat|poppins|anton|bebas|bangers|archivo, `pos` sus|mijloc|jos, `size` mic|normal|mare, `lit` model|maj|norm, `wpl` 0-5 (0=auto), `hookd` cutie|neon|galben). Fonturile Poppins/Anton/Bebas/Bangers/Archivo se descarcă la rulare în `fonts/` (raw.githubusercontent.com/google/fonts), randarea folosește `ass=...:fontsdir=fonts`; Montserrat vine din apt. Valorile vechi `hormozi|pop|minimal` se mapează pe `evid|word|simplu`. Hook: pop-in animat (scale + mișcare), design cutie roșie / neon în culoarea aleasă / text mare. Efecte AI: bară roșie de progres jos, zoom ~3,5% creep + pulsuri 8% pe replici cheie, `eq` contrast 1.05 / saturație 1.1. Zone sigure: jos 640 px, sus 520 px, hook 300 px.
9. **Rezultat:** `clipN.mp4`, `thumbN.jpg`, `meta.json` (hook, desc, alts, reason, score, dur), `result.json` cu timpi pe etape (`descarcare_audio`, `transcriere`, `selectie_ai`, `randare`, `total`).

## 5. Stocare (`store.py`) — DE CE
Fișierele din „Releases" **nu pot fi citite din browser** (fără CORS) → previzualizarea și descărcarea au picat. Acum clipurile sunt pe branch-ul orfan `clips` al repo-ului privat, **comprimat într-un singur commit la fiecare publicare** (fără umflarea istoricului). `index.json` listează rulările; PWA citește fișierele cu Git Blobs API (`Accept: application/vnd.github.raw+json`, api.github.com are CORS), cu progres și reîncercări; pe iPhone „Salvează în Poze" prin `navigator.share`. Moduri: `publish | old (șterge >48 h) | all | import` (mută clipuri vechi din Releases). „Șterge tot" pornește `clean.yml` cu `mode=all`.

## 6. Ce a fost testat și ce NU
**Testat local (sandbox, ffmpeg + Playwright, cu GitHub/Groq/Gemini/yt-dlp simulate):** tot pipeline-ul cap-coadă, layout-urile (față urmărită / stivuit / larg, verificate vizual pe fețe desenate), tăieturi pe liniște, loudness, rezerva Groq când Gemini e blocat, `store.py` pe un repo git local, interfața (salvare cu conflict reîncercat, ediție selectivă, QR, conectare telefon, stocare, progres).
**Confirmat de utilizator pe GitHub real:** generare de clipuri cap-coadă, preview în Stocare, descărcare pe PC.
**Patch 2026-12-06 testat:** toate cele 9 stiluri + combinații de font/culoare/poziție/hook randate cu ffmpeg+libass (cadre verificate vizual); interfața cu Playwright (selectare, preview live, fără erori JS). **NETESTAT:** pipeline complet pe GitHub cu stilurile noi, descărcarea fonturilor pe runner, animațiile în mișcare (am verificat doar cadre statice), \blur/glow pe iPhone.
**Neconfirmat:** descărcare cu „Salvează în Poze" pe iPhone după ultimele schimbări; calitatea pe episoade reale (praguri față/scenă), cheia NVIDIA reală, QR (CDN), rezerva Groq pe GitHub real.
**Observații din ultima rulare reală:** pasul `install` a durat **8 min 5 s** (din ~10 min total) → prima prioritate de optimizat; fără cookies direct a eșuat rapid, **prin WARP descărcarea a mers**; o rulare a căzut la AI (probabil limită Gemini), a doua zi a mers.

## 7. Probleme întâlnite → soluții (să nu se repete)
- 401 = token greșit/expirat; secretul `STORAGE_TOKEN` trebuie să fie identic cu tokenul din aplicație.
- 422 la pornire = `clip.yml` greșit/dezactivat; aplicația diagnostichează prin `GET /actions/workflows`.
- 409 la scrieri concurente în Contents API → coadă de scrieri + retry.
- iOS Safari: input ≥16 px, fără zoom la dublu-tap, autoplay oprit în Low Power Mode, `share()` cere gest al utilizatorului.
- Orice 429 de la Gemini la fiecare model → nu mai dormi, treci la următorul furnizor.

## 8. Fișiere și versiuni
Pachetul curent: `klipro-public.zip` (index.html, pipeline.py, store.py, sw.js, manifest, icoane, clip.yml, clean.yml, prev/*.mp4). Pentru update se urcă `index.html`, `pipeline.py`, `sw.js`; `clip.yml`/`clean.yml` se înlocuiesc doar când se spune explicit (se lipește conținutul în editorul GitHub; `.github/workflows/...` se creează prin redenumirea fișierului cu calea completă).

## 9. TODO prioritizat
0. Utilizatorul vrea montaj mai bogat decât crop (hook-uri animate, neon etc.): următorii pași posibili = emoji/sunet la momente cheie, B-roll, tranziții, hook cu cuvinte care apar pe rând.
1. **Instalarea de 8 min:** împarte `install` în pași cu timp vizibil (apt, pip, docker), rulează apt și pip în paralel, `--no-install-recommends`, docker în fundal; vezi ce e lent înainte să presupui.
2. Măsoară timpii reali din `result.json` și optimizează (de ex. renunțare sigură la `--force-keyframes-at-cuts`, randare per clip în joburi separate).
3. Reglaj pe episoade reale: praguri scenă/față, hook-uri, alegerea momentelor.
4. Posibil: detectare vorbitor activ (audio-vizual) pentru scene cu 3+ oameni; „cold open"; pas de verificare a regulilor.
5. Teste automate offline în CI (video sintetic + stub-uri) și `actionlint`.

## 10. Cum se testează în sandbox (de refăcut în chatul nou)
Sursă sintetică 1080p cu mai multe scene + audio cu rafale de „vorbire" aliniate la cuvinte (cu decalaj deliberat față de timestamp-uri), `yt-dlp`/Groq/Gemini/NIM simulate (monkeypatch pe `subprocess.run` și `requests`), detector de fețe înlocuit cu poziții false pe scenă. Interfața: Playwright cu `page.route('https://api.github.com/**')` și un depozit fals în memorie.

## 11. Regula de lucru la fiecare patch
- În chatul nou: atașează `klipro-public.zip` + acest fișier, spune ce vrei schimbat.
- Claude modifică doar fișierele necesare, **testează local** (ffmpeg + Playwright cu stub-uri) și spune clar ce n-a putut verifica.
- La finalul fiecărui patch, Claude dă ÎNAPOI cele două fișiere actualizate: `klipro-public.zip` (cu schimbările) și `KLIPRO_HANDOFF.md` (cu secțiunile 6 „testat/netestat", 8 „fișiere și versiuni", 9 „TODO" și linia „Versiune" puse la zi).
- Update în GitHub: se urcă doar fișierele schimbate; workflow-urile (`clip.yml`, `clean.yml`) se înlocuiesc doar când patch-ul le schimbă, și se spune explicit.

## 12. Istoric patch-uri
- 2026-12-06: UI subtitrări ca în capturile utilizatorului (grilă 9 stiluri, culoare, font, poziție, mărime, litere, cuvinte pe rând, preview live), 3 design-uri de hook animat, bară de progres, zoom mai vizibil, grading ușor. Fișiere schimbate: `index.html`, `pipeline.py`, `sw.js`. Workflow-urile NU s-au schimbat. `prev/*.mp4` nu mai sunt folosite.
- 2026-12-05: pipeline cu 3 pași AI (candidați → judecător → hook-uri), NVIDIA NIM opțional, tăieturi pe liniște, layout pe scene (crop / stivuit / larg cu blur), stil „Simplu alb", rezervă Groq pe ferestre când Gemini/NIM eșuează (furnizorii căzuți sunt sărați pentru restul rulării), aplicația arată detaliile erorii.
