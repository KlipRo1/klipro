// KLIPRO - aplicatia: taburi, Generare, Stocare, lista Editor, Setari, pornire. (API/joburi: github.js | editor: editor.js)
const MAIN=['gen','stor','edt','set'];
function tab(n){MAIN.forEach((x,i)=>{$('#'+x).hidden=x!=n;$$('.dock button')[i].classList.toggle('on',x==n)});$('#ht').textContent={gen:'',stor:'Stocare',edt:'Editor',set:'Setări'}[n];L.tab=n;scrollTo(0,0);if(n=='stor')load();if(n=='set')check();if(n=='edt')refreshIndex().then(renderEdt)}
window.addEventListener('resize',()=>{if(E){fitCv();E.okey=null;E.redraw=1}});
function setSeg(k,v){O[k]=String(v);const sg=$(`#gen .seg[data-k=${k}]`);if(sg)[...sg.children].forEach(x=>x.classList.toggle('on',x.dataset.v==String(v)))}
document.addEventListener('click',e=>{const b=e.target.closest('#gen .seg button');if(b){setSeg(b.parentElement.dataset.k,b.dataset.v);return}const c=e.target.closest('#stl .tcd');if(c){if(c.dataset.new)newStl();else{O.sid=c.dataset.id;renderStl()}}const l=e.target.closest('#lays .lcd');if(l){O.lay=l.dataset.l;renderLays()}});
document.addEventListener('change',e=>{const t=e.target;if(t.dataset&&t.dataset.o)O[t.dataset.o]=t.checked?'1':'0'});
async function paste(){try{$('#u').value=(await navigator.clipboard.readText()).trim();L.u=$('#u').value}catch{toast('Lipește linkul manual')}}
function renderLays(){const el=$('#lays'),x=el.scrollLeft,y=O.lay;el.innerHTML=LAYS.map(l=>`<div class="lcd${y==l[0]?' on':''}" data-l="${l[0]}">${layIc(l[0])}<b>${l[1]}</b><span>${l[2]}</span></div>`).join('');el.scrollLeft=x;
 $('#layx').innerHTML=y=='react'?`<label class="lbl">Ordine</label><div class="seg" data-k="swap"><button data-v="0">Cameră sus</button><button data-v="1">Conținut sus</button></div><div class="chk" style="margin-top:10px"><input type="checkbox" id="o_rs" data-o="rs" ${O.rs=='1'?'checked':''}> Când omul oprește clipul și vorbește, trece pe ecran plin cu el (doar la pauză reală)</div><label class="lbl">Clipul din reacție, ca pop-out peste el</label><div class="seg" data-k="rp"><button data-v="auto">Cât e oprit</button><button data-v="ref">Doar la „uite”</button><button data-v="off">Oprit</button></div><small style="display:block;margin-top:8px">Camera sus, tăiată exact, conținutul lipit sub ea, fără benzi negre. Merge când sursa e un stream cu cameră în colț. Pe celelalte surse cade pe Auto.</small>`:'<small style="display:block;margin-top:8px">Clipping alege singur pe tot clipul, scenă cu scenă: plin pe om, larg sau split.</small>';
 if(y=='react'){setSeg('swap',O.swap);setSeg('rp',O.rp)}}
function renderStl(){const el=$('#stl'),x=el.scrollLeft,lib=LIB();if(!lib.some(s=>s.id==O.sid))O.sid=lib[0].id;
 el.innerHTML=lib.map(s=>{const b=subBox(['asta','e','tare'],1,s,.2,[]);return`<div class="tcd big${O.sid==s.id?' on':''}" data-id="${s.id}"><b style="${b.css}">${b.html}</b><span>${esc(s.name)}</span></div>`}).join('')+'<div class="tcd big add" data-new="1"><b>+</b><span>Stil nou</span></div>';el.scrollLeft=x;
 $('#stlb').innerHTML=`<button class="ghost" onclick="editStl()">Personalizează „${esc((lib.find(s=>s.id==O.sid)||{}).name||'')}”</button>`}
