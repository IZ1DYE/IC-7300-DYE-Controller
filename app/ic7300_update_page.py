"""Same update workflow on HTTP and HTTPS. Only HTTPS renders a password field."""
import re


def page(language, nonce=""):
    secure = bool(nonce)
    document = (PAGE.replace("@AUTH@", AUTH if secure else "")
                .replace("@NONCE@", ' nonce="' + nonce + '"' if secure else "")
                .replace("@LANG@", "it" if language == "it" else "en"))
    return re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", lambda m: m[1 if language == "it" else 2], document)


AUTH = """
<form id="approval" hidden autocomplete="off">
  <h2>[[Conferma installazione|Confirm installation]] <span id="target"></span></h2>
  <p>[[Il controller crea un backup, riavvia i servizi e verifica il ritorno in RX. Lascia aperta la pagina.|The controller backs up the app, restarts services and checks RX. Keep this page open.]]</p>
  <p>[[Continua solo se hai verificato il certificato HTTPS di questo Raspberry.|Continue only if you have verified this Raspberry Pi’s HTTPS certificate.]]</p>
  <label for="password">[[Password del Raspberry per|Raspberry Pi password for]] <b>ic7300</b></label>
  <input id="password" type="password" autocomplete="off" maxlength="512" required>
  <div class="actions">
    <button class="primary" type="submit" id="confirm">[[Conferma e installa|Confirm and install]]</button>
    <button type="button" id="cancel">[[Annulla|Cancel]]</button>
  </div>
</form>
"""

