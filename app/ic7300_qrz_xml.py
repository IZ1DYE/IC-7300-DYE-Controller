"""Optional, local configuration for the QRZ Callbook XML client used by CW RX.

Use the QRZ HTTPS panel or run python3 ~/ic7300_qrz_xml.py --configure on the Pi.
Only confirmed base calls are eligible. No QRZ Logbook writes or purchases.
"""
from collections import OrderedDict, namedtuple
from getpass import getpass
from html.parser import HTMLParser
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
PHOTO_HOSTS = {"files.qrz.com", "cdn.qrz.com", "cdn-bio.qrz.com", "cdn-xml.qrz.com"}
MEDIA = PHOTO_HOSTS | {"www.qrz.com", "qrz.com"}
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


def make_thumbnail(raw, size=(180,160), *, biography=False):
    """Keep the original proportions and discard metadata before serving an image."""
    try:
        with Image.open(io.BytesIO(raw), formats=("JPEG", "PNG", "WEBP", "GIF")) as image:
            if image.width * image.height > 6_000_000:
                return None
            if biography and (not photo_shape(image.width, image.height) or getattr(image, "is_animated", False)):
                return None
            image.thumbnail(size, Image.Resampling.LANCZOS)
            if biography and looks_like_badge(image):
                return None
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


def thumbnail(url, *, biography=False):
    """Restrict downloads to QRZ."""
    if not url:
        return None
    try:
        uri = urlsplit(url)
        if (uri.scheme != "https" or uri.netloc.lower() not in MEDIA or not uri.path.startswith("/")
                or uri.path.startswith("//") or "\\" in url):
            return None
        raw = https(uri.hostname, uri.path + ("?" + uri.query if uri.query else ""), 2 * 1024 * 1024)
        return make_thumbnail(raw, (800, 600), biography=biography)
    except TimeoutError:
        if biography:
            raise
        return None
    except (Unavailable, OSError, ValueError, http.client.HTTPException):
        return None


def linked_thumbnail(folder, call):
    """A specifically selected public QRZ primary-image URL."""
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


def photo_shape(width, height):
    short, long = sorted((width, height))
    return short >= 64 and long >= 96 and long <= 3.5 * short


def looks_like_badge(image):
    """Skip common club emblems on plain backgrounds without a heavy vision dependency."""
    sample = image.resize((40, 40), Image.Resampling.NEAREST).convert("RGBA")
    # Transparent margins and a flat white canvas are common even in unnamed badges.
    pixels = sample.get_flattened_data() if hasattr(sample, "get_flattened_data") else list(sample.getdata())
    if sum(a < 128 for _, _, _, a in pixels) >= 320:
        return True
    white = [min(r, g, b) >= 245 for r, g, b, _ in pixels]
    return all(white[i] for i in (0, 39, 1560, 1599)) and sum(white) >= 400


