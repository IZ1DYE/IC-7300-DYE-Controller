"""QRZ Callbook settings for the controller's existing HTTPS listener."""
import hmac
import html
import json
import secrets
import ssl
from string import Template
from urllib.parse import urlsplit

import ic7300_qrz_xml as qrz


def configured():
    try:
        return qrz.read_config(qrz.CONFIG)
    except FileNotFoundError:
        return None


def update(fields):
    """Return a fixed result code, never the submitted values or an XML response."""
    if not isinstance(fields, dict) or set(fields) - {"action", "username", "password", "previous"}:
        return 400, "invalid"
    if any(not isinstance(v, str) or len(v) > 256 or any(ord(c) < 32 or 0xd800 <= ord(c) <= 0xdfff for c in v)
           for v in fields.values()):
        return 400, "invalid"
    action = fields.get("action")
    if action not in ("check", "save", "disable"):
        return 400, "invalid"
    previous = fields.get("previous", "")
    if action != "check":
        try:
            account = configured()
        except (OSError, ValueError):
            return 409, "config"
        if account and not hmac.compare_digest(account["password"].encode(), previous.encode()):
            return 403, "previous"
        if not account and previous:
            return 409, "stale"
    if action == "disable":
        try:
            qrz.CONFIG.unlink(missing_ok=True)
        except OSError:
            return 409, "config"
        return 200, "removed"
    username = fields.get("username", "").strip()
    password = fields.get("password", "")
    if not username or len(username) > 80 or not password:
        return 400, "invalid"
    new = {"username": username, "password": password}
    client = qrz.Callbook(new)
    try:
        client.login()
    except qrz.Unavailable as error:
        return (422, "login") if str(error) == "login" else (502, "offline")
    except Exception:
        # Keep server diagnostics and credentials out of the web and service logs.
        return 502, "offline"
    if action == "save":
        try:
            if configured() != account:
                return 409, "stale"
            qrz.save_config(qrz.CONFIG, new)
        except (OSError, ValueError):
            return 409, "config"
    return 200, ("saved" if action == "save" else "checked") + ("Limited" if client.limited else "")


def handle(request, origins, language):
    nonce = secrets.token_urlsafe(24)

    def send(status, code, document=None):
        data = (document or json.dumps({"result": code})).encode("utf-8")
        request.send_response(status)
        request.send_header("Content-Type", ("text/html" if document else "application/json") + "; charset=utf-8")
        request.send_header("Cache-Control", "no-store")
        request.send_header("Referrer-Policy", "no-referrer")
        request.send_header("X-Content-Type-Options", "nosniff")
        request.send_header("Content-Security-Policy",
                            "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'; "
                            "connect-src 'self'; style-src 'nonce-" + nonce + "'; script-src 'nonce-" + nonce + "'")
        request.send_header("Content-Length", str(len(data)))
        request.end_headers()
        request.wfile.write(data)

    origin = "https://" + request.headers.get("Host", "").lower()
    if (not isinstance(request.connection, ssl.SSLSocket) or origin not in origins
            or len(request.headers.get_all("Host", [])) != 1):
        return send(403, "origin")
    if request.command == "GET":
        try:
            state = "enabled" if configured() else "off"
        except (OSError, ValueError):
            state = "config"
        host = urlsplit(origin).hostname
        return send(200, None, page(language, host, state, nonce))
    if (request.command != "POST" or request.headers.get("Origin", "").lower() != origin
            or request.headers.get("X-DYE-QRZ") != "1" or request.headers.get_content_type() != "application/json"):
        return send(403, "origin")
    try:
        size = int(request.headers.get("Content-Length", "0"))
        if not 1 <= size <= 4096 or request.headers.get("Transfer-Encoding"):
            return send(400, "invalid")
        fields = json.loads(request.rfile.read(size).decode("utf-8"))
    except (ValueError, RecursionError, OSError):
        return send(400, "invalid")
    return send(*update(fields))


