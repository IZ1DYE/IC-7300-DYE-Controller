"""Read-only Telnet stream for the controller's DX Cluster panel."""
import collections
import datetime as dt
import ipaddress
import json
import re
import socket
import threading
import time
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from ic7300_bands import FT4_BANDS, MSK144_BANDS, SSTV_BANDS, WSPR_BANDS

NODES = (("G6NHU-2", "dxspider.co.uk", 7300), ("EA4RCH-5", "ea4rch.dxfun.com", 8000))
SUMMIT = "https://www.dxsummit.fi/api/v1/spots?limit=100"
SOURCES = ("auto", "summit", "manual")
HISTORY_MINUTES = (5, 10, 15, 30, 60, 180, 360)
BANDS = (
    ("160 m", 1_800_000, 2_000_000), ("80 m", 3_500_000, 4_000_000),
    ("60 m", 5_250_000, 5_450_000), ("40 m", 7_000_000, 7_300_000),
    ("30 m", 10_100_000, 10_150_000), ("20 m", 14_000_000, 14_350_000),
    ("17 m", 18_068_000, 18_168_000), ("15 m", 21_000_000, 21_450_000),
    ("12 m", 24_890_000, 24_990_000), ("10 m", 28_000_000, 29_700_000),
    ("8 m", 40_000_000, 45_000_000), ("6 m", 50_000_000, 54_000_000),
    ("5 m", 60_000_000, 61_000_000), ("4 m", 70_000_000, 70_500_000),
    ("2 m", 144_000_000, 148_000_000), ("70 cm", 420_000_000, 450_000_000),
)
MODES = ("CW", "SSB", "FT8", "FT4", "RTTY", "WSPR", "MSK144", "SSTV", "JS8Call", "APRS", "RPR", "Q65", "FM", "AM", "PSK", "—")
CALL = re.compile(r"[A-Z0-9/]{3,15}")
SPOT = re.compile(r"^DX de\s+([A-Z0-9/-]+):\s+(\d{1,9}(?:\.\d{1,3})?)\s+([A-Z0-9/-]+)\s+(.*?)\s+(\d{4})Z(?:\s|$)", re.I)
MODE = re.compile(r"\b(CW(?:-R)?|SSB|USB|LSB|FT8|FT4|RTTY(?:-R)?|WSPR|MSK144|SSTV|JS8(?:CALL)?|APRS|RPR|Q65|FM|AM|PSK(?:31|63|125)?)\b", re.I)
FT8_DIAL = (1_840_000, 3_573_000, 5_357_000, 7_074_000, 10_136_000, 14_074_000,
            18_100_000, 21_074_000, 24_915_000, 28_074_000, 40_680_000, 50_313_000, 70_154_000)
SSB_ACTIVITY = ((3_650_000,3_800_000), (7_100_000,7_200_000), (14_125_000,14_350_000),
                (18_120_000,18_168_000), (21_151_000,21_450_000), (24_940_000,24_990_000),
                (28_320_000,29_000_000))
CW_ACTIVITY = ((1_810_000,1_838_000), (3_500_000,3_560_000), (7_000_000,7_037_000),
               (10_100_000,10_129_000), (14_000_000,14_060_000), (18_068_000,18_095_000),
               (21_000_000,21_070_000), (24_890_000,24_915_000), (28_000_000,28_070_000))


def estimate_mode(hz):
    channels = [mode for mode, presets in (("FT4",FT4_BANDS),("MSK144",MSK144_BANDS),
                ("SSTV",SSTV_BANDS),("WSPR",WSPR_BANDS)) if any(hz==preset for _,preset in presets)]
    if hz in FT8_DIAL:
        channels.append("FT8")
    if channels:
        return channels[0] if len(channels)==1 else "—"
    for mode, ranges in (("CW",CW_ACTIVITY),("SSB",SSB_ACTIVITY)):
        if any(low<=hz<=high for low,high in ranges):
            return mode
    return "—"


