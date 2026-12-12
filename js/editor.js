// KLIPRO - editorul (canvas + overlay): sabloane, hook, subtitrari, cadru per scena, B-roll, taiere. Randeaza DOAR clipul deschis.
/* ---------- EDITOR ---------- */
const CAPS={karaoke:{sz:62,mw:3,up:1},evid:{sz:62,mw:3,up:1},word:{sz:120,mw:1,up:1},clasic:{sz:64,mw:3,up:1},colorat:{sz:64,mw:3,up:1},neon:{sz:64,mw:3,up:1},cutie:{sz:60,mw:3,up:1},simplu:{sz:62,mw:1,up:0},fara:{sz:62,mw:3,up:0},sublin:{sz:62,mw:3,up:1},fantoma:{sz:62,mw:3,up:1},creste:{sz:62,mw:3,up:1},umbra:{sz:62,mw:3,up:1}};
const FNT={impl:['Montserrat',1],montserrat:['Montserrat',1],poppins:['Poppins',1],anton:['Anton',1.1],bebas:['Bebas Neue',1.3],bangers:['Bangers',1.15],archivo:['Archivo Black',.95]};
const STY=[['karaoke','Karaoke'],['evid','Evidențiat'],['word','Un cuvânt'],['clasic','Clasic'],['colorat','Colorat'],['neon','Neon'],['cutie','Cutie'],['simplu','Simplu'],['sublin','Subliniat'],['fantoma','Fantomă'],['creste','Crește'],['umbra','Umbră 3D'],['fara','Fără']];
const COL=['#FFE600','#6EE76E','#E11D2E','#5DB7F2','#EC4899','#F0922F','#FFFFFF'];
const FN=[['impl','Implicit'],['poppins','Poppins'],['anton','Anton'],['bebas','Bebas'],['bangers','Bangers'],['archivo','Archivo']];
const TPL=[{n:'Clean',cap:'simplu',color:'#FFFFFF',font:'impl',pos:'jos',size:'normal',lit:'model',wpl:'auto',hookd:'cutie'},
 {n:'Hormozi',cap:'evid',color:'#FFE600',font:'anton',pos:'jos',size:'normal',lit:'maj',wpl:'auto',hookd:'galben'},
 {n:'Neon',cap:'neon',color:'#EC4899',font:'poppins',pos:'mijloc',size:'normal',lit:'maj',wpl:'auto',hookd:'neon'},
 {n:'Karaoke',cap:'karaoke',color:'#6EE76E',font:'impl',pos:'jos',size:'normal',lit:'maj',wpl:'auto',hookd:'cutie'},
 {n:'Roșu',cap:'colorat',color:'#E11D2E',font:'bebas',pos:'mijloc',size:'mare',lit:'maj',wpl:'auto',hookd:'galben'},
 {n:'Un cuvânt',cap:'word',color:'#FFE600',font:'bangers',pos:'mijloc',size:'normal',lit:'maj',wpl:'1',hookd:'neon'},
 {n:'Fantomă',cap:'fantoma',color:'#FFFFFF',font:'poppins',pos:'jos',size:'normal',lit:'maj',wpl:'auto',hookd:'cutie'},
 {n:'Cinema',cap:'sublin',color:'#FFE600',font:'poppins',pos:'jos',size:'normal',lit:'norm',wpl:'auto',hookd:'galben'},
 {n:'Retro',cap:'umbra',color:'#E11D2E',font:'anton',pos:'mijloc',size:'mare',lit:'maj',wpl:'2',hookd:'galben'},
 {n:'Crește',cap:'creste',color:'#6EE76E',font:'archivo',pos:'jos',size:'normal',lit:'maj',wpl:'auto',hookd:'cutie'},
 {n:'Bold',cap:'clasic',color:'#FFFFFF',font:'archivo',pos:'mijloc',size:'mare',lit:'maj',wpl:'2',hookd:'galben',olw:'gros'},
 {n:'Sport',cap:'evid',color:'#5DB7F2',font:'bebas',pos:'jos',size:'mare',lit:'maj',wpl:'auto',hookd:'neon'}];
