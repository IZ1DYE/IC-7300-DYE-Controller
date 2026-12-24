"""Check and stage verified controller releases without changing the radio."""
import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

VERSION = "1.1.8"
REPO = "IZ1DYE/IC-7300-DYE-Controller"
API = f"https://api.github.com/repos/{REPO}"
ASSET = "IC-7300_DYE_Controller.run"
LIMIT = 100 * 1024 * 1024
CONFIG = Path.home() / ".config/ic7300-web"
TOKEN = CONFIG / "github-update-token"
STAGED = CONFIG / "updates" / ASSET
DISPLAY_PROFILE = Path("/run/ic7300-display/profile")


def local_authorization_available():
    try:
        return (DISPLAY_PROFILE.read_text().strip() in ("kuman", "hdmi", "spotpear")
                and Path("/usr/bin/pkexec").is_file()
                and Path("/usr/local/sbin/ic7300-authorize-update").is_file())
    except OSError:
        return False


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).scheme != "https":
            raise ValueError("Invalid download redirect")
        result = super().redirect_request(req, fp, code, msg, headers, newurl)
        if result is not None and urlsplit(newurl).hostname != urlsplit(req.full_url).hostname:
            result.remove_header("Authorization")
        return result


def open_api(path, accept="application/vnd.github+json"):
    headers = {"Accept": accept, "User-Agent": "IC-7300-DYE-Controller", "X-GitHub-Api-Version": "2022-11-28"}
    opener = urllib.request.build_opener(SafeRedirect())
    try:
        return opener.open(urllib.request.Request(API + path, headers=headers), timeout=30)
    except urllib.error.HTTPError as error:
        if error.code not in (401, 403, 404) or not TOKEN.is_file():
            raise
    value = TOKEN.read_text().strip()
    if not value:
        raise ValueError("GitHub token empty")
    headers["Authorization"] = "Bearer " + value
    return opener.open(urllib.request.Request(API + path, headers=headers), timeout=30)


def version_tuple(tag):
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", tag, re.I)
    if not match:
        raise ValueError("Invalid release version")
    return tuple(map(int, match.groups()))


def release_info():
    with open_api("/releases/latest") as response:
        release = json.load(response)
    tag = release["tag_name"]
    version_tuple(tag)
    asset = next((a for a in release["assets"] if a["name"] == ASSET), None)
    if not asset or not 0 < asset["size"] <= LIMIT:
        raise ValueError("Release has no valid installer")
    digest = asset.get("digest") or ""
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
        raise ValueError("Release has no SHA-256 digest")
    return {"version": tag, "id": int(asset["id"]), "size": asset["size"], "sha256": digest[7:],
            "notes": str(release.get("body") or "")[:4000]}


def sha256_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def stage_release(info, destination=STAGED):
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = destination.with_suffix(".part")
    try:
        with open_api(f"/releases/assets/{info['id']}", "application/octet-stream") as response:
            with temporary.open("wb") as stream:
                os.chmod(temporary, 0o600)
                total = 0
                while chunk := response.read(65536):
                    total += len(chunk)
                    if total > info["size"]:
                        raise ValueError("Unexpected download size")
                    stream.write(chunk)
        if total != info["size"] or sha256_file(temporary) != info["sha256"]:
            raise ValueError("Installer integrity check failed")
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