def spot_record(spotter, frequency, call, comment, utc):
    try:
        hz = int(Decimal(str(frequency)) * 1000)
    except (InvalidOperation, ValueError, OverflowError):
        return None
    if not 30_000 <= hz <= 500_000_000_000 or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", utc):
        return None
    band = next((name for name, low, high in BANDS if low <= hz <= high), "Altre")
    match = MODE.search(comment)
    mode = match[1].upper() if match else estimate_mode(hz)
    radio_mode = {"USB":"USB", "LSB":"LSB", "RTTY-R":"RTTYR", "CW-R":"CWR", "JS8":"JS8", "JS8CALL":"JS8"}.get(mode)
    if mode in ("USB", "LSB"):
        mode = "SSB"
    elif mode == "CW-R":
        mode = "CW"
    elif mode in ("JS8", "JS8CALL"):
        mode = "JS8Call"
    elif mode == "RTTY-R":
        mode = "RTTY"
    elif mode.startswith("PSK"):
        mode = "PSK"
    return dict(spotter=spotter.upper(), hz=hz, call=call.upper(), comment=comment[:100],
                utc=utc, band=band, mode=mode, radio_mode=radio_mode, estimated=not match and mode!="—")


def parse_spot(line):
    match = SPOT.match(line.strip())
    if not match:
        return None
    spotter, frequency, call, comment, utc = match.groups()
    return spot_record(spotter, frequency, call, comment, utc[:2]+":"+utc[2:])


def source_config(source, host="", port=7300):
    if source not in SOURCES:
        raise ValueError("Sorgente DX non valida")
    if source == "manual" and (not isinstance(host,str) or not re.fullmatch(
            r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?", host)
            or type(port) is not int or not 1 <= port <= 65535):
        raise ValueError("Inserisci un hostname pubblico e una porta tra 1 e 65535")
    return dict(source=source, host=host if source == "manual" else "", port=port if source == "manual" else 7300)


def public_address(host, port):
    for _, _, _, _, address in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM):
        ip = ipaddress.ip_address(address[0])
        if ip.is_global and not ip.is_multicast:
            return address[0]
    raise ValueError("Il nodo manuale deve avere un indirizzo IP pubblico")


RBN_URL = "https://rbn.telegraphy.de/bandmap.php"
RBN_BANDS = ("160", "80", "60", "40", "30", "20", "17", "15", "12", "10", "6")
RBN_FLAGS = (*RBN_BANDS, "EU", "NA", "AS", "SA", "AF", "OC",
             "<10", "10-14", "15-19", "20-24", "25-29", "30-34", "35-39", ">39")


RBN_SPEEDS = {"<10": (0, 9), "10-14": (10, 14), "15-19": (15, 19),
              "20-24": (20, 24), "25-29": (25, 29), "30-34": (30, 34),
              "35-39": (35, 39), "40+": (40, 999)}


RBN_REGIONS = ("Global", "ITA", "EUR", "USA", "EST", "ASIA")
RBN_EAST = frozenset(("by", "bg", "cz", "hu", "md", "pl", "ro", "ru", "sk", "ua"))

def rbn_matches_region(entity, region):
    _, code, continent = entity
    return (region == "Global"
            or region == "ITA" and code == "it"
            or region == "EUR" and continent == "EU"
            or region == "USA" and code == "us"
            or region == "EST" and continent == "EU" and code in RBN_EAST
            or region == "ASIA" and continent == "AS")


