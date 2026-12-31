// klips46: indicator "lichid" pe bara si pe optiuni + ecran de generare simplificat
(()=>{
const q=s=>document.querySelector(s);
const adv=q('#gen .adv'),ru=q('#ru'),ql=q('#gen .seg[data-k=q]');
if(adv&&ru&&ql){const f=adv.querySelector('summary');f.textContent='Mai multe opțiuni';f.after(ru.previousElementSibling,ru,ql.previousElementSibling,ql)}
const names={'Număr clipuri':'Câte clipuri','Lungime':'Câte secunde','Stil clip':'Cum arată clipul','Stil subtitrări':'Subtitrări'};
document.querySelectorAll('#gen .lbl').forEach(l=>{const n=names[l.textContent.trim()];if(n)l.textContent=n});
function pill(c){const b=c.querySelector(':scope>button.on');if(!b||!b.offsetWidth)return;
 for(const[k,v]of[['x',b.offsetLeft],['y',b.offsetTop],['w',b.offsetWidth],['h',b.offsetHeight]])c.style.setProperty('--'+k,v+'px')}
const seen=new WeakSet,ro=new ResizeObserver(a=>a.forEach(e=>pill(e.target)));
function scan(){document.querySelectorAll('.dock,.seg').forEach(c=>{if(!seen.has(c)){seen.add(c);ro.observe(c)}pill(c)})}
let r=0;const later=()=>{r=r||requestAnimationFrame(()=>{r=0;scan()})};
const mo=new MutationObserver(later);
document.querySelectorAll('.dock,main,#ed').forEach(n=>mo.observe(n,{subtree:true,childList:n.id!=='ed',attributes:true,attributeFilter:['class','hidden','open']}));
scan();
})();
// klips47: generare in 3 carduri (link / stil clip / subtitrari + optiuni)
(()=>{
const q=s=>document.querySelector(s),el=(h)=>{const d=document.createElement('div');d.innerHTML=h;return d.firstElementChild};
const card=q('#gen .lk');if(!card)return;
const segN=q('#gen .seg[data-k=n]'),boxN=segN.parentElement,opt3=boxN.parentElement;
const num=el('<div class="num"><label class="lbl">Câte clipuri <b id="nv"></b></label><input type="range" id="nr" min="1" max="20" step="1"><small id="nh"></small></div>');
const P=[1,2,3].map(()=>el('<div class="pane"></div>'));
const lays=q('#lays'),stl=q('#stl'),sw=q('#gen .sw2'),adv=q('#gen .adv'),gb=q('#gb');
P[0].append(card.querySelector('.lki')||'',card.querySelector('h2'),card.querySelector('p'),q('#gen .url'),num);
boxN.remove();P[0].append(opt3);
P[1].append(el('<h2>Cum arată clipul</h2>'),lays,q('#layx'));lays.previousElementSibling;
P[2].append(el('<h2>Subtitrări</h2>'),stl,q('#stlb'),el('<label class="lbl">Ce pui pe clip</label>'),sw,adv);
const head=el('<div class="steps"><button data-s="0">Link</button><button data-s="1">Stil clip</button><button data-s="2">Subtitrări</button></div>');
const foot=el('<div class="foot"><button id="bk">Înapoi</button><button id="nx" class="p">Continuă</button></div>');
foot.append(gb);card.replaceChildren(head,...P,foot);
let s=Math.min(2,+sessionStorage.step||0);
function go(n){if(n>0&&!q('#u').value.trim()){if(s)n=0;else{toast('Pune mai întâi linkul');return q('#u').focus()}}
 const back=n<s;s=Math.max(0,Math.min(2,n));sessionStorage.step=s;
 P.forEach((p,i)=>{p.hidden=i!=s;p.classList.toggle('rv',back)});
 [...head.children].forEach((b,i)=>{b.classList.toggle('on',i==s);b.classList.toggle('done',i<s)});
 q('#bk').hidden=!s;q('#nx').hidden=s==2;gb.hidden=s!=2;scrollTo(0,0)}
head.onclick=e=>{const b=e.target.closest('button');if(b)go(+b.dataset.s)};
q('#bk').onclick=()=>go(s-1);q('#nx').onclick=()=>go(s+1);
let x=null,y=0;card.addEventListener('touchstart',e=>{x=e.target.closest('input,textarea,.rail2 #stl')?null:e.touches[0].clientX;y=e.touches[0].clientY},{passive:true});
card.addEventListener('touchend',e=>{if(x==null)return;const dx=e.changedTouches[0].clientX-x,dy=e.changedTouches[0].clientY-y;if(Math.abs(dx)>70&&Math.abs(dx)>2*Math.abs(dy))go(s+(dx<0?1:-1))},{passive:true});
const r=q('#nr');
function sync(){const v=Math.max(1,Math.min(20,+O.n||5));r.value=v;q('#nv').textContent=v;r.style.setProperty('--f',(v-1)/19*100+'%');q('#nh').textContent=v>10?'Multe clipuri: durează mai mult și pot ieși mai puține, dacă videoul e scurt.':''}
r.oninput=()=>{O.n=String(r.value);sync()};
const old=window.setSeg;window.setSeg=(k,v)=>{old(k,v);if(k=='n')sync()};sync();
const PV={auto:'<u class="man"></u><u class="cap"></u>',react:'<u class="top"><u class="man"></u></u><u class="vid"></u><u class="cap"></u>',note:'<u class="man"></u><u class="big">WOW</u><u class="ring"></u>'};
const deco=()=>lays.querySelectorAll('.lcd').forEach(c=>{if(!c.querySelector('.pv'))c.prepend(el(`<i class="pv pv-${c.dataset.l}">${PV[c.dataset.l]||PV.auto}</i>`))});
new MutationObserver(deco).observe(lays,{childList:true});deco();go(s);
})();
