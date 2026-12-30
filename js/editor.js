// KLIPRO - editorul (canvas + overlay): stil clip (Auto / Reactie), hook, subtitrari custom, cadru per scena, B-roll, taiere. Randeaza DOAR clipul deschis.
/* ---------- EDITOR ---------- */
const BASE={blur:true,fx:true,subs:true,hook:true};
function hkBox(t,st,px){const f=FNT[st.font]||FNT.impl,hd=st.hookd,col=st.color,base=`font-family:'${f[0]}',sans-serif;`;t=esc(t.toUpperCase());
 if(hd=='neon')return{css:base+`font-size:${76*f[1]*px}px;color:#fff;text-shadow:0 0 ${8*px}px ${col},0 0 ${20*px}px ${col};`,html:t};
 if(hd=='galben')return{css:base+`font-size:${76*f[1]*px}px;color:${col};-webkit-text-stroke:${14*px}px #000;paint-order:stroke fill;`,html:t};
 return{css:base+`font-size:${58*f[1]*px}px;color:#fff;`,html:`<span style="background:#E11D2E;padding:${10*px}px ${22*px}px;box-decoration-break:clone;-webkit-box-decoration-break:clone;line-height:1.55">${t}</span>`}}
const V=$('#vid'),CV=$('#cv'),cx=CV.getContext('2d',{alpha:false,desynchronized:true}),BG=document.createElement('canvas');BG.width=36;BG.height=64;const bx=BG.getContext('2d');
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v)),NI=(a,b)=>Math.round(a/b);
/* ---------- stiluri de clip: Auto / Plin / Larg / Split / Reacție / Ilustrații ---------- */
/* ---------- stiluri de clip: doar Auto si Reactie ---------- */
const LAYS=[['auto','Clipping','Decide singur'],['react','Reacție','Cameră + conținut'],['note','Motion','Grafică + doar voce']],LAYN=Object.fromEntries(LAYS.map(l=>[l[0],l[1]]));
const isPan=l=>l=='react';
function layIc(k){const F='fill="currentColor"',O='fill="none" stroke="currentColor" stroke-width="1.6"',fr='<rect x="1.5" y="1.5" width="33" height="61" rx="5" '+O+'/>',pe=(x,y,r)=>`<circle cx="${x}" cy="${y}" r="${r}" ${F}/><path d="M${x-r*1.8} ${y+r*3.2}a${r*1.8} ${r*2.2} 0 0 1 ${r*3.6} 0z" ${F}/>`;
 const b={auto:'<path d="M18 17l3 9 9 3-9 3-3 9-3-9-9-3 9-3z" '+F+'/>',react:'<path d="M1.5 25h33" '+O+'/>'+pe(18,12,3.6)+'<rect x="7" y="30" width="22" height="26" rx="2" '+O+'/><path d="M16 39l6 4-6 4z" '+F+'/>'}[k];
 return `<svg viewBox="0 0 36 64" aria-hidden="true">${fr}${b}</svg>`}
function pplPlan(P,sp){const z=clamp(+sp.pz||1,.5,2),w=P.w,h=P.h;let L=(P.ppl||[]).filter(p=>p.fh).sort((a,b)=>(b.sc||1)*b.fw-(a.sc||1)*a.fw).slice(0,2);if(!L.length)L=[{cx:.5,cy:.38,fw:.1,fh:.14,tr:[],sc:1}];
 const crop=(p,ar,k,man,minw=0)=>{let ch=clamp(p.fh*h*k/z,.3*h,h);ch=Math.max(ch,Math.min(h,minw/ar));let cw=ch*ar;if(cw>w){cw=w;ch=cw/ar}const m=man&&sp.px!=null,cxp=m?sp.px:p.cx,cyp=man&&sp.py!=null?sp.py:p.cy;
  return{cw,ch,y:clamp(cyp*h-.42*ch,0,h-ch),x:clamp(cxp*w-cw/2,0,w-cw),tr:m?[]:(p.tr||[]).map(([t,c])=>[t,clamp(c*w-cw/2,0,w-cw)])}};
 if(L.length>=2&&sp.px==null&&sp.py==null){const P2=[...L].sort((a,b)=>a.cx-b.cx),c=P2.map(p=>crop(p,.5625,6,false));if(Math.abs(P2[0].cx-P2[1].cx)*w>=.8*c[0].cw)return{kind:'two',crops:c};
  const bo={cx:(P2[0].cx+P2[1].cx)/2,cy:Math.min(P2[0].cy,P2[1].cy),fh:Math.max(P2[0].fh,P2[1].fh),tr:[]};return{kind:'one',crops:[crop(bo,1.125,4.2,false,Math.abs(P2[0].cx-P2[1].cx)*w+3*Math.max(P2[0].fw,P2[1].fw)*w)]}}
 return{kind:'one',crops:[crop(L[0],1.125,4.2,true)]}}
function drawPpl(y0,t,pl,k,W,ph){if(pl.kind=='one'){const c=pl.crops[0],x=c.tr.length?interp(c.tr,t):c.x;cx.drawImage(V,x*k,c.y*k,c.cw*k,c.ch*k,0,y0,W,ph)}else pl.crops.forEach((c,i)=>{const x=c.tr.length?interp(c.tr,t):c.x;cx.drawImage(V,x*k,c.y*k,c.cw*k,c.ch*k,i*W/2,y0,W/2,ph)})}
function drawScr(y0,W,ph,st){const vw=V.videoWidth,vh=V.videoHeight;if(st.blur){bx.drawImage(V,0,0,vw,vh,0,0,36,64);cx.drawImage(BG,0,0,36,64,0,y0,W,ph);cx.fillStyle='#0003';cx.fillRect(0,y0,W,ph)}const r=Math.min(W/vw,ph/vh),dw=vw*r,dh=vh*r;cx.drawImage(V,0,0,vw,vh,(W-dw)/2,y0+(ph-dh)/2,dw,dh)}
/* geometria stilului Reactie: ACEEASI matematica ca cam_plan / full_plan / pop_plan din render.py (camera + continut lipite, ecran plin pe om, pop-out) */
const ev2=v=>Math.floor(Math.trunc(v)/2)*2;
function camPlan(P,sp){const cam=sp.cam||P.cam;if(!cam||P.w/P.h<1.3)return null;const w=P.w,h=P.h,PW=1080,OH=1920,bx=cam.x*w,by=cam.y*h,bw=cam.w*w,bh=cam.h*h,cn=sp.cnt||P.cnt,rx=cn?cn.x*w:0,ry=cn?cn.y*h:0,rw=cn?cn.w*w:w,rh=cn?cn.h*h:h;
 const Hc=sp.ch?ev2(OH*clamp(+sp.ch,.22,.55)):ev2(clamp(OH-clamp(PW*rh/rw,.56*OH,.70*OH),.30*OH,.44*OH)),Hp=OH-Hc,z=clamp(+sp.pz||1,1,3),ar=PW/Hc,cw0=bw/z,ch0=bh/z;let cw,chh;if(cw0/ch0>ar){cw=ch0*ar;chh=ch0}else{cw=cw0;chh=cw0/ar}
 const p=(P.ppl||[])[0],fx=p&&p.cx*w>=bx&&p.cx*w<=bx+bw?p.cx*w:bx+bw/2,fy=p&&p.cy*h>=by&&p.cy*h<=by+bh?p.cy*h:by+bh/2,cx0=clamp(fx-cw/2,bx,bx+bw-cw),cy0=clamp(fy-.45*chh,by,by+bh-chh);
 const cz=sp.cz==null?1:clamp(+sp.cz,0,1),A=PW/Hp;let cvw,cvh;if(rw/rh>A){cvh=rh;cvw=rh*A}else{cvw=rw;cvh=rw/A}
 let vw=ev2(cvw+(rw-cvw)*(1-cz)),vh=ev2(cvh+(rh-cvh)*(1-cz));const sx=sp.sx==null?.5:clamp(+sp.sx,0,1),sy=sp.sy==null?.5:clamp(+sp.sy,0,1),wx=ev2(clamp(rx+(rw-vw)*sx,0,w-vw)),wy=ev2(clamp(ry+(rh-vh)*sy,0,h-vh)),exact=Math.abs(vw/vh-A)<.006,r=Math.min(PW/vw,Hp/vh),dw=exact?PW:ev2(vw*r),dh=exact?Hp:ev2(vh*r);
 return{Hc,Hp,cam:[ev2(cx0),ev2(cy0),ev2(cw),ev2(chh)],win:[wx,wy,vw,vh],dw,dh,exact,up:PW/Math.max(2,ev2(cw)),upc:PW/Math.max(2,vw)}}