class BiographyPhotos(HTMLParser):
    """Read only img metadata from QRZ Callbook's html= response. Never render HTML."""
    decoration = re.compile(
        r"logo|banner|counter|award|certificate|certificat|diplom|bandiera|badges?|button|"
        r"spacer|pixel|qrcode|qr_code|trophy|icon|visitor|tracker|flag|sponsor|animat|"
        r"(?:^|[^a-z])anim(?:[^a-z]|$)|"
        r"(?:^|[^a-z])(?:map|kaart|mappa|ari|arrl|darc|skcc|eqsl|lotw|veron|vrza)(?:[^a-z]|$)",
        re.I)
    filename = re.compile(r"[A-Za-z0-9_~-](?:[A-Za-z0-9._~()+-]|%20){0,239}\.(?:jpe?g|png|webp|gif)", re.I)

    def __init__(self, call):
        super().__init__()
        self.prefix = "/" + call[-1].lower() + "/" + call.lower() + "/"
        self.urls = []
        self.template_depth = 0

    def handle_endtag(self, tag):
        if tag in ("template", "noscript", "iframe"):
            self.template_depth = max(0, self.template_depth - 1)

    def handle_starttag(self, tag, attrs):
        if tag in ("template", "noscript", "iframe"):
            self.template_depth += 1
        if tag != "img" or self.template_depth or len(self.urls) >= 2:
            return
        attr = {k: v or "" for k, v in attrs}
        src = attr.get("src", "").strip()
        if len(src) > 512 or not src.isascii() or any(ord(c) < 32 for c in src):
            return
        try:
            uri = urlsplit(src)
        except ValueError:
            return
        # A biography is operator-supplied. Never follow external links, base URLs,
        # embedded credentials, other calls' folders, redirects or arbitrary queries.
        if (uri.scheme != "https" or uri.netloc.lower() not in PHOTO_HOSTS or uri.fragment
                or not uri.path.lower().startswith(self.prefix)
                or (uri.query and not re.fullmatch(r"p=[a-f0-9]{1,64}", uri.query, re.I))):
            return
        name = uri.path[len(self.prefix):]
        if not self.filename.fullmatch(name) or self.decoration.search(
                " ".join((name, attr.get("alt", "")[:128], attr.get("title", "")[:128]))):
            return
        style = "".join(attr.get("style", "")[:512].lower().split())
        if "hidden" in attr or "display:none" in style or "visibility:hidden" in style:
            return
        sizes = []
        for axis in ("width", "height"):
            px = re.search(r"(?:^|;)" + axis + r":(\d{1,5})px(?:;|$)", style)
            px = px or re.fullmatch(r"(\d{1,5})(?:px)?", attr.get(axis, "").strip())
            if px:
                sizes.append(int(px[1]))
        if (sizes and min(sizes) < 64) or (len(sizes) == 2 and not photo_shape(*sizes)):
            return
        if src not in self.urls:
            self.urls.append(src)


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

    def biography_photo(self, call):
        """One official Callbook biography lookup, reusing the verified XML session."""
        if not self.key or not CALL.fullmatch(call):
            return None
        raw = https("xmldata.qrz.com", "/xml/current/", 512 * 1024, {"s": self.key, "html": call})
        if b"<error>" in raw.lower() or b"\0" in raw:
            return None
        parser = BiographyPhotos(call)
        parser.feed(raw.decode("utf-8", errors="replace"))
        parser.close()
        for url in parser.urls:
            picture = thumbnail(url, biography=True)
            if picture:
                return picture
        return None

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