const TD={olw:'norm',olc:'#000000',dy:0,pop:true};
const BASE={blur:true,fx:true,subs:true,hook:true,kw:true,olw:'norm',olc:'#000000',dy:0,pop:true};
const OLC=['#000000','#FFFFFF','#E11D2E','#FFE600','#1D4ED8'];
function capInfo(st){const c=CAPS[st.cap]||CAPS.clasic,f=FNT[st.font]||FNT.impl;return{c,f,up:st.lit=='maj'?true:st.lit=='norm'?false:!!c.up,mw:(+st.wpl)||c.mw,sz:c.sz*({mic:.85,mare:1.25}[st.size]||1)*f[1]}}
function subBox(ws,act,st,px,keys){const ci=capInfo(st),n=st.cap,col=st.color,tx=w=>ci.up?w.toUpperCase():w,ks=(keys||[]).map(k=>k.toLowerCase());
 const isk=w=>st.kw!==false&&['evid','clasic','cutie'].includes(n)&&ks.includes(w.toLowerCase().replace(/[.,!?;:"]/g,''));
 let css=`font-family:'${ci.f[0]}',sans-serif;font-size:${(ci.sz*px).toFixed(1)}px;color:#fff;`;
 const OW={fara:0,sub:3.5,norm:7,gros:12}[st.olw||'norm']??7,OC=st.olc||'#000000';
 css+=n=='simplu'?`text-shadow:0 ${3*px}px ${6*px}px #000b;`:n=='neon'?`text-shadow:0 0 ${8*px}px ${col},0 0 ${18*px}px ${col};`:n=='umbra'?`text-shadow:${7*px}px ${7*px}px 0 ${col};-webkit-text-stroke:${(OW*.6*px).toFixed(1)}px ${OC};paint-order:stroke fill;`:`-webkit-text-stroke:${(OW*px).toFixed(1)}px ${OC};paint-order:stroke fill;`;
 if(n=='colorat'||n=='word')css+=`color:${col};`;
 let h='';if(n=='fara')return{css,html:''};
 if(n=='word')h=tx(ws[act]||'');else if(n=='simplu')h=tx(ws[act]||'');
 else h=ws.map((w,i)=>{const a=i==act;let s=esc(tx(w));const pp=st.pop!==false?';display:inline-block;transform:scale(1.12)':'';
  if(n=='karaoke')return a?`<span style="color:${col}${pp}">${s}</span>`:s;
  if(n=='sublin')return a?`<span style="color:${col};text-decoration:underline;text-decoration-thickness:${3*px}px;text-underline-offset:${6*px}px${pp}">${s}</span>`:s;
  if(n=='fantoma')return `<span style="opacity:${a?1:.4}">${s}</span>`;
  if(n=='creste')return i>act?`<span style="visibility:hidden">${s}</span>`:a?`<span style="color:${col}">${s}</span>`:s;
  if(n=='evid')return a?`<span style="background:${col};-webkit-text-stroke:0;padding:0 ${6*px}px;border-radius:${6*px}px;color:#000">${s}</span>`:s;
  if(isk(w))return `<span style="color:${col}">${s}</span>`;return s}).join(' ');
 if(n=='cutie')h=`<span style="background:#000;padding:${4*px}px ${10*px}px;-webkit-text-stroke:0">${h}</span>`;
 return{css,html:h}}
function hkBox(t,st,px){const f=FNT[st.font]||FNT.impl,hd=st.hookd,col=st.color,base=`font-family:'${f[0]}',sans-serif;`;t=esc(t.toUpperCase());
 if(hd=='neon')return{css:base+`font-size:${76*f[1]*px}px;color:#fff;text-shadow:0 0 ${8*px}px ${col},0 0 ${20*px}px ${col};`,html:t};
 if(hd=='galben')return{css:base+`font-size:${76*f[1]*px}px;color:${col};-webkit-text-stroke:${14*px}px #000;paint-order:stroke fill;`,html:t};
 return{css:base+`font-size:${58*f[1]*px}px;color:#fff;`,html:`<span style="background:#E11D2E;padding:${10*px}px ${22*px}px;box-decoration-break:clone;-webkit-box-decoration-break:clone;line-height:1.55">${t}</span>`}}
const V=$('#vid'),CV=$('#cv'),cx=CV.getContext('2d',{alpha:false,desynchronized:true}),BG=document.createElement('canvas');BG.width=36;BG.height=64;const bx=BG.getContext('2d');
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v)),NI=(a,b)=>Math.round(a/b);
function defSpec(p){const sp=p.spec||{},st=sp.style||JSON.parse(L.style||'null')||{...TPL[0]};return{a:p.a,b:p.b,scenes:p.scenes.map(s=>({...s})),hook:sp.hook||(p.idea.hooks||[])[0]||p.idea.title||'',hi:0,style:{...BASE,...st},broll:[]}}
function interp(pts,t){if(!pts||!pts.length)return null;if(t<=pts[0][0])return pts[0][1];for(let i=1;i<pts.length;i++)if(t<=pts[i][0]){const[a,x]=pts[i-1],[b,y]=pts[i];return x+(y-x)*(t-a)/Math.max(1e-3,b-a)}return pts[pts.length-1][1]}
function sceneAt(t){const sc=E.spec.scenes;return sc.find(s=>t>=s.a&&t<s.b)||(t<sc[0].a?sc[0]:sc[sc.length-1])}
function cropCx(s,t){if(s.mx!=null)return s.mx;const v=interp(s.tr,t);return v==null?(s.cx??.5):v}
function twoCr(fa,w,h){const ar=1080/960;let ch=clamp((fa[0][3]+fa[1][3])/2*4.6,.5*h,h),cw=ch*ar;if(cw>w){cw=w;ch=cw/ar}return[cw,ch]}
function draw(t){const W=CV.width,H=CV.height,vw=V.videoWidth,vh=V.videoHeight;if(!vw)return;const s=sceneAt(t),st=E.spec.style,P=E.prep,k=vw/P.w;
 cx.fillStyle='#000';cx.fillRect(0,0,W,H);const br=E.spec.broll.find(b=>t>=b.a&&t<b.b);
 if(br&&br.img&&br.img.naturalWidth){const iw=br.img.naturalWidth,ih=br.img.naturalHeight,sc=Math.max(W/iw,H/ih);cx.drawImage(br.img,(W-iw*sc)/2,(H-ih*sc)/2,iw*sc,ih*sc);return}
 if(s.mode=='wide'){if(st.blur){const cw=vh*9/16;bx.drawImage(V,Math.max(0,(vw-cw)/2),0,Math.min(cw,vw),vh,0,0,36,64);cx.imageSmoothingEnabled=true;cx.drawImage(BG,0,0,36,64,0,0,W,H);cx.fillStyle='#0003';cx.fillRect(0,0,W,H)}
  const h2=W*vh/vw;cx.drawImage(V,0,0,vw,vh,0,(H-h2)/2,W,h2)}
 else if(s.mode=='split'&&s.fa){const[cw,ch]=twoCr(s.fa,P.w,P.h);for(let i=0;i<2;i++){const f=s.fa[i],tr=s.tr2&&s.tr2[i],c=tr&&tr.length?interp(tr,t):f[0]/P.w,x=clamp(c*P.w-cw/2,0,P.w-cw),y=clamp(f[1]-.42*ch,0,P.h-ch);cx.drawImage(V,x*k,y*k,cw*k,ch*k,0,i*H/2,W,H/2)}}
 else{const sw=vh*9/16,x=clamp(cropCx(s,t)*vw-sw/2,0,Math.max(0,vw-sw));cx.drawImage(V,x,0,Math.min(sw,vw),vh,0,0,W,H)}}
function fitCv(){const w=Math.min(720,Math.max(360,Math.round($('#stg').clientWidth*(devicePixelRatio||1)/2)*2));if(CV.width!=w){CV.width=w;CV.height=Math.round(w*16/9/2)*2}cx.imageSmoothingEnabled=true;cx.imageSmoothingQuality='high'}
function regroup(){E.okey=null;E.redraw=1;const sp=E.spec,ws=E.prep.words.filter(w=>w[1]>=sp.a-.15&&w[2]<=sp.b+.2),ci=capInfo(sp.style);E.groups=[];let cur=[];
 for(const w of ws){if(cur.length&&(cur.length>=ci.mw||cur.reduce((a,z)=>a+z[0].length,0)+w[0].length>24)){E.groups.push(cur);cur=[]}cur.push(w)}if(cur.length)E.groups.push(cur)}
function overlay(t){const sp=E.spec,st=sp.style,stg=$('#stg'),px=stg.clientWidth/1080,s=sceneAt(t),hk=$('#hkt'),sb=$('#sbt'),split=s.mode=='split';
 const hv=!!(st.hook&&sp.hook&&t-sp.a<3.4&&t>=sp.a);let g=null;if(st.subs&&st.cap!='fara')for(const q of E.groups){if(t>=q[0][1]&&t<=q[q.length-1][2]+.05){g=q;break}}let act=0;if(g)g.forEach((w,i)=>{if(t>=w[1])act=i});
 const key=(hv?1:0)+'|'+(g?E.groups.indexOf(g):-1)+'|'+act+'|'+split+'|'+st.pos+'|'+px;if(key!==E.okey){E.okey=key;
 if(hv){const b=hkBox(sp.hook,st,px);hk.style.cssText=b.css+(split?'bottom:53%;top:auto;':'');hk.innerHTML=b.html;hk.style.display='block'}else hk.style.display='none';
 if(!g){sb.style.display='none'}else{const b=subBox(g.map(w=>w[0]),act,st,px,E.prep.idea.keys);const pos=split?'mijloc':st.pos,dy=split?0:(+st.dy||0)*px;
  sb.style.cssText=b.css+(pos=='sus'?`top:calc(27% - ${dy}px);`:pos=='mijloc'?`top:calc(50% - ${dy}px);transform:translateY(-50%);`:`bottom:calc(33.3% + ${dy}px);`);sb.innerHTML=b.html;sb.style.display='block'}}
 $('#pbr').style.display=st.fx?'block':'none';$('#pbr').style.width=clamp((t-sp.a)/(sp.b-sp.a)*100,0,100)+'%'}
const HASRV='requestVideoFrameCallback' in HTMLVideoElement.prototype;let VFN=0,RVON=0;
let VMT=null;V.addEventListener('playing',()=>{if(HASRV&&!RVON){RVON=1;const f=(n,m)=>{VFN++;VMT=m&&m.mediaTime;try{V.requestVideoFrameCallback(f)}catch{RVON=0}};V.requestVideoFrameCallback(f)}});V.addEventListener('pause',()=>{VMT=null});V.addEventListener('seeking',()=>{VMT=null});
function frame(now){if(!E)return;const sp=E.spec;E.raf=requestAnimationFrame(frame);let t=!V.paused&&VMT!=null?VMT:V.currentTime;if(!V.paused&&t>=sp.b){V.pause();V.currentTime=sp.a;t=sp.a;$('#pp').textContent='▶';E.redraw=1}
 if(V.paused&&!E.redraw&&E.lt===t)return;if(!V.paused){if(HASRV&&now-(E.lf||0)<120){if(E.vfl===VFN)return;E.vfl=VFN}else if(!HASRV&&now-(E.lf||0)<30)return}E.lf=now;E.lt=t;E.redraw=0;
 E.t=t;tlSync(t);draw(t);overlay(t);const sc_=Math.floor(t-sp.a);if(E.ls!==sc_||E.rt){E.ls=sc_;E.rt=0;$('#tt').textContent=fs2(t-sp.a)+' / '+fs2(sp.b-sp.a)}{const dd=Math.max(0,t-sp.a);$('#tcc').textContent=fs2(dd)+':'+String(Math.floor(dd%1*30)).padStart(2,'0')}const sk=$('#sk');if(document.activeElement!==sk)sk.value=t;
 if(E.sc!==sceneAt(t)){E.sc=sceneAt(t);if(E.tab=='cadru'||E.tab=='reframe')drawPanel();tlMark()}}
V.addEventListener('seeked',()=>{if(E)E.redraw=1});V.addEventListener('loadeddata',()=>{if(E)E.redraw=1});
function playPause(){if(V.paused){if(V.currentTime>=E.spec.b-.1||V.currentTime<E.spec.a)V.currentTime=E.spec.a;V.play();$('#pp').textContent='❚❚'}else{V.pause();$('#pp').textContent='▶'}}
let SQ;$('#sk').addEventListener('input',e=>{const v=+e.target.value;cancelAnimationFrame(SQ);SQ=requestAnimationFrame(()=>{V.currentTime=v})});
function seekTo(t){V.currentTime=clamp(t,E.spec.a,E.spec.b-.05)}
async function openEditor(en){document.body.classList.add('lock');$('#ed').classList.add('s');$('#el').classList.add('s');$('#elt').textContent='Se încarcă editorul…';$('#els').textContent='';E=null;L.ed=en.id;
 try{const pj=JSON.parse(await(await blob(en.files['prep.json'],en.id,'prep.json','application/json')).text());
  const pb=await blob(en.files['proxy.mp4'],en.id,'proxy.mp4','video/mp4',(g,l,t2)=>{$('#els').textContent=t2?`Eroare de rețea, reîncerc (${t2}/3)…`:`${(g/1e6).toFixed(1)}${l?' / '+(l/1e6).toFixed(1):''} MB`});
  let dr=null;try{dr=JSON.parse(L['d_'+en.id]||'null')}catch{}
  E={pid:en.id,prep:pj,spec:dr||defSpec(pj),tab:null,t:pj.a,hist:[],hp:-1};E.spec.broll.forEach(b=>{b.img=new Image();b.img.src=b.th});
  $('#et').textContent=pj.idea.title;V.src=URL.createObjectURL(pb);await new Promise((ok,no)=>{V.onloadedmetadata=ok;V.onerror=()=>no(new Error('video'))});
  setRange();fitCv();V.currentTime=E.spec.a;regroup();E.sc=null;$('#el').classList.remove('s');$('#pp').textContent='▶';drawTabs();drawPanel();hpush();tlRender();thumbs();frame()}
 catch(e){$('#elt').textContent='Nu pot deschide editorul';$('#els').textContent=e.message+'. Dacă au trecut 48 h, apasă Înapoi și pregătește ideea din nou.'}}
function setRange(){const sk=$('#sk');sk.min=E.spec.a;sk.max=E.spec.b}
let dt;function dirty(){if(E){E.redraw=1;E.okey=null;E.rt=1}clearTimeout(dt);dt=setTimeout(()=>{saveDraft();E&&hpush()},400)}
function saveDraft(){if(E)L['d_'+E.pid]=JSON.stringify(E.spec,(k,v)=>k=='img'?undefined:v)}
function closeEd(){if(E){E.dead=1;cancelAnimationFrame(E.raf);clearTimeout(dt)}V.pause();if(V.src)URL.revokeObjectURL(V.src);V.removeAttribute('src');E=null;delete L.ed;$('#ed').classList.remove('s','pan');document.body.classList.remove('lock');renderEdt()}
function saveBack(){if(E){saveDraft();L.style=JSON.stringify(styleOnly(E.spec.style))}closeEd();tab(L.tab=='edt'||L.tab=='stor'?L.tab:'gen');toast('Salvat.')}
const styleOnly=s=>({cap:s.cap,color:s.color,font:s.font,pos:s.pos,size:s.size,lit:s.lit,wpl:s.wpl,hookd:s.hookd,olw:s.olw,olc:s.olc,dy:s.dy,pop:s.pop});
const IC={"hook": "<path d=\"M5 4h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-8l-5 4v-4H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z\"/><path d=\"M8 9h8M8 12h5\"/>", "sub": "<rect x=\"3\" y=\"5\" width=\"18\" height=\"14\" rx=\"3\"/><path d=\"M10 10a2 2 0 1 0 0 4M17 10a2 2 0 1 0 0 4\"/>", "broll": "<rect x=\"3\" y=\"6\" width=\"13\" height=\"12\" rx=\"3\"/><path d=\"M16 11l5-3v8l-5-3z\"/>", "reframe": "<path d=\"M4 9V6a2 2 0 0 1 2-2h3M15 4h3a2 2 0 0 1 2 2v3M20 15v3a2 2 0 0 1-2 2h-3M9 20H6a2 2 0 0 1-2-2v-3\"/><rect x=\"9\" y=\"9\" width=\"6\" height=\"6\" rx=\"1\"/>", "sab": "<rect x=\"3\" y=\"3\" width=\"8\" height=\"8\" rx=\"2\"/><rect x=\"13\" y=\"3\" width=\"8\" height=\"8\" rx=\"2\"/><rect x=\"3\" y=\"13\" width=\"8\" height=\"8\" rx=\"2\"/><path d=\"M17 14v6M14 17h6\"/>", "cadru": "<path d=\"M7 3v14h14M3 7h14v14\"/>", "taie": "<circle cx=\"6\" cy=\"7\" r=\"3\"/><circle cx=\"6\" cy=\"17\" r=\"3\"/><path d=\"M8.500 8.500L20 19M8.500 15.500L20 5\"/>"},TABS=[['hook','Hook'],['sub','Subtitrări'],['broll','B-roll'],['reframe','Re-frame'],['sab','Șabloane'],['cadru','Cadru'],['taie','Tăiere']],rp=(k,v)=>k=='img'?undefined:v,PPS=24;
function drawTabs(){$('#tabs').innerHTML=TABS.map(t=>`<button data-t="${t[0]}" class="${E.tab==t[0]?'on':''}"><svg viewBox="0 0 24 24">${IC[t[0]]}</svg>${t[1]}${t[0]=='hook'&&E.spec.style.hook?'<i></i>':''}</button>`).join('');$('#chip').textContent=E.spec.style.hook?'Hook activ':'Hook oprit'}
$('#tabs').addEventListener('click',e=>{const b=e.target.closest('button');if(!b||!E)return;b.dataset.t==E.tab?closePanel(1):openPanel(b.dataset.t)});
function openPanel(t){E.tab=t;E.snap=JSON.stringify(E.spec,rp);if(t=='sab'){try{const c=document.createElement('canvas');c.width=90;c.height=160;c.getContext('2d').drawImage(CV,0,0,90,160);E.shot=c.toDataURL('image/jpeg',.7)}catch{E.shot=''}}drawTabs();drawPanel()}
function closePanel(ok){if(!E)return;if(!ok)restore(E.snap);E.tab=null;drawTabs();drawPanel();tlRender();dirty()}
function hpush(){const x=JSON.stringify(E.spec,rp);if(E.hist[E.hp]===x)return;E.hist.length=E.hp+1;E.hist.push(x);E.hp=E.hist.length-1;hbtn()}
function hbtn(){$('#un').disabled=E.hp<1;$('#rd').disabled=E.hp>=E.hist.length-1}
function restore(x){E.spec=JSON.parse(x);E.spec.broll.forEach(b=>{b.img=new Image();b.img.src=b.th});setRange();V.currentTime=clamp(V.currentTime,E.spec.a,E.spec.b-.05);regroup();E.sc=null;tlRender();drawTabs();drawPanel();dirty()}
function undo(d){const i=E.hp+d;if(i<0||i>=E.hist.length)return;E.hp=i;restore(E.hist[i]);hbtn()}
function menu(){if(E&&confirm('Resetezi toate editările acestui clip?'))restore(JSON.stringify(defSpec(E.prep),rp))}
function stgTap(e){if(E&&!e.target.closest('#el'))playPause()}
function tlRender(){if(!E)return;const sp=E.spec,d=sp.b-sp.a,w=d*PPS,cw=$('#tlw').clientWidth;if(!cw)return;const h=cw/2,M={crop:'Plin',wide:'Larg',split:'Split'};let r='';for(let t=0;t<=d;t+=5)r+=`<i class="tk" style="left:${t*PPS}px">${fs2(t)}</i>`;
 $('#tlc').style.width=(w+cw)+'px';$('#tlc').innerHTML=`<div class="ti" style="margin-left:${h}px;width:${w}px"><div class="rl">${r}</div><div class="tt1">${sp.style.hook&&sp.hook?`<div class="bk hk" data-t="hook" style="left:0;width:${Math.min(3.4,d)*PPS}px">Hook: ${esc(sp.hook)}</div>`:''}</div><div class="tt1 v1"><canvas id="ths" width="${Math.round(w)}" height="46"></canvas>${sp.scenes.map((s,j)=>`<div class="sg" data-j="${j}" style="left:${(s.a-sp.a)*PPS}px;width:${(s.b-s.a)*PPS}px"><em>${M[s.mode]}</em></div>`).join('')}</div><div class="tt1">${sp.broll.map(b=>`<div class="bk bl" data-t="broll" style="left:${(b.a-sp.a)*PPS}px;width:${(b.b-b.a)*PPS}px;background-image:url('${esc(b.th)}')"></div>`).join('')}</div><div class="tt1 au"><canvas id="wf" width="${Math.round(w)}" height="36"></canvas></div></div>`;
 const g=$('#wf').getContext('2d');g.fillStyle='#ff5a66';for(let x=0;x<w;x+=3){const t=sp.a+x/PPS,on=E.prep.words.some(q=>t>=q[1]&&t<=q[2]),v=on?.35+.65*Math.abs(Math.sin(x*12.9898)*43758.5453%1):.08;g.fillRect(x,18-v*17,2,v*34)}
 paintThs();tlMark();E.tlU=0}
function tlMark(){if(!E)return;const c=sceneAt(E.t);$$('#tlc .sg').forEach((e,j)=>e.classList.toggle('on',E.spec.scenes[j]==c));qmR(c)}
const QM=[['crop','Plin'],['wide','Larg'],['split','Split']];
function qmR(c){const q=$('#qm'),k=E.pid+E.spec.scenes.indexOf(c)+c.mode+(c.fa?1:0);if(q.dataset.k==k)return;q.dataset.k=k;q.innerHTML=QM.map(m=>`<button data-m="${m[0]}" class="${c.mode==m[0]?'on':''}" ${m[0]=='split'&&!c.fa?'disabled':''}>${m[1]}</button>`).join('')+'<button data-m="cut">✂ Taie aici</button>'}
$('#qm').addEventListener('click',e=>{const b=e.target.closest('button');if(!b||!E)return;b.dataset.m=='cut'?act('cut'):act('mode',b.dataset.m)});
function tlSync(t){if(E.tlU)return;const w=$('#tlw'),x=(t-E.spec.a)*PPS;if(Math.abs(w.scrollLeft-x)>.5)w.scrollLeft=x}
function paintThs(){const c=$('#ths');if(c&&E.ths)c.getContext('2d').drawImage(E.ths,E.spec.a*PPS,0,c.width,46,0,0,c.width,46)}
async function thumbs(){const e=E,sp=e.spec,tv=document.createElement('video'),tw=26;tv.muted=true;tv.playsInline=true;tv.src=V.src;e.ths=document.createElement('canvas');e.ths.width=Math.ceil(e.prep.dur*PPS);e.ths.height=46;const g=e.ths.getContext('2d');
 try{await new Promise((ok,no)=>{tv.onloadeddata=ok;tv.onerror=no;setTimeout(no,6000)});for(let t=sp.a;t<sp.b&&!e.dead;t+=tw/PPS){tv.currentTime=t;await new Promise(ok=>{tv.onseeked=ok;setTimeout(ok,1200)});const vw=tv.videoWidth,vh=tv.videoHeight,sw=Math.min(vw,vh*tw/46);g.drawImage(tv,(vw-sw)/2,0,sw,vh,t*PPS,0,tw,46);if(E==e)paintThs()}}catch{}tv.removeAttribute('src')}
const TW=$('#tlw');let tlT;const hold=()=>{if(E){E.tlU=1;clearTimeout(tlT)}},rel=()=>{clearTimeout(tlT);tlT=setTimeout(()=>{if(E)E.tlU=0},300)};
TW.addEventListener('touchstart',hold,{passive:true});TW.addEventListener('touchend',rel);TW.addEventListener('touchcancel',rel);TW.addEventListener('wheel',()=>{hold();rel()},{passive:true});
TW.addEventListener('scroll',()=>{if(!E||!E.tlU)return;rel();if(!V.paused){V.pause();$('#pp').textContent='▶'}{const x=E.spec;cancelAnimationFrame(TW.q);TW.q=requestAnimationFrame(()=>{if(E)V.currentTime=clamp(x.a+TW.scrollLeft/PPS,x.a,x.b-.05)})}});
$('#tlc').addEventListener('click',e=>{if(!E)return;const s=e.target.closest('.sg'),b=e.target.closest('.bk');if(b)openPanel(b.dataset.t);else if(s)seekTo(E.spec.scenes[+s.dataset.j].a+.05)});
const dots=()=>`<div class="dots">${COL.map(c=>`<div class="dot${E.spec.style.color.toUpperCase()==c?' on':''}" data-a="color" data-v="${c}" style="background:${c}"></div>`).join('')}</div>`;
const dotsK=(k,arr)=>`<div class="dots">${arr.map(c=>`<div class="dot${String(E.spec.style[k]||'').toUpperCase()==c.toUpperCase()?' on':''}" data-a="${k}" data-v="${c}" style="background:${c}"></div>`).join('')}</div>`;
const segs=(k,arr)=>`<div class="seg">${arr.map(a=>`<button data-a="${k}" data-v="${a[0]}" class="${String(E.spec.style[k])==a[0]?'on':''}">${a[1]}</button>`).join('')}</div>`;
function drawPanel(){if(!E)return;const sp=E.spec,st=sp.style,pn=$('#pn'),ob=pn.querySelector('.shb'),or=pn.querySelector('.rail2'),top=ob?ob.scrollTop:0,rx0=or?or.scrollLeft:0;let h='';$('#ed').classList.toggle('pan',!!E.tab);if(!E.tab){pn.innerHTML='';return}
 if(E.tab=='sab'){h=`<div class="rail2">${TPL.map((t,i)=>{const b=subBox(['asta','e','tare'],2,{...BASE,...t},.2,[]);return `<div class="tcd big${st.cap==t.cap&&st.color==t.color&&st.font==t.font?' on':''}" data-a="tpl" data-v="${i}" style="${E.shot?`background-image:linear-gradient(#0008,#000c),url(${E.shot})`:''}"><b style="${b.css}">${b.html||'—'}</b><span>${t.n}</span></div>`}).join('')}</div><small style="display:block">Șablonul schimbă stilul subtitrărilor și al hook-ului. Apasă Aplică ca să-l păstrezi.</small>`}
 else if(E.tab=='hook'){const hs=E.prep.idea.hooks||[];h=`<div class="chk"><input type="checkbox" data-a="hookon" ${st.hook?'checked':''}> Text hook pe ecran (primele 3 secunde)</div><div class="hks">${hs.map((x,i)=>`<button data-a="hookpick" data-v="${i}" class="${sp.hook==x?'on':''}">${esc(x)}</button>`).join('')}</div>
  <label class="lbl">Sau scrie tu</label><input data-r="hooktxt" value="${esc(sp.hook)}" maxlength="80"><label class="lbl">Design</label>${segs('hookd',[['cutie','Cutie roșie'],['neon','Neon'],['galben','Text mare']])}<label class="lbl">Culoare</label>${dots()}`}
 else if(E.tab=='sub'){h=`<div class="chk"><input type="checkbox" data-a="subson" ${st.subs?'checked':''}> Subtitrări automate</div><div class="rail2">${STY.map(s=>{const b=subBox(['asta','e','tare'],2,{...st,cap:s[0]},.17,[]);return `<div class="tcd${st.cap==s[0]?' on':''}" data-a="cap" data-v="${s[0]}"><b style="${b.css}">${b.html||'—'}</b><span>${s[1]}</span></div>`}).join('')}</div>
  <label class="lbl">Culoare</label>${dots()}<label class="lbl">Font</label><div class="fch">${FN.map(f=>`<button data-a="font" data-v="${f[0]}" class="${st.font==f[0]?'on':''}" style="font-family:'${(FNT[f[0]]||FNT.impl)[0]}'">${f[1]}</button>`).join('')}</div>
  <label class="lbl">Poziție</label>${segs('pos',[['sus','Sus'],['mijloc','Mijloc'],['jos','Jos']])}<label class="lbl">Mărime</label>${segs('size',[['mic','Mic'],['normal','Normal'],['mare','Mare']])}
  <label class="lbl">Litere</label>${segs('lit',[['model','Ca în model'],['maj','MAJ'],['norm','Normale']])}<label class="lbl">Cuvinte pe rând</label>${segs('wpl',[['auto','Auto'],['1','1'],['2','2'],['3','3'],['4','4']])}
  <label class="lbl">Contur</label>${segs('olw',[['fara','Fără'],['sub','Subțire'],['norm','Normal'],['gros','Gros']])}<label class="lbl">Culoare contur</label>${dotsK('olc',OLC)}
  <label class="lbl">Poziție fină (jos ↔ sus)</label><div class="row"><input type="range" min="-300" max="300" step="10" value="${st.dy||0}" data-r="dy"><button data-a="dy0" style="flex:none">Reset</button></div>
  <div class="chk"><input type="checkbox" data-a="pop" ${st.pop!==false?'checked':''}> Animație „pop” pe cuvântul activ</div><div class="chk"><input type="checkbox" data-a="kw" ${st.kw!==false?'checked':''}> Cuvinte cheie colorate</div><div class="chk"><input type="checkbox" data-a="fx" ${st.fx?'checked':''}> Bară de progres roșie</div>`}
 else if(E.tab=='cadru'||E.tab=='reframe'){const rf=E.tab=='reframe',s=sceneAt(E.t),i=sp.scenes.indexOf(s),M={crop:'Plin',wide:'Larg',split:'Split'};
  h=`<div class="sbar">${sp.scenes.map((x,j)=>`<div class="sn${x==s?' on':''}" data-a="scene" data-v="${j}"><b>${M[x.mode]}</b>${fs2(x.a-sp.a)}–${fs2(x.b-sp.a)}</div>`).join('')}</div>`;if(rf)h+=`<div class="modes">${[['crop','Plin','<rect x="8" y="3" width="8" height="18" rx="2"/>'],['wide','Larg','<rect x="3" y="8" width="18" height="8" rx="2"/>'],['split','Split','<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M4 12h16"/>']].map(m=>`<button data-a="mode" data-v="${m[0]}" class="${s.mode==m[0]?'on':''}" ${m[0]=='split'&&!s.fa?'disabled':''}><svg viewBox="0 0 24 24">${m[2]}</svg>${m[1]}</button>`).join('')}</div><small>Plin = ecran întreg pe om. Larg = tot cadrul, cu fundal blur. Split = doi oameni sus/jos (doar când sunt detectați doi).</small>`;
  if(!rf&&s.mode=='crop')h+=`<label class="lbl" style="margin-top:4px">Poziție stânga ↔ dreapta</label><div class="row"><input type="range" min="0" max="100" value="${Math.round(cropCx(s,E.t)*100)}" data-r="mx"><button data-a="auto" style="flex:none">${s.mx!=null?'Auto':'Auto ✓'}</button></div>`;
  if(!rf)h+=`<div class="row" style="margin-top:8px"><button data-a="cut">Împarte scena aici</button><button data-a="merge" ${i==0?'disabled':''}>Unește cu cea dinainte</button></div><div class="chk"><input type="checkbox" data-a="blur" ${st.blur?'checked':''}> Fundal blur la cadrul larg</div>
  <small>Plin = ecran întreg pe om. Larg = tot cadrul pe mijloc. Split = doi oameni sus/jos. Dacă o scenă e greșită, împarte-o și schimbă cadrul.</small>`}
 else if(E.tab=='broll'){const bl=E.prep.broll||[];h=bl.length?bl.map((s,i)=>{const it=sp.broll.find(b=>b.slot==i);return `<div class="br"><b>${fs2(s.at-sp.a)} · ${esc(s.q)}</b>${s.c.length?`<div class="cs">${s.c.map((c,j)=>`<img src="${esc(c.th)}" data-a="bpick" data-v="${i}_${j}" class="${it&&it.url==c.url?'on':''}">`).join('')}</div>`:'<small style="display:block">Nu am găsit imagini.</small>'}
   ${it?`<div class="row"><button data-a="bdur" data-v="${i}_-1">− durată</button><button class="ghost" disabled>${(it.b-it.a).toFixed(1)} s</button><button data-a="bdur" data-v="${i}_1">+ durată</button><button data-a="bdel" data-v="${i}">Scoate</button></div>`:''}</div>`}).join(''):`<small>Nu sunt sugestii de B-roll pentru acest clip. B-roll-ul are nevoie de cheia Pexels (Setări) și de momente cu ceva concret de arătat.</small>`;
  h+='<small style="display:block;margin-top:8px">Imaginea înlocuiește video-ul, dar vocea continuă. În previzualizare vezi doar o poză; în clipul final e video.</small>'}
 else{h=`<div class="row"><div><small>Start</small><div class="row" style="margin-top:4px"><button data-a="tr" data-v="a_-1">−1s</button><button data-a="tr" data-v="a_1">+1s</button></div></div><div><small>Final</small><div class="row" style="margin-top:4px"><button data-a="tr" data-v="b_-1">−1s</button><button data-a="tr" data-v="b_1">+1s</button></div></div></div>
  <div class="row" style="margin-top:10px"><button data-a="tr" data-v="a_cur">Începe de la cursor</button><button data-a="tr" data-v="b_cur">Termină la cursor</button></div><small style="display:block;margin-top:10px">Durată: ${(sp.b-sp.a).toFixed(1)} s. Capetele se potrivesc singure pe cuvinte. Poți extinde clipul cu aproximativ 6 s față de ce a ales AI-ul, în ambele părți.</small>`}
 const TT={sab:['Șabloane',TPL.length+' stiluri'],hook:['Hook',''],sub:['Stil subtitrări','Alege un șablon'],reframe:['Cadru scenă',''],cadru:['Poziție și scene',''],broll:['B-roll',''],taie:['Tăiere','']}[E.tab];
 pn.innerHTML=`<div class="shh"><b>${TT[0]}</b><span>${TT[1]}</span></div><div class="shb">${h}</div><div class="shf"><button class="ghost" onclick="closePanel(0)">Anulează</button><button class="p" onclick="closePanel(1)">Aplică</button></div>`;pn.querySelector('.shb').scrollTop=top;const r2=pn.querySelector('.rail2');if(r2)r2.scrollLeft=rx0}
function snapA(t){const w=E.prep.words.reduce((m,x)=>Math.abs(x[1]-t)<Math.abs(m[1]-t)?x:m,E.prep.words[0]||[0,t,t]);return Math.abs(w[1]-t)<.8?Math.max(0,w[1]-.15):t}
function snapB(t){const w=E.prep.words.reduce((m,x)=>Math.abs(x[2]-t)<Math.abs(m[2]-t)?x:m,E.prep.words[0]||[0,t,t]);return Math.abs(w[2]-t)<.8?w[2]+.25:t}
function act(a,v,el){const sp=E.spec,st=sp.style,s=sceneAt(E.t);
 if(a=='tpl'){Object.assign(st,TD,TPL[+v])}else if(a=='dy0')st.dy=0;else if(a=='pop')st.pop=el.checked;else if(a=='color')st.color=v;else if(['hookd','pos','size','lit','wpl','font','cap','olw','olc'].includes(a))st[a]=v;
 else if(a=='hookon')st.hook=el.checked;else if(a=='subson')st.subs=el.checked;else if(a=='kw')st.kw=el.checked;else if(a=='fx')st.fx=el.checked;else if(a=='blur')st.blur=el.checked;
 else if(a=='hookpick')sp.hook=E.prep.idea.hooks[+v];
 else if(a=='scene'){seekTo(sp.scenes[+v].a+.05)}
 else if(a=='mode'){s.mode=v}else if(a=='auto'){delete s.mx}
 else if(a=='cut'){const t=Math.round(E.t*30)/30;if(t-s.a<.6||s.b-t<.6)return toast('Mută cursorul mai în interiorul scenei');sp.scenes.splice(sp.scenes.indexOf(s)+1,0,{...s,a:t});s.b=t}
 else if(a=='merge'){const i=sp.scenes.indexOf(s);if(i>0){sp.scenes[i-1].b=s.b;sp.scenes.splice(i,1)}}
 else if(a=='bpick'){const[i,j]=v.split('_').map(Number),sl=E.prep.broll[i],c=sl.c[j],a0=clamp(sl.at,sp.a,sp.b-3);sp.broll=sp.broll.filter(b=>b.slot!=i);const it={slot:i,a:a0,b:Math.min(sp.b,a0+3),url:c.url,th:c.th};it.img=new Image();it.img.src=c.th;sp.broll.push(it);seekTo(a0+.3)}
 else if(a=='bdur'){const[i,d]=v.split('_').map(Number),it=sp.broll.find(b=>b.slot==i);if(it)it.b=clamp(it.b+d,it.a+1,Math.min(sp.b,it.a+8))}
 else if(a=='bdel')sp.broll=sp.broll.filter(b=>b.slot!=+v);
 else if(a=='tr'){const[w,d]=v.split('_'),dur=E.prep.dur;let a0=sp.a,b0=sp.b;
  if(w=='a')a0=d=='cur'?E.t:a0+ +d;else b0=d=='cur'?E.t:b0+ +d;a0=snapA(clamp(a0,0,dur));b0=snapB(clamp(b0,0,dur));if(b0-a0<5)return toast('Clipul trebuie să aibă minim 5 secunde');
  sp.a=a0;sp.b=b0;setRange();if(V.currentTime<a0||V.currentTime>b0)V.currentTime=a0}
 regroup();dirty();drawPanel();tlRender();drawTabs()}
$('#pn').addEventListener('click',e=>{const t=e.target.closest('[data-a]');if(t&&E&&t.tagName!='INPUT')act(t.dataset.a,t.dataset.v,t)});
$('#pn').addEventListener('change',e=>{const t=e.target;if(t.type=='checkbox'&&t.dataset.a)act(t.dataset.a,null,t)});
$('#pn').addEventListener('input',e=>{const t=e.target,r=t.dataset.r;if(!r||!E)return;if(r=='mx'){sceneAt(E.t).mx=+t.value/100}else if(r=='hooktxt'){E.spec.hook=t.value}else if(r=='dy'){E.spec.style.dy=+t.value}dirty()});
let PUBB=0;async function publish(){if(!E||PUBB)return;const sp=E.spec,P=E.prep;
 if(JOBS.some(j=>!j.done&&j.kind=='render'&&j.pid==E.pid))return toast('Acest clip se randează deja.');PUBB=1;saveDraft();
 const style={...sp.style,hook:sp.style.hook&&!!sp.hook,wpl:sp.style.wpl=='auto'?0:+sp.style.wpl};
 const spec={a:sp.a,b:sp.b,scenes:sp.scenes,words:P.words.filter(w=>w[1]>=sp.a-1&&w[2]<=sp.b+1),hook:sp.hook,keys:P.idea.keys||[],desc:P.idea.desc||'',title:P.idea.title,score:P.idea.score,style,broll:sp.broll.map(b=>({a:b.a,b:b.b,url:b.url}))};
 try{await startJob('render',{items:[{pid:E.pid,spec}],quality:CFG.opts&&CFG.opts.q||'inalt'},P.idea.title||'Clip',{n:1,pid:E.pid});L.style=JSON.stringify(styleOnly(sp.style));closeEd();tab('stor');toast('Se randează doar acest clip. Înlocuiește varianta veche în Stocare.',5000)}
 catch(e){toast(e.message,5500)}finally{PUBB=0}}