function fullPlan(P,sp){const cam=sp.cam||P.cam;if(!cam||P.w/P.h<1.3)return null;const w=P.w,h=P.h,PW=1080,OH=1920,i_=.012*cam.h*h,bx=cam.x*w+i_,by=cam.y*h+i_,bw=cam.w*w-2*i_,bh=cam.h*h-2*i_,p=(P.ppl||[])[0],fx=p&&p.cx*w>=bx&&p.cx*w<=bx+bw?p.cx*w:bx+bw/2,fy=p&&p.cy*h>=by&&p.cy*h<=by+bh?p.cy*h:by+bh/2;
 let U=Math.min(3.4,OH/bh),cwid=PW/U;if(cwid>bw){U=PW/bw;cwid=bw}const Hf=ev2(bh*U);
 if(Hf>=OH-4){let cw_,ch_;if(bh*PW/OH<=bw){cw_=bh*PW/OH;ch_=bh}else{cw_=bw;ch_=bw*OH/PW}const x=clamp(fx-cw_/2,bx,bx+bw-cw_),y=clamp(fy-.42*ch_,by,by+bh-ch_);return{x:ev2(x),y:ev2(y),cw:ev2(cw_),ch:ev2(ch_),Hf:OH,cover:true,up:OH/Math.max(2,ev2(ch_))}}
 return{x:ev2(clamp(fx-cwid/2,bx,bx+bw-cwid)),y:ev2(by),cw:ev2(cwid),ch:ev2(bh),Hf,cover:false,up:U}}
function popPlan(P,sp){const cn=sp.cnt||P.cnt;if(!cn)return null;const w=P.w,h=P.h,rw=cn.w*w,rh=cn.h*h,ca=rw/rh;let CW,CH;if(ca>=1){CW=900;CH=ev2(900/ca)}else{CH=640;CW=ev2(Math.max(360,640*ca))}
 return{x:Math.floor((1080-CW)/2/2)*2,y:1920-130-CH,cw:CW,ch:CH,win:[ev2(cn.x*w),ev2(cn.y*h),ev2(rw),ev2(rh)]}}
let _cpk='',_cp=null;function camPlanC(P,sp){const k=[P.pid,sp.lay,sp.cam?JSON.stringify(sp.cam):'',sp.ch,sp.pz,sp.cz,sp.sx,sp.sy,(sp.cnt||P.cnt)?1:0].join('|');if(k!==_cpk){_cpk=k;_cp=camPlan(P,sp)}return _cp}
function rsegAt(t){const sp=E.spec,P=E.prep;if(sp.lay!='react'||sp.rs===false||!(sp.cnt||P.cnt)||!(sp.cam||P.cam))return null;return(P.rsegs||[]).find(x=>t>=x.a&&t<x.b)||null}
function popList(sg,rp){return(rp=='ref'?sg.pop:sg.pa)||[]}
function popAt(t,sg,rp){if(!sg||sg.m!='full'||rp=='off')return null;return popList(sg,rp).find(q=>t>=q[0]&&t<q[1])||null}
/* animatia cardului: ACELEASI valori ca pop_anim() din render.py (intra 0,30 s de la 80% cu revenire usoara si urca 44 px; iese 0,22 s micsorandu-se 12% si coborand 34 px; transparenta 0,2 s) */
function popAnim(t,p0,p1){const u=clamp((t-p0)/.30,0,1),e=1+2*(u-1)**3+(u-1)**2,v=clamp((t-(p1-.22))/.22,0,1);return{f:(.8+.2*e)*(1-.12*v*v),dy:(1-e)*44+34*v*v,al:Math.min(clamp((t-p0)/.2,0,1),clamp((p1-t)/.2,0,1))}}
function rrect(g,x,y,w,h,r){g.beginPath();g.moveTo(x+r,y);g.arcTo(x+w,y,x+w,y+h,r);g.arcTo(x+w,y+h,x,y+h,r);g.arcTo(x,y+h,x,y,r);g.arcTo(x,y,x+w,y,r);g.closePath()}
function drawCamPanels(cp){const sp=E.spec,P=E.prep,W=CV.width,K=W/1080,k=V.videoWidth/P.w,Hc=cp.Hc*K,Hp=cp.Hp*K,sw=!!sp.swap,yc=sw?Hp:0,yp=sw?0:Hc,[a,b,c,d]=cp.cam,[wx,wy,vw,vh]=cp.win;
 cx.drawImage(V,a*k,b*k,c*k,d*k,0,yc,W,Hc);
 if(cp.exact)cx.drawImage(V,wx*k,wy*k,vw*k,vh*k,0,yp,W,Hp);else{if(sp.style.blur){bx.drawImage(V,wx*k,wy*k,vw*k,vh*k,0,0,36,64);cx.drawImage(BG,0,0,36,64,0,yp,W,Hp);cx.fillStyle='#0003';cx.fillRect(0,yp,W,Hp)}const dw=cp.dw*K,dh=cp.dh*K;cx.drawImage(V,wx*k,wy*k,vw*k,vh*k,(W-dw)/2,yp+(Hp-dh)/2,dw,dh)}}