PhotoEntry = namedtuple("PhotoEntry", "expires info data link_stamp retry_at")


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
        self.bio_cache = {}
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
                if entry.link_stamp != self.link_stamp(call):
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
        self.bio_cache.clear()
        self.local_cache.clear()

    def decorate(self, state):
        groups = [state.get("cwContacts")]
        if state.get("cwSkimmer"):
            for key in ("cwSkimmerRows", "cwSkimmerHeld"):
                groups += [row.get("contacts") for row in state.get(key, [])]
        people = [person for info in groups if info for person in info["stations"]]
        now = time.monotonic()
        with self.lock:
            self.refresh(now)
            state["cwQrzXml"] = self.status
            self.wanted = tuple(dict.fromkeys(p["qrz"] for p in people)) if self.client or self.local_stamp else ()
            for cache in (self.cache, self.local_cache, self.bio_cache):
                for key in [k for k, item in cache.items() if item[0] <= now]:
                    del cache[key]
            if not self.wanted:
                return
            for person in people:
                entry = self.cache.get(person["qrz"])
                local = self.local_cache.get(person["qrz"])
                profile = entry[1] if entry else {}
                if (local and local.data and not profile.get("photo") and
                        (local.info["photoSource"] == "local" or profile.get("status") in ("ok", "limited"))):
                    profile = {**profile, **local.info}
                bio = self.bio_cache.get(person["qrz"])
                if bio and bio.data and not profile.get("photo") and profile.get("status") in ("ok", "limited"):
                    profile = {**profile, **bio.info}
                if profile:
                    person["profile"] = profile
            if self.worker is None and self.pending(now):
                self.worker = threading.Thread(target=self.process, name="cw-qrz", daemon=True)
                self.worker.start()

    def pending(self, now):
        if self.local_stamp:
            for call in self.wanted:
                if call in self.cache and self.cache[call][2]:
                    continue
                entry = self.local_cache.get(call)
                if entry is None or (entry.retry_at is not None and now >= entry.retry_at):
                    return call, "selected"
        if self.client and now >= self.retry:
            for call in self.wanted:
                if call not in self.cache:
                    return call, "record"
            # Prioritize both stations' details before spending time on optional photos.
            for call in self.wanted:
                expires, profile, photo = self.cache[call]
                local = self.local_cache.get(call)
                if (expires <= now or photo or profile.get("status") not in ("ok", "limited")
                        or (local and (local.data or local.retry_at is not None))):
                    continue
                bio = self.bio_cache.get(call)
                if bio is None or (bio.retry_at is not None and now >= bio.retry_at):
                    return call, "bio"
        return None

    def selected_photo(self, call, verified, link_stamp, *, retry=False):
        """Keep operator-selected links out of the XML cache, even on first lookup."""
        picture = linked_thumbnail(self.photos, call) if verified and link_stamp else None
        source = "qrz" if picture else "local"
        if not picture:
            picture = local_thumbnail(self.photos, call)
        info = {"photo": "/cw-qrz-photo/" + secrets.token_hex(12),
                "photoSource": source} if picture else {}
        # A failed CDN fetch gets one more chance while the call is visible.
        # Keep the verified XML record and let the worker handle other calls meanwhile.
        now = time.monotonic()
        retry_at = now + 30 if verified and link_stamp and not picture and not retry else None
        return PhotoEntry(now + 900, info, picture, link_stamp, retry_at)

    def remember_photo(self, call, entry, stamp):
        if self.local_stamp == stamp and entry.link_stamp == self.link_stamp(call):
            self.local_cache[call] = entry
            while len(self.local_cache) > 24:
                self.local_cache.popitem(last=False)

    def fetch_biography(self, call, client, cached):
        # A missing or malformed biography must never discard a verified name or QTH.
        picture = retry_at = None
        try:
            picture = client.biography_photo(call)
        except (OSError, http.client.HTTPException, Unavailable) as exc:
            if not isinstance(exc, Unavailable) or str(exc) == "offline":
                retry_at = time.monotonic() + 30
        except Exception:
            # Untrusted HTML and image decoders can raise assorted parsing errors.
            # Do not log server responses, profile data or session keys.
            pass
        info = {"photo": "/cw-qrz-photo/" + secrets.token_hex(12),
                "photoSource": "bio"} if picture else {}
        with self.lock:
            if self.client is client and self.cache.get(call) is cached:
                if call in self.bio_cache:
                    retry_at = None
                self.bio_cache[call] = PhotoEntry(cached[0], info, picture, None, retry_at)

    def process(self):
        try:
            while True:
                with self.lock:
                    job = self.pending(time.monotonic())
                    if not job:
                        return
                    call, kind = job
                    client, stamp = self.client, self.local_stamp
                    link_stamp = self.link_stamp(call)
                    cached = self.cache.get(call)
                    prior = self.local_cache.get(call)
                if kind == "bio":
                    self.fetch_biography(call, client, cached)
                    time.sleep(2)
                    continue
                if kind == "selected":
                    verified = client and cached and cached[1].get("status") in ("ok", "limited")
                    retry = prior is not None and prior.link_stamp == link_stamp and prior.retry_at is not None
                    entry = self.selected_photo(call, verified, link_stamp, retry=retry)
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
                        old, _ = self.cache.popitem(last=False)
                        self.bio_cache.pop(old, None)
                time.sleep(2)
        finally:
            with self.lock:
                self.worker = None

    def photo(self, path):
        with self.lock:
            now = time.monotonic()
            return next((data for cache in (self.cache, self.local_cache, self.bio_cache)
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