class RbnBandmap:
    def __init__(self, entity=None):
        self.entity = entity
        self.lock = threading.Lock()
        self.rows = []
        self.updated = 0.0
        self.next_fetch = 0.0
        self.failed = False

    def snapshot(self, band, speed="", sort="utc", descending=True, region="Global", membership=None):
        if region not in RBN_REGIONS:
            raise ValueError("Regione RBN non valida.")
        if band and band not in RBN_BANDS:
            raise ValueError("Banda RBN non valida.")
        if speed and speed not in RBN_SPEEDS:
            raise ValueError("Velocità RBN non valida.")
        if sort not in ("freq", "utc", "wpm"):
            raise ValueError("Ordinamento RBN non valido.")
        with self.lock:
            now = time.monotonic()
            if now >= self.next_fetch:
                self.next_fetch = now + 30
                try:
                    self.rows = self.fetch()
                    self.updated = time.monotonic()
                    self.failed = False
                except (OSError, ValueError):
                    self.failed = True
            fresh = self.updated and now - self.updated <= 90
            rows = [row for row in self.rows if not band or row["band"] == band] if fresh else []
            if speed:
                low, high = RBN_SPEEDS[speed]
                rows = [row for row in rows if row["wpm_min"] is not None
                        and row["wpm_min"] <= high and row["wpm_max"] >= low]
            if region != "Global":
                rows = [row for row in rows if self.entity and rbn_matches_region(self.entity(row["call"]), region)]
            if membership is not None:
                rows = [row for row in rows if membership(row)]
            if sort == "freq":
                rows.sort(key=lambda row: row["hz"], reverse=descending)
            elif sort == "wpm":
                known = sorted((row for row in rows if row["wpm_min"] is not None),
                               key=lambda row: row["wpm_min"], reverse=descending)
                rows = known + [row for row in rows if row["wpm_min"] is None]
            else:
                rows.sort(key=lambda row: row["age"], reverse=not descending)
            status = "Aggiornamento RBN non disponibile" if self.failed else ""
            return dict(spots=rows[:80], status=status)

    def fetch(self):
        params = dict.fromkeys(RBN_FLAGS, "true")
        params.update(req=1, maxAge=20, sort=3, callFilter="*", ownCall="IC7300-DYE", selfSpots="false")
        with urlopen(RBN_URL + "?" + urlencode(params), timeout=7) as response:
            payload = response.read(2_000_001)
        if len(payload) > 2_000_000:
            raise ValueError("Risposta RBN troppo grande.")
        data = json.loads(payload)
        if not isinstance(data, list):
            raise ValueError("Risposta RBN non valida.")
        rows = []
        observed_at = time.time()
        for spot in data:
            if not isinstance(spot, dict):
                continue
            call, band, frequency = (spot.get(key) for key in ("dxcall", "band", "freq"))
            if not isinstance(call, str) or not CALL.fullmatch(call) or band not in RBN_BANDS:
                continue
            try:
                hz = int(Decimal(str(frequency)) * 1000)
                age = int(spot["age"])
            except (InvalidOperation, ValueError, OverflowError, TypeError, KeyError):
                continue
            limits = next(((lo, hi) for name, lo, hi in BANDS if name == band + " m"), None)
            if limits is None or not limits[0] <= hz <= limits[1] or not 0 <= age <= 20:
                continue
            speed = str(spot.get("wpm", ""))
            match = re.fullmatch(r"([1-9][0-9]{0,2})(?:-([1-9][0-9]{0,2}))?", speed)
            limits_wpm = sorted((int(match[1]), int(match[2] or match[1]))) if match else (None, None)
            utc = time.strftime("%H:%M", time.gmtime(observed_at - age * 60))
            rows.append(dict(hz=hz, call=call, band=band, age=age, utc=utc, mode="CW",
                             wpm=speed if match else "", wpm_min=limits_wpm[0], wpm_max=limits_wpm[1]))
        return sorted(rows, key=lambda row: row["age"])

    def find_spot(self, hz, call):
        with self.lock:
            if not self.updated or time.monotonic() - self.updated > 90:
                return None
            return next((row.copy() for row in self.rows if (row["hz"], row["call"]) == (hz, call)), None)


RBN_SNR = re.compile(r"(?<![\w.])([+-]?\d{1,3}(?:\.\d+)?)\s*dB\b", re.I)


def report_snr(comment):
    match = RBN_SNR.search(comment)
    return float(match[1]) if match else None