function drawFull(fp,sg,t){const sp=E.spec,P=E.prep,W=CV.width,H=CV.height,K=W/1080,k=V.videoWidth/P.w;
 if(fp.cover)cx.drawImage(V,fp.x*k,fp.y*k,fp.cw*k,fp.ch*k,0,0,W,H);else{bx.drawImage(V,fp.x*k,fp.y*k,fp.cw*k,fp.ch*k,0,0,36,64);cx.drawImage(BG,0,0,36,64,0,0,W,H);const hf=fp.Hf*K;cx.drawImage(V,fp.x*k,fp.y*k,fp.cw*k,fp.ch*k,0,(H-hf)/2,W,hf)}
 const pp=popPlan(P,sp),pv=pp&&popAt(t,sg,sp.rp||'auto');if(!pv)return;const an=popAnim(t,pv[0],pv[1]);if(an.al<=0)return;const w=pp.cw*K,h=pp.ch*K,bw=6*K;
 cx.save();cx.globalAlpha=an.al;cx.translate(W/2,(pp.y+pp.ch/2+an.dy)*K);cx.scale(an.f,an.f);cx.translate(-w/2,-h/2);cx.shadowColor='rgba(0,0,0,.5)';cx.shadowBlur=28*K;cx.shadowOffsetY=12*K;cx.fillStyle='#E11D2E';rrect(cx,-bw,-bw,w+2*bw,h+2*bw,34*K);cx.fill();cx.shadowColor='transparent';rrect(cx,0,0,w,h,28*K);cx.clip();const[wx,wy,vw,vh]=pp.win;cx.drawImage(V,wx*k,wy*k,vw*k,vh*k,0,0,w,h);cx.restore()}
function camBase(){const P=E.prep,c=E.spec.cam||P.cam;if(c)return{...c};const p=(P.ppl||[])[0]||{cx:.5,cy:.5,fw:.1,fh:.14},w=clamp(p.fw*3.4,.14,.4),h=w*P.w*.75/P.h;return{x:clamp(p.cx-w/2,0,1-w),y:clamp(p.cy-h*.45,0,1-h),w,h,conf:0}}
function camEdit(k,v){const c=camBase(),P=E.prep,asp=c.w*P.w/(c.h*P.h);if(k=='camx')c.x=clamp(v,0,1-c.w);else if(k=='camy')c.y=clamp(v,0,1-c.h);else{const mx=c.x+c.w/2,my=c.y+c.h/2;let w=clamp(v,.08,.6),h=w*P.w/asp/P.h;if(h>.9){h=.9;w=h*P.h*asp/P.w}c.w=w;c.h=h;c.x=clamp(mx-w/2,0,1-w);c.y=clamp(my-h/2,0,1-h)}
 E.spec.cam={x:+c.x.toFixed(4),y:+c.y.toFixed(4),w:+c.w.toFixed(4),h:+c.h.toFixed(4),conf:c.conf||0,how:'manual'}}
function camPrev(){const c=$('#camv');if(!c||!V.videoWidth)return;const P=E.prep,g=c.getContext('2d'),W=c.width,H=c.height=Math.round(W*P.h/P.w);g.drawImage(V,0,0,W,H);const r=E.spec.cam||P.cam,n=E.spec.cnt||P.cnt;if(r){g.fillStyle='#0006';g.fillRect(0,0,W,H);g.drawImage(V,r.x*V.videoWidth,r.y*V.videoHeight,r.w*V.videoWidth,r.h*V.videoHeight,r.x*W,r.y*H,r.w*W,r.h*H);g.strokeStyle='#E11D2E';g.lineWidth=3;g.strokeRect(r.x*W,r.y*H,r.w*W,r.h*H)}
 if(n){g.strokeStyle='#5DB7F2';g.lineWidth=2;g.setLineDash([7,5]);g.strokeRect(n.x*W,n.y*H,n.w*W,n.h*H);g.setLineDash([])}}
function drawPanels(t){const sp=E.spec,P=E.prep,cpn=sp.lay=='react'?camPlanC(P,sp):null;if(cpn){const sg=rsegAt(t);if(sg&&sg.m=='full'){const fp=fullPlan(P,sp);if(fp){drawFull(fp,sg,t);return}}drawCamPanels(cpn);return}
 const W=CV.width,H=CV.height,ph=H/2,k=V.videoWidth/P.w,pl=pplPlan(P,sp),sw=!!sp.swap;drawPpl(sw?ph:0,t,pl,k,W,ph);drawScr(sw?0:ph,W,ph,sp.style)}
function setLay(v){const sp=E.spec;sp.lay=v=='react'||v=='note'?v:'auto';if(sp.lay!='react')sp.scenes.forEach(s=>{s.mode=s.am||s.mode})}
function defSpec(p){const sp=p.spec||{},st=sp.style||JSON.parse(L.style||'null')||LIB()[0];return{a:p.a,b:p.b,scenes:p.scenes.map(s=>({...s})),hook:sp.hook||(p.idea.hooks||[])[0]||p.idea.title||'',hi:0,style:fixStyle(st),broll:[],lay:['react','note'].includes(sp.lay||p.lay)?(sp.lay||p.lay):'auto',swap:!!sp.swap,pz:sp.pz||1,px:sp.px??null,py:sp.py??null,cam:sp.cam||null,ch:sp.ch??null,cz:sp.cz??null,sx:sp.sx??null,sy:sp.sy??null,rs:sp.rs!==false,rp:sp.rp||'auto'}}
function interp(pts,t){if(!pts||!pts.length)return null;if(t<=pts[0][0])return pts[0][1];for(let i=1;i<pts.length;i++)if(t<=pts[i][0]){const[a,x]=pts[i-1],[b,y]=pts[i];return x+(y-x)*(t-a)/Math.max(1e-3,b-a)}return pts[pts.length-1][1]}
function sceneAt(t){const sc=E.spec.scenes;return sc.find(s=>t>=s.a&&t<s.b)||(t<sc[0].a?sc[0]:sc[sc.length-1])}
function cropCx(s,t){if(s.mx!=null)return s.mx;const v=interp(s.tr,t);return v==null?(s.cx??.5):v}
function twoCr(fa,w,h){const ar=1080/960;let ch=clamp((fa[0][3]+fa[1][3])/2*4.6,.5*h,h),cw=ch*ar;if(cw>w){cw=w;ch=cw/ar}return[cw,ch]}
function draw(t){const W=CV.width,H=CV.height,vw=V.videoWidth,vh=V.videoHeight;if(!vw)return;const s=sceneAt(t),st=E.spec.style,P=E.prep,k=vw/P.w;
 cx.fillStyle='#000';cx.fillRect(0,0,W,H);if(isPan(E.spec.lay)){drawPanels(t);return}const br=E.spec.broll.find(b=>t>=b.a&&t<b.b);
 if(br&&br.img&&br.img.naturalWidth){const iw=br.img.naturalWidth,ih=br.img.naturalHeight,sc=Math.max(W/iw,H/ih);cx.drawImage(br.img,(W-iw*sc)/2,(H-ih*sc)/2,iw*sc,ih*sc);return}
 if(s.mode=='wide'){if(st.blur){const cw=vh*9/16;bx.drawImage(V,Math.max(0,(vw-cw)/2),0,Math.min(cw,vw),vh,0,0,36,64);cx.imageSmoothingEnabled=true;cx.drawImage(BG,0,0,36,64,0,0,W,H);cx.fillStyle='#0003';cx.fillRect(0,0,W,H)}
  const h2=W*vh/vw;cx.drawImage(V,0,0,vw,vh,0,(H-h2)/2,W,h2)}
 else if(s.mode=='split'&&s.fa){const[cw,ch]=twoCr(s.fa,P.w,P.h);for(let i=0;i<2;i++){const f=s.fa[i],tr=s.tr2&&s.tr2[i],c=tr&&tr.length?interp(tr,t):f[0]/P.w,x=clamp(c*P.w-cw/2,0,P.w-cw),y=clamp(f[1]-.42*ch,0,P.h-ch);cx.drawImage(V,x*k,y*k,cw*k,ch*k,0,i*H/2,W,H/2)}}
 else{const sw=vh*9/16,x=clamp(cropCx(s,t)*vw-sw/2,0,Math.max(0,vw-sw));cx.drawImage(V,x,0,Math.min(sw,vw),vh,0,0,W,H)}}
