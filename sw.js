// KLIPRO - service worker: aplicatia se deschide din cache (instant), iar versiunea noua se aduce in fundal.
const C='klips48',F=['./','index.html','app.css','glass.css','js/ui.js','js/github.js','js/substyle.js','js/editor.js','js/app.js','js/tutorial.js','js/extra.js','manifest.webmanifest','icon-192.png'];
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(C).then(c=>c.addAll(F)))});
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>/^klipro\d+$/.test(x)&&x!=C).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!='GET'||new URL(r.url).origin!=location.origin)return;
e.respondWith(caches.open(C).then(c=>c.match(r).then(m=>{const n=fetch(r,{cache:'no-cache'}).then(x=>{if(x.ok)c.put(r,x.clone());return x}).catch(()=>m);if(m)e.waitUntil(n.catch(()=>0));return m||n})))});