# Keep setting messages on the HTTPS page. The RX dashboard only gets a state label.
LABELS = {
    "it": {
        "title": "Accesso a QRZ", "off": "Da configurare", "enabled": "Configurato",
        "intro": "Mostra nome, QTH e foto dei corrispondenti in CW singolo e nello Skimmer, quando disponibili.",
        "user": "Nominativo QRZ", "password": "Password QRZ", "current": "Password QRZ già salvata",
        "currentHint": "Serve per sostituire o rimuovere l’account sul Raspberry.",
        "show": "Mostra password", "check": "Verifica", "save": "Verifica e salva",
        "disable": "Disattiva e rimuovi", "close": "Torna al controller",
        "confirm": "Vuoi rimuovere le credenziali da questo Raspberry e interrompere le ricerche QRZ XML?",
        "notice": "Salvando, autorizzi il Raspberry a inviare a QRZ i nominativi confermati. Le credenziali vengono salvate in un file locale privato. Nessun acquisto automatico.",
        "pending": "Operazione in corso…", "invalid": "Controlla il nominativo e la password QRZ.",
        "config": "File di configurazione non accessibile. Controlla i permessi sul Raspberry.",
        "login": "Accesso rifiutato da QRZ. Verifica le credenziali. Nessuna modifica.",
        "previous": "Controlla la password già salvata sul Raspberry. Nessuna modifica.",
        "stale": "La configurazione è cambiata. Ricarica la pagina.",
        "offline": "QRZ non raggiungibile. Configurazione invariata.",
        "network": "Risposta del Raspberry non ricevuta. Ricarica la pagina per controllare lo stato.",
        "origin": "Riapri QRZ dal menu del controller.",
        "checked": "Accesso verificato. Credenziali non salvate.",
        "checkedLimited": "Accesso verificato con dati limitati. Alcune foto possono mancare. Credenziali non salvate.",
        "saved": "Credenziali verificate e salvate. QRZ XML attivo.",
        "savedLimited": "Credenziali salvate. QRZ XML attivo con dati limitati. Alcune foto possono mancare.",
        "removed": "Credenziali rimosse. Le ricerche QRZ XML sono disattivate.",
    },
    "en": {
        "title": "QRZ sign-in", "off": "Not configured", "enabled": "Configured",
        "intro": "Show each station’s name, QTH and photo when available in single-channel CW and CW Skimmer.",
        "user": "QRZ callsign", "password": "QRZ password", "current": "Previously saved QRZ password",
        "currentHint": "Required to replace or remove the account on this Pi.",
        "show": "Show password", "check": "Check login", "save": "Verify and save",
        "disable": "Disable and remove", "close": "Back to controller",
        "confirm": "Remove the credentials from this Pi and stop QRZ XML lookups?",
        "notice": "Saving lets the Pi send confirmed callsigns to QRZ. Credentials are stored in a private local file. No automatic purchases.",
        "pending": "Working…", "invalid": "Check your QRZ callsign and password.",
        "config": "Cannot access the configuration file. Check its permissions on the Pi.",
        "login": "QRZ rejected the login. Check your credentials. No changes were made.",
        "previous": "Check the password previously saved on the Pi. No changes were made.",
        "stale": "The configuration has changed. Reload this page.",
        "offline": "QRZ is unavailable. The configuration is unchanged.",
        "network": "No response from the Pi. Reload this page to check the status.",
        "origin": "Reopen QRZ from the controller menu.",
        "checked": "Login verified. Credentials were not saved.",
        "checkedLimited": "Login verified with limited data. Photos may be missing. Credentials were not saved.",
        "saved": "Credentials verified and saved. QRZ XML is active.",
        "savedLimited": "Credentials saved. QRZ XML is active with limited data. Photos may be missing.",
        "removed": "Credentials removed. QRZ XML lookups are disabled.",
    },
}


def page(language, host, state, nonce):
    lang = language if language in LABELS else "en"
    labels = LABELS[lang]
    return PAGE.substitute(lang=lang, host=html.escape(host, quote=True), nonce=nonce, state=state,
                           status=labels[state], labels=json.dumps(labels).replace("<", "\\u003c"), **labels)