function fitCv(){const w=Math.min(720,Math.max(360,Math.round($('#stg').clientWidth*(devicePixelRatio||1)/2)*2));if(CV.width!=w){CV.width=w;CV.height=Math.round(w*16/9/2)*2}cx.imageSmoothingEnabled=true;cx.imageSmoothingQuality='high'}
function regroup(){E.okey=null;E.redraw=1;if(E.spec.fix)E.prep.words.forEach(w=>{const f=E.spec.fix[w[1]];if(f)w[0]=f});const sp=E.spec,ws=E.prep.words.filter(w=>w[1]>=sp.a-.15&&w[2]<=sp.b+.2),mw=nst(sp.style).wpl;E.groups=[];let cur=[];
 for(const w of ws){if(cur.length&&(cur.length>=mw||cur.reduce((a,z)=>a+z[0].length,0)+w[0].length>24)){E.groups.push(cur);cur=[]}cur.push(w)}if(cur.length)E.groups.push(cur)}
function overlay(t){const sp=E.spec,st=sp.style,stg=$('#stg'),px=stg.clientWidth/1080,s=sceneAt(t),hk=$('#hkt'),sb=$('#sbt'),pan=isPan(sp.lay),cpn=sp.lay=='react'?camPlanC(E.prep,sp):null,sg=cpn?rsegAt(t):null,full=!!(sg&&sg.m=='full'),pp=full?popPlan(E.prep,sp):null,pv=full&&pp?popAt(t,sg,sp.rp||'auto'):null;
 const split=!full&&(s.mode=='split'||pan),seam=cpn?(sp.swap?cpn.Hp:cpn.Hc)/19.2:50,popY=pv?(pp.y-90)/19.2:0;
 const hv=!!(st.hook&&sp.hook&&t-sp.a<3.4&&t>=sp.a);let g=null;if(st.subs)for(const q of E.groups){if(t>=q[0][1]&&t<=q[q.length-1][2]+.05){g=q;break}}let act=0;if(g)g.forEach((w,i)=>{if(t>=w[1])act=i});
 const key=(hv?1:0)+'|'+(g?E.groups.indexOf(g):-1)+'|'+act+'|'+split+'|'+full+'|'+(pv?1:0)+'|'+px+'|'+seam;if(key!==E.okey){E.okey=key;
  if(hv){const b=hkBox(sp.hook,st,px);hk.style.cssText=b.css+(cpn?`top:${60*px}px;`:split&&!pan?'bottom:53%;top:auto;':'');hk.innerHTML=b.html;hk.style.display='block'}else hk.style.display='none';
  if(!g){sb.style.display='none'}else{const b=subBox(g.map(w=>w[0]),act,st,px,E.prep.idea.keys,true),ns=nst(st),dy=ns.dy*px;let at;
   if(pv)at=`top:${popY}%;transform:translateY(-50%);`;else if(split)at=`top:${seam}%;transform:translateY(-50%);`;else at=ns.pos=='sus'?`top:calc(27% - ${dy}px);`:ns.pos=='mijloc'?`top:calc(50% - ${dy}px);transform:translateY(-50%);`:`bottom:calc(33.3% + ${dy}px);`;
   sb.style.cssText=b.css+at;sb.innerHTML=b.html;sb.classList.remove('l-fade','l-slide','l-zoom');void sb.offsetWidth;if(act==0&&b.lcls)sb.classList.add(b.lcls);sb.style.display='block'}}
 $('#pbr').style.display=st.fx?'block':'none';$('#pbr').style.width=clamp((t-sp.a)/(sp.b-sp.a)*100,0,100)+'%'}
const HASRV='requestVideoFrameCallback' in HTMLVideoElement.prototype;let VFN=0,RVON=0;
let VMT=null;V.addEventListener('playing',()=>{if(HASRV&&!RVON){RVON=1;const f=(n,m)=>{VFN++;VMT=m&&m.mediaTime;try{V.requestVideoFrameCallback(f)}catch{RVON=0}};V.requestVideoFrameCallback(f)}});V.addEventListener('pause',()=>{VMT=null});V.addEventListener('seeking',()=>{VMT=null});
function frame(now){if(!E)return;const sp=E.spec;E.raf=requestAnimationFrame(frame);let t=!V.paused&&VMT!=null?VMT:V.currentTime;if(!V.paused&&t>=sp.b){V.pause();V.currentTime=sp.a;t=sp.a;$('#pp').textContent='▶';E.redraw=1}
 if(V.paused&&!E.redraw&&E.lt===t)return;if(!V.paused){if(HASRV&&now-(E.lf||0)<120){if(E.vfl===VFN)return;E.vfl=VFN}else if(!HASRV&&now-(E.lf||0)<30)return}E.lf=now;E.lt=t;E.redraw=0;
 E.t=t;tlSync(t);draw(t);overlay(t);if(E.tab=='stil'&&E.spec.lay=='react')camPrev();const sc_=Math.floor(t-sp.a);if(E.ls!==sc_||E.rt){E.ls=sc_;E.rt=0;$('#tt').textContent=fs2(t-sp.a)+' / '+fs2(sp.b-sp.a)}{const dd=Math.max(0,t-sp.a);$('#tcc').textContent=fs2(dd)+':'+String(Math.floor(dd%1*30)).padStart(2,'0')}const sk=$('#sk');if(document.activeElement!==sk)sk.value=t;
 if(E.sc!==sceneAt(t)){E.sc=sceneAt(t);if(E.tab=='cadru'||E.tab=='reframe')drawPanel();tlMark()}}