class OfficialRbn(RbnBandmap):
    """One shared read-only connection to the official CW/RTTY relay."""
    def __init__(self, entity):
        super().__init__(entity)
        self.stream_lock = threading.Lock()
        self.stream_rows = collections.deque(maxlen=15000)
        self.on_report = None
        self.stream_status = "In attesa del feed ufficiale"
        self.worker = None

    def start(self, call):
        if not CALL.fullmatch(call or ""):
            return
        with self.stream_lock:
            if self.worker is None or not self.worker.is_alive():
                self.worker = threading.Thread(target=self.run, args=(call,), daemon=True)
                self.worker.start()

    def run(self, call):
        while True:
            try:
                with socket.create_connection(("telnet.reversebeacon.net", 7000), timeout=10) as conn:
                    conn.settimeout(45)
                    conn.recv(4096)
                    conn.sendall((call + "\r\n").encode("ascii"))
                    with self.stream_lock:
                        self.stream_status = "RBN ufficiale · Live"
                    buffer = b""
                    while True:
                        data = conn.recv(8192)
                        if not data:
                            raise OSError("RBN disconnected")
                        buffer += data
                        while b"\n" in buffer:
                            raw, buffer = buffer.split(b"\n", 1)
                            line = raw.decode("ascii", "ignore").replace("-#:", ":")
                            row = parse_spot(line)
                            if not row or row["mode"] != "CW" or row["estimated"]:
                                continue
                            band = row["band"].removesuffix(" m")
                            if band not in RBN_BANDS:
                                continue
                            speed = re.search(r"\b(\d{1,3})\s+WPM\b", row["comment"], re.I)
                            wpm = int(speed[1]) if speed else None
                            row.update(band=band, wpm=str(wpm) if wpm else "",
                                       wpm_min=wpm, wpm_max=wpm, timestamp=time.time(),
                                       snr=report_snr(row["comment"]), source="rbn-official")
                            with self.stream_lock:
                                self.stream_rows.append(row)
                            if self.on_report is not None:
                                self.on_report(row)
                        if len(buffer) > 65536:
                            buffer = b""
            except OSError:
                with self.stream_lock:
                    self.stream_status = "RBN ufficiale · Riconnessione"
                time.sleep(10)

    def find_spot(self, hz, call):
        # The reports view reads the shared stream directly, independently of
        # the legacy 80-row cache. Only accept real, current spots for tuning.
        cutoff = time.time() - 1200
        with self.stream_lock:
            return next((r.copy() for r in reversed(self.stream_rows)
                         if r["timestamp"] >= cutoff and (r["hz"], r["call"]) == (hz, call)), None)

    def fetch(self):
        now = time.time()
        with self.stream_lock:
            rows = {}
            for row in reversed(self.stream_rows):
                age = int((now - row["timestamp"]) / 60)
                if age <= 20:
                    rows.setdefault((row["call"], row["hz"]), dict(row, age=age))
            return list(rows.values())

    def snapshot(self, *args, **kwargs):
        result = super().snapshot(*args, **kwargs)
        with self.stream_lock:
            result["status"] = self.stream_status
        return result

class TelnetInput:
    def __init__(self):
        self.state = ""
        self.command = 0

    def feed(self, data, connection):
        plain = bytearray()
        for value in data:
            if self.state == "option":
                if self.command in (251, 253):
                    connection.sendall(bytes((255, 254 if self.command == 251 else 252, value)))
                self.state = ""
            elif self.state == "sub":
                if value == 255:
                    self.state = "sub-end"
            elif self.state == "sub-end":
                self.state = "" if value == 240 else "sub"
            elif self.state == "command":
                self.state = ""
                if value == 255:
                    plain.append(value)
                elif value == 250:
                    self.state = "sub"
                elif 251 <= value <= 254:
                    self.command, self.state = value, "option"
            elif value == 255:
                self.state = "command"
            else:
                plain.append(value)
        return plain.decode("ascii", "ignore")


