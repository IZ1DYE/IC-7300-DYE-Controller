"""Optional, local configuration for the QRZ Callbook XML client used by CW RX.

Use the QRZ HTTPS panel or run python3 ~/ic7300_qrz_xml.py --configure on the Pi.
Only confirmed base calls are eligible. No QRZ Logbook writes or purchases.
"""
from collections import OrderedDict
from getpass import getpass
import argparse
import http.client
import io
import json
import os
from pathlib import Path
import re
import secrets
import stat
import sys
import tempfile
import threading
import time
from urllib.parse import urlencode, urlsplit
import xml.etree.ElementTree as ET

from PIL import Image, ImageOps

CONFIG = Path.home() / ".config" / "ic7300-web" / "qrz-xml.json"
AGENT = "IC-7300-DYE-Controller/1.0 (CW RX; IZ1DYE)"
MEDIA = {"files.qrz.com", "cdn.qrz.com", "cdn-bio.qrz.com", "www.qrz.com", "qrz.com"}
CALL = re.compile(r"(?:[A-Z]{1,2}|[0-9][A-Z]|[A-Z][0-9])[0-9][A-Z]{1,4}")


class Unavailable(Exception):
    """Fixed status only. A server response, URL or password must not reach logs."""


def https(host, path, limit, fields=None):
    connection = http.client.HTTPSConnection(host, timeout=6)
    headers = {"User-Agent": AGENT, "Accept-Encoding": "identity"}
    try:
        if fields is None:
            connection.request("GET", path, headers=headers)
        else:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
            connection.request("POST", path, body=urlencode(fields).encode("ascii"), headers=headers)
        response = connection.getresponse()
        # Do not forward credentials or image requests to a redirect target.
        if response.status != 200:
            raise Unavailable("offline")
        payload = response.read(limit + 1)
        if len(payload) > limit:
            raise Unavailable("size")
        return payload
    finally:
        connection.close()


def query(**fields):
    body = https("xmldata.qrz.com", "/xml/current/", 128 * 1024, fields)
    if b"<!DOCTYPE" in body.upper() or b"<!ENTITY" in body.upper() or b"\0" in body:
        raise Unavailable("data")
    root = ET.fromstring(body)
    def values(section):
        elem = root.find("{*}" + section)
        return {node.tag.rsplit("}", 1)[-1]: (node.text or "").strip() for node in elem} if elem is not None else {}
    return values("Session"), values("Callsign")


def make_thumbnail(raw, size=(180,160)):
    """Keep the original proportions and discard metadata before serving an image."""
    try:
        with Image.open(io.BytesIO(raw), formats=("JPEG", "PNG", "WEBP", "GIF")) as image:
            if image.width * image.height > 6_000_000:
                return None
            image.thumbnail(size, Image.Resampling.LANCZOS)
            thumb = ImageOps.exif_transpose(image).convert("RGB")
            thumb.thumbnail(size, Image.Resampling.LANCZOS)
            thumb.info.clear()
            out = io.BytesIO()
            thumb.save(out, "JPEG", quality=92, subsampling=0)
            if out.tell() > 512 * 1024:
                return None
            return out.getvalue()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return None


def local_thumbnail(folder, call):
    """Read only explicitly named station photos from the operator's directory."""
    if not CALL.fullmatch(call) or folder.is_symlink():
        return None
    for extension in (".jpg", ".jpeg", ".png"):
        path = folder / (call + extension)
        try:
            props = path.lstat()
            if not stat.S_ISREG(props.st_mode) or props.st_size > 2 * 1024 * 1024:
                continue
            with path.open("rb") as f:
                data = f.read(2 * 1024 * 1024 + 1)
            if len(data) <= 2 * 1024 * 1024:
                result = make_thumbnail(data)
                if result:
                    return result
        except OSError:
            continue
    return None


def thumbnail(url):
    """Restrict downloads to QRZ."""
    if not url:
        return None
    try:
        uri = urlsplit(url)
        if (uri.scheme != "https" or uri.netloc.lower() not in MEDIA or not uri.path.startswith("/")
                or uri.path.startswith("//") or "\\" in url):
            return None
        raw = https(uri.hostname, uri.path + ("?" + uri.query if uri.query else ""), 2 * 1024 * 1024)
        return make_thumbnail(raw, (800, 600))
    except (Unavailable, OSError, ValueError, http.client.HTTPException):
        return None


def linked_thumbnail(folder, call):
    """A specifically selected public QRZ primary-image URL. Never parse a profile page."""
    if not CALL.fullmatch(call) or folder.is_symlink():
        return None
    try:
        path = folder / (call + ".url")
        props = path.lstat()
        if not stat.S_ISREG(props.st_mode) or props.st_size > 1024:
            return None
        url = path.read_text(encoding="ascii").strip()
        prefix = "https://cdn-bio.qrz.com/" + call[-1].lower() + "/" + call.lower() + "/"
        if not url.startswith(prefix) or not re.fullmatch(
                r"[A-Za-z0-9._-]+\.(?:jpg|jpeg|png|webp)(?:\?p=[a-f0-9]{1,64})?",
                url[len(prefix):], re.I):
            return None
        return thumbnail(url)
    except (OSError, ValueError):
        return None