V.addEventListener('seeked',()=>{if(E)E.redraw=1});V.addEventListener('loadeddata',()=>{if(E)E.redraw=1});
function playPause(){if(V.paused){if(V.currentTime>=E.spec.b-.1||V.currentTime<E.spec.a)V.currentTime=E.spec.a;V.play();$('#pp').textContent='❚❚'}else{V.pause();$('#pp').textContent='▶'}}
let SQ;$('#sk').addEventListener('input',e=>{const v=+e.target.value;cancelAnimationFrame(SQ);SQ=requestAnimationFrame(()=>{V.currentTime=v})});
function seekTo(t){V.currentTime=clamp(t,E.spec.a,E.spec.b-.05)}
async function openEditor(en){document.body.classList.add('lock');$('#ed').classList.add('s');$('#el').classList.add('s');$('#elt').textContent='Se încarcă editorul…';$('#els').textContent='';E=null;L.ed=en.id;
 try{const pj=JSON.parse(await(await blob(en.files['prep.json'],en.id,'prep.json','application/json')).text());
  const pb=await blob(en.files['proxy.mp4'],en.id,'proxy.mp4','video/mp4',(g,l,t2)=>{$('#els').textContent=t2?`Eroare de rețea, reîncerc (${t2}/3)…`:`${(g/1e6).toFixed(1)}${l?' / '+(l/1e6).toFixed(1):''} MB`});
  let dr=null;try{dr=JSON.parse(L['d_'+en.id]||'null')}catch{}
  E={pid:en.id,prep:pj,spec:dr||defSpec(pj),tab:null,t:pj.a,hist:[],hp:-1};E.spec.style=fixStyle(E.spec.style);Object.assign(E.spec,{cam:E.spec.cam||null,ch:E.spec.ch??null,cz:E.spec.cz??null,sx:E.spec.sx??null,sy:E.spec.sy??null,lay:['react','note'].includes(E.spec.lay)?E.spec.lay:'auto',swap:!!E.spec.swap,pz:E.spec.pz||1,px:E.spec.px??null,py:E.spec.py??null,rs:E.spec.rs!==false,rp:E.spec.rp=='ref'||E.spec.rp=='off'?E.spec.rp:'auto'});E.spec.broll.forEach(b=>{b.img=new Image();b.img.src=b.th});
  $('#et').textContent=pj.idea.title;V.src=URL.createObjectURL(pb);await new Promise((ok,no)=>{V.onloadedmetadata=ok;V.onerror=()=>no(new Error('video'))});
  setRange();fitCv();V.currentTime=E.spec.a;regroup();E.sc=null;$('#el').classList.remove('s');$('#pp').textContent='▶';drawTabs();drawPanel();hpush();tlRender();thumbs();frame()}
 catch(e){$('#elt').textContent='Nu pot deschide editorul';$('#els').textContent=e.message+'. Dacă au trecut 48 h, apasă Înapoi și pregătește ideea din nou.'}}
function setRange(){const sk=$('#sk');sk.min=E.spec.a;sk.max=E.spec.b}
let dt;function dirty(){if(E){E.redraw=1;E.okey=null;E.rt=1}clearTimeout(dt);dt=setTimeout(()=>{saveDraft();E&&hpush()},400)}
function saveDraft(){if(E)L['d_'+E.pid]=JSON.stringify(E.spec,(k,v)=>k=='img'?undefined:v)}
function closeEd(){if(E){E.dead=1;cancelAnimationFrame(E.raf);clearTimeout(dt)}V.pause();if(V.src)URL.revokeObjectURL(V.src);V.removeAttribute('src');E=null;delete L.ed;$('#ed').classList.remove('s','pan');document.body.classList.remove('lock');renderEdt()}
function saveBack(){if(E){saveDraft();L.style=JSON.stringify(styleOnly(E.spec.style))}closeEd();tab(L.tab=='edt'||L.tab=='stor'?L.tab:'gen');toast('Salvat.')}
const IC={"hook": "<path d=\"M5 4h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-8l-5 4v-4H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z\"/><path d=\"M8 9h8M8 12h5\"/>", "sub": "<rect x=\"3\" y=\"5\" width=\"18\" height=\"14\" rx=\"3\"/><path d=\"M10 10a2 2 0 1 0 0 4M17 10a2 2 0 1 0 0 4\"/>", "broll": "<rect x=\"3\" y=\"6\" width=\"13\" height=\"12\" rx=\"3\"/><path d=\"M16 11l5-3v8l-5-3z\"/>", "reframe": "<path d=\"M4 9V6a2 2 0 0 1 2-2h3M15 4h3a2 2 0 0 1 2 2v3M20 15v3a2 2 0 0 1-2 2h-3M9 20H6a2 2 0 0 1-2-2v-3\"/><rect x=\"9\" y=\"9\" width=\"6\" height=\"6\" rx=\"1\"/>", "sab": "<rect x=\"3\" y=\"3\" width=\"8\" height=\"8\" rx=\"2\"/><rect x=\"13\" y=\"3\" width=\"8\" height=\"8\" rx=\"2\"/><rect x=\"3\" y=\"13\" width=\"8\" height=\"8\" rx=\"2\"/><path d=\"M17 14v6M14 17h6\"/>", "cadru": "<path d=\"M7 3v14h14M3 7h14v14\"/>", "stil": "<rect x=\"4\" y=\"3\" width=\"16\" height=\"8\" rx=\"2\"/><rect x=\"4\" y=\"13\" width=\"16\" height=\"8\" rx=\"2\"/>", "taie": "<circle cx=\"6\" cy=\"7\" r=\"3\"/><circle cx=\"6\" cy=\"17\" r=\"3\"/><path d=\"M8.500 8.500L20 19M8.500 15.500L20 5\"/>"},TABS=[['stil','Stil'],['hook','Hook'],['sub','Subtitrări'],['broll','B-roll'],['reframe','Re-frame'],['cadru','Cadru'],['taie','Tăiere']],rp=(k,v)=>k=='img'?undefined:v,PPS=24;
function drawTabs(){$('#tabs').innerHTML=TABS.filter(t=>!(isPan(E.spec.lay)&&(t[0]=='cadru'||t[0]=='reframe'))).map(t=>`<button data-t="${t[0]}" class="${E.tab==t[0]?'on':''}"><svg viewBox="0 0 24 24">${IC[t[0]]}</svg>${t[1]}${t[0]=='hook'&&E.spec.style.hook?'<i></i>':''}</button>`).join('');$('#chip').textContent=E.spec.style.hook?'Hook activ':'Hook oprit'}
$('#tabs').addEventListener('click',e=>{const b=e.target.closest('button');if(!b||!E)return;b.dataset.t==E.tab?closePanel(1):openPanel(b.dataset.t)});
function openPanel(t){E.tab=t;E.snap=JSON.stringify(E.spec,rp);drawTabs();drawPanel()}
function closePanel(ok){if(!E)return;if(!ok)restore(E.snap);E.tab=null;drawTabs();drawPanel();tlRender();dirty()}
function hpush(){const x=JSON.stringify(E.spec,rp);if(E.hist[E.hp]===x)return;E.hist.length=E.hp+1;E.hist.push(x);E.hp=E.hist.length-1;hbtn()}
function hbtn(){$('#un').disabled=E.hp<1;$('#rd').disabled=E.hp>=E.hist.length-1}
function restore(x){E.spec=JSON.parse(x);E.spec.broll.forEach(b=>{b.img=new Image();b.img.src=b.th});setRange();V.currentTime=clamp(V.currentTime,E.spec.a,E.spec.b-.05);regroup();E.sc=null;tlRender();drawTabs();drawPanel();dirty()}
function undo(d){const i=E.hp+d;if(i<0||i>=E.hist.length)return;E.hp=i;restore(E.hist[i]);hbtn()}
function menu(){if(E&&confirm('Resetezi toate editările acestui clip?'))restore(JSON.stringify(defSpec(E.prep),rp))}
function stgTap(e){if(E&&!e.target.closest('#el'))playPause()}
function tlSegs(sp,M){const P=E.prep;if(sp.lay=='react'&&sp.rs!==false&&(sp.cnt||P.cnt)&&(sp.cam||P.cam)&&(P.rsegs||[]).some(x=>x.m=='full'))return P.rsegs.filter(x=>x.b>sp.a&&x.a<sp.b).map(x=>({a:Math.max(x.a,sp.a),b:Math.min(x.b,sp.b),l:x.m=='full'?'Cameră plin':'Reacție'}));
 return sp.lay=='react'?[{a:sp.a,b:sp.b,l:'Reacție'}]:sp.scenes.map(s=>({a:s.a,b:s.b,l:M[s.mode]}))}