PAGE = Template(r"""<!doctype html>
<html lang="$lang">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>$title · IC-7300 DYE Controller</title>
<style nonce="$nonce">
:root{color-scheme:dark;--cyan:#54d7ff;--edge:#304d62;--muted:#b2cadb}
*{box-sizing:border-box}
body{margin:0;background:#080f17;color:#edf6ff;font:16px/1.45 system-ui,sans-serif}
main{width:min(calc(100% - 24px),554px);margin:clamp(12px,6vh,52px) auto;background:#101f2d;
 border:1px solid var(--edge);border-radius:15px;overflow:hidden}
header,.title,.actions,.toggle{display:flex;align-items:center;gap:12px}
header,.title{justify-content:space-between}
header{padding:10px 18px;background:#1a4774;border-bottom:3px solid var(--cyan);font-weight:700}
header a{display:grid;place-items:center;width:40px;height:40px;background:#112d48;border:1px solid #6f94b2;
 border-radius:8px;color:#fff;text-decoration:none}
section{padding:22px 24px}
.title{flex-wrap:wrap;gap:6px}
h1{font-size:1.55rem;letter-spacing:-.02em;margin:0}
#status{padding:4px 11px;background:#1c3143;color:#c5dced;font-size:.81rem;border:1px solid #43637d;border-radius:20px}
[data-state=enabled] #status{color:#77f5be;background:#0d4038;border-color:#207961}
p{margin:9px 0 0;color:var(--muted);font-size:.94rem}
label{display:block;font-weight:600;margin:16px 0 6px}
input:not([type=checkbox]){width:100%;height:46px;color:white;font:inherit;
 padding:8px 12px;background:#081521;border:1px solid #476982;border-radius:8px}
input:focus-visible,button:focus-visible,a:focus-visible{outline:2px solid var(--cyan);outline-offset:3px}
.toggle{font-weight:400;gap:9px;cursor:pointer;width:fit-content;font-size:.9rem;margin:12px 0;color:#d9e8f4}
input[type=checkbox]{width:17px;height:17px;accent-color:#1885d6;margin:0}
.actions{margin:19px 0 0;gap:10px;flex-wrap:wrap}
button{color:white;background:#193348;border:1px solid #47728f;border-radius:8px;
 padding:10px 16px;min-height:46px;cursor:pointer;font:600 .97rem/1.25 system-ui,sans-serif}
button:hover,header a:hover{filter:brightness(1.16)}
button:disabled{opacity:.62;cursor:wait}
#check{flex:1}
#save{flex:1.7;background:#176ab2;border-color:#55bfff}
#disable{color:#ffb5b5;border-color:#9c535e;background:transparent;width:100%;margin-top:12px}
#reply:not(:empty){border-left:3px solid var(--cyan);margin-top:16px;padding:8px 12px;
 background:#0b1824;color:#c4ecff;font-size:.93rem}
#reply[data-tone=bad]{border-color:#ff8c8c;color:#ffcaca}
#reply[data-tone=ok]{border-color:#52e0ac;color:#9cf4cf}
footer{padding:15px 24px 18px;border-top:1px solid var(--edge);background:#0d1b27;color:var(--muted);font-size:.85rem}
footer b{display:block;color:var(--cyan);font-size:.87rem;margin-bottom:4px}
body:not([data-state=enabled]) .existing,body[data-state=config] form{display:none}
@media(max-width:480px){section,footer{padding:16px}header{font-size:.93rem;padding:8px 14px}
 h1{font-size:1.3rem}button{padding:10px 8px}#save{flex-basis:54%}}
</style>
</head>
<body data-state="$state">
<main>
<header>IC-7300 DYE Controller
<a href="http://$host:8080/" title="$close" aria-label="$close">
<svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M4 4L16 16M16 4L4 16"/></svg>
</a></header>
<section>
<div class="title"><h1>$title</h1><span id="status">$status</span></div>
<p>$intro</p>
<form method="post" action="/qrz" autocomplete="off">
<label for="user">$user</label>
<input id="user" required maxlength="80" autocomplete="username" autocapitalize="characters" spellcheck="false">
<label for="password">$password</label>
<input type="password" id="password" required maxlength="256" autocomplete="off">
<label class="toggle"><input type="checkbox" id="show">$show</label>
<div class="existing">
<label for="previous">$current</label>
<input type="password" id="previous" maxlength="256" autocomplete="off" aria-describedby="hint">
<p id="hint">$currentHint</p>
</div>
<div class="actions">
<button type="submit" id="check" value="check">$check</button>
<button type="submit" id="save" value="save">$save</button>
</div>
<button class="existing" id="disable" type="submit" value="disable" formnovalidate>$disable</button>
</form>
<div role="status" id="reply" aria-live="polite"></div>
</section>
<footer><b>QRZ XML Callbook</b>$notice</footer>
</main>
<script nonce="$nonce">
'use strict';
const msg=$labels;
const byId=id=>document.getElementById(id);
const form=document.querySelector('form'), pass=byId('password'), previous=byId('previous');
let busy=false;
function mask(){
  byId('show').checked=false;
  pass.type='password';
}
function clearSecrets(){
  mask();
  pass.value=previous.value='';
}
function setStatus(state){
  document.body.dataset.state=state;
  byId('status').textContent=msg[state];
  form.reset();
  clearSecrets();
}
function feedback(code,tone){
  byId('reply').textContent=msg[code]||msg.network;
  byId('reply').dataset.tone=tone;
}
byId('show').addEventListener('change',e=>{pass.type=e.target.checked?'text':'password'});
window.addEventListener('pagehide',clearSecrets);
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
form.addEventListener('submit',async e=>{
  e.preventDefault();
  if(busy)return;
  mask();
  const action=e.submitter?.value||'check';
  const fields={action};
  if(action!=='disable'){
    fields.username=byId('user').value.trim();
    fields.password=pass.value;
  }
  if(action!=='check'&&document.body.dataset.state==='enabled'){
    if(!previous.value){feedback('previous','bad');previous.focus();return}
    fields.previous=previous.value;
  }
  if(action==='disable'&&!window.confirm(msg.confirm))return;
  busy=true;
  const controls=form.querySelectorAll('button,input');
  controls.forEach(c=>c.disabled=true);
  feedback('pending','');
  try{
    const response=await fetch('/qrz',{method:'POST',mode:'same-origin',redirect:'error',cache:'no-store',
      headers:{'Content-Type':'application/json','X-DYE-QRZ':'1'},body:JSON.stringify(fields)});
    const {result}=await response.json();
    if(response.ok&&action!=='check')setStatus(action==='disable'?'off':'enabled');
    if(!response.ok)clearSecrets();
    feedback(result,response.ok?'ok':'bad');
  }catch{
    clearSecrets();
    feedback('network','bad');
  }finally{
    controls.forEach(c=>c.disabled=false);
    busy=false;
  }
});
</script>
</body>
</html>
""")