class UpdateService:
    def __init__(self):
        self.lock = threading.Lock()
        self.info = None
        self.connected = False
        self.staged = False
        self.authorization_requested = False
        self.authorizing = False
        self.running = False
        self.message = "Verifica aggiornamenti / Check for updates"

    def status(self):
        with self.lock:
            info = self.info or {}
            staged = bool(self.staged and info and STAGED.is_file() and STAGED.stat().st_size == info.get("size"))
            return {"current": VERSION, "latest": info.get("version", ""),
                    "available": bool(info and version_tuple(info["version"]) > version_tuple(VERSION)),
                    "busy": self.running or self.authorizing or self.authorization_requested, "message": self.message, "configured": TOKEN.is_file(), "connected": self.connected,
                    "authorizationRequested": self.authorization_requested, "authorizing": self.authorizing,
                    "localAuthorizationAvailable": local_authorization_available(),
                    "staged": staged, "sha256": info.get("sha256", ""), "notes": info.get("notes", "")}

    def start(self, action):
        if action not in ("check", "download"):
            raise ValueError("Azione non valida")
        with self.lock:
            if self.running or self.authorizing or self.authorization_requested:
                raise ValueError("Operazione in corso")
            self.running = True
            self.message = "Attendere / Please wait"
        threading.Thread(target=self.worker, args=(action,), daemon=True).start()

    def request_authorization(self):
        with self.lock:
            if not local_authorization_available():
                raise ValueError("Installazione locale via SSH necessaria")
            if self.running or self.authorizing or self.authorization_requested or not self.staged:
                raise ValueError("Pacchetto non pronto")
            self.authorization_requested = True
            self.message = "Autorizza sul Raspberry / Authorize on the Raspberry"

    def claim_authorization(self):
        with self.lock:
            if not self.authorization_requested:
                return False
            self.authorization_requested = False
            self.authorizing = True
            self.message = "Autorizzazione amministrativa locale / Local administrator approval"
            return True

    def cancel_authorization(self):
        with self.lock:
            if self.authorizing:
                raise ValueError("Annullare nella finestra di autorizzazione locale")
            self.authorization_requested = False
            self.message = "Autorizzazione annullata / Authorization cancelled"

    def finish_authorization(self):
        with self.lock:
            self.authorizing = self.authorization_requested = False
            self.message = "Installazione annullata o non riuscita / Installation cancelled or failed"

    def periodic(self):
        # Check at startup and every six hours, without downloading automatically.
        while True:
            try:
                self.start("check")
            except ValueError:
                pass
            time.sleep(21600)

    def notification(self):
        with self.lock:
            return bool(self.info and version_tuple(self.info["version"]) > version_tuple(VERSION))

    def authorization_pending(self):
        with self.lock:
            return self.authorization_requested

    def worker(self, action):
        message = "Verifica o download fallito / Check or download failed"
        connected = False
        staged = False
        try:
            info = release_info()
            available = version_tuple(info["version"]) > version_tuple(VERSION)
            connected = True
            with self.lock:
                self.info = info
            if action == "download" and available:
                stage_release(info)
                staged = True
                message = "Download verificato / Download verified"
            elif available and STAGED.is_file() and STAGED.stat().st_size == info["size"] and sha256_file(STAGED) == info["sha256"]:
                staged = True
                message = "Download verificato / Download verified"
            else:
                message = "Aggiornamento disponibile / Update available" if available else "Versione aggiornata / Up to date"
        except urllib.error.HTTPError as error:
            message = "Repository non accessibile / Repository not accessible" if error.code in (401, 403, 404) else "Errore GitHub / GitHub error"
        except (OSError, ValueError, KeyError, TypeError):
            message = "Verifica o download fallito / Check or download failed"
        finally:
            with self.lock:
                self.connected = connected
                self.staged = staged
                if not connected:
                    self.info = None
                self.running = False
                self.message = message


service = UpdateService()