class Callbook:
    def __init__(self, account):
        self.account = account
        self.key = None
        self.limited = False

    def login(self):
        session, _ = query(username=self.account["username"], password=self.account["password"], agent=AGENT)
        self.key = session.get("Key")
        if not self.key or session.get("Error"):
            raise Unavailable("login")
        self.limited = session.get("SubExp", "").lower() == "non-subscriber"

    def lookup(self, call):
        if not CALL.fullmatch(call):
            raise Unavailable("data")
        for attempt in range(2):
            if not self.key:
                self.login()
            session, record = query(s=self.key, callsign=call)
            error = session.get("Error", "").lower()
            if "session" in error or "invalid key" in error:
                self.key = None
                if attempt == 0:
                    continue
                raise Unavailable("login")
            self.key = session.get("Key") or self.key
            if "not found" in error:
                return {"status": "missing"}, None
            if error or record.get("call", "").upper() != call:
                raise Unavailable("data")
            limited = self.limited or "subscription" in session.get("Message", "").lower()
            def clean(field):
                return " ".join(record.get(field, "").split())[:60]
            name = " ".join(part for part in (clean("fname"), clean("name")) if part)
            # Never include street address, email, coordinates, keys or raw XML in /state.
            profile = {"status": "limited" if limited else "ok", "name": name, "qth": clean("addr2")}
            picture = thumbnail(record.get("image"))
            if picture:
                profile["photo"] = "/cw-qrz-photo/" + secrets.token_hex(12)
                profile["photoSource"] = "qrz"
            return profile, picture


def read_config(path):
    if path.is_symlink():
        raise ValueError()
    props = path.stat()
    if not stat.S_ISREG(props.st_mode) or props.st_size > 8192:
        raise ValueError()
    if os.name == "posix" and (props.st_mode & 0o077 or props.st_uid != os.getuid()):
        raise ValueError()
    values = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(values, dict) or not all(isinstance(values.get(k), str) and values[k]
                                               for k in ("username", "password")):
        raise ValueError()
    return values


def save_config(path, account):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as f:
        try:
            json.dump(account, f)
            f.close()
            os.replace(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)


