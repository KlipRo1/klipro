// klips40: corectare cuvinte (atingi subtitrarea in editor) + raport fara chei
document.addEventListener('click',e=>{
 if(!e.target.closest('#sbt')||!E||!E.groups)return;
 const t=V.currentTime,g=E.groups.find(q=>t>=q[0][1]&&t<=q[q.length-1][2]+.05);if(!g)return;
 V.pause();const n=prompt('Corectează textul (păstrează '+g.length+' cuvinte):',g.map(w=>w[0]).join(' '));
 if(n==null)return;const a=n.trim().split(/\s+/);
 if(a.length!=g.length)return toast('Trebuie exact '+g.length+' cuvinte');
 E.spec.fix=E.spec.fix||{};g.forEach((w,i)=>{if(w[0]!=a[i]){w[0]=a[i];E.spec.fix[w[1]]=a[i]}});regroup();
});
{const s=document.createElement('style');s.textContent='#sbt{pointer-events:auto}';document.head.append(s);
const b=document.createElement('button');b.textContent='Copiază raportul ultimului clip editat';b.style.cssText='display:block;width:100%;padding:14px;margin:10px 0;border:1px solid #e5252a;border-radius:12px;background:none;color:inherit';
b.onclick=()=>{if(typeof E=='undefined'||!E||!E.prep)return toast('Deschide întâi un clip în Editor');
 const P=E.prep,p=E.spec;navigator.clipboard.writeText(JSON.stringify({versiune:40,stil:p.lay,a:p.a,b:p.b,w:P.w,h:P.h,cam:p.cam||P.cam,cnt:p.cnt||P.cnt,pauze:P.rsegs,scene:p.scenes})).then(()=>toast('Raport copiat'),()=>toast('Nu pot copia'))};
document.getElementById('set').append(b)}
