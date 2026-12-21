"""Read-only view of the controller's ADIF log."""
from datetime import datetime
from html import escape
import re
from urllib.parse import parse_qs, urlencode

TAG = re.compile(rb"<([A-Z][A-Z0-9_]*)(?::([0-9]{1,9})(?::[A-Z])?)?>", re.I)
FIELDS = ("QSO_DATE", "TIME_ON", "CALL", "BAND", "FREQ", "MODE",
          "GRIDSQUARE", "RST_SENT", "RST_RCVD")
HEADINGS = ("Data UTC", "Ora UTC", "Nominativo", "Banda", "MHz", "Modo",
            "Locator", "Inviato", "Ricevuto")
PAGE_SIZE = 30


def read_records(adif):
    record = {}
    position = 0
    while match := TAG.search(adif, position):
        name = match[1].decode("ascii").upper()
        position = match.end()
        if match[2] is not None:
            end = position + int(match[2])
            if end > len(adif):
                break
            if name in FIELDS or name == "MY_GRIDSQUARE":
                record[name] = adif[position:end].decode("ascii", errors="replace").strip()
            position = end
        elif name == "EOH":
            record = {}
        elif name == "EOR":
            if record.get("CALL"):
                yield record
            record = {}


def display_fields(record):
    data = [record.get(name) or "—" for name in FIELDS]
    try:
        data[0] = datetime.strptime(data[0], "%Y%m%d").strftime("%d/%m/%Y")
    except ValueError:
        pass
    if re.fullmatch(r"[0-9]{4}(?:[0-9]{2})?", data[1]):
        data[1] = ":".join(data[1][i:i+2] for i in range(0, len(data[1]), 2))
    return data


def geo_cells(country, flag, km):
    icon = (f'<img class="flag" alt="" src="data:image/png;base64,{escape(flag)}">'
            if flag else "")
    distance = f"{km:,}".replace(",", ".") if km is not None else "—"
    return f'<td>{icon}{escape(country or "—")}</td><td class="distance">{distance}</td>'