function tlRender(){if(!E)return;const sp=E.spec,d=sp.b-sp.a,w=d*PPS,cw=$('#tlw').clientWidth;if(!cw)return;const h=cw/2,M={crop:'Plin',wide:'Larg',split:'Split'};let r='';for(let t=0;t<=d;t+=5)r+=`<i class="tk" style="left:${t*PPS}px">${fs2(t)}</i>`;
 $('#tlc').style.width=(w+cw)+'px';$('#tlc').innerHTML=`<div class="ti" style="margin-left:${h}px;width:${w}px"><div class="rl">${r}</div><div class="tt1">${sp.style.hook&&sp.hook?`<div class="bk hk" data-t="hook" style="left:0;width:${Math.min(3.4,d)*PPS}px">Hook: ${esc(sp.hook)}</div>`:''}</div><div class="tt1 v1"><canvas id="ths" width="${Math.round(w)}" height="46"></canvas>${tlSegs(sp,M).map(s=>`<div class="sg" data-a="${s.a}" data-b="${s.b}" style="left:${(s.a-sp.a)*PPS}px;width:${(s.b-s.a)*PPS}px"><em>${s.l}</em></div>`).join('')}</div><div class="tt1">${sp.broll.map(b=>`<div class="bk bl" data-t="broll" style="left:${(b.a-sp.a)*PPS}px;width:${(b.b-b.a)*PPS}px;background-image:url('${esc(b.th)}')"></div>`).join('')}</div><div class="tt1 au"><canvas id="wf" width="${Math.round(w)}" height="36"></canvas></div></div>`;
 const g=$('#wf').getContext('2d');g.fillStyle='#ff5a66';for(let x=0;x<w;x+=3){const t=sp.a+x/PPS,on=E.prep.words.some(q=>t>=q[1]&&t<=q[2]),v=on?.35+.65*Math.abs(Math.sin(x*12.9898)*43758.5453%1):.08;g.fillRect(x,18-v*17,2,v*34)}
 paintThs();tlMark();E.tlU=0}
function tlMark(){if(!E)return;const t=E.t;$$('#tlc .sg').forEach(e=>e.classList.toggle('on',t>=+e.dataset.a&&t<+e.dataset.b));qmR(sceneAt(t))}
const QM=[['crop','Plin'],['wide','Larg'],['split','Split']];
function qmR(c){const q=$('#qm'),k=E.pid+E.spec.scenes.indexOf(c)+c.mode+(c.fa?1:0)+E.spec.lay;if(q.dataset.k==k)return;q.dataset.k=k;if(isPan(E.spec.lay)){q.innerHTML=`<button data-m="stil" class="on">Stil: ${LAYN[E.spec.lay]}</button>`;return}q.innerHTML=QM.map(m=>`<button data-m="${m[0]}" class="${c.mode==m[0]?'on':''}" ${m[0]=='split'&&!c.fa?'disabled':''}>${m[1]}</button>`).join('')+'<button data-m="cut">✂ Taie aici</button>'}
$('#qm').addEventListener('click',e=>{const b=e.target.closest('button');if(!b||!E)return;b.dataset.m=='cut'?act('cut'):b.dataset.m=='stil'?openPanel('stil'):act('mode',b.dataset.m)});
function tlSync(t){if(E.tlU)return;const w=$('#tlw'),x=(t-E.spec.a)*PPS;if(Math.abs(w.scrollLeft-x)>.5)w.scrollLeft=x}
function paintThs(){const c=$('#ths');if(c&&E.ths)c.getContext('2d').drawImage(E.ths,E.spec.a*PPS,0,c.width,46,0,0,c.width,46)}
async function thumbs(){const e=E,sp=e.spec,tv=document.createElement('video'),tw=26;tv.muted=true;tv.playsInline=true;tv.src=V.src;e.ths=document.createElement('canvas');e.ths.width=Math.ceil(e.prep.dur*PPS);e.ths.height=46;const g=e.ths.getContext('2d');
 try{await new Promise((ok,no)=>{tv.onloadeddata=ok;tv.onerror=no;setTimeout(no,6000)});for(let t=sp.a;t<sp.b&&!e.dead;t+=tw/PPS){tv.currentTime=t;await new Promise(ok=>{tv.onseeked=ok;setTimeout(ok,1200)});const vw=tv.videoWidth,vh=tv.videoHeight,sw=Math.min(vw,vh*tw/46);g.drawImage(tv,(vw-sw)/2,0,sw,vh,t*PPS,0,tw,46);if(E==e)paintThs()}}catch{}tv.removeAttribute('src')}