PAGE = r"""<!doctype html>
<html lang="@LANG@">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>[[Aggiornamenti|Updates]] · DYE Controller</title>
<style@NONCE@>
:root{color-scheme:dark;--dim:#a7bfd2;--cyan:#69d9ff;--green:#88e8c6;--line:#29475c}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:#09141f;color:#eef6ff;font:16px/1.5 system-ui,sans-serif}
main{width:min(100%,800px);margin:auto;padding:26px 24px 48px}
h1{font-size:clamp(28px,5vw,36px);line-height:1.15;letter-spacing:-.7px;margin:21px 0}
h2{font-size:17px;margin:0;font-weight:650}
p{margin:4px 0;color:var(--dim);font-size:14px}
a,summary{color:var(--cyan);text-underline-offset:3px}
a:hover,summary:hover{color:white}
nav,.heading,.actions,.step,.meta{display:flex;align-items:center;gap:12px}
nav,.heading{justify-content:space-between}
nav{flex-wrap:wrap;font-size:14px}
nav a{text-decoration:none}
#channel{color:var(--green)}
section,details{border:1px solid var(--line);border-radius:14px;background:#102231;overflow:hidden}
.heading{padding:22px;background:#122b40;flex-wrap:wrap;border-bottom:1px solid var(--line)}
.meta{gap:26px}
.meta span{display:block;color:var(--dim);font-size:13px}
.meta b{font:650 22px/1.4 ui-monospace,monospace}
.meta i{font:24px system-ui;color:#6993af}
#github{display:inline-flex;align-items:center;gap:8px;color:var(--dim);font-size:14px}
#github::before{content:"";width:8px;height:8px;border-radius:50%;background:currentColor}
#github[data-state=online],.complete{color:var(--green)}
#github[data-state=offline],#error{color:#ffb5ab}
.step{padding:20px 22px;border-bottom:1px solid var(--line);gap:16px}
.step>div{flex:1}
.num{width:32px;height:32px;display:grid;place-items:center;border:1px solid #47708f;color:#aed5ef;border-radius:50%;font:600 15px system-ui}
.step[data-state=ready] .num{background:#193d55;color:var(--cyan);border-color:#45bff3}
.step[data-state=done] .num{background:#16433d;color:var(--green);border-color:#409d84}
button,input{font:inherit;border:1px solid #528db3;background:#183c58;color:#eef6ff;border-radius:8px;padding:10px 15px;min-height:44px}
button{cursor:pointer;font-size:15px;font-weight:600}
.step button{min-width:166px}
button:hover:enabled{filter:brightness(1.2)}
button:disabled{color:#98adbe;background:#152a3a;border-color:#345267;cursor:default}
.primary:enabled{background:#48c9f7;border-color:#7dddff;color:#031e2c}
:focus-visible{outline:3px solid #ffc976;outline-offset:3px}
.foot{padding:17px 22px;background:#0e1e2b}
.foot p{margin:0}
#status{color:#d7e8f5;font-weight:550;font-size:15px}
#status.complete{color:var(--green)}
#error{margin-top:7px}
#touch{margin-top:14px}
#touch button{font-size:14px}
form{padding:20px 22px;background:#132f43;border-bottom:1px solid var(--line)}
form label{display:block;font-size:15px;margin-top:18px}
form input{background:#091824;width:min(100%,390px);margin:7px 0 16px}
.actions{flex-wrap:wrap}
details{margin-top:14px;padding:14px 20px}
summary{font-size:15px;font-weight:550;cursor:pointer}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.6 system-ui;color:#c5d8e6;margin:12px 0 2px}
code{font:13px/1.5 monospace;overflow-wrap:anywhere;color:#bad7eb}
details p{margin-top:12px}
@media(max-width:600px){
 main{padding:18px 12px 32px}.step{display:grid;grid-template-columns:30px 1fr;gap:10px 13px;padding:17px 15px}
 .step button{grid-column:2;width:100%}.step .num{align-self:start}.meta{gap:16px}
 .heading,.foot,form{padding:16px}.heading{align-items:flex-start}.actions button{flex:auto}
}
</style></head>
<body><main>
<nav><a id="back" href="/">← DYE Controller</a><a id="secure" href="/updates">[[Apri in HTTPS|Open in HTTPS]] ↗</a><span id="channel" hidden>HTTPS</span></nav>
<h1>[[Aggiornamenti|Updates]]</h1>
<section>
 <div class="heading">
  <div class="meta"><div><span>[[Installata|Installed]]</span><b id="current">—</b></div><i aria-hidden="true">→</i>
  <div><span>[[Ultima release|Latest release]]</span><b id="latest">—</b></div></div>
  <div id="github">GitHub</div>
 </div>
 <div class="step" id="s1"><span class="num">1</span><div><h2>[[Verifica versione|Check version]]</h2>
 <p>[[Confronta con l’ultima release su GitHub.|Compare with the latest release on GitHub.]]</p></div>
 <button id="check" disabled>[[Verifica|Check]]</button></div>
 <div class="step" id="s2"><span class="num">2</span><div><h2>[[Scarica pacchetto|Download package]]</h2>
 <p id="filehint">[[Controllo automatico di dimensione e SHA-256.|File size and SHA-256 are checked automatically.]]</p></div>
 <button id="download" disabled>[[Scarica|Download]]</button></div>
 <div class="step" id="s3"><span class="num">3</span><div><h2>[[Installa dal browser|Install from browser]]</h2>
 <p id="webhint">[[Conferma su HTTPS anche senza display.|Confirm over HTTPS, even without a display.]]</p></div>
 <button id="web" class="primary" disabled>[[Installa via web|Install via web]]</button></div>
 @AUTH@
 <div class="foot">
  <p id="status" role="status">[[Connessione al controller…|Connecting to controller…]]</p>
  <p id="error" role="alert" hidden></p>
  <div id="touch" hidden><button id="authorize">[[Conferma sul touch|Approve on touchscreen]]</button>
  <button id="cancel-auth" hidden>[[Annulla richiesta|Cancel request]]</button></div>
 </div>
</section>
<details id="release" hidden><summary>[[Note della release|Release notes]] <span id="notetag"></span></summary>
<pre id="notes"></pre><p>SHA-256</p><code id="digest"></code></details>
<details><summary>[[Requisiti e ripristino|Requirements and recovery]]</summary>
<p>[[Per installare dal browser servono il servizio HTTPS sulla porta 8443 e la password dell’account amministratore ic7300. Verifica il certificato del Raspberry prima di inserire la password.|To install from a browser, use the HTTPS service on port 8443 and the password of the ic7300 administrator account. Verify the Raspberry Pi certificate before entering the password.]]</p>
<p>[[Disattiva la trasmissione automatica e attendi RX. Il controller crea un backup e ripristina i file precedenti se il controllo dei servizi non riesce.|Disarm automatic transmission and wait for RX. The controller creates a backup and restores previous files if the service checks fail.]]</p>
<p><a href="https://github.com/IZ1DYE/IC-7300-DYE-Controller/blob/main/docs/[[AGGIORNAMENTI|UPDATES]].md" target="_blank" rel="noopener noreferrer">[[Guida al ripristino e alternativa SSH|Recovery guide and SSH alternative]] ↗</a></p>
</details>
</main>
<script@NONCE@>
'use strict';
const el=id=>document.getElementById(id);
const it=document.documentElement.lang==='it';
const t=(a,b)=>it?a:b;
const https=location.protocol==='https:' && !!el('approval');
const secureURL='https://'+location.hostname+':8443/updates';
el('secure').href=secureURL;
el('secure').hidden=https;
el('channel').hidden=!https;
el('back').href='http://'+location.hostname+':8080/';
let last=null, sending=false, sequence=0, approval=null, pending=null, outcome='';
let openForm=https && location.hash==='#install';
if(openForm) history.replaceState(null,'','/updates');
if(https)try{pending=JSON.parse(sessionStorage.getItem('dyeJob'))}catch{}
function track(job){
 pending=job;
 try{if(job) sessionStorage.setItem('dyeJob',JSON.stringify(job));else sessionStorage.removeItem('dyeJob')}catch{}
}
const messages={
 invalid:t('Richiesta non valida. Riprova.','Invalid request. Try again.'),
 stale:t('Conferma scaduta o pacchetto cambiato. Controlla la versione e riprova.','Approval expired or package changed. Check the version and try again.'),
 denied:t('Accesso negato. Verifica la password dell’account ic7300.','Access denied. Check the ic7300 account password.'),
 limit:t('Troppi tentativi. Attendi un minuto.','Too many attempts. Wait one minute.'),
 rx:t('Disattiva TX automatico, ferma MARINE RX, termina le misure e attendi RX.','Disarm automatic TX, stop MARINE RX and measurements, then wait for RX.'),
 unavailable:t('Verifica servizio HTTPS e permessi amministrativi di ic7300.','Check HTTPS and the administrator permissions of ic7300.'),
 offline:t('Controller non raggiungibile. Nuovo tentativo in corso…','Controller unavailable. Reconnecting…'),
 failed:t('Installazione non riuscita. Controlla la versione installata prima di riprovare.','Installation failed. Check the installed version before retrying.'),
 unknown:t('Esito non confermato. Verifica la versione installata.','Result unknown. Check the installed version.')
};
function error(key=''){
 el('error').hidden=!key;
 el('error').textContent=messages[key]||key;
}
async function request(data){
 const controller=new AbortController();
 const timeout=setTimeout(()=>controller.abort(),data?.action==='install'?42000:8000);
 try{
  const opts={cache:'no-store',signal:controller.signal,redirect:'error'};
  if(data) Object.assign(opts,{method:'POST',headers:{'Content-Type':'application/json','X-DYE-Update':'1'},body:JSON.stringify(data)});
  const res=await fetch('/updates.json',opts);
  const json=await res.json();
  if(!res.ok) throw {key:json.error||(res.status>=500?'offline':'stale')};
  return json;
 }finally{clearTimeout(timeout)}
}
function closeForm(){
 approval=null;
 if(https){el('password').value='';el('approval').hidden=true}
}
function disable(){
 for(const id of ['check','download','web','authorize','cancel-auth']) el(id).disabled=true;
 if(https) el('confirm').disabled=true;
}
function step(n,state){
 const row=el('s'+n);
 row.dataset.state=state;
 row.querySelector('.num').textContent=state==='done'?'✓':n;
}
function setStatus(text,ok=false){
 el('status').textContent=text;
 el('status').classList.toggle('complete',ok);
}
function display(s){
 last=s;
 const job=s.webJob||{};
 const staged=s.available&&s.staged&&s.connected;
 const isCurrent=s.connected&&!s.available;
 const checking=s.busy&&!s.webBusy&&!s.authorizing&&!s.authorizationRequested;
 if(approval && (!staged||!s.rxReady||s.busy||approval.version!==s.latest||approval.sha256!==s.sha256||approval.current!==s.current)){
  closeForm();error(!s.rxReady?'rx':'stale');
 }
 if(pending&&!sending){
  if(job.job===pending.job&&job.version===pending.version&&job.sha256===pending.sha256){
   if(job.phase==='done'&&'v'+s.current===job.version){
    outcome=t('Installazione completata · ','Installation complete · ')+job.version+' · RX';
    track(null);error();
   }else if(job.phase==='failed'||job.phase==='unknown'){
    track(null);error(job.phase);
   }
  }
  if(pending&&Date.now()-pending.at>300000){track(null);error('unknown')}
 }
 const busy=s.busy||sending||!!pending, blocked=busy||!!approval;
 el('current').textContent='v'+s.current;
 el('latest').textContent=s.latest||'—';
 el('github').dataset.state=s.connected?'online':checking?'checking':'offline';
 el('github').textContent=checking?t('GitHub · verifica…','GitHub · checking…'):s.connected?t('GitHub connesso','GitHub connected'):t('GitHub non connesso','GitHub disconnected');
 el('check').disabled=blocked;
 el('download').disabled=blocked||!s.available||staged;
 el('web').disabled=blocked||!staged||!s.webAuthorizationAvailable||!s.rxReady;
 el('filehint').textContent=staged?t('Dimensione e SHA-256 verificati.','Size and SHA-256 verified.'):t('Controllo automatico di dimensione e SHA-256.','File size and SHA-256 are checked automatically.');
 el('webhint').textContent=!s.webAuthorizationAvailable?messages.unavailable:staged&&!s.rxReady?messages.rx:t('Conferma su HTTPS anche senza display.','Confirm over HTTPS, even without a display.');
 step(1,s.connected?'done':'ready');step(2,staged?'done':s.available?'ready':'');
 step(3,outcome?'done':staged?'ready':'');
 if(https) el('confirm').disabled=busy||!approval;
 el('touch').hidden=!s.authorizationRequested&&(!s.localAuthorizationAvailable||!staged||!!approval||s.webBusy||!!pending);
 el('authorize').hidden=!!s.authorizationRequested;
 el('authorize').disabled=blocked||!s.rxReady;
 el('cancel-auth').hidden=!s.authorizationRequested;
 el('cancel-auth').disabled=sending;
 el('release').hidden=!s.latest;
 el('notetag').textContent=s.latest||'';
 el('notes').textContent=(s.notes||'').replace(/^#{1,6}\s+/gm,'').replace(/\*\*/g,'');
 el('digest').textContent=s.sha256||'';
 const msg=(s.message||'').split(' / ');
 if(pending||s.webBusy){
  const phase=s.webBusy&&job.phase;
  setStatus(phase==='installing'?t('Backup e installazione in corso. Attendi il riavvio dei servizi…','Backing up and installing. Waiting for services to restart…'):t('Verifica e installazione in corso…','Checking and installing…'));
 }else if(approval)setStatus(t('Conferma il pacchetto selezionato.','Confirm the selected package.'));
 else if(outcome)setStatus(outcome,true);
 else if(isCurrent&&!checking)setStatus(t('Versione aggiornata. Nessun download necessario.','Up to date. No download needed.'),true);
 else setStatus(msg[it?0:1]||msg[0],staged&&!busy);
}
async function refresh(){
 if(sending)return;
 const seq=++sequence;
 try{
  const state=await request();
  if(seq!==sequence||sending)return;
  display(state);
  if(openForm){
   openForm=false;
   if(!el('web').disabled)await prepare();
   else if(!pending)error(!state.rxReady?'rx':'stale');
  }
 }catch{
  if(seq!==sequence||sending)return;
  disable();
  el('github').dataset.state='checking';el('github').textContent='GitHub';
  if(pending&&Date.now()-pending.at>300000){track(null);error('unknown')}
  setStatus(pending?t('Riavvio dei servizi. Riconnessione…','Restarting services. Reconnecting…'):messages.offline);
 }
}
async function control(action){
 if(sending)return;
 sending=true;++sequence;disable();error();outcome='';
 try{await request({action})}catch(e){error(e.key||'offline')}
 finally{sending=false;await refresh()}
}
el('check').onclick=()=>control('check');
el('download').onclick=()=>control('download');
el('authorize').onclick=()=>control('authorize');
el('cancel-auth').onclick=()=>control('cancel-authorization');
el('web').onclick=()=>{if(!https)location.assign(secureURL+'#install');else prepare()};
async function prepare(){
 if(!https||sending||!last||pending)return;
 sending=true;++sequence;disable();error();outcome='';
 try{
  approval=await request({action:'prepare',version:last.latest,current:last.current,sha256:last.sha256});
  el('target').textContent=approval.version;
  el('approval').hidden=false;
  el('password').focus();
 }catch(e){error(e.key||'offline')}
 finally{sending=false;await refresh()}
}
if(https){
 el('cancel').onclick=()=>{closeForm();display(last);el('web').focus()};
 window.addEventListener('pagehide',closeForm);
 el('approval').onsubmit=async event=>{
  event.preventDefault();
  if(!approval||sending||pending||el('confirm').disabled)return;
  sending=true;++sequence;disable();error();
  const data={action:'install',ticket:approval.ticket,password:el('password').value};
  const {job,sha256,version}=approval;
  track({job,sha256,version,at:Date.now()});
  closeForm();
  setStatus(t('Autorizzazione in corso…','Authorizing…'));
  try{
   const response=request(data);
   data.password='';
   await response;
  }catch(e){
   if(e.key&&e.key!=='offline'){track(null);error(e.key)}
   else setStatus(messages.offline);
  }finally{sending=false;await refresh()}
 };
}
async function poll(){await refresh();setTimeout(poll,pending||last?.busy?1600:4000)}
poll();
</script></body></html>"""
