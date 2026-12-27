"""Single self-contained LAN view of the same receiver as the physical display."""
import json
import ic7300_marine_land
from ic7300_marine import CHANNELS, OFFSET, STATIONS


def page(language):
    data = dict(channels=CHANNELS,offset=OFFSET,coast=ic7300_marine_land.COAST,stations=STATIONS)
    return HTML.replace("__DATA__",json.dumps(data,separators=(",",":"))).replace("__LANG__","it" if language=="it" else "en")


HTML = r'''<!doctype html>
<html lang="__LANG__"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MARINE RX · IC-7300 DYE Controller</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#08121c;color:#eef6ff;font:16px/1.45 system-ui,sans-serif}
main{width:min(1360px,100%);margin:auto;padding:16px}header,.row,.tabs,.spread,footer{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header{border-radius:14px 14px 0 0;background:#173f69;padding:14px 20px;border-bottom:3px solid #47d6ff}
h1,h2,p{margin:0}h1{font-size:1.28rem;letter-spacing:.04em}h2{font-size:1.06rem;color:#74dfff}
small,footer,.sub{color:#aac3d7;font-size:.88rem}.spacer{flex:1}.spread{justify-content:space-between}
article{min-width:0;background:#101f2d;border:1px solid #28465c;padding:18px;border-radius:14px}
#controls{margin:0 0 14px;border-radius:0 0 14px 14px}
button,a,select{cursor:pointer;min-height:42px;border-radius:8px;border:1px solid #39617d;background:#182f42;font:600 .94rem system-ui;color:inherit;padding:9px 14px;text-decoration:none}
button:hover,a:hover,select:hover{border-color:#82dcff}button:disabled,a[aria-disabled=true]{opacity:.47;cursor:default}
button[aria-pressed=true],#start{background:#166abb;border-color:#68beff}
#stop{background:#482a37;border-color:#b56c7e}#exit{font-size:1.14rem;line-height:1}
#lamp{font-size:.84rem;font-weight:650;padding:5px 12px;border-radius:30px;background:#102b42}
#lamp.live{color:#94ffcc;background:#0e443b}#vfo,time,#freq{font:600 .96rem ui-monospace,Consolas,monospace}
#controls .row{margin-top:16px}#freq{min-width:146px;color:#90f2d4}#target{color:#c7e4f8}
#feed{margin-top:14px;gap:12px;padding:12px;background:#091622;border-radius:8px}
#feed strong{color:#8eefd2;font-size:.96rem}#meter{width:125px;height:7px;background:#243e52;border-radius:4px;overflow:hidden}
#meter i{height:100%;display:block;background:linear-gradient(90deg,#12a8d7,#7dffbe)}
#stationTable{margin-top:20px}#stationTable button{display:flex;width:100%;margin-top:6px;align-items:center;text-align:left;justify-content:space-between;font-size:.86rem}#stationTable small{color:inherit;text-align:right;font-size:.78rem}#error{color:#ffc881;margin-top:8px}#columns{display:grid;grid-template-columns:1.2fr 1fr;gap:14px}
#items{max-height:540px;overflow:auto}#items section,#empty,#liveText{margin-top:12px;border-radius:9px;background:#091622;padding:14px;border:1px solid #25465e}
#items section.urgent{border-color:#ffb850}#items strong{color:#90f2d4}#items .urgent strong{color:#ffd27a}
pre{font:1rem/1.6 ui-monospace,monospace;white-space:pre-wrap;overflow-wrap:anywhere;margin:9px 0 0}#liveText{color:#93e5ff}
#empty{padding:42px 18px;text-align:center;color:#acc5d7}#empty strong{display:block;color:#ecf7ff;margin-bottom:8px}
#map{display:block;touch-action:none;width:min(100%,350px);height:auto;margin:auto;cursor:grab}#map:active{cursor:grabbing}
#place{max-width:100%;flex:1;min-width:0}#pins{margin:8px 0 12px;justify-content:center}#pins button{font-size:1.1rem;min-width:45px}
#chart{width:100%;height:auto;max-height:540px;object-fit:contain;display:block;margin:10px auto}#faxbar{margin-top:14px}
#navPlan{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:14px 0 0;padding:12px 16px;background:#102e46;border:1px solid #335c75;border-radius:10px}
#navPlan>div{display:grid;gap:2px}#navPlan small{font-size:.82rem;color:#aad5ed}
#navPlan strong{font-size:1.13rem}#navPlan time{font-size:1rem;color:#e3f4ff}
#navPlan #navTimer{text-align:right}#navTimer b{font:700 1.65rem ui-monospace,Consolas,monospace;color:#74e4ff}
#navWindow{color:#ffda8b;font-size:.88rem}#navPlan+#feed{margin-top:9px}
#stage[data-signal]{display:inline-flex;align-items:center;gap:9px;color:#b1c6d9}
#stage[data-signal=search],#stage[data-signal=waiting],#stage[data-signal=paused]{color:#ffce79}
#stage[data-signal=locked]{color:#79ffbc}
#stage[data-signal]::before{content:"";height:10px;width:10px;flex-shrink:0;border-radius:50%;background:currentColor}
#stage[data-signal=locked]::before{box-shadow:0 0 0 4px #72ffac25}
@media(max-width:540px){#navPlan{padding:10px;gap:7px;flex-wrap:wrap}#navPlan strong{font-size:.97rem}#navPlan time{font-size:.87rem}#navTimer b{font-size:1.24rem}#navPlan small,#navWindow{font-size:.77rem}#navPlan>div:first-child{flex:1 1 152px}}
[hidden]{display:none!important}footer{margin:14px 3px}footer b{color:#ffcb86}
@media(max-width:850px){#columns{grid-template-columns:1fr}#items{max-height:380px}main{padding:9px}article{padding:13px}header{padding:12px}#brand{display:none}}
@media(max-width:540px){.tabs{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}.tabs button{padding:9px 4px}#start,#stop{flex:1}#controls .row{gap:7px}#vfo{font-size:.8rem}#lamp{padding:4px 8px}h1{font-size:1rem}#clock{display:none}#meter{width:84px}}
</style></head>
<body><main><header><h1>MARINE RX</h1><span id="brand">IC-7300 DYE Controller</span><span class="spacer"></span><span id="lamp">—</span><time id="clock"></time><a id="exit" href="/" aria-label="Controller">✕</a></header>
<article id="controls"><div class="spread"><div class="tabs"><button>NAVTEX</button><button>DSC</button><button>WXFAX</button></div><span id="vfo"></span></div>
<div class="row"><label for="freq" id="channel"></label><select id="freq"></select><span id="target"></span><span class="spacer"></span>
<button id="start"></button><button id="stop" disabled></button></div>
<div id="navPlan" hidden>
<div><small id="navCaption"></small><strong id="navStation"></strong><time id="navTime"></time><span id="navWindow" hidden></span></div>
<div id="navTimer"><small id="navIn"></small><b id="navLeft" role="timer">--:--:--</b></div>
</div>
<div class="row" id="feed"><strong id="stage">—</strong><span class="spacer"></span><div id="meter"><i></i></div><small id="level"></small><small id="stats"></small></div>
<p id="error" role="alert"></p></article>
<div id="columns">
<article><div class="spread"><h2 id="title"></h2><small id="count"></small></div>
<div id="faxbar" class="row" hidden><button id="manual"></button><a id="save" download="DYE-WXFAX.png" hidden>PNG ↓</a></div>
<a id="full" target="_blank" rel="noopener" style="border:none;background:none;padding:0" hidden><img id="chart" alt="WXFAX"></a>
<pre id="liveText" hidden></pre><div id="empty"><strong></strong><p></p></div><div id="items"></div><div id="stationTable"></div></article>
<article><div class="spread"><h2 id="globetitle"></h2><small id="total"></small></div>
<canvas id="map" width="840" height="840"></canvas>
<div class="row" id="pins"><button id="minus" aria-label="Zoom out">−</button><button id="home"></button><button id="plus" aria-label="Zoom in">+</button></div>
<div class="row"><select id="place" aria-label="Station"></select></div><p id="placeInfo" class="sub" style="margin-top:10px"></p>
</article></div>
<footer><b id="warning"></b><span id="note"></span></footer>
</main><script>
'use strict';
const data=__DATA__, $=id=>document.getElementById(id), it=document.documentElement.lang==='it', t=(a,b)=>it?a:b;
let mode='NAVTEX', freq=490000, state=null, busy=false, loading=false, initial=true, touched=false, key='', picture='';
const tabs=[...document.querySelectorAll('.tabs button')], khz=h=>String(h/1000).replace('.',it?',':'.')+' kHz';
const defaults={NAVTEX:490000,DSC:8414500,WXFAX:7880000};
const entryMode=tabs.find(b=>b.textContent===location.hash.slice(1))?.textContent;
const hints={NAVTEX:t('Bollettini e avvisi ai naviganti · SITOR-B','Maritime safety broadcasts · SITOR-B'),DSC:t('Chiamate digitali marittime · MF/HF','Digital selective calling · MF/HF'),WXFAX:t('Carte meteorologiche · 120 LPM / IOC 576','Weather charts · 120 LPM / IOC 576')};
$('channel').textContent=t('Frequenza','Frequency');
$('stop').textContent=t('Stop · ripristina VFO','Stop · restore VFO');
$('manual').textContent=t('Inizia a metà carta','Join chart in progress');
$('globetitle').textContent=t('Stazioni costiere','Coastal stations');
$('warning').textContent=t('Solo ascolto · uso sperimentale','Receive only · experimental');
$('note').textContent=t('Non sostituisce le apparecchiature di sicurezza di bordo. X torna al controller senza arrestare la ricezione.','Not a substitute for onboard safety equipment. X returns to the controller and keeps reception running.');
const cv=$('map'),ctx=cv.getContext('2d'),rad=Math.PI/180;
let lat=40,lon=10,zoom=1,points=[],sites=[],chosen=-1,drag=null;
const clamp=(v,l,h)=>Math.max(l,Math.min(h,v));
function paint(){
 const R=380*zoom, sy=Math.sin(lat*rad), cy=Math.cos(lat*rad);
 function xy(a,b){const p=a*rad,q=(b-lon)*rad,c=Math.cos(p),s=Math.sin(p),h=c*Math.cos(q);
 return [420+R*c*Math.sin(q),420-R*(cy*s-sy*h),sy*s+cy*h]}
 function path(list,color,weight){ctx.beginPath();let last=false;for(const [a,b] of list){let [x,y,z]=xy(a,b);if(z>=0){if(last)ctx.lineTo(x,y);else ctx.moveTo(x,y)}last=z>=0}ctx.lineWidth=weight;ctx.strokeStyle=color;ctx.stroke()}
 ctx.clearRect(0,0,840,840);ctx.save();ctx.beginPath();ctx.arc(420,420,R,0,Math.PI*2);ctx.clip();
 const bg=ctx.createRadialGradient(320,270,5,400,420,590);bg.addColorStop(0,'#17486a');bg.addColorStop(1,'#081e32');ctx.fillStyle=bg;ctx.fillRect(0,0,840,840);
 for(const outline of data.coast){
   const line=outline.map(([x,y])=>[y,x]),p=line.map(e=>xy(...e));
   const start=p.findIndex(v=>v[2]>=0);
   if(start<0)continue;
   ctx.beginPath();ctx.moveTo(p[start][0],p[start][1]);
   let end=null;
   for(let j=1;j<=p.length;j++){
    const [x,y,z]=p[(j+start)%p.length],[u,v,d]=p[(j-1+start)%p.length];
    if((d>=0)!=(z>=0)){
     const q=d/(d-z),angle=Math.atan2(v+(y-v)*q-420,u+(x-u)*q-420);
     if(z<0){end=angle;ctx.lineTo(420+R*Math.cos(angle),420+R*Math.sin(angle))}
     else if(end!==null)ctx.arc(420,420,R,end,angle,Math.sin(angle-end)<0);
    }
    if(z>=0)ctx.lineTo(x,y)
   }
   ctx.closePath();ctx.fillStyle='#206272';ctx.fill();
   path(line,'#68a8b7',2);
 }
 for(let a=-75;a<=75;a+=15)path(Array.from({length:121},(_,i)=>[a,i*3-180]),'#5595af66',1.25);
 for(let b=-180;b<180;b+=15)path(Array.from({length:61},(_,i)=>[i*3-90,b]),'#5595af66',1.25);
 ctx.restore();ctx.strokeStyle='#5096b2';ctx.lineWidth=3;ctx.beginPath();ctx.arc(420,420,R,0,2*Math.PI);ctx.stroke();
 points=[];
 sites.forEach((s,i)=>{let [x,y,z]=xy(...s.coords);if(z<0)return;points.push({x,y,i});
  ctx.fillStyle=i===chosen?'#ffcd68':s.channels.includes(freq)?'#6bffce':'#a6c1d9';ctx.strokeStyle='#071721';ctx.lineWidth=4;
  ctx.beginPath();ctx.arc(x,y,i===chosen?12:9,0,Math.PI*2);ctx.fill();ctx.stroke()});
 const pick=points.find(p=>p.i===chosen);
 if(pick && pick.x>=0&&pick.x<840&&pick.y>=0&&pick.y<840){
   const {x,y}=pick;ctx.strokeStyle='#ffcb74';ctx.beginPath();ctx.arc(x,y,21,0,2*Math.PI);ctx.stroke();
   ctx.font='bold 27px system-ui';ctx.textAlign='center';const label=sites[chosen].name,w=ctx.measureText(label).width+36,X=clamp(x,w/2+5,835-w/2),Y=y<90?y+55:y-55;
   ctx.fillStyle='#071929';ctx.fillRect(X-w/2,Y-24,w,48);ctx.fillStyle='#ffdb90';ctx.fillText(label,X,Y+10)
 }
 $('home').textContent=t('Centra','Center')+' · '+zoom.toFixed(1)+'×';
}
function selectPlace(i,change){
 chosen=i;$('place').value=String(i);
 const s=sites[i];if(s&&change&&!s.channels.includes(freq)) setFreq(s.channels[0],false);
 if(s){[lat,lon]=s.coords;zoom=1}
 else{lat=37;lon=9;zoom=1}
 $('placeInfo').textContent=s?[s.ids?s.ids[s.channels.indexOf(freq)]+' · ':'',s.channels.map(khz).join(' / '),t(' · Sito indicativo',' · Approximate site')].join(''):mode==='DSC'?t('Elenco indicativo · seleziona un sito per centrarlo','Directory · select a site to center it'):t('Nessuna stazione in elenco per questa frequenza.','No station listed for this frequency.');
 directory();paint();
}
function directory(){
 const table=$('stationTable');table.replaceChildren();
 const heading=document.createElement('h2');
 heading.textContent=mode==='NAVTEX'?t('Stazioni e orari meteo · UTC','Stations and weather times · UTC'):mode==='DSC'?t('Siti di ascolto DSC','DSC monitoring sites'):t('Stazioni WXFAX','WXFAX stations');
 table.append(heading);
 sites.forEach((s,i)=>{
  if(mode==='NAVTEX'&&!s.channels.includes(freq))return;
  const code=s.ids[s.channels.indexOf(freq)],b=document.createElement('button'),sub=document.createElement('small');
  b.setAttribute('aria-pressed',String(i===chosen));b.textContent=(code?code+' · ':'')+s.name;
  sub.textContent=code?s.weather[freq].join(' · '):s.channels.map(h=>h/1000).join(' / ')+' kHz';
  b.append(sub);b.onclick=()=>{touched=true;selectPlace(i,true)};table.append(b)
 });
 table.hidden=table.children.length===1;
}
function setFreq(h,reset=true){
 freq=h;$('freq').value=String(h);
 $('target').textContent='USB '+khz(h-data.offset[mode]);
 if(reset){selectPlace(mode==='DSC'?-1:sites.findIndex(s=>s.channels.includes(h)),false);marker=''}
 render();
}
function selectMode(m,h=defaults[m]){
 mode=m;tabs.forEach(b=>b.setAttribute('aria-pressed',String(b.textContent===m)));
 $('freq').replaceChildren(...data.channels[m].map(f=>new Option(khz(f),f)));
 sites=data.stations.filter(s=>s.mode===m);
 $('place').replaceChildren(new Option(t('Seleziona sito','Select site'),-1),...sites.map((s,i)=>new Option(s.name,i)));
 $('place').options[0].disabled=true;
 $('title').textContent=hints[m];$('total').textContent=sites.length+t(' siti · elenco indicativo',' sites · directory');
 key='';setFreq(h)
}
tabs.forEach(b=>b.onclick=()=>{touched=true;selectMode(b.textContent)});
$('freq').onchange=e=>{touched=true;setFreq(+e.target.value)};
$('place').onchange=e=>{touched=true;selectPlace(+e.target.value,true)};
$('home').onclick=()=>selectPlace(chosen,false);
function scale(k){zoom=clamp(zoom*k,1,16);paint()}
$('plus').onclick=()=>scale(1.4);$('minus').onclick=()=>scale(1/1.4);
cv.onwheel=e=>{e.preventDefault();scale(e.deltaY<0?1.18:1/1.18)};
cv.onpointerdown=e=>{cv.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,lat,lon]};
cv.onpointermove=e=>{if(!drag)return;let k=134/(cv.clientWidth*zoom);lon=drag[3]-(e.clientX-drag[0])*k;lat=clamp(drag[2]+(e.clientY-drag[1])*k,-89,89);paint()};
cv.onpointercancel=()=>drag=null;
cv.onpointerup=e=>{if(drag&&Math.hypot(e.clientX-drag[0],e.clientY-drag[1])<6){
 const rect=cv.getBoundingClientRect(),D=p=>Math.hypot(p.x-(e.clientX-rect.x)*840/rect.width,p.y-(e.clientY-rect.y)*840/rect.height),p=points.sort((a,b)=>D(a)-D(b))[0];
 if(p&&D(p)<38){touched=true;selectPlace(p.i,true)}
}drag=null};
let marker='';
function siteName(r){
 return ({target:t('Destinatario','To'),sender:t('Mittente','From'),probable:t('Stazione probabile','Likely station'),ambiguous:t('Codice condiviso','Shared code'),regional:t('Possibile sito B1','Possible B1 site')})[r.role]+' · '+r.site
}
const navLabels={
 idle:t('RX inattivo','RX idle'),waiting:t('Attesa audio','Waiting for audio'),
 paused:t('In pausa · controlla VFO e RX','Paused · check VFO and RX'),
 search:t('Ricerca ZCZC','Searching for ZCZC'),locked:t('Agganciato · ZCZC','Locked · ZCZC'),
 offline:t('Connessione assente','Disconnected')};
const navKinds={warning:t('Avvisi','Warnings'),weather:t('Meteo','Weather'),both:t('Avvisi e meteo','Warnings and weather')};
const pad=n=>String(n).padStart(2,'0');
let syncedAt=0;
function navTick(){
 const plan=state?.navtex?.channels[freq];
 if(mode!=='NAVTEX'||!plan)return;
 const left=Math.max(0,plan.seconds-Math.floor((performance.now()-syncedAt)/1000));
 const digits=[Math.floor(left/3600),Math.floor(left/60)%60,left%60].map(pad).join(':');
 if($('navLeft').textContent!==digits)$('navLeft').textContent=digits;
}
function renderNav(s,same){
 const nav=s?.navtex,plan=nav?.channels[freq],next=plan?.upcoming,slot=plan?.window;
 const signal=!nav?'offline':same?nav.signal:'idle';
 $('stage').dataset.signal=signal;
 $('stage').textContent=signal==='idle'&&s?.active?t('Canale selezionato · premi Avvia RX','Selected channel · press Start RX'):navLabels[signal];
 if(signal==='locked'&&nav.code){
  $('stage').textContent=t('Agganciato','Locked')+' · '+nav.code;
  if(nav.site)$('stage').textContent+=' · '+siteName(nav)
 }
 if(!same||signal==='paused'){$('level').textContent='— dBFS';$('meter').firstElementChild.style.width='0';$('stats').textContent=''}
 $('navCaption').textContent=t('Prossima trasmissione prevista','Next scheduled broadcast');
 $('navStation').textContent=next?next.station+' · '+next.code:nav?t('Orari non disponibili per questo canale','No schedule for this channel'):t('In attesa del controller','Waiting for controller');
 $('navTime').hidden=$('navTimer').hidden=!next;
 $('navWindow').hidden=!slot;
 if(next){
  $('navTime').textContent=next.utc+' UTC · '+navKinds[next.kind];
  $('navIn').textContent=t('Tra','In');
  if(slot)$('navWindow').textContent=t('Fascia attuale · ','Current slot · ')+slot.station+' · '+slot.utc+' UTC';
  navTick();
 }
}
function render(){
 const s=state,a=s?.active,same=a?.mode===mode&&a?.hz===freq,fax=mode==='WXFAX';
 $('start').textContent=same?t('In ascolto','Listening'):t('Avvia RX','Start RX');
 $('start').disabled=busy||!s||same||s.transmitting!==false;
 $('stop').disabled=busy||!a;$('manual').disabled=busy||!same||!s?.faxManual;
 $('lamp').textContent=a?a.mode+' · '+khz(a.hz):t('Inattivo','Idle');$('lamp').classList.toggle('live',!!a&&s.audio);
 $('vfo').textContent=s?.dial?'VFO '+(s.dial/1e6).toFixed(6)+' MHz · '+(s.mode||'—'):'—';
 $('stage').textContent=a&&!s.audio?t('Attesa audio · ','Waiting for audio · ')+(s.status||''):s?.status||'—';
 $('meter').firstElementChild.style.width=a&&s.audio?clamp((s.level+90)*100/90,0,100)+'%':'0';
 $('level').textContent=a&&s.audio?s.level+' dBFS':'— dBFS';
 $('stats').textContent=a?s.seconds.toFixed(0)+' s · '+(a.mode==='WXFAX'?s.lines+' L':'FEC '+s.corrected+' · ERR '+s.errors)+' · '+t('Perdite ','Drops ')+s.lost:'';
 $('navPlan').hidden=mode!=='NAVTEX';
 if(mode==='NAVTEX')renderNav(s,same);else delete $('stage').dataset.signal;
 $('liveText').hidden=!same||!s.preview;if(!$('liveText').hidden)$('liveText').textContent=s.preview;
 $('faxbar').hidden=!fax;
 const rows=(s?.messages||[]).filter(r=>r.mode===mode),show=fax&&s?.lines>0;
 if(mode==='NAVTEX'&&same&&s.navtex?.role==='probable'&&marker!==s.navtex.code){
  marker=s.navtex.code;
  const idx=sites.findIndex(p=>p.name===s.navtex.site);
  if(idx>=0)selectPlace(idx,false);
 }
 if(mode==='DSC'){
  const last=rows.find(r=>r.hz===freq);
  if(last&&marker!==last.utc){
   marker=last.utc;
   const idx=sites.findIndex(p=>p.name===last.site);
   selectPlace(idx,false);
   if(idx>=0)$('placeInfo').textContent=siteName(last)+t(' · posizione indicativa della stazione',' · approximate coast station position')
  }
 }
 $('full').hidden=$('save').hidden=!show;
 if(show&&picture!==s.picture){
   picture=s.picture;$('full').href=$('save').href='/marine/chart.png?v='+picture;
   $('chart').src='/marine/chart.png?small=1&v='+picture;
 }
 $('empty').hidden=!!(show||rows.length||same&&s.preview);
 $('empty').firstElementChild.textContent=same?t('In attesa del segnale','Waiting for signal'):t('Seleziona un canale e premi Avvia RX','Select a channel and press Start RX');
 $('empty').lastElementChild.textContent=fax?t('Aggancio automatico o avvio manuale durante la carta.','Automatic sync or manual start during a chart.'):mode==='NAVTEX'?t('Le stazioni trasmettono a orari prestabiliti.','Stations broadcast at scheduled times.'):t('Sono mostrate solo le chiamate con ECC valido.','Only calls with valid ECC are shown.');
 $('count').textContent=fax?(s?.lines||0)+t(' righe',' lines'):rows.length+t(' messaggi',' messages');
 let next=JSON.stringify(rows);if(next===key)return;key=next;
 $('items').replaceChildren(...rows.map(r=>{
  let section=document.createElement('section'),title=document.createElement('strong'),meta=document.createElement('small'),body=document.createElement('pre');
  if(r.urgent)section.className='urgent';title.textContent=r.title+(r.partial?' · …':'');meta.textContent='   '+r.utc+' UTC · '+khz(r.hz);body.textContent=(r.site?siteName(r)+'\n':'')+r.text;section.append(title,meta,body);return section
 }));
}
async function request(action){
 if(busy||(!action&&loading))return;
 if(action){busy=true;render()}else loading=true;
 try{
  const path=action?'/marine/control':'/marine/state';
  const r=await fetch(path,action?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,mode,hz:freq})}:{cache:'no-store'});
  const s=await r.json();if(!r.ok)throw Error(s.message||r.status);
  if(!action&&(busy||state&&s.revision<state.revision&&performance.now()-lastControl<2000))return;
  if(action)lastControl=performance.now();
  if(action||!state)$('error').textContent='';
  const follow=initial&&!touched&&(!entryMode||entryMode===s.active?.mode);
  if(s.active&&(follow||state&&s.revision!==state.revision))selectMode(s.active.mode,s.active.hz);
  initial=false;state=s;syncedAt=performance.now()
 }catch(e){$('error').textContent=e.message;if(!action)state=null}
 finally{if(action)busy=false;else loading=false;render()}
}
$('chart').onerror=()=>{picture=''};
let lastControl=-5000;
for(const a of ['start','stop','manual'])$(a).onclick=()=>request(a);
setInterval(navTick,250);
selectMode(entryMode||'NAVTEX');request();setInterval(()=>{
 const now=state?.navtex?state.navtex.utc*1000+performance.now()-syncedAt:Date.now();
 $('clock').textContent=new Date(now).toISOString().slice(11,19)+' UTC';
 if(!document.hidden)request()
},1000);
</script></body></html>'''