const TW=$('#tlw');let tlT;const hold=()=>{if(E){E.tlU=1;clearTimeout(tlT)}},rel=()=>{clearTimeout(tlT);tlT=setTimeout(()=>{if(E)E.tlU=0},300)};
TW.addEventListener('touchstart',hold,{passive:true});TW.addEventListener('touchend',rel);TW.addEventListener('touchcancel',rel);TW.addEventListener('wheel',()=>{hold();rel()},{passive:true});
TW.addEventListener('scroll',()=>{if(!E||!E.tlU)return;rel();if(!V.paused){V.pause();$('#pp').textContent='▶'}{const x=E.spec;cancelAnimationFrame(TW.q);TW.q=requestAnimationFrame(()=>{if(E)V.currentTime=clamp(x.a+TW.scrollLeft/PPS,x.a,x.b-.05)})}});
$('#tlc').addEventListener('click',e=>{if(!E)return;const s=e.target.closest('.sg'),b=e.target.closest('.bk');if(b)openPanel(b.dataset.t);else if(s)seekTo(+s.dataset.a+.05)});
const dots=()=>dotsK('hkc',COL);
const dotsK=(k,arr)=>`<div class="dots">${arr.map(c=>`<div class="dot${String(E.spec.style[k]||'').toUpperCase()==c.toUpperCase()?' on':''}" data-a="${k}" data-v="${c}" style="background:${c}"></div>`).join('')}</div>`;
const segs=(k,arr)=>`<div class="seg">${arr.map(a=>`<button data-a="${k}" data-v="${a[0]}" class="${String(E.spec.style[k])==a[0]?'on':''}">${a[1]}</button>`).join('')}</div>`;
function drawPanel(){if(!E)return;const sp=E.spec,st=sp.style,pn=$('#pn'),ob=pn.querySelector('.shb'),or=pn.querySelector('.rail2'),top=ob?ob.scrollTop:0,rx0=or?or.scrollLeft:0;let h='';$('#ed').classList.toggle('pan',!!E.tab);if(!E.tab){pn.innerHTML='';return}
 if(E.tab=='stil'){const ss=(k,arr,cur)=>`<div class="seg">${arr.map(a=>`<button data-a="${k}" data-v="${a[0]}" class="${String(cur)==a[0]?'on':''}">${a[1]}</button>`).join('')}</div>`,sl=(r,v,mn,mx)=>`<input type="range" min="${mn}" max="${mx}" value="${Math.round(v)}" data-r="${r}">`;
  h=`<div class="rail2">${LAYS.map(l=>`<div class="lcd${sp.lay==l[0]?' on':''}" data-a="lay" data-v="${l[0]}">${layIc(l[0])}<b>${l[1]}</b><span>${l[2]}</span></div>`).join('')}</div>`;
  if(sp.lay=='auto')h+='<small style="display:block">Clipping alege singur, pe fiecare scenă, cadrul cel mai bun: plin pe om, larg (tot cadrul) sau split (doi oameni). Dacă o scenă e greșită, o schimbi din tabul Cadru.</small>';
  else if(E.prep.w/E.prep.h<1.3)h+='<small style="display:block">Sursa e deja verticală, așa că Reacția nu se aplică.</small>';
  else{const cp=camPlan(E.prep,sp),rc=sp.cam||E.prep.cam,bc=camBase(),sgs=(E.prep.rsegs||[]).filter(x=>x.m=='full'),np=sgs.reduce((a,x)=>a+popList(x,sp.rp).length,0),cn=sp.cnt||E.prep.cnt;
   h+=`<label class="lbl">Ordine</label>${ss('swap',[['0','Cameră sus'],['1','Conținut sus']],+!!sp.swap)}`;
   if(cp){h+=`<canvas id="camv" class="camv" width="360" height="203"></canvas><small style="display:block;margin-bottom:8px">${sp.cam?'Camera e reglată de tine.':'Camera a fost găsită automat ('+Math.round((rc.conf||0)*100)+'%).'} Chenar roșu = camera, chenar albastru = conținutul. ${cn?'':'Conținutul nu a fost găsit, așa că folosesc tot cadrul.'}</small>
    <label class="lbl">Camera: stânga ↔ dreapta</label>${sl('camx',bc.x*100,0,100)}<label class="lbl">Camera: sus ↔ jos</label>${sl('camy',bc.y*100,0,100)}<label class="lbl">Camera: mărime tăiere</label>${sl('camw',bc.w*100,8,60)}
    <div class="row" style="margin-top:6px"><button data-a="camauto" ${sp.cam?'':'disabled'}>Revino la camera automată</button></div>
    <label class="lbl">Cât loc ocupă camera</label><div class="row">${sl('ch',(sp.ch||cp.Hc/1920)*100,22,55)}<button data-a="chauto" style="flex:none">Auto</button></div>
    <label class="lbl">Zoom pe cameră</label>${sl('pz',(sp.pz||1)*100,100,300)}
    <label class="lbl">Conținut: tot conținutul ↔ umple panoul</label>${sl('cz',(sp.cz==null?1:sp.cz)*100,0,100)}<label class="lbl">Conținut: stânga ↔ dreapta</label>${sl('sx',(sp.sx==null?.5:sp.sx)*100,0,100)}<label class="lbl">Conținut: sus ↔ jos</label><div class="row">${sl('sy',(sp.sy==null?.5:sp.sy)*100,0,100)}<button data-a="sxauto" style="flex:none">Auto</button></div>
    <div class="chk"><input type="checkbox" data-a="blur" ${st.blur?'checked':''}> Fundal blur când conținutul nu umple panoul</div>
    <div class="chk"><input type="checkbox" data-a="rs" ${sp.rs!==false?'checked':''}> Când omul oprește clipul și vorbește, trece pe ecran plin cu el (doar la pauză reală)</div>
    ${sp.rs!==false?`<label class="lbl">Clipul din reacție, ca pop-out peste el</label>${ss('rp',[['auto','Cât e oprit'],['ref','Doar la „uite”'],['off','Oprit']],sp.rp||'auto')}<small style="display:block">Ecranul plin pe om apare doar când clipul e OPRIT de tot (nu când se mișcă puțin). „Cât e oprit” = clipul stă jos într-un card cât timp e oprit; „Doar la uite” = apare când spune „uite”, „asta”, „clipul”… ${sgs.length?sgs.length+(sgs.length==1?' trecere':' treceri')+' pe ecran plin detectate, '+np+' pop-out.':'Nu am găsit momente cu clipul oprit și omul vorbind.'}</small>`:''}`}
   else{const pp0=pplPlan(E.prep,{...sp,px:null,py:null}).crops[0];h+=`<small style="display:block;margin:8px 0">Nu am găsit o cameră clară (facecam) în acest clip, așa că Reacție taie după față și pune tot cadrul sursei pe celălalt panou.</small><button data-a="cammanual" style="margin-bottom:8px">Încadrează camera manual</button>
    <label class="lbl">Zoom pe om</label><div class="row"><input type="range" min="50" max="200" step="5" value="${Math.round((sp.pz||1)*100)}" data-r="pz"><button data-a="pauto" style="flex:none">Auto</button></div>
    <label class="lbl">Poziție om stânga ↔ dreapta</label><input type="range" min="0" max="100" value="${Math.round((sp.px??(pp0.x+pp0.cw/2)/E.prep.w)*100)}" data-r="px"><label class="lbl">Poziție om sus ↔ jos</label><input type="range" min="0" max="100" value="${Math.round((sp.py??((E.prep.ppl||[])[0]||{cy:.4}).cy)*100)}" data-r="py">`}}}
 else if(E.tab=='hook'){const hs=E.prep.idea.hooks||[];h=`<div class="chk"><input type="checkbox" data-a="hookon" ${st.hook?'checked':''}> Text hook pe ecran (primele 3 secunde)</div><div class="hks">${hs.map((x,i)=>`<button data-a="hookpick" data-v="${i}" class="${sp.hook==x?'on':''}">${esc(x)}</button>`).join('')}</div>
  <label class="lbl">Sau scrie tu</label><input data-r="hooktxt" value="${esc(sp.hook)}" maxlength="80"><label class="lbl">Design</label>${segs('hookd',[['cutie','Cutie roșie'],['neon','Neon'],['galben','Text mare']])}<label class="lbl">Culoare</label>${dots()}`}
 else if(E.tab=='sub'){const lib=LIB();h=`<div class="chk"><input type="checkbox" data-a="subson" ${st.subs?'checked':''}> Subtitrări automate</div><div class="rail2">${lib.map(s=>{const b=subBox(['asta','e','tare'],1,s,.17,[]);return `<div class="tcd${sameSt(s,st)?' on':''}" data-a="stylepick" data-v="${s.id}"><b style="${b.css}">${b.html}</b><span>${esc(s.name)}</span></div>`}).join('')}<div class="tcd add" data-a="newstyle"><b>+</b><span>Stil nou</span></div></div>
  <div class="row"><button data-a="editstyle">Personalizează stilul</button></div><small style="display:block">Alegi un stil salvat sau îl construiești tu: font, culori, contur, cutie, strălucire, evidențierea cuvântului și animații. Îl salvezi o dată și îl refolosești la orice clip.</small>
  <div class="chk"><input type="checkbox" data-a="fx" ${st.fx?'checked':''}> Bară de progres roșie</div>`}
 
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
 const TT={stil:['Stil clip','Clipping sau Reacție'],hook:['Hook',''],sub:['Subtitrări','Stilul tău, salvat'],reframe:['Cadru scenă',''],cadru:['Poziție și scene',''],broll:['B-roll',''],taie:['Tăiere','']}[E.tab];
 pn.innerHTML=`<div class="shh"><b>${TT[0]}</b><span>${TT[1]}</span></div><div class="shb">${h}</div><div class="shf"><button class="ghost" onclick="closePanel(0)">Anulează</button><button class="p" onclick="closePanel(1)">Aplică</button></div>`;pn.querySelector('.shb').scrollTop=top;const r2=pn.querySelector('.rail2');if(r2)r2.scrollLeft=rx0}