class Cluster:
    def __init__(self, nodes=NODES, config_path=None):
        self.nodes = nodes
        self.config_path = config_path
        self.config = source_config("auto")
        self.paused = False
        if config_path:
            try:
                saved = json.loads(config_path.read_text())
                paused = saved.pop("paused", False)
                self.config = source_config(**saved)
                self.paused = paused is True
            except (OSError, ValueError, TypeError):
                pass
        self.revision = 0
        self.lock = threading.Lock()
        self.call = ""
        self.worker = None
        self.node = ""
        self.status = "In attesa"
        self.rows = collections.deque(maxlen=12000)
        self.history_cache = {}
        self.history_errors = set()
        self.history_pending = set()

    def configure(self, source, host="", port=7300):
        config = source_config(source, host, port)
        if source == "manual":
            public_address(host, port)
        with self.lock:
            if self.config != config or self.paused:
                self.set_config(config, paused=False)
            return self.config.copy()

    def disconnect(self):
        with self.lock:
            if not self.paused:
                self.set_config(self.config, paused=True)

    def set_config(self, config, paused):
        # Called with the lock held so publication and persistence share a revision.
        if self.config_path:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.config_path.with_suffix(".tmp")
            temp.write_text(json.dumps(dict(config, paused=paused)))
            temp.replace(self.config_path)
        self.config, self.paused = config, paused
        self.revision += 1
        self.rows.clear()
        self.history_cache.clear()
        self.history_errors.clear()
        self.history_pending.clear()
        self.node, self.status = "", "In attesa"

    def find_spot(self, hz, call, spotter, utc):
        with self.lock:
            return next((row.copy() for row in [*self.rows, *(r for _, rows in self.history_cache.values() for r in rows)]
                         if (row["hz"], row["call"], row["spotter"], row["utc"]) == (hz, call, spotter, utc)), None)

    def history_fetch(self, band, revision):
        limits = next(((lo, hi) for name, lo, hi in BANDS if name == band), None)
        query = {"limit": 1000}
        if limits:
            mhz = {1:"1.8", 3:"3.5", 5:"5", 7:"7", 10:"10", 14:"14", 18:"18", 21:"21", 24:"24", 28:"28", 40:"40", 50:"50", 60:"60", 70:"70", 144:"144", 420:"430"}
            prefix = mhz.get(limits[0]//1_000_000)
            if prefix:
                query["include"] = prefix + "MHz"
        try:
            request = Request(SUMMIT.partition("?")[0] + "?" + urlencode(query),
                              headers={"User-Agent":"DYE-Controller/1.0", "Accept":"application/json"})
            try:
                with urlopen(request, timeout=15) as response:
                    records = json.loads(response.read(2_000_000))
            except (OSError, ValueError):
                query["limit"] = 250
                request = Request(SUMMIT.partition("?")[0] + "?" + urlencode(query),
                                  headers={"User-Agent":"DYE-Controller/1.0", "Accept":"application/json"})
                with urlopen(request, timeout=15) as response:
                    records = json.loads(response.read(2_000_000))
            rows = []
            for item in records:
                stamp = dt.datetime.fromisoformat(item["time"]).replace(tzinfo=dt.timezone.utc).timestamp()
                row = spot_record(item["de_call"], item["frequency"], item["dx_call"], item.get("info") or "", item["time"][11:16])
                if row and (not band or row["band"] == band):
                    rows.append(dict(row, node="DX Summit", timestamp=stamp))
            with self.lock:
                if revision == self.revision:
                    self.history_cache[band] = (time.monotonic(), rows)
                    self.history_errors.discard(band)
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            with self.lock:
                if revision == self.revision:
                    self.history_cache[band] = (time.monotonic(), self.history_cache.get(band, (0, []))[1])
                    self.history_errors.add(band)
        finally:
            with self.lock:
                if revision == self.revision:
                    self.history_pending.discard(band)

    def snapshot(self, call, band="", mode="", minutes=15):
        if minutes not in HISTORY_MINUTES:
            raise ValueError("Intervallo storico non valido")
        with self.lock:
            self.call = call if CALL.fullmatch(call or "") else ""
            enabled = not self.paused and (self.call or self.config["source"] == "summit")
            if enabled and self.worker is None:
                self.worker = threading.Thread(target=self.run, name="dx-cluster", daemon=True)
                self.worker.start()
            history = []
            if enabled and self.config["source"] == "summit":
                cached_at, history = self.history_cache.get(band, (-100, []))
                if band not in self.history_pending and time.monotonic() - cached_at > 90:
                    self.history_pending.add(band)
                    threading.Thread(target=self.history_fetch, args=(band, self.revision), daemon=True).start()
            if not band and enabled and self.config["source"] == "summit":
                history = [*history, *(row for _, rows in self.history_cache.values() for row in rows)]
            cutoff = time.time() - minutes * 60
            merged = {}
            for row in [*self.rows, *history]:
                if row.get("timestamp", 0) >= cutoff and (not band or row["band"] == band) and (not mode or row["mode"] == mode):
                    key = (row["call"], row["hz"], row["spotter"], row["utc"], row["comment"])
                    merged[key] = row
            rows = sorted(merged.values(), key=lambda row: row["timestamp"], reverse=True)[:60]
            return dict(node=self.node, status="Disconnesso" if self.paused else
                        self.status if enabled else "Imposta il nominativo FT8", paused=self.paused,
                        historyPending=band in self.history_pending, historyError=band in self.history_errors, historyMinutes=minutes,
                        config=self.config.copy(), spots=rows if enabled else [],
                        bands=[name for name, _, _ in BANDS]+["Altre"], modes=MODES)

    def run(self):
        while True:
            with self.lock:
                call, config, revision = self.call, self.config, self.revision
                paused = self.paused
            if paused:
                self.pause(revision, 2)
                continue
            if config["source"] == "summit":
                self.summit(revision)
                self.pause(revision, 15)
                continue
            if not call:
                time.sleep(2)
                continue
            nodes = [(config["host"],config["host"],config["port"])] if config["source"]=="manual" else self.nodes
            for name, host, port in nodes:
                with self.lock:
                    if call != self.call or revision != self.revision:
                        break
                    self.node, self.status = name, "Connessione"
                try:
                    address = public_address(host, port) if config["source"]=="manual" else host
                    self.stream(name, address, port, call, revision)
                except (OSError, ValueError):
                    with self.lock:
                        if revision == self.revision:
                            self.status = "Riconnessione"
            self.pause(revision, 10)

    def pause(self, revision, seconds):
        for _ in range(seconds):
            with self.lock:
                if revision != self.revision:
                    return
            time.sleep(1)

    def summit(self, revision):
        with self.lock:
            if revision != self.revision:
                return
            self.node = "DX Summit"
        try:
            request = Request(SUMMIT, headers={"User-Agent": "DYE-Controller/1.0", "Accept": "application/json"})
            with urlopen(request, timeout=8) as response:
                records = json.loads(response.read(256_000))
            if not isinstance(records,list):
                raise ValueError("Risposta DX Summit non valida")
            rows = []
            for item in records[:100]:
                row = spot_record(item["de_call"],item["frequency"],item["dx_call"],
                                  item.get("info") or "",item["time"][11:16])
                if row:
                    rows.append(dict(row,node="DX Summit",timestamp=dt.datetime.fromisoformat(item["time"]).replace(tzinfo=dt.timezone.utc).timestamp()))
            with self.lock:
                if revision == self.revision:
                    existing = {(r["call"], r["hz"], r["spotter"], r["utc"], r["comment"]): r for r in self.rows if r["timestamp"] >= time.time()-21600}
                    existing.update({(r["call"], r["hz"], r["spotter"], r["utc"], r["comment"]): r for r in rows})
                    self.rows.clear()
                    self.rows.extend(sorted(existing.values(), key=lambda r:r["timestamp"], reverse=True)[:12000])
                    self.status = "Live"
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            with self.lock:
                if revision == self.revision:
                    self.status = "Riconnessione"

    def stream(self, name, host, port, call, revision):
        logged_in = False
        buffer = ""
        telnet = TelnetInput()
        last_data = time.monotonic()
        with socket.create_connection((host, port), timeout=8) as conn:
            conn.settimeout(4)
            while True:
                with self.lock:
                    if self.call != call or self.revision != revision:
                        return
                try:
                    data = conn.recv(4096)
                except socket.timeout:
                    if time.monotonic() - last_data > (120 if logged_in else 12):
                        raise TimeoutError("DX Cluster inattivo")
                    continue
                if not data:
                    raise OSError("DX Cluster disconnesso")
                last_data = time.monotonic()
                buffer = (buffer + telnet.feed(data, conn)).replace("\r", "")
                if not logged_in and re.search(r"(?:login|call(?:sign)?):\s*$", buffer, re.I):
                    conn.sendall((call + "\r\n").encode("ascii"))
                    buffer, logged_in = "", True
                    continue
                if len(buffer) > 32768:
                    raise ValueError("Risposta DX Cluster troppo lunga")
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    row = parse_spot(line)
                    if row and logged_in:
                        row["node"] = name
                        now = dt.datetime.now(dt.timezone.utc)
                        hour, minute = map(int, row["utc"].split(":"))
                        stamp = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
                        if stamp > now:
                            stamp -= dt.timedelta(days=1)
                        row["timestamp"] = stamp.timestamp()
                        with self.lock:
                            if self.revision != revision:
                                return
                            self.status = "Live"
                            if not any(all(old[k] == row[k] for k in ("spotter","hz","call","utc")) for old in self.rows):
                                self.rows.appendleft(row)