function editStl(){const s=LIB().find(x=>x.id==O.sid)||LIB()[0];openBuilder(s,{id:s.id,onSave:n=>{O.sid=n.id;renderStl()},onDel:()=>{O.sid='';renderStl()}})}
function newStl(){openBuilder({...DEF},{name:'',onSave:n=>{O.sid=n.id;renderStl()}})}
function applyOpts(q){$('#ru').value=q.rules||'';['n','len','q'].forEach(k=>q[k]&&setSeg(k,q[k]));['subs','hook','blur','fx'].forEach(k=>{if(q[k]!=null){O[k]=String(q[k]);const c=$('#o_'+k);if(c)c.checked=O[k]=='1'}});['lay','swap','rs','rp','sid'].forEach(k=>{if(q[k]!=null)O[k]=String(q[k])});if(O.rp=='always')O.rp='auto';if(O.lay!='react'&&O.lay!='note')O.lay='auto';renderLays();renderStl()}
function renderGen(){renderJobs()}
/* ---------- Generare: un tap = o singura lucrare ---------- */
async function saveOpts(o){await patchCfg(c=>{c.opts=o});CFG.opts=o}
let GB=0;async function startGenerate(){if(GB)return;GB=1;const b=$('#gb');b.disabled=true;
 try{if(!S.t){toast('Conectează-te întâi în Setări');return tab('set')}
  const url=$('#u').value.trim();if(!/^https?:\/\/\S+$/.test(url))return toast('Lipește un link YouTube valid');
  if(JOBS.some(j=>!j.done&&j.kind=='generate'&&vid(j.url)==vid(url)))return toast('Acest link se procesează deja.');
  const ln=O.len.split('-').map(Number),rules=$('#ru').value.trim();
  const job={url,rules,n:+O.n,min:ln[0],max:ln[1],quality:O.q,subs:O.subs=='1',hook:O.hook=='1',blur:O.blur=='1',fx:O.fx=='1',lay:O.lay,swap:O.swap=='1',rs:O.rs=='1',rp:O.rp,style:styleOnly(LIB().find(s=>s.id==O.sid)||LIB()[0])};
  await saveOpts({rules,n:O.n,len:O.len,q:O.q,subs:O.subs,hook:O.hook,blur:O.blur,fx:O.fx,sid:O.sid,lay:O.lay,swap:O.swap,rs:O.rs,rp:O.rp});
  await startJob('generate',job,url.replace(/^https?:\/\/(www\.)?/,''),{url,n:job.n});toast('Pornit. Poți ieși din aplicație, generarea continuă.',5500)}
 catch(e){toast(e.message,5500)}finally{GB=0;b.disabled=false;renderGen()}}
/* ---------- index: ce se actualizeaza cand se schimba stocarea ---------- */
function onIndex(){renderEdt();if(!$('#stor').hidden)renderStor();prefetchAll()}
/* ---------- Stocare: clipuri finite ---------- */
function allClips(){const hb=+L.hide||0,out=[];IX.runs.forEach(run=>{const age=Date.now()-run.ts*1000;if(age>172800e3||run.ts*1000<hb)return;run.clips.forEach(t=>out.push({run,t,age,g:run.id.replace(/_c\d+$/,'')}))});
 const gt={};out.forEach(x=>{gt[x.g]=Math.max(gt[x.g]||0,x.run.ts)});return out.sort((a,b)=>gt[b.g]-gt[a.g]||(b.t.score||0)-(a.t.score||0))}
const THB={};
function renderStor(){const el=$('#list'),cl=allClips();
 if(!cl.length){renderStor.sig='';el.innerHTML=LOADING?'<div class="vc sk"></div><div class="vc sk"></div>':'<div class="empty"><svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="4"/><path d="M10 9l5 3-5 3z"/></svg><b>Niciun clip încă</b><small>Pune un link în Generare și clipurile apar aici.</small><button class="p" onclick="tab(\'gen\')">Generează clipuri</button></div>';return}
 const sig=cl.map(x=>x.run.id+x.t.pid+x.t.sha+Math.round(x.age/36e5)).join();if(sig===renderStor.sig&&el.children.length)return;renderStor.sig=sig;const top=scrollY;el.innerHTML='';
 cl.forEach(({run,t,age})=>{const left=Math.max(1,Math.round(48-age/36e5)),d=document.createElement('div');d.className='vc';
  d.innerHTML=`<div class="ph"></div><div class="vb"><b>${esc(t.title||t.hook||t.file)}</b><small>${t.dur?Math.round(t.dur)+' s · ':''}se șterge în ${left} h</small>${t.desc?`<p class="vd">${esc(t.desc)}</p>`:''}${t.qc&&t.qc.length?`<p class="vd" style="color:#e5252a">Atenție: ${esc([].concat(t.qc).join(' · '))}</p>`:''}<button class="edb">Editează</button></div>`;
  if(t.tsha){const k=t.tsha;if(THB[k])d.querySelector('.ph').prepend(THB[k].cloneNode());else blob(k,run.id,t.thumb,'image/jpeg').then(bl=>{const i=new Image();i.src=URL.createObjectURL(bl);THB[k]=i;d.querySelector('.ph').prepend(i.cloneNode())}).catch(()=>{})}
  d.querySelector('.edb').onclick=e=>{e.stopPropagation();editClip(t.pid)};d.onclick=()=>openM(run,t);el.append(d)});scrollTo(0,top)}
