// KLIPRO - API GitHub: cereri cu cache, scriere in stocare, joburi (pornire, progres, rezultat, anulare), descarcare blob-uri.
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)],L=localStorage;
let S=JSON.parse(L.k||'{}'),CFG={},HAS={},PRE={},ED=new Set(),O={n:'5',len:'30-60',q:'inalt',subs:'1',hook:'1',sid:'',blur:'1',fx:'1',lay:'auto',swap:'0',rs:'1',rp:'auto'},JOBS=JSON.parse(L.jobs||'[]').filter(j=>Date.now()-j.t0<6*36e5),IX=(()=>{try{const x=JSON.parse(L.ix||'null');return x&&x.runs?{runs:x.runs,work:x.work||[]}:{runs:[],work:[]}}catch{return{runs:[],work:[]}}})(),E=null;
const ET={},SH={};
const NET={rl:0,off:0};
function netState(off){if(NET.off==off)return;NET.off=off;const n=$('#net');if(n)n.hidden=!off}
const api=async(p,o={})=>{const h={Authorization:'Bearer '+S.t,Accept:'application/vnd.github+json',...o.headers},g=!o.method||o.method=='GET',cg=g&&!/raw/.test(h.Accept),k=p+h.Accept;if(cg&&ET[k])h['If-None-Match']=ET[k].e;
 let r;for(let i=0;;i++){try{r=await fetch('https://api.github.com'+p,{...o,headers:h});netState(0);if(g&&r.status>=500&&i<2){await sleep(800*(i+1));continue}break}
  catch(e){if(g&&i<2){await sleep(800*(i+1));continue}netState(1);throw new Error('Fără conexiune la internet. Reîncerc automat când revine.')}}
 if((r.status==403||r.status==429)&&r.headers.get('x-ratelimit-remaining')==='0')NET.rl=Math.max(NET.rl,+r.headers.get('x-ratelimit-reset')*1e3||Date.now()+6e4);
 if(cg&&r.status==304&&ET[k])return new Response(ET[k].b,{status:200});
 if(cg&&r.ok&&r.headers.get('etag')){try{ET[k]={e:r.headers.get('etag'),b:await r.clone().text()}}catch{}}return r};
