// Klips - tutorialul din Setari
(()=>{
const G=[
['GitHub token','https://github.com/settings/personal-access-tokens/new',['Intră în contul tău GitHub.','Nume: Klips. Alege data de expirare.','Repository access: „Only select repositories” → klipro și klipro-storage.','Permissions → Actions: Read and write. Contents: Read and write.','Generate token, copiază-l și lipește-l în Setări, la Conectare GitHub.']],
['Groq (transcriere, necesar)','https://console.groq.com/keys',['Fă cont sau loghează-te.','Apasă „Create API Key”.','Copiază cheia (o vezi o singură dată) și pune-o în Setări.']],
['NVIDIA (alege clipurile)','https://build.nvidia.com/settings/api-keys',['Fă cont NVIDIA.','Apasă „Generate API Key”.','Copiază cheia și pune-o în Setări.']],
['Gemini (rezervă)','https://aistudio.google.com/apikey',['Loghează-te cu Google.','Apasă „Create API key”.','Copiază cheia și pune-o în Setări.']],
['Pexels (B-roll, opțional)','https://www.pexels.com/api/',['Fă cont Pexels.','Cere cheia API.','Copiază cheia și pune-o în Setări.']]];
const set=document.getElementById('set');if(!set)return;
set.insertAdjacentHTML('afterbegin','<div class="card"><h3>Tutorial</h3><button id="tutb" style="width:100%">Cum iau cheile și tokenul</button></div>');
document.body.insertAdjacentHTML('beforeend','<div id="tut" hidden role="dialog" aria-label="Tutorial"><button id="tutx">Închide</button><h2>Pornire în câțiva pași</h2>'+G.map(([t,u,s],i)=>`<details style="--i:${i}"><summary>${t}</summary><ol>${s.map((x,j)=>`<li style="--j:${j}">${x}</li>`).join('')}</ol><a href="${u}" target="_blank" rel="noopener">Deschide site-ul →</a></details>`).join('')+'<p>După ce pui cheile, apasă Salvează. Nu le trimite nimănui.</p></div>');
const T=document.getElementById('tut');
document.getElementById('tutb').onclick=()=>T.hidden=false;
document.getElementById('tutx').onclick=()=>T.hidden=true;
})();