let LOADING=false;
async function load(){if(!S.t)return;LOADING=!IX.runs.length;renderStor();await refreshIndex();LOADING=false;renderStor();prefetchAll()}
function editClip(pid){if(E)return;const w=IX.work.find(x=>x.kind=='prep'&&x.id==pid);if(!w)return toast('Sursa pentru editare nu mai există (au trecut 48 h sau ai șters tot).',5500);closeM();openEditor(w)}
async function openM(run,t){const v=$('#mv'),sv=$('#msv'),ios=/iPhone|iPad|iPod/.test(navigator.userAgent);v.removeAttribute('src');document.body.classList.add('lock');$('#mt').textContent=t.title||t.hook||t.file;$('#mr').textContent=[t.hook,t.dur?Math.round(t.dur)+' s':''].filter(Boolean).join(' · ');
 $('#mdsc').textContent=t.desc||'';$('#mdsc').style.display=t.desc?'block':'none';$('#mcp').style.display=t.desc?'block':'none';$('#mme').onclick=()=>editClip(t.pid);$('#md').classList.add('s');
 $('#mgh').href=`https://github.com/${S.o}/${S.v}/blob/clips/${run.id}/${t.file}`;sv.disabled=true;sv.textContent='Se descarcă…';$('#mst').textContent='Se descarcă clipul…';let bl=null;
 $('#msv').onclick=()=>{if(!bl)return;const f=new File([bl],t.file,{type:'video/mp4'});if(navigator.canShare&&navigator.canShare({files:[f]}))navigator.share({files:[f]}).catch(e=>{if(e.name!='AbortError')toast('Nu pot salva: '+e.name+'. Încearcă Deschide în GitHub.',5000)});else Object.assign(document.createElement('a'),{href:URL.createObjectURL(bl),download:t.file}).click()};
 $('#mcp').onclick=()=>{navigator.clipboard.writeText((t.title?t.title+'\n':'')+(t.desc||'')).then(()=>toast('Text copiat')).catch(()=>toast('Nu pot copia'))};
 try{bl=await blob(t.sha,run.id,t.file,'video/mp4',(g,l,t2)=>{$('#mst').textContent=t2?`Eroare de rețea, reîncerc (${t2}/3)…`:`Se descarcă… ${(g/1e6).toFixed(1)}${l?' / '+(l/1e6).toFixed(1):''} MB`});
  v.src=URL.createObjectURL(bl);$('#mst').textContent='';sv.disabled=false;sv.textContent=ios?'Salvează în Poze':'Descarcă';v.play().catch(()=>{})}
 catch(e){$('#mst').textContent='Nu am putut descărca clipul ('+(e.name||'')+': '+e.message+'). Folosește Deschide în GitHub.';sv.textContent='Indisponibil'}}
function closeM(){const v=$('#mv');v.pause();if(v.src)URL.revokeObjectURL(v.src);v.removeAttribute('src');$('#md').classList.remove('s');document.body.classList.remove('lock')}
const dispatchClean=async m=>{const r=await api(`/repos/${S.o}/${S.p}/actions/workflows/clean.yml/dispatches`,{method:'POST',body:JSON.stringify({ref:'main',inputs:{mode:m}})});if(!r.ok)throw new Error(r.status==404?'Lipsește clean.yml din repo-ul public.':explain(r.status))};
async function clr(){if(!confirm('Ștergi toate clipurile și sursele de editare? Nu se mai poate anula.'))return;
 try{await dispatchClean('all');L.hide=Date.now();IX={runs:[],work:[]};Object.keys(L).filter(k=>k.startsWith('d_')).forEach(k=>delete L[k]);renderStor();renderEdt();toast('Se șterge… durează ~30 s')}catch(e){toast(e.message,5000)}}