PAGE = """<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>DYE Controller · Updates</title>
<style>body{margin:0;background:#0b1520;color:#e8f4ff;font:16px system-ui}main{max-width:760px;margin:auto;padding:20px}section{background:#102231;border:1px solid #39556a;border-radius:12px;padding:18px}button,a{color:#e8f4ff}button{background:#193c58;border:1px solid #599bc5;border-radius:6px;padding:12px;margin:6px 6px 6px 0;cursor:pointer}button:disabled{opacity:.45}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#08121b;padding:12px}p{line-height:1.5}.connection{display:inline-block;padding:6px 12px;border:1px solid #ff9aab;border-radius:6px;background:#752c39;color:#ffe4e8;font-weight:600}.connection[data-state=connected]{background:#174d3c;color:#b1f7c4;border-color:#65d798}.connection[data-state=busy]{background:#523d1b;color:#ffd077;border-color:#e8b866}#authorize:not(:disabled){background:#174d3c;border-color:#65d798}</style><main><a href="/">← Indietro / Back</a><h1>Aggiornamenti / Updates</h1><section><p class="connection" id="github-connection" role="status">GitHub non connesso / Disconnected</p><p>Versione installata / Installed: <strong id="current"></strong><br>Release GitHub: <strong id="latest">—</strong></p><button id="check">Verifica aggiornamenti / Check</button><button id="download" disabled>Scarica / Download</button><button id="authorize" hidden disabled>Installa aggiornamento / Install update</button><button id="cancel-auth" hidden>Annulla richiesta / Cancel request</button><p id="status" role="status"></p><pre id="notes"></pre><div id="token-instructions" hidden><p>Per un repository privato configura un token GitHub di sola lettura sul Raspberry / For a private repository configure a read-only token on the Raspberry:</p><pre>python3 ~/ic7300_updates.py configure</pre></div><p id="install" hidden>Pacchetto verificato. Premere Installa e autorizzare sul Raspberry / Verified package. Press Install and authorize locally on the Raspberry.</p><details id="commands" hidden><summary>Installazione SSH / SSH installation</summary><pre>cd ~/.config/ic7300-web/updates\nsudo bash IC-7300_DYE_Controller.run --update\nsudo reboot\n# Rollback\nsudo bash IC-7300_DYE_Controller.run --rollback\nsudo reboot</pre></details></section></main><script>
const el=id=>document.getElementById(id);let busy=false;
function connection(s){const badge=el('github-connection'),checking=s.busy&&!s.authorizing&&!s.authorizationRequested;badge.dataset.state=checking?'busy':s.connected?'connected':'disconnected';badge.textContent=checking?'GitHub · Verifica in corso / Checking':s.connected?'GitHub connesso / Connected':'GitHub non connesso / Disconnected';}
async function refresh(){try{const r=await fetch('/updates.json',{cache:'no-store'});if(!r.ok)throw Error();const s=await r.json();el('current').textContent=s.current;el('latest').textContent=s.latest||'—';el('status').textContent=s.message;el('notes').textContent=s.notes||'';el('check').disabled=s.busy;el('download').disabled=s.busy||!s.available;el('authorize').hidden=!s.staged||!s.localAuthorizationAvailable;el('authorize').disabled=s.busy||!s.staged||!s.localAuthorizationAvailable;el('cancel-auth').hidden=!s.authorizationRequested;el('token-instructions').hidden=s.configured||s.connected;el('install').hidden=el('commands').hidden=!s.staged;el('install').textContent=s.localAuthorizationAvailable?'Pacchetto verificato. Premere Installa e autorizzare sul Raspberry / Verified package. Press Install and authorize locally on the Raspberry.':'Pacchetto verificato. Raspberry senza display: installazione amministrativa via SSH / Verified package. Headless Raspberry: install via SSH.';if(s.staged&&!s.localAuthorizationAvailable)el('commands').open=true;connection(s);busy=s.busy;}catch{connection({});el('status').textContent='Server non disponibile / Server unavailable';}}
async function action(action){if(busy&&action!=='cancel-authorization')return;busy=true;el('check').disabled=el('download').disabled=true;try{const result=await fetch('/updates.json',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action})});if(!result.ok){const data=await result.json();window.alert(data.message||'Operazione non riuscita / Operation failed');}}finally{await refresh();}}
el('cancel-auth').onclick=()=>action('cancel-authorization');el('check').onclick=()=>action('check');el('download').onclick=()=>action('download');el('authorize').onclick=()=>{if(confirm('Installare la Release verificata? Autorizzazione amministrativa sul Raspberry. / Install the verified release? Approve locally on the Raspberry.'))action('authorize')};refresh();setInterval(refresh,1500);
</script>"""


def configure():
    value = getpass.getpass("GitHub read-only token (empty to remove): ").strip()
    if not value:
        TOKEN.unlink(missing_ok=True)
        return
    CONFIG.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(TOKEN, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write(value + "\n")


if __name__ == "__main__":
    if sys.argv[1:] == ["configure"]:
        configure()
    else:
        raise SystemExit("Usage: python3 ic7300_updates.py configure")