function snapA(t){const w=E.prep.words.reduce((m,x)=>Math.abs(x[1]-t)<Math.abs(m[1]-t)?x:m,E.prep.words[0]||[0,t,t]);return Math.abs(w[1]-t)<.8?Math.max(0,w[1]-.15):t}
function snapB(t){const w=E.prep.words.reduce((m,x)=>Math.abs(x[2]-t)<Math.abs(m[2]-t)?x:m,E.prep.words[0]||[0,t,t]);return Math.abs(w[2]-t)<.8?w[2]+.25:t}
function act(a,v,el){const sp=E.spec,st=sp.style,s=sceneAt(E.t);
 if(a=='stylepick'){const q=LIB().find(x=>x.id==v);if(q)sp.style={...sp.style,...styleOnly(q)}}
 else if(a=='editstyle'||a=='newstyle'){const cur=LIB().find(x=>sameSt(x,st)),isNew=a=='newstyle',base=isNew?{...DEF}:{...sp.style},orig=JSON.stringify(sp.style);
  openBuilder(base,{id:isNew?null:(cur&&cur.id)||null,name:isNew?'':cur?cur.name:'Stilul meu',apply:'Salvează și folosește',onLive:ns=>{sp.style={...sp.style,...ns};regroup();dirty()},onSave:n=>{sp.style={...sp.style,...styleOnly(n)};regroup();dirty();if(E)drawPanel()},onCancel:()=>{sp.style=JSON.parse(orig);regroup();dirty();if(E)drawPanel()},onDel:()=>{if(E)drawPanel()}});return}
 else if(a=='hookd'||a=='hkc')st[a]=v;
 else if(a=='hookon')st.hook=el.checked;else if(a=='subson')st.subs=el.checked;else if(a=='fx')st.fx=el.checked;else if(a=='blur')st.blur=el.checked;
 else if(a=='rs')sp.rs=el.checked;else if(a=='rp')sp.rp=v;
 else if(a=='hookpick')sp.hook=E.prep.idea.hooks[+v];
 else if(a=='lay'){setLay(v);E.sc=null}else if(a=='swap')sp.swap=v=='1';else if(a=='pauto'){sp.pz=1;sp.px=null;sp.py=null}else if(a=='cammanual'){E.spec.cam=(()=>{const c=camBase();return{x:+c.x.toFixed(4),y:+c.y.toFixed(4),w:+c.w.toFixed(4),h:+c.h.toFixed(4),conf:0,how:'manual'}})()}else if(a=='camauto'){sp.cam=null}else if(a=='chauto'){sp.ch=null}else if(a=='sxauto'){sp.sx=null;sp.sy=null}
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
$('#pn').addEventListener('input',e=>{const t=e.target,r=t.dataset.r;if(!r||!E)return;if(r=='camx'||r=='camy'||r=='camw')camEdit(r,+t.value/100);else if(r=='ch')E.spec.ch=+t.value/100;else if(r=='cz')E.spec.cz=+t.value/100;else if(r=='sx')E.spec.sx=+t.value/100;else if(r=='sy')E.spec.sy=+t.value/100;else if(r=='pz')E.spec.pz=+t.value/100;else if(r=='px')E.spec.px=+t.value/100;else if(r=='py')E.spec.py=+t.value/100;else if(r=='mx'){sceneAt(E.t).mx=+t.value/100}else if(r=='hooktxt'){E.spec.hook=t.value}dirty()});
let PUBB=0;async function publish(){if(!E||PUBB)return;const sp=E.spec,P=E.prep;
 if(JOBS.some(j=>!j.done&&j.kind=='render'&&j.pid==E.pid))return toast('Acest clip se randează deja.');PUBB=1;saveDraft();
 const style={...fixStyle(sp.style),hook:sp.style.hook&&!!sp.hook};
 const spec={a:sp.a,b:sp.b,scenes:sp.scenes,words:P.words.filter(w=>w[1]>=sp.a-1&&w[2]<=sp.b+1),hook:sp.hook,keys:P.idea.keys||[],desc:P.idea.desc||'',title:P.idea.title,score:P.idea.score,style,broll:isPan(sp.lay)?[]:sp.broll.map(b=>({a:b.a,b:b.b,url:b.url})),lay:sp.lay,swap:!!sp.swap,pz:sp.pz||1,px:sp.px,py:sp.py,ppl:P.ppl||[],cam:sp.cam||P.cam||null,cnt:P.cnt||null,rsegs:P.rsegs||[],rs:sp.rs!==false,rp:sp.rp||'auto',ch:sp.ch||null,cz:sp.cz,sx:sp.sx,sy:sp.sy};
 try{await startJob('render',{items:[{pid:E.pid,spec}],quality:CFG.opts&&CFG.opts.q||'inalt'},P.idea.title||'Clip',{n:1,pid:E.pid});L.style=JSON.stringify(styleOnly(sp.style));closeEd();tab('stor');toast('Se randează doar acest clip. Înlocuiește varianta veche în Stocare.',5000)}
 catch(e){toast(e.message,5500)}finally{PUBB=0}}