/* ---------- tab Editor: proiecte deschise / ciorne ---------- */
function renderEdt(){const el=$('#edl');if(!el)return;const rows=IX.work.filter(w=>w.kind=='prep'&&Date.now()/1000-w.ts<172800).sort((a,b)=>b.ts-a.ts);
 el.innerHTML=rows.length?rows.map(w=>`<div class="pr"><div><b>${esc(w.title||'Clip')}</b><small>${L['d_'+w.id]?'ciornă salvată':'gata de editat'} · se șterge în ${Math.max(1,Math.round(48-(Date.now()/1000-w.ts)/3600))} h</small></div><button class="${L['d_'+w.id]?'sec':''}" onclick="openProj('${w.id}')">${L['d_'+w.id]?'Continuă':'Deschide'}</button></div>`).join(''):'<div class="m">Niciun clip de editat încă. Generează clipuri sau deschide unul din Stocare.</div>'}
function openProj(id){const w=IX.work.find(x=>x.id==id);if(w&&!E)openEditor(w)}
/* ---------- setari ---------- */
const SEC=[{k:'groq',t:'Cheie Groq (transcriere)'},{k:'nvidia',t:'Cheie NVIDIA NIM (Qwen 3.5)',opt:1},{k:'gemini',t:'Cheie Gemini (verificare + descrieri)',opt:1},{k:'pexels',t:'Cheie Pexels (B-roll)',opt:1}];
function renderSec(){$('#secs').innerHTML=SEC.map(s=>{const has=HAS[s.k],ed=ED.has(s.k)||!has;
 return `<div class="sec2"><div class="sh"><b>${s.t}</b><span class="tag ${has?'ok':(s.opt?'opt':'no')}">${has?'salvat ✓':(s.opt?'opțional':'lipsește')}</span></div><div class="kv">`+(ed?`<input id="f_${s.k}" type="password" autocomplete="off" placeholder="Lipește cheia${has?' nouă':''}">`+(has?`<button class="lnk" onclick="cancel('${s.k}')">Anulează</button>`:''):`<div class="pv">${esc(PRE[s.k]||'')}</div><button class="lnk" onclick="edit('${s.k}')">Schimbă</button>`)+'</div></div>'}).join('')}
function eye(){const i=$('#s_t');i.type=i.type=='password'?'text':'password'}
function edit(k){ED.add(k);renderSec();$('#f_'+k).focus()}function cancel(k){ED.delete(k);renderSec()}
const mask=v=>v?(v.length>10?v.slice(0,4)+'…'+v.slice(-4):'••••••'):'';
async function check(){['o','t','p','v'].forEach(k=>{const e=$('#s_'+k);if(document.activeElement!==e)e.value=S[k]||''});
 if(!S.t){HAS={};PRE={};renderSec();$('#chk').textContent='Completează conectarea și apasă Salvează.';$('#warn').hidden=true;return}
 const o=[];let r=await api(R());
 if(r.ok){o.push(['Repo privat găsit',1]);if(!(await r.json()).private)o.push(['ATENȚIE: repo-ul privat e PUBLIC. Fă-l privat.',0])}else{o.push([explain(r.status),0]);HAS={};renderSec();$('#chk').innerHTML=o.map(x=>`<div style="color:var(--r2)">✗ ${esc(x[0])}</div>`).join('');return}
 CFG=await loadCfg();HAS={groq:!!CFG.groq,gemini:!!CFG.gemini,nvidia:!!CFG.nvidia,pexels:!!CFG.pexels};if(adoptRemoteStyles(CFG))renderStl();PRE={groq:mask(CFG.groq),gemini:mask(CFG.gemini),nvidia:mask(CFG.nvidia),pexels:mask(CFG.pexels)};
 const c=await api(`${R()}/commits?path=cookies.txt&per_page=1`),cj=c.ok?await c.json():[];HAS.cookies=cj.length>0;PRE.cookies=cj.length?'salvate ✓ ('+new Date(cj[0].commit.author.date).toLocaleDateString('ro')+')':'';$('#ckst').textContent=PRE.cookies;
 if(!window._ap&&CFG.opts){window._ap=1;applyOpts(CFG.opts)}
 if(!ED.size)renderSec();const ok=HAS.groq;$('#warn').hidden=ok;$('#hs').innerHTML=ok?'<u></u>ok':'';
 $('#chk').innerHTML=o.map(x=>`<div style="color:${x[1]?'#86efac':'var(--r2)'}">${x[1]?'✓':'✗'} ${esc(x[0])}</div>`).join('')}