class Directory:
    """One bounded worker and a short-lived RAM cache. No I/O on the decoder thread."""
    def __init__(self, path=CONFIG):
        self.path = path
        self.lock = threading.Lock()
        self.stamp = self.client = None
        self.next_check = self.retry = 0
        self.status = "off"
        self.worker = None
        self.wanted = ()
        self.cache = OrderedDict()
        self.photos = path.with_name("qrz-photos")
        self.local_stamp = None
        self.local_cache = OrderedDict()

    def link_stamp(self, call):
        """Also notice in-place edits, which don't update the directory mtime."""
        if self.local_stamp and CALL.fullmatch(call):
            try:
                info = (self.photos / (call + ".url")).lstat()
                if stat.S_ISREG(info.st_mode):
                    return info.st_ino, info.st_mtime_ns, info.st_size
            except OSError:
                pass
        return None

    def refresh(self, now):
        if now < self.next_check:
            return
        self.next_check = now + 3
        try:
            folder = self.photos.lstat()
            local_stamp = (folder.st_ino, folder.st_mtime_ns) if stat.S_ISDIR(folder.st_mode) else None
        except OSError:
            local_stamp = None
        if self.local_stamp != local_stamp:
            self.local_stamp = local_stamp
            self.local_cache.clear()
        else:
            for call, entry in list(self.local_cache.items()):
                if entry[3] != self.link_stamp(call):
                    del self.local_cache[call]
        try:
            props = self.path.lstat()
            stamp = (props.st_ino, props.st_mtime_ns, props.st_mode, props.st_uid)
            if stamp == self.stamp:
                return
            client, status = Callbook(read_config(self.path)), "ready"
        except FileNotFoundError:
            stamp, client, status = None, None, "off"
        except (OSError, ValueError):
            stamp, client, status = None, None, "config"
        self.client, self.status, self.stamp = client, status, stamp
        self.retry = 0
        self.cache.clear()
        self.local_cache.clear()

    def decorate(self, state):
        groups = [state.get("cwContacts")]
        if state.get("cwSkimmer"):
            groups += [row.get("contacts") for row in state.get("cwSkimmerRows", [])]
        people = [person for info in groups if info for person in info["stations"]]
        now = time.monotonic()
        with self.lock:
            self.refresh(now)
            state["cwQrzXml"] = self.status
            self.wanted = tuple(dict.fromkeys(p["qrz"] for p in people)) if self.client or self.local_stamp else ()
            for cache in (self.cache, self.local_cache):
                for key in [k for k, item in cache.items() if item[0] <= now]:
                    del cache[key]
            if not self.wanted:
                return
            for person in people:
                entry = self.cache.get(person["qrz"])
                local = self.local_cache.get(person["qrz"])
                profile = entry[1] if entry else {}
                if (local and local[2] and not profile.get("photo") and
                        (local[1]["photoSource"] == "local" or profile.get("status") in ("ok", "limited"))):
                    profile = {**profile, **local[1]}
                if profile:
                    person["profile"] = profile
            if self.worker is None and self.pending(now):
                self.worker = threading.Thread(target=self.process, name="cw-qrz", daemon=True)
                self.worker.start()

    def pending(self, now):
        if self.local_stamp:
            for call in self.wanted:
                if call not in self.local_cache and not (call in self.cache and self.cache[call][2]):
                    return call, True
        if self.client and now >= self.retry:
            for call in self.wanted:
                if call not in self.cache:
                    return call, False
        return None

    def selected_photo(self, call, verified, link_stamp):
        """Keep operator-selected links out of the XML cache, even on first lookup."""
        picture = linked_thumbnail(self.photos, call) if verified and link_stamp else None
        source = "qrz" if picture else "local"
        if not picture:
            picture = local_thumbnail(self.photos, call)
        info = {"photo": "/cw-qrz-photo/" + secrets.token_hex(12),
                "photoSource": source} if picture else {}
        return time.monotonic() + 900, info, picture, link_stamp

    def remember_photo(self, call, entry, stamp):
        if self.local_stamp == stamp and entry[3] == self.link_stamp(call):
            self.local_cache[call] = entry
            while len(self.local_cache) > 24:
                self.local_cache.popitem(last=False)

    def process(self):
        try:
            while True:
                with self.lock:
                    job = self.pending(time.monotonic())
                    if not job:
                        return
                    call, local = job
                    client, stamp = self.client, self.local_stamp
                    link_stamp = self.link_stamp(call)
                    cached = self.cache.get(call)
                if local:
                    verified = client and cached and cached[1].get("status") in ("ok", "limited")
                    entry = self.selected_photo(call, verified, link_stamp)
                    with self.lock:
                        if self.client is client:
                            self.remember_photo(call, entry, stamp)
                    continue
                try:
                    profile, picture = client.lookup(call)
                    entry = None
                    if not picture and link_stamp and profile.get("status") in ("ok", "limited"):
                        entry = self.selected_photo(call, True, link_stamp)
                except Exception as exc:
                    # Do not let a network or parsing error leak credentials in a traceback.
                    with self.lock:
                        if self.client is client:
                            failed_login = isinstance(exc, Unavailable) and str(exc) == "login"
                            self.status = "login" if failed_login else "offline"
                            self.retry = float("inf") if failed_login else time.monotonic() + 90
                    return
                with self.lock:
                    if self.client is not client:
                        return
                    self.status = "limited" if client.limited or profile["status"] == "limited" else "ready"
                    self.cache[call] = (time.monotonic() + 900, profile, picture)
                    if entry:
                        self.remember_photo(call, entry, stamp)
                    while len(self.cache) > 24:
                        self.cache.popitem(last=False)
                time.sleep(2)
        finally:
            with self.lock:
                self.worker = None

    def photo(self, path):
        with self.lock:
            now = time.monotonic()
            return next((data for cache in (self.cache, self.local_cache)
                         for expiry, info, data, *_ in cache.values()
                         if expiry > now and info.get("photo") == path), None)


def main():
    parser = argparse.ArgumentParser(description="IC-7300 DYE · QRZ XML Callbook · CW RX")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--configure", action="store_true")
    group.add_argument("--disable", action="store_true")
    group.add_argument("--status", action="store_true")
    args = parser.parse_args()
    if args.disable:
        CONFIG.unlink(missing_ok=True)
        print("QRZ XML disattivato. Configurazione locale rimossa.")
        return 0
    if args.status:
        try:
            read_config(CONFIG)
        except FileNotFoundError:
            print("QRZ XML disattivato.")
        except (OSError, ValueError):
            print("Configurazione QRZ XML non leggibile. Verificare proprietario e permessi (600).")
            return 1
        else:
            print("QRZ XML configurato. La verifica online avviene al primo nominativo confermato.")
        return 0
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        print("Apri un terminale interattivo sul Raspberry (ssh -t) per proteggere la password.")
        return 1
    print("QRZ XML per il CW. Nessun acquisto. L'account gratuito può restituire dati limitati.")
    print("I nominativi confermati verranno inviati a QRZ. Nome, città e foto disponibili saranno")
    print("visibili a chi accede al pannello. Credenziali locali nel file privato " + str(CONFIG))
    if input("Continuare? [s/N] ").strip().lower() not in ("s", "si", "sì", "y", "yes"):
        return 0
    account = {"username": input("Utente QRZ: ").strip(), "password": getpass("Password QRZ: ")}
    if not all(account.values()):
        print("Dati incompleti, configurazione invariata.")
        return 1
    try:
        book = Callbook(account)
        book.login()
        save_config(CONFIG, account)
    except Unavailable as error:
        print("Verifica l'accesso a QRZ." if str(error) == "login" else "Servizio QRZ non disponibile.")
        return 1
    except (OSError, ValueError, http.client.HTTPException, ET.ParseError):
        print("Errore di rete o di configurazione. Nessuna modifica.")
        return 1
    print("Accesso QRZ verificato." + (" Account senza abbonamento, dati limitati." if book.limited else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
