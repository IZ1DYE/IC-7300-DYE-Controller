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

VERSION = "1.3.0"
REPO = "IZ1DYE/IC-7300-DYE-Controller"
API = f"https://api.github.com/repos/{REPO}"
ASSET = "IC-7300_DYE_Controller.run"
LIMIT = 100 * 1024 * 1024
CONFIG = Path.home() / ".config/ic7300-web"
TOKEN = CONFIG / "github-update-token"
STAGED = CONFIG / "updates" / ASSET
DISPLAY_PROFILE = Path("/run/ic7300-display/profile")


WEB_RESULT = Path("/run/ic7300-web-update.json")
WEB_HELPER = "/usr/local/sbin/ic7300-authorize-update"


def web_authorization_available():
    return (all(os.access(p, os.X_OK) for p in (WEB_HELPER, "/usr/bin/sudo", "/usr/bin/systemd-run"))
            and Path("/etc/pam.d/sudo").is_file() and (CONFIG / "wifi-cert.pem").is_file())


def web_job():
    """Only the fixed root helper can publish a result in /run."""
    try:
        job = json.loads(WEB_RESULT.read_text())
        if job["phase"] in ("verifying", "installing") and time.time() - WEB_RESULT.stat().st_mtime > 900:
            job["phase"] = "unknown"
        return job
    except (OSError, KeyError, TypeError, ValueError):
        return {}


def rx_ready(station):
    with station.lock:
        state = station.state
        return (state.get("transmitting") is False and not station.transmitter.enabled
                and not station.transmitter.lock.locked() and not station.msk_tx.running
                and not station.msk_tx.armed and not any(state.get(k) for k in (
                    "js8TxBusy", "js8TxArmed", "antennaMeasuring", "antennaComparing", "marineRx"))
                and not (state.get("swrScan") or {}).get("running"))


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
    if release.get("prerelease") or release.get("draft"):
        raise ValueError("Not a stable release")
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
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
        return digest.hexdigest()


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
        self.reservation = None
        self.connected = False
        self.staged = False
        self.authorization_requested = False
        self.authorizing = False
        self.running = False
        self.message = "Verifica aggiornamenti / Check for updates"

    def _web_busy(self, job):
        if self.reservation and (self.reservation[1] < time.monotonic() or job.get("job") == self.reservation[0]):
            self.reservation = None
        return bool(self.reservation or job.get("phase") in ("installing", "verifying"))

    def reserve_web(self, data):
        with self.lock:
            info = self.info or {}
            if (self.running or self.authorizing or self.authorization_requested or self._web_busy(web_job())
                    or not self.staged or not self.connected or not web_authorization_available()
                    or data.get("current") != VERSION or not info or data.get("version") != info["version"]
                    or data.get("sha256") != info["sha256"] or version_tuple(info["version"]) <= version_tuple(VERSION)
                    or not re.fullmatch("[a-f0-9]{32}", str(data.get("job", "")))):
                raise ValueError("Pacchetto non pronto")
            self.reservation = (data["job"], time.monotonic() + 60)

    def release_web(self, job):
        with self.lock:
            if self.reservation and self.reservation[0] == job:
                self.reservation = None

    def status(self):
        with self.lock:
            job = web_job()
            web_busy = self._web_busy(job)
            info = self.info or {}
            staged = bool(self.staged and info and STAGED.is_file() and STAGED.stat().st_size == info.get("size"))
            return {"current": VERSION, "latest": info.get("version", ""),
                    "available": bool(info and version_tuple(info["version"]) > version_tuple(VERSION)),
                    "webAuthorizationAvailable": web_authorization_available(), "webJob": job, "webBusy": web_busy,
                    "busy": web_busy or self.running or self.authorizing or self.authorization_requested, "message": self.message, "configured": TOKEN.is_file(), "connected": self.connected,
                    "authorizationRequested": self.authorization_requested, "authorizing": self.authorizing,
                    "localAuthorizationAvailable": local_authorization_available(),
                    "staged": staged, "sha256": info.get("sha256", ""), "notes": info.get("notes", "")}

    def start(self, action):
        if action not in ("check", "download"):
            raise ValueError("Azione non valida")
        with self.lock:
            if self.running or self.authorizing or self.authorization_requested or self._web_busy(web_job()):
                raise ValueError("Operazione in corso")
            self.running = True
            self.message = "Download in corso / Downloading" if action == "download" else "Verifica in corso / Checking"
        threading.Thread(target=self.worker, args=(action,), daemon=True).start()

    def request_authorization(self):
        with self.lock:
            if not local_authorization_available():
                raise ValueError("Installazione locale via SSH necessaria")
            if self.running or self.authorizing or self.authorization_requested or self._web_busy(web_job()) or not self.staged:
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
                time.sleep(10)
                continue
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