async function saveAll(){const b=$('#sv'),st=$('#sst');b.disabled=true;b.textContent='Se salvează…';st.style.color='#86efac';st.textContent='';const done=[];
 try{const n={o:$('#s_o').value.trim(),t:$('#s_t').value.trim(),p:$('#s_p').value.trim()||'klipro',v:$('#s_v').value.trim()||'klipro-storage'};
  if(!n.o||!n.t)throw new Error('Completează utilizatorul și tokenul GitHub.');S=n;L.k=JSON.stringify(S);done.push('conexiune');
  const r0=await api(R());if(!r0.ok)throw new Error(explain(r0.status));if(!(await r0.json()).private)throw new Error('Repo-ul privat e public. Fă-l privat în GitHub, apoi salvează din nou.');
  const ch={};SEC.forEach(s=>{const e=$('#f_'+s.k);if(e&&e.value.trim())ch[s.k]=e.value.trim()});const ck=$('#f_cookies').value.trim();if(ck)ch.cookies=ck;
  if(SEC.some(s=>ch[s.k])){const c=await loadCfg();SEC.forEach(s=>{if(ch[s.k]){c[s.k]=ch[s.k];done.push(s.t.replace('Cheie ','').split(' (')[0])}});await putf('config.json',JSON.stringify(c))}
  if(ch.cookies){await putf('cookies.txt',ch.cookies+'\n');done.push('cookies')}
  ED.clear();$('#f_cookies').value='';st.textContent='Salvat ✓ '+done.join(' · ');toast('Salvat ✓')}
 catch(e){st.style.color='var(--r2)';st.textContent=(done.length?'Salvat: '+done.join(', ')+'. ':'')+'Eroare: '+e.message}
 b.disabled=false;b.textContent='Salvează';await check()}
const b64u=s=>btoa(s).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');
function link(){return location.origin+location.pathname+'#c='+b64u(JSON.stringify(S))}
function lib(){return window.qrcode?Promise.resolve():new Promise((ok,no)=>{const s=document.createElement('script');s.src='https://cdn.jsdelivr.net/npm/qrcode-generator@1.4.4/qrcode.js';s.onload=ok;s.onerror=()=>{const t=document.createElement('script');t.src='https://cdnjs.cloudflare.com/ajax/libs/qrcode-generator/1.4.4/qrcode.min.js';t.onload=ok;t.onerror=no;document.head.append(t)};document.head.append(s)})}
async function qr(){if(!S.t)return toast('Salvează întâi conexiunea');const b=$('#qrbox');b.textContent='Se generează…';
 try{await lib();const q=qrcode(0,'L');q.addData(link());q.make();b.innerHTML='<img alt="QR" src="'+q.createDataURL(5,2)+'"><small>Scanează cu camera iPhone-ului și apasă linkul. Codul conține tokenul, nu-l arăta nimănui.</small>'}
 catch{b.innerHTML='<small>Nu am putut genera codul QR. Deschide acest link pe telefon:</small><input readonly value="'+esc(link())+'" onclick="this.select()">'}}
/* ---------- pornire ---------- */
if(location.hash.startsWith('#c=')){try{S=JSON.parse(atob(location.hash.slice(3).replace(/-/g,'+').replace(/_/g,'/')));L.k=JSON.stringify(S);history.replaceState(null,'',location.pathname);setTimeout(()=>toast('Conectat ✓ Cheile se încarcă automat'),400)}catch{}}
$('#u').value=L.u||'';$('#u').addEventListener('input',e=>{L.u=e.target.value});renderLays();renderStl();
if(!S.t)tab('set');else tab(MAIN.includes(L.tab)?L.tab:'gen');renderJobs();
if(S.t){onIndex();if(L.ed){const w=IX.work.find(x=>x.id==L.ed);if(w&&!E)openEditor(w)}}   // din cache: aplicatia si editorul apar imediat
Promise.all([check().catch(()=>{}),refreshIndex()]).then(()=>{if(!S.t)return;onIndex();if(L.ed&&!E){const w=IX.work.find(x=>x.id==L.ed);if(w)openEditor(w);else delete L.ed}pollJobs()});
if('serviceWorker'in navigator){const had=!!navigator.serviceWorker.controller;navigator.serviceWorker.addEventListener('controllerchange',()=>{if(had&&!E&&!sessionStorage.rl){sessionStorage.rl=1;location.reload()}});navigator.serviceWorker.register('sw.js').catch(()=>{})}
