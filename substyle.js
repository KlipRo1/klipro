// KLIPRO - stilul de subtitrari CUSTOM: schema (aceeasi ca DEF din subs.py), biblioteca salvata, previzualizarea HTML si constructorul de stiluri.
const DEF={v:2,font:'montserrat',size:62,color:'#FFFFFF',up:0,wpl:1,spc:0,pos:'jos',dy:0,ow:0,oc:'#000000',sh:3,shc:'#000000',box:0,bc:'#000000',bo:70,bp:12,glow:0,gc:'#E11D2E',hl:'none',hc:'#E11D2E',ia:100,rev:0,anim:'none',lanim:'none',kw:0,kc:'#FFE600',hookd:'cutie',hkc:'#FFE600'};
const FNT={montserrat:['Montserrat',1],poppins:['Poppins',1],anton:['Anton',1.1],bebas:['Bebas Neue',1.3],bangers:['Bangers',1.15],archivo:['Archivo Black',.95],lilita:['Lilita One',1],righteous:['Righteous',1]};
const FN=[['montserrat','Montserrat'],['poppins','Poppins'],['anton','Anton'],['bebas','Bebas'],['bangers','Bangers'],['archivo','Archivo'],['lilita','Lilita'],['righteous','Righteous']];
const COL=['#FFFFFF','#FFE600','#E11D2E','#6EE76E','#5DB7F2','#EC4899','#F0922F','#000000'];
const NUM=['v','size','up','wpl','spc','dy','ow','sh','box','bo','bp','glow','ia','rev','kw'],clampN=(v,a,b)=>Math.max(a,Math.min(b,v));
function nst(s){const o={...DEF,...(s||{})};NUM.forEach(k=>{const n=+o[k];o[k]=isNaN(n)?DEF[k]:n});if(o.font=='impl'||!FNT[o.font])o.font='montserrat';o.size=clampN(o.size,24,160);o.wpl=o.wpl?clampN(Math.round(o.wpl),1,5):3;o.ow=clampN(o.ow,0,24);o.sh=clampN(o.sh,0,24);o.glow=clampN(o.glow,0,40);o.bp=clampN(o.bp,2,40);o.bo=clampN(o.bo,0,100);o.ia=clampN(o.ia,10,100);o.dy=clampN(o.dy,-400,400);o.spc=clampN(o.spc,-3,14);
 if(!['none','color','box','under','glow'].includes(o.hl))o.hl='none';if(!['none','pop','bounce','shake','fade'].includes(o.anim))o.anim='none';if(!['none','fade','slide','zoom'].includes(o.lanim))o.lanim='none';if(!['sus','mijloc','jos'].includes(o.pos))o.pos='jos';
 ['color','oc','shc','bc','gc','hc','kc','hkc'].forEach(k=>{if(!/^#[0-9a-f]{6}$/i.test(o[k]))o[k]=DEF[k]});if(!['cutie','neon','galben'].includes(o.hookd))o.hookd='cutie';return o}
const styleOnly=s=>{const n=nst(s),o={};Object.keys(DEF).forEach(k=>o[k]=n[k]);return o};
const fixStyle=s=>({blur:!s||s.blur!==false,fx:!s||s.fx!==false,subs:!s||s.subs!==false,hook:!s||s.hook!==false,...styleOnly(s)});
const sameSt=(a,b)=>JSON.stringify(styleOnly(a))==JSON.stringify(styleOnly(b));
const lumOf=c=>{const m=/^#?([0-9a-f]{6})$/i.exec(c||'');if(!m)return 0;const n=parseInt(m[1],16);return .299*(n>>16)+.587*(n>>8&255)+.114*(n&255)};
const rgba=(c,a)=>{const n=parseInt(c.slice(1),16);return`rgba(${n>>16},${n>>8&255},${n&255},${a})`};
/* ---------- biblioteca de stiluri salvate (localStorage + config.json din repo-ul privat) ---------- */
function LIB(){let a=[];try{a=JSON.parse(L.styles||'[]')}catch{}if(!Array.isArray(a)||!a.length)a=[{...DEF,id:'s0',name:'Simplu'}];return a.map((x,i)=>({...styleOnly(x),id:x.id||('s'+i),name:x.name||'Stil'}))}
function setLIB(a){L.styles=JSON.stringify(a);syncStyles()}
let SYT;function syncStyles(){clearTimeout(SYT);SYT=setTimeout(()=>{if(S.t)patchCfg(c=>{c.styles=LIB()}).catch(()=>{})},1500)}
function adoptRemoteStyles(c){if(!L.styles&&c&&Array.isArray(c.styles)&&c.styles.length){L.styles=JSON.stringify(c.styles);return true}return false}
function saveStyleLib(st,id,name){const a=LIB(),n={...styleOnly(st),id:id||('s'+Date.now().toString(36)),name:(name||'Stil nou').slice(0,24)},i=a.findIndex(x=>x.id==n.id);if(i>=0)a[i]=n;else a.push(n);setLIB(a);return n}
function delStyleLib(id){const a=LIB().filter(x=>x.id!=id);setLIB(a.length?a:[{...DEF,id:'s0',name:'Simplu'}])}
/* ---------- previzualizare HTML (cat mai aproape de ASS-ul randat) ---------- */
function subBox(ws,act,s,px,keys,live){const st=nst(s),f=FNT[st.font],sz=st.size*f[1]*px,ks=(keys||[]).map(k=>k.toLowerCase()),tx=w=>st.up?w.toUpperCase():w;
 let css=`font-family:'${f[0]}',sans-serif;font-size:${sz.toFixed(1)}px;color:${st.color};letter-spacing:${(st.spc*px).toFixed(1)}px;`;
 const sh=[];if(st.sh)sh.push(`${(st.sh*px).toFixed(1)}px ${(st.sh*px).toFixed(1)}px 0 ${st.shc}`);if(st.glow)sh.push(`0 0 ${(st.glow*.6*px).toFixed(1)}px ${st.gc}`,`0 0 ${(st.glow*1.3*px).toFixed(1)}px ${st.gc}`);if(sh.length)css+=`text-shadow:${sh.join(',')};`;
 if(st.ow)css+=`-webkit-text-stroke:${(st.ow*2*px).toFixed(1)}px ${st.oc};paint-order:stroke fill;`;
 const hid=i=>st.rev&&i>act,bpx=(st.bp*px).toFixed(1);
 let h=ws.map((w,i)=>{const t=esc(tx(w));if(hid(i))return`<span style="visibility:hidden">${t}</span>`;let sty='',cl='';
  if(i==act){cl=live&&st.anim!='none'?'a-'+st.anim:'';if(st.anim!='none')sty+='display:inline-block;';
   if(st.hl=='color')sty+=`color:${st.hc};`;else if(st.hl=='box')sty+=`background:${st.hc};color:${lumOf(st.hc)>150?'#000':'#fff'};-webkit-text-stroke:0;text-shadow:none;padding:0 ${(st.bp*.5*px).toFixed(1)}px;`;else if(st.hl=='under')sty+=`color:${st.hc};text-decoration:underline;text-decoration-thickness:${(3*px).toFixed(1)}px;text-underline-offset:${(6*px).toFixed(1)}px;`;
   else if(st.hl=='glow')sty+=`color:${st.hc};text-shadow:0 0 ${((st.glow||9)*.7*px).toFixed(1)}px ${st.hc},0 0 ${((st.glow||9)*1.5*px).toFixed(1)}px ${st.hc};`}
  else{if(st.ia<100)sty+=`opacity:${st.ia/100};`;if(st.kw&&ks.includes(w.toLowerCase().replace(/[.,!?;:"]/g,'')))sty+=`color:${st.kc};`}
  return sty||cl?`<span${cl?` class="${cl}"`:''} style="${sty}">${t}</span>`:t}).join(' ');
 if(st.box)h=`<span style="background:${rgba(st.bc,st.bo/100)};padding:${(st.bp*.55*px).toFixed(1)}px ${bpx}px;-webkit-text-stroke:0;box-decoration-break:clone;-webkit-box-decoration-break:clone">${h}</span>`;
 return{css,html:h,lcls:live&&st.lanim!='none'?'l-'+st.lanim:''}}
function hkBox(t,s,px){const st=nst(s),f=FNT[st.font],hd=st.hookd,col=st.hkc,base=`font-family:'${f[0]}',sans-serif;`;t=esc(t.toUpperCase());
 if(hd=='neon')return{css:base+`font-size:${76*f[1]*px}px;color:#fff;text-shadow:0 0 ${8*px}px ${col},0 0 ${20*px}px ${col};`,html:t};
 if(hd=='galben')return{css:base+`font-size:${76*f[1]*px}px;color:${col};-webkit-text-stroke:${14*px}px #000;paint-order:stroke fill;`,html:t};
 return{css:base+`font-size:${58*f[1]*px}px;color:#fff;`,html:`<span style="background:#E11D2E;padding:${10*px}px ${22*px}px;box-decoration-break:clone;-webkit-box-decoration-break:clone;line-height:1.55">${t}</span>`}}
/* ---------- constructorul de stiluri (foaie jos, cu previzualizare vie) ---------- */
const BG_=[['Text',[['font','font','Font'],['size','range',[30,120,1],'Mărime'],['color','color','Culoare text'],['up','seg',[[0,'Normale'],[1,'MAJUSCULE']],'Litere'],['wpl','seg',[[1,'1'],[2,'2'],[3,'3'],[4,'4']],'Cuvinte pe rând'],['spc','range',[-2,12,1],'Spațiere litere']]],
 ['Poziție',[['pos','seg',[['sus','Sus'],['mijloc','Mijloc'],['jos','Jos']],'Poziție'],['dy','range',[-300,300,10],'Poziție fină (jos ↔ sus)']]],
 ['Contur și umbră',[['ow','range',[0,16,1],'Contur'],['oc','color','Culoare contur'],['sh','range',[0,16,1],'Umbră'],['shc','color','Culoare umbră']]],
 ['Cutie în spatele textului',[['box','seg',[[0,'Fără'],[1,'Cu cutie']],'Cutie'],['bc','color','Culoare cutie'],['bo','range',[10,100,5],'Opacitate cutie'],['bp','range',[4,30,1],'Mărime cutie']]],
 ['Strălucire',[['glow','range',[0,30,1],'Strălucire (glow)'],['gc','color','Culoare strălucire']]],
 ['Cuvântul activ',[['hl','seg',[['none','Fără'],['color','Culoare'],['box','Cutie'],['under','Subliniat'],['glow','Strălucire']],'Evidențiere'],['hc','color','Culoare evidențiere'],['ia','range',[20,100,5],'Vizibilitate celelalte cuvinte'],['rev','seg',[[0,'Toate'],[1,'Apar pe rând']],'Cuvintele']]],
 ['Animații',[['anim','seg',[['none','Fără'],['pop','Pop'],['bounce','Săritură'],['shake','Tremur'],['fade','Apare']],'Cuvântul activ'],['lanim','seg',[['none','Fără'],['fade','Apare'],['slide','Urcă'],['zoom','Zoom']],'Linia, la început']]],
 ['Cuvinte cheie',[['kw','seg',[[0,'Oprit'],[1,'Colorate']],'Cuvinte importante'],['kc','color','Culoare cuvinte cheie']]]];
let B=null,BT=null;
function ctlHTML(st){return BG_.map(([g,cs],gi)=>`<details class="bgp"${gi<2?' open':''}><summary>${g}</summary>${cs.map(c=>{const[k,t,a,lb]=c,v=st[k];
 if(t=='font')return`<label class="lbl">${a}</label><div class="fch">${FN.map(f=>`<button data-bk="${k}" data-bv="${f[0]}" class="${v==f[0]?'on':''}" style="font-family:'${FNT[f[0]][0]}'">${f[1]}</button>`).join('')}</div>`;
 if(t=='seg')return`<label class="lbl">${lb}</label><div class="seg">${a.map(x=>`<button data-bk="${k}" data-bv="${x[0]}" class="${String(v)==String(x[0])?'on':''}">${x[1]}</button>`).join('')}</div>`;
 if(t=='range')return`<label class="lbl">${lb}: <b>${v}</b></label><input type="range" min="${a[0]}" max="${a[1]}" step="${a[2]}" value="${v}" data-br="${k}">`;
 return`<label class="lbl">${a}</label><div class="dots">${COL.map(c=>`<div class="dot${String(v).toUpperCase()==c?' on':''}" data-bk="${k}" data-bv="${c}" style="background:${c}"></div>`).join('')}<input type="color" class="cpk" value="${v}" data-bc="${k}"></div>`}).join('')}</details>`).join('')}
function bPrev(){if(!B)return;const p=$('#bprev'),st=B.st,ws=['asta','e','un','test','frumos','acum'],n=nst(st).wpl,g=Math.floor(B.i/n)%Math.ceil(ws.length/n),act=B.i%n,grp=ws.slice(g*n,g*n+n),a=Math.min(act,grp.length-1),b=subBox(grp,a,st,p.clientWidth/1080*1.9,['test'],true);p.innerHTML=`<div class="bln ${a==0?b.lcls:''}" style="${b.css}">${b.html}</div>`}
function bRender(){if(!B)return;const sb=$('#sb'),keep=sb.querySelector('.bbody'),top=keep?keep.scrollTop:0,open=[...sb.querySelectorAll('details')].map(d=>d.open);
 sb.innerHTML=`<div class="bsh"><div class="bhd"><input id="bname" maxlength="24" value="${esc(B.name)}" placeholder="Numele stilului"><button class="lnk" data-bx="x">✕</button></div><div id="bprev" class="bprev"></div><div class="bbody">${ctlHTML(B.st)}</div><div class="bft"><button class="ghost" data-bx="cancel">Anulează</button>${B.id&&LIB().length>1?'<button class="ghost" data-bx="del">Șterge</button>':''}<button class="p" data-bx="save">${B.opt.apply||'Salvează'}</button></div></div>`;
 sb.querySelectorAll('details').forEach((d,i)=>{if(open[i]!=null)d.open=open[i]});const nb=sb.querySelector('.bbody');if(nb)nb.scrollTop=top;bPrev()}
function openBuilder(st,opt={}){B={st:nst(st),name:opt.name||'',id:opt.id||null,opt,i:0};if(!B.name)B.name=opt.id?(LIB().find(x=>x.id==opt.id)||{}).name||'Stil':'Stilul meu';$('#sb').classList.add('s');bRender();clearInterval(BT);BT=setInterval(()=>{if(B){B.i++;if(B.i>=60)B.i=0;bPrev()}},600)}
function closeBuilder(){clearInterval(BT);B=null;$('#sb').classList.remove('s');$('#sb').innerHTML=''}
function bSet(k,v){if(!B)return;B.st[k]=typeof DEF[k]=='number'?+v:v;B.st=nst(B.st);B.opt.onLive&&B.opt.onLive(styleOnly(B.st))}
document.addEventListener('click',e=>{if(!B)return;const t=e.target.closest('[data-bk],[data-bx]');if(!t)return;
 if(t.dataset.bk){bSet(t.dataset.bk,t.dataset.bv);bRender();return}
 const a=t.dataset.bx;if(a=='x'||a=='cancel'){B.opt.onCancel&&B.opt.onCancel();closeBuilder()}
 else if(a=='del'){if(confirm('Ștergi acest stil din bibliotecă?')){delStyleLib(B.id);B.opt.onDel&&B.opt.onDel();closeBuilder()}}
 else if(a=='save'){const nm=($('#bname').value||'').trim()||'Stilul meu',n=saveStyleLib(B.st,B.id,nm);B.opt.onSave&&B.opt.onSave(n);closeBuilder()}});
document.addEventListener('input',e=>{if(!B)return;const t=e.target;if(t.dataset.br){bSet(t.dataset.br,t.value);const l=t.previousElementSibling;if(l)l.innerHTML=l.innerHTML.replace(/<b>.*<\/b>/,'<b>'+t.value+'</b>');bPrev()}
 else if(t.dataset.bc){bSet(t.dataset.bc,t.value);bPrev()}else if(t.id=='bname')B.name=t.value});
document.addEventListener('change',e=>{if(B&&e.target.dataset.bc)bRender()});