const R=()=>`/repos/${S.o}/${S.v}`,esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const b64=s=>btoa(unescape(encodeURIComponent(s))),fmt=ms=>{ms=Math.floor(ms/1000);return Math.floor(ms/60)+':'+String(ms%60).padStart(2,'0')},sleep=ms=>new Promise(r=>setTimeout(r,ms)),fs2=t=>{t=Math.max(0,t);return Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0')};
function toast(t,ms=3200){const e=$('#toast');e.textContent=t;e.className='s';clearTimeout(e.t);e.t=setTimeout(()=>e.className='',ms)}
function explain(s,p){if(NET.rl>Date.now())return'Limita GitHub a fost atinsă. Reîncerc după '+new Date(NET.rl).toLocaleTimeString('ro',{hour:'2-digit',minute:'2-digit'})+'.';return s==401?'Token greșit sau expirat. Fă unul nou.':s==403?'Tokenul nu are voie să scrie. Pune Contents: Read and write.':s==404?'Repo-ul privat nu există sau tokenul nu are acces la el.':`Eroare GitHub ${s}${p?' la '+p:''}.`}
let Q=Promise.resolve();const queue=f=>{const r=Q.then(f);Q=r.catch(()=>{});return r};
function putf(p,t){return queue(async()=>{const u=`${R()}/contents/${p}`;let last;
 for(let i=0;i<5;i++){let sha=i==0?SH[u]:undefined;if(sha===undefined){const g=await api(u);sha=g.ok?(await g.json()).sha:undefined}
  const r=await api(u,{method:'PUT',body:JSON.stringify({message:'u',content:b64(t),sha})});
  if(r.ok){try{SH[u]=(await r.json()).content.sha}catch{}return}delete SH[u];last=r;if(r.status!=409&&r.status!=422)break;await sleep(500*(i+1))}
 throw new Error(explain(last.status,p))})}
async function get(p){const r=await api(`${R()}/contents/${p}`);return r.ok?decodeURIComponent(escape(atob((await r.json()).content.replace(/\n/g,'')))):null}
const loadCfg=async()=>JSON.parse(await get('config.json')||'{}');
async function patchCfg(fn){const r=await api(`${R()}/contents/config.json`);if(r.status!=200&&r.status!=404)throw new Error(explain(r.status));const c=r.ok?JSON.parse(decodeURIComponent(escape(atob((await r.json()).content.replace(/\n/g,'')))) ):{};fn(c);await putf('config.json',JSON.stringify(c));return c}
const ER={cookies:'YouTube a blocat descărcarea. Încearcă din nou peste câteva minute sau adaugă cookies în Setări → Avansat.',download:'Descărcarea din YouTube a eșuat. Încearcă din nou peste câteva minute.',groq:'Transcrierea a eșuat: cheia Groq lipsește sau a depășit limita, iar videoclipul nu are subtitrări.',ai:'AI-ul nu a găsit momente potrivite. Încearcă alt videoclip.',rules:'Niciun moment nu respectă regulile campaniei. Încearcă alt videoclip sau reguli mai largi.',crash:'Procesarea a picat. Verifică Actions în GitHub.',store:'Nu am putut scrie în stocare (alt job scria în același timp). Încearcă din nou.',render:'Randarea a eșuat.',master:'Sursa nu mai există (au trecut 48 h). Generează din nou.',unavail:'Videoclipul nu poate fi descărcat (privat, șters, doar pentru membri sau blocat în regiune). Încearcă alt link.',live:'Videoclipul e live sau încă nu a început. Încearcă după ce se termină.',full:'Stocarea GitHub e plină sau un fișier e prea mare. Apasă „Șterge tot” în Stocare și încearcă din nou.'};
/* ---------- joburi (analiza / pregatire / randare) ---------- */
const saveJobs=()=>{L.jobs=JSON.stringify(JOBS.slice(-12))};
async function startJob(kind,job,label,extra={}){
 const id=kind[0]+Date.now();job.mode=kind;await putf(`jobs/${id}.json`,JSON.stringify(job));
 const r=await api(`/repos/${S.o}/${S.p}/actions/workflows/clip.yml/dispatches`,{method:'POST',body:JSON.stringify({ref:'main',inputs:{job:id}})});
 if(!r.ok){let m='';try{m=(await r.json()).message||''}catch{}let hint=explain(r.status,'pornire');
  if(r.status==422||r.status==404){const w=await api(`/repos/${S.o}/${S.p}/actions/workflows`);if(w.ok){const c=((await w.json()).workflows||[]).find(x=>x.path.endsWith('/clip.yml'));
   if(!c)hint='Nu găsesc .github/workflows/clip.yml în repo-ul '+S.p+'.';else if(c.state!='active')hint='Workflow-ul clip e dezactivat. Actions → clip → Enable workflow.';
   else if(c.name!='clip')hint='clip.yml e greșit (nume găsit: '+c.name+'). Lipește din nou conținutul corect.';else hint=m||hint}}
  throw new Error(hint)}
 JOBS.push({id,kind,label,t0:Date.now(),pc:Date.now(),pct:2,text:'În coadă la GitHub…',...(kind=='generate'?{job}:{}),...extra});saveJobs();renderJobs();renderGen();return id}
const JK={generate:'Generez clipuri',render:'Randez clipul'};
const vid=u=>{try{const x=new URL(u);return x.hostname.includes('youtu.be')?x.pathname.slice(1):x.searchParams.get('v')||x.pathname.split('/').filter(Boolean).pop()||u}catch{return u}};
function jobHint(j){if(j.err||j.done)return'';const idle=Date.now()-(j.pc||j.t0);
 if(j.rs=='queued'&&Date.now()-j.t0>180e3)return'GitHub întârzie pornirea (coadă). Nu trebuie să faci nimic, aștept.';
 if(idle>15*6e4)return'Pare blocat de mult timp. Apasă × ca să oprești, apoi încearcă din nou.';
 if(idle>5*6e4)return'Pasul ăsta durează mai mult decât de obicei (YouTube sau AI-ul răspund greu). Aștept, nu trebuie să faci nimic.';return''}
function renderJobs(){const a=JOBS.filter(j=>!j.dismissed);const h=a.map(j=>{const hint=jobHint(j),act=j.err?(j.kind=='generate'&&j.job?`<button class="rt" onclick="retryJob('${j.id}')">Reîncearcă</button>`:j.pid?`<button class="rt" onclick="openProj('${j.pid}');dismiss('${j.id}')">Deschide editorul</button>`:''):'';
 return `<div class="job"><div class="top"><b>${JK[j.kind]}: ${esc(j.label).slice(0,40)}</b><span>${j.err?'✗':j.pct+'%'}${j.err?'':' · <i class="jt" data-t0="'+j.t0+'">'+fmt(Date.now()-j.t0)+'</i>'}</span>${j.err?'':`<button class="x" onclick="dismiss('${j.id}')" aria-label="Scoate din listă">×</button>`}</div>${j.err?`<small>${esc(j.err)}</small><div class="ja">${act}<button class="lnk" onclick="dismiss('${j.id}')">Închide</button></div>`:`<div class="bar"><i style="width:${j.pct}%"></i></div><small>${esc(j.text)}</small>${hint?`<small class="hint">${esc(hint)}</small>`:''}`}</div>`}).join('');
 if(h===renderJobs.h)return;renderJobs.h=h;$$('.act').forEach(e=>{e.hidden=!a.length});$$('.jobs').forEach(e=>{e.innerHTML=h})}
let RB=0;async function retryJob(id){if(RB)return;const j=JOBS.find(x=>x.id==id);if(!j||!j.job)return;RB=1;
 try{if(JOBS.some(x=>!x.done&&x.kind=='generate'&&vid(x.url)==vid(j.url)))return toast('Acest link se procesează deja.');
  await startJob('generate',{...j.job},j.label,{url:j.url,n:j.n});j.dismissed=true;saveJobs();toast('Reîncerc generarea.',3500)}
 catch(e){toast(e.message,5500)}finally{RB=0;renderJobs()}}
async function dismiss(id){const j=JOBS.find(x=>x.id==id);if(!j)return;if(!j.done){if(!confirm('Oprești această lucrare?'))return;if(j.run)try{await api(`/repos/${S.o}/${S.p}/actions/runs/${j.run}/cancel`,{method:'POST'})}catch{}}j.dismissed=true;j.done=true;saveJobs();renderJobs();renderGen()}
let polling=false;
async function pollJobs(){if(polling||!S.t||document.hidden||NET.rl>Date.now())return;polling=true;try{const act=JOBS.filter(j=>!j.done);if(!act.length)return;let runs=[];try{const r=await api(`/repos/${S.o}/${S.p}/actions/runs?event=workflow_dispatch&per_page=30`);if(r.ok)runs=(await r.json()).workflow_runs||[]}catch{}
 let idx=0;
 for(const j of act){try{const w=runs.find(q=>q.display_title==j.id),fin=w&&w.status=='completed';if(w){j.rs=w.status;if(!j.run)j.run=w.id}
  if(fin||!w&&Date.now()-j.t0>60e3){const x=await get(`results/${j.id}.json`);if(x){await finishJob(j,JSON.parse(x));continue}}
  if(!fin){const p=await get(`progress/${j.id}.json`);if(p){const q=JSON.parse(p);if(q.pct!==j.pct||q.text!==j.text)j.pc=Date.now();j.pct=q.pct;j.text=q.text;if(q.ready!=null&&q.ready!==j.rdy){j.rdy=q.ready;idx=1}}else if(w&&w.status=='in_progress')j.text='Pregătesc serverul (instalări)…'}
  if(fin){j.cd=(j.cd||0)+1;if(j.cd>=3){j.done=true;j.err=w.conclusion=='success'?'S-a terminat, dar rezultatul nu a ajuns în stocare. Încearcă din nou.':'Procesarea a picat. Vezi eroarea în GitHub → Actions.'}}
  else if(Date.now()-j.t0>160*6e4){j.done=true;j.err='Durează prea mult (peste 2 h 40). Încearcă din nou.'}
 }catch(e){}}
 saveJobs();if(idx){await refreshIndex();onIndex()}renderJobs()}finally{polling=false}}
(function tick(){pollJobs().catch(()=>{}).finally(()=>setTimeout(tick,document.hidden?3e4:JOBS.some(j=>!j.done&&j.rs=='queued')?12e3:6e3))})();
setInterval(()=>{if(document.hidden)return;$$('.jt').forEach(e=>{e.textContent=fmt(Date.now()-e.dataset.t0)})},1000);const resume=async()=>{if(document.hidden||!S.t||Date.now()-(resume.t||0)<4000)return;resume.t=Date.now();pollJobs();try{await refreshIndex();onIndex()}catch{}};document.addEventListener('visibilitychange',resume);addEventListener('pageshow',resume);addEventListener('focus',resume);addEventListener('online',resume);
async function finishJob(j,res){j.done=true;
 if(!res.ok){j.err=(ER[res.code]||'Eșuat: '+res.code)+(res.msg&&res.code!='rules'?' ('+String(res.msg).slice(-120)+')':'');return}
 j.dismissed=true;await refreshIndex();onIndex();const f=res.failed||[],tm=res.timing&&res.timing.total?' · '+fmt(res.timing.total*1000):'';
 if(j.kind=='generate')toast(`${res.n} ${res.n==1?'clip gata':'clipuri gata'} în Stocare ✓${f.length?` (${f.length} nu s-au putut randa)`:''}${tm}`,f.length?7000:5000);
 else toast(f.length?`Nu s-a putut randa: ${(f[0].why||'').slice(0,70)}`:'Clip randat ✓ Înlocuiește varianta veche'+tm,f.length?7000:4500)}
/* ---------- stocare: index + fisiere ---------- */
const ixp=async()=>{const r=await api(`${R()}/contents/index.json?ref=clips`);if(r.status==404)return{runs:[],work:[]};if(!r.ok)return null;return JSON.parse(decodeURIComponent(escape(atob((await r.json()).content.replace(/\n/g,'')))))};
const BC={};let VL=[];
/* cache pe disc: previzualizarea (proxy), prep si miniaturile raman si dupa reincarcarea aplicatiei, deci editorul se deschide instant */
let BCS=null;try{BCS=window.caches?caches.open('klipro-b'):null}catch{}
const keepB=f=>/^(prep\.json|proxy\.mp4|thumb)/.test(f||'');
async function cget(sha){try{const c=await BCS,m=c&&await c.match('/b/'+sha);return m?await m.blob():null}catch{return null}}
async function cput(sha,bl){try{const c=await BCS;c&&await c.put('/b/'+sha,new Response(bl,{headers:{'Content-Type':bl.type||'application/octet-stream'}}))}catch{}}
async function pruneBlobs(){try{const c=await BCS;if(!c)return;const ok=new Set();IX.work.forEach(w=>Object.values(w.files||{}).forEach(x=>ok.add('/b/'+x)));IX.runs.forEach(r=>r.clips.forEach(t=>t.tsha&&ok.add('/b/'+t.tsha)));for(const k of await c.keys())if(!ok.has(new URL(k.url).pathname))await c.delete(k)}catch{}}
const mem=(sha,bl,type)=>{if(type=='video/mp4'){VL=VL.filter(x=>x!=sha);VL.push(sha);while(VL.length>3)delete BC[VL.shift()]}return BC[sha]=bl};
async function blob(sha,run,file,type,onp){if(BC[sha])return BC[sha];const keep=keepB(file);if(keep){const c=await cget(sha);if(c)return mem(sha,c,type)}const H={headers:{Accept:'application/vnd.github.raw+json'}};let last;
 for(let i=0;i<3;i++){try{let r=await api(`${R()}/git/blobs/${sha}`,H);if(!r.ok)r=await api(`${R()}/contents/${run}/${file}?ref=clips`,H);if(!r.ok)throw new Error('GitHub '+r.status);
  const len=+r.headers.get('content-length')||0,ch=[];let got=0;
  if(r.body&&r.body.getReader){const rd=r.body.getReader();for(;;){const{done,value}=await rd.read();if(done)break;ch.push(value);got+=value.length;onp&&onp(got,len,0)}}else{const ab=new Uint8Array(await r.arrayBuffer());ch.push(ab);got=ab.length}
  const bl=new Blob(ch,{type});if(keep)cput(sha,bl);return mem(sha,bl,type)}catch(e){last=e;onp&&onp(0,0,i+1);await sleep(1500*(i+1))}}
 throw last}
async function refreshIndex(){try{const x=await ixp();if(x){IX=x;IX.work=IX.work||[];IX.runs=IX.runs||[];try{L.ix=JSON.stringify(IX)}catch{}pruneBlobs()}}catch{}}
const ago=ts=>{const h=(Date.now()/1000-ts)/3600;return h<1?Math.max(1,Math.round(h*60))+' min':Math.round(h)+' h'};
/* ---------- editorul se deschide instant: previzualizarea ultimelor clipuri se aduce din timp ---------- */
async function prefetch(en){try{await blob(en.files['prep.json'],en.id,'prep.json','application/json');await blob(en.files['proxy.mp4'],en.id,'proxy.mp4','video/mp4')}catch{}}
let PFQ=Promise.resolve();function prefetchAll(){if(document.hidden)return;IX.work.filter(w=>w.kind=='prep'&&w.files['proxy.mp4']&&!BC[w.files['proxy.mp4']]).sort((a,b)=>b.ts-a.ts).slice(0,3).forEach(w=>{PFQ=PFQ.then(()=>prefetch(w))})}
