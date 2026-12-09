{
const KATS=[["markt","Markt & E-Mobilität"],["hersteller","Hersteller & Jobs"],["werkstatt","Werkstatt & Technik"],["politik","Politik & Recht"],["ausbildung","Ausbildung & Fachkräfte"],["sonst","Sonstiges"]];
const KATNAME=Object.fromEntries(KATS);
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const safeUrl=u=>/^https?:\/\//i.test(u||"")?u:"#";
const zeit=d=>{const t=new Date(d);return isNaN(t)?null:t};
const wann=d=>{if(!d)return "";const h=(Date.now()-d)/36e5;
  if(h<1)return "vor wenigen Minuten";if(h<24)return `vor ${Math.round(h)} Std.`;
  return d.toLocaleDateString("de-DE",{day:"numeric",month:"short"})};

let daten={meldungen:[]},kat="alle";
try{const k=localStorage.getItem("kfz-kat");if(k)kat=k}catch(e){}
const chips=document.getElementById("chips"),q=document.getElementById("q");
document.getElementById("jahr").textContent=new Date().getFullYear();

function kopf(){
  const ms=daten.meldungen,stand=zeit(daten.stand);
  const n24=ms.filter(m=>{const d=zeit(m.datum);return d&&Date.now()-d<864e5}).length;
  document.getElementById("fGes").textContent=ms.length;
  document.getElementById("fNeu").textContent=n24;
  document.getElementById("fWerk").textContent=ms.filter(m=>m.kat==="werkstatt").length;
  document.getElementById("fAus").textContent=ms.filter(m=>m.kat==="ausbildung").length;
  document.getElementById("meta").textContent=stand?`Stand: ${stand.toLocaleDateString("de-DE",{weekday:"long",day:"numeric",month:"long",year:"numeric"})}, ${stand.toLocaleTimeString("de-DE",{hour:"2-digit",minute:"2-digit"})} Uhr`:"";
  const qs=daten.quellen||[];
  document.getElementById("qbox").hidden=!qs.length;
  document.getElementById("status").innerHTML=qs.map(s=>`<span class="${s.ok?"ok":"err"}">${esc(s.name)}${s.ok?` (${esc(s.anzahl)})`:": diesmal nicht erreichbar"}</span>`).join("");
  const used=KATS.map(k=>k[0]).filter(k=>ms.some(m=>m.kat===k));
  if(kat!=="alle"&&!used.includes(kat))kat="alle";
  chips.querySelectorAll(".chip").forEach(c=>c.remove());
  chips.insertAdjacentHTML("afterbegin",[["alle","Alle"],...used.map(k=>[k,KATNAME[k]])].map(([k,l])=>`<button class="chip" type="button" data-k="${k}" aria-pressed="${k===kat}">${esc(l)}</button>`).join(""));
}
function liste(){
  const t=q.value.trim().toLowerCase();
  const l=daten.meldungen.filter(m=>kat==="alle"||m.kat===kat)
    .filter(m=>!t||[m.titel,m.text,m.quelle,m.unterricht].join(" ").toLowerCase().includes(t))
    .sort((a,b)=>String(b.datum).localeCompare(String(a.datum)));
  document.getElementById("count").textContent=`${l.length} ${l.length===1?"Meldung":"Meldungen"}`;
  document.getElementById("grid").innerHTML=l.length?l.map(m=>{const d=zeit(m.datum),neu=d&&Date.now()-d<864e5,u=esc(safeUrl(m.url));return `
    <article class="item${neu?" neu":""}">
      <div class="top"><span class="kat">${esc(KATNAME[m.kat]||"Sonstiges")}</span><span>${esc(wann(d))}</span>${neu?'<span class="badge">Neu</span>':""}</div>
      <h3><a href="${u}" target="_blank" rel="noopener">${esc(m.titel)}</a></h3>
      ${m.text?`<p>${esc(m.text)}</p>`:""}
      ${m.unterricht?`<div class="tip"><b>Für den Unterricht</b>${esc(m.unterricht)}</div>`:""}
      <div class="src"><span>${esc(m.quelle)}</span><a href="${u}" target="_blank" rel="noopener">Artikel lesen →</a></div>
    </article>`}).join(""):`<div class="empty">${daten.meldungen.length?"Keine Meldung passt zu diesem Filter.":"Gerade keine Meldungen vorhanden."}</div>`;
}
function laden(){
  fetch("news.json?"+Date.now(),{cache:"no-store"}).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()}).then(d=>{
    daten=d;daten.meldungen=Array.isArray(d.meldungen)?d.meldungen:[];kopf();liste();
  }).catch(()=>{
    if(!daten.meldungen.length){document.getElementById("meta").textContent="Die Meldungen konnten gerade nicht geladen werden.";
    document.getElementById("grid").innerHTML='<div class="empty">Bitte die Seite neu laden.</div>'}
  });
}
chips.addEventListener("click",e=>{const b=e.target.closest(".chip");if(!b)return;kat=b.dataset.k;
  chips.querySelectorAll(".chip").forEach(c=>c.setAttribute("aria-pressed",c===b));
  try{localStorage.setItem("kfz-kat",kat)}catch(e){}liste()});
q.addEventListener("input",liste);
laden();
setInterval(laden,2*60*60*1000);
}