def page(adif, query, geography, eqsl=lambda row:"—"):
    params = parse_qs(query, keep_blank_values=True, max_num_fields=16)
    call = params.get("call", [""])[0].strip().upper()[:20]
    requested = params.get("page", ["1"])[0]
    number = int(requested) if re.fullmatch(r"[0-9]{1,8}", requested) else 1
    records = sorted(read_records(adif), key=lambda row: (row.get("QSO_DATE", ""), row.get("TIME_ON", "")),
                     reverse=True)
    rows = [row for row in records if call in row["CALL"].upper()]
    pages = max(1, (len(rows)+PAGE_SIZE-1)//PAGE_SIZE)
    number = max(1, min(pages, number))
    start = (number-1)*PAGE_SIZE
    table = "".join("<tr>"+"".join(f"<td>{escape(value)}</td>" for value in display_fields(row))
                    + geo_cells(*geography(row)) + f"<td>{escape(eqsl(row))}</td></tr>"
                    for row in rows[start:start+PAGE_SIZE])
    if not table:
        empty = "Nessun QSO trovato." if call else "Il registro è vuoto."
        table = f'<tr><td colspan="{len(HEADINGS) + 3}">{empty}</td></tr>'
    headers = "".join(f'<th scope="col">{label}</th>' for label in (*HEADINGS, "Nazione", "km", "eQSL"))
    links = []
    for destination, caption in ((number-1, "Precedente"), (number+1, "Successiva")):
        if 1 <= destination <= pages:
            url = escape("/mini-log?"+urlencode({"call": call, "page": destination}))
            links.append(f'<a class="button" href="{url}">{caption}</a>')
    return f'''<!doctype html><html lang="it"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mini-log · IC-7300 DYE Controller</title>
<style>
*{{box-sizing:border-box}} body{{margin:0;background:#0b1520;color:#e8f4ff;font:16px system-ui}}
main{{max-width:1280px;margin:2rem auto;padding:0 1rem}}
header,section{{background:#102130;border:1px solid #2e4658;border-radius:14px;padding:1rem;margin-bottom:1rem}}
header,form,nav{{display:flex;align-items:center;gap:.7rem;flex-wrap:wrap}}
h1{{font-size:1.55rem;color:#a6f1dc;margin:0 auto 0 0}}
a{{color:#a6f1dc}} .button,button,input{{background:#172d40;color:inherit;border:1px solid #41627a;
border-radius:8px;padding:.65rem .8rem;font:inherit}} .button{{text-decoration:none}}
button{{cursor:pointer}} input{{width:11rem;text-transform:uppercase}} #qrz-key{{width:min(20rem,100%);text-transform:none}} .qrz-row{{display:flex;flex-wrap:wrap;gap:.65rem;align-items:center}} .qrz-status{{background:#182e40;border-radius:8px;padding:.65rem;display:inline-block}} .qrz-status[data-checked="true"][data-verified="false"]{{background:#533c1d;color:#ffe1a0}} .qrz-status[data-verified="true"]{{background:#174d3c;color:#afffe1}}
a:focus-visible,button:focus-visible,input:focus-visible{{outline:2px solid #65beff;outline-offset:2px}}
.scroll{{overflow-x:auto}} table{{border-collapse:collapse;width:100%;text-align:left;white-space:nowrap}}
td,th{{padding:.72rem .6rem;border-bottom:1px solid #294457}} td{{font-variant-numeric:tabular-nums}}
.flag{{width:24px;height:16px;object-fit:contain;vertical-align:middle;margin-right:.45rem}}
.distance{{text-align:right}}
th,p{{color:#abcdde}} td:nth-child(3){{font-weight:700;color:#a6f1dc}} nav{{margin-top:1rem}}
</style>
<main><header><h1>Mini-log</h1><a class="button" href="/">Indietro</a>
<a class="button" href="/ft8-log.adi" download>Scarica .adi</a></header>
<section><form action="/mini-log" method="get"><label for="call">Nominativo</label>
<input id="call" name="call" value="{escape(call)}" maxlength="20" spellcheck="false">
<button type="submit">Cerca</button>{'<a href="/mini-log">Azzera</a>' if call else ''}</form>
<p>{len(rows)} QSO{' su '+str(len(records)) if call else ''}</p>
<div class="scroll"><table><thead><tr>{headers}</tr></thead><tbody>{table}</tbody></table></div>
{('<nav aria-label="Pagine">Pagina '+str(number)+' di '+str(pages)+' '+''.join(links)+'</nav>') if pages>1 else ''}
</section><section aria-labelledby="qrz-heading">
<h2 id="qrz-heading">QRZ Logbook</h2>
<p id="qrz-status" class="qrz-status" role="status">Verifica configurazione…</p>
<p>Chiave API del logbook QRZ. <a href="https://www.qrz.com/docs/logbook30/api" target="_blank" rel="noopener">Dove trovare la chiave</a></p>
<div class="qrz-row"><label for="qrz-key">Chiave API</label><input id="qrz-key" type="password" maxlength="80" autocomplete="off" placeholder="Inserisci chiave API">
<button id="qrz-save" type="button">Salva chiave</button><button id="qrz-check" type="button">Verifica QRZ</button><button id="qrz-upload" type="button">Carica log QRZ</button></div>
<p id="qrz-result" aria-live="polite"></p>
<script>
const e=id=>document.getElementById(id);
function showQRZ(s){{
 e("qrz-status").textContent=s.verified?"QRZ connesso · chiave accettata":s.configured?(s.checked?"Chiave salvata · accesso non convalidato":"Chiave salvata · da verificare"):"Chiave non configurata";
 e("qrz-status").dataset.verified=String(s.verified); e("qrz-status").dataset.checked=String(s.checked);
 e("qrz-result").textContent=s.message||"";
 e("qrz-save").disabled=!!s.busy;e("qrz-check").disabled=!s.configured||s.busy;e("qrz-upload").disabled=!s.verified||s.busy;
}}
async function statusQRZ(){{try{{const r=await fetch("/qrz-log",{{cache:"no-store"}});if(r.ok)showQRZ(await r.json());}}catch{{e("qrz-result").textContent="Controller non raggiungibile";}}}}
async function actionQRZ(action){{
 const data={{action}};if(action==="qrz-key")data.key=e("qrz-key").value.trim();
 if(action==="qrz-upload"){{if(!confirm("Caricare tutti i QSO reali del Mini-log su QRZ?"))return;data.confirmed=true;}}
 try{{const r=await fetch("/qrz-log",{{method:"POST",headers:{{"Content-Type":"application/json"}},body:JSON.stringify(data)}});const s=await r.json();if(!r.ok){{e("qrz-result").textContent=s.message;return;}}
 if(action==="qrz-key")e("qrz-key").value="";showQRZ(s);
 }}catch{{e("qrz-result").textContent="Operazione non disponibile";}}
}}
e("qrz-save").onclick=()=>actionQRZ("qrz-key");
e("qrz-check").onclick=()=>actionQRZ("qrz-verify");
e("qrz-upload").onclick=()=>actionQRZ("qrz-upload");
statusQRZ();setInterval(statusQRZ,2000);
</script></section><section><h2>eQSL</h2>
<p id="eqsl-connection" class="qrz-status" data-checked="true" data-verified="false">Non connesso</p><p id="eqsl-status">Caricamento…</p>
<div class="qrz-row"><label>Username eQSL <input id="eqsl-call" maxlength="80" autocomplete="username" style="text-transform:none"></label>
<label>Password <input id="eqsl-password" type="password" maxlength="80" autocomplete="off"></label>
<label>QTH nickname <input id="eqsl-qth" maxlength="40"></label>
<button onclick="eqslAction('save')">Salva account</button>
<button onclick="eqslAction('verify')">Verifica account</button>
<button id="eqsl-auto" onclick="eqslAction('auto')">Auto eQSL</button>
<button onclick="eqslAction('simulate')">Simula</button></div>
<script>
let eqslState={{}};
function eqslShow(s){{eqslState=s;e('eqsl-connection').textContent=s.verified?'Connesso':'Non connesso';e('eqsl-connection').dataset.verified=String(s.verified);e('eqsl-connection').style.background=s.verified?'#174d3c':'#852c3b';e('eqsl-connection').style.color='#fff';e('eqsl-status').textContent=(s.message||'')+' · '+(s.sent||0)+' inviati · '+(s.ag||0)+' AG';e('eqsl-auto').textContent=s.auto?'Auto eQSL ON':'Auto eQSL OFF';e('eqsl-auto').style.background=s.auto?'#1765b1':'';}}
async function eqslAction(action){{try{{const data={{action}};if(action==='save'){{data.call=e('eqsl-call').value;data.password=e('eqsl-password').value;data.qth=e('eqsl-qth').value;}}if(action==='auto'){{data.enabled=!eqslState.auto;if(data.enabled&&!confirm('Inviare automaticamente le eQSL dei prossimi QSO FT8?'))return;}}const r=await fetch('/eqsl',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(data)}});if(!r.ok)throw Error('Operazione non riuscita');eqslShow(await r.json());e('eqsl-password').value='';}}catch(error){{e('eqsl-status').textContent=error.message;}}}}
fetch('/eqsl').then(r=>r.json()).then(s=>{{eqslShow(s);e('eqsl-call').value=s.call||'';e('eqsl-qth').value=s.qth||'';}});
</script></section><section><h2>Rullino eQSL</h2><button id="eqsl-sync">Sincronizza QSL ricevute</button><p id="eqsl-inbox-status"></p><progress id="eqsl-sync-progress" hidden style="width:100%;accent-color:#349cff"></progress><div class="qrz-row"><label>Anno <select id="eqsl-year"></select></label><label>Banda <select id="eqsl-band"></select></label><label>Modo <select id="eqsl-mode"></select></label><span id="eqsl-count"></span></div><div id="eqsl-cards" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(225px,1fr));gap:.5rem;margin-top:1rem"></div><dialog id="eqsl-card-dialog" style="background:#102130;color:#e8f4ff;border:1px solid #41627a;border-radius:12px;max-width:90vw"><button onclick="this.parentElement.close()">Chiudi</button><p id="eqsl-card-caption"></p><div id="eqsl-card-wait" role="status" hidden><p>Attendi, caricamento cartolina eQSL…</p><progress style="width:100%;accent-color:#349cff"></progress></div><p id="eqsl-card-error" hidden>Cartolina non disponibile. Riprova tra qualche secondo.</p><img id="eqsl-card-img" hidden style="max-width:100%;max-height:70vh"></dialog>
<script>
let inboxRows=[];
const inboxFilters=[['eqsl-year',r=>r.QSO_DATE.slice(0,4)],['eqsl-band',r=>r.BAND.toUpperCase()],['eqsl-mode',r=>r.MODE.toUpperCase()]];
function filterInbox(){{const rows=inboxRows.filter(r=>inboxFilters.every(([id,get])=>!e(id).value||get(r)===e(id).value));e('eqsl-count').textContent=rows.length+' / '+inboxRows.length+' QSL';e('eqsl-cards').replaceChildren();for(const r of rows){{const b=document.createElement('button');b.textContent=r.CALL+' · '+r.QSO_DATE+' · '+r.BAND+' · '+r.MODE;b.onclick=()=>{{e('eqsl-card-caption').textContent=b.textContent;const img=e('eqsl-card-img'),wait=e('eqsl-card-wait'),error=e('eqsl-card-error');img.hidden=true;error.hidden=true;wait.hidden=false;img.onload=()=>{{wait.hidden=true;img.hidden=false;}};img.onerror=()=>{{wait.hidden=true;error.hidden=false;}};e('eqsl-card-dialog').showModal();img.src='/eqsl-card/'+r.id;}};e('eqsl-cards').append(b);}}}}
function renderInbox(s){{e('eqsl-inbox-status').textContent=s.message;inboxRows=s.rows||[];for(const [id,get] of inboxFilters){{const select=e(id),old=select.value;select.replaceChildren(new Option('Tutti',''));for(const v of [...new Set(inboxRows.map(get))].sort().reverse())select.add(new Option(v,v));select.value=[...select.options].some(o=>o.value===old)?old:'';select.onchange=filterInbox;}}filterInbox();}}
e('eqsl-sync').onclick=async()=>{{e('eqsl-sync').disabled=true;e('eqsl-sync-progress').hidden=false;try{{const r=await fetch('/eqsl-inbox',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{action:'sync'}})}});if(!r.ok)throw Error('Sincronizzazione non riuscita');renderInbox(await r.json());}}catch(error){{e('eqsl-inbox-status').textContent=error.message;}}finally{{e('eqsl-sync').disabled=false;e('eqsl-sync-progress').hidden=true;}}}};
fetch('/eqsl-inbox').then(r=>r.json()).then(renderInbox);
</script></section></main></html>'''.encode("utf-8")


def worked_today(adif, date, hz, bands):
    """Return the most recent UTC contact for each call on the VFO band."""
    def band_for(frequency):
        return next((name for name, low, high in bands
                     if low * 1000 <= frequency <= high * 1000), "")

    band = band_for(hz) if isinstance(hz, int) else ""
    worked = {}
    if not band:
        return worked
    for row in read_records(adif):
        if row.get("QSO_DATE") != date:
            continue
        row_band = row.get("BAND", "").lower()
        if not row_band:
            try:
                row_band = band_for(int(float(row.get("FREQ", ""))*1_000_000))
            except (ValueError, OverflowError):
                continue
        if row_band == band:
            call = row["CALL"].upper()
            stamp = row.get("TIME_ON", "")
            if call not in worked or stamp > worked[call]:
                worked[call] = stamp
    return worked


def touch_page(adif, query, geography, eqsl=lambda row:"—"):
    params = parse_qs(query, max_num_fields=4)
    call = params.get("call", [""])[0].strip().upper()[:20]
    requested = params.get("page", ["1"])[0]
    number = int(requested) if re.fullmatch(r"[0-9]{1,8}", requested) else 1
    records = sorted(read_records(adif), key=lambda row: (row.get("QSO_DATE", ""), row.get("TIME_ON", "")),
                     reverse=True)
    records = [row for row in records if call in row["CALL"].upper()]
    size = 4
    pages = max(1, (len(records)+size-1)//size)
    number = max(1, min(pages, number))
    start = (number-1)*size
    return dict(page=number, pages=pages, count=len(records),
                rows=[[*display_fields(row), *geography(row), eqsl(row)] for row in records[start:start+size]])
