"""Shared marine RX service. Only USB RX tuning, never key a transmitter."""
import collections
import datetime as dt
import threading
import time
import math
import json
import os
import re
from pathlib import Path

import numpy as np
from ic7300_marine_dsp import FSK, Fax

# Assigned frequencies in Hz, not dial readings. Approximate locations.
# See docs/MARINE-RX.md for the source tables and scope of this directory.
HF = (4207500,6312000,8414500,12577000,16804500)
CHANNELS = {"NAVTEX":(490000,518000,4209500),"DSC":(2187500,)+HF,
            "WXFAX":(3855000,7880000,13882500,4235000,6340500,9110000,12750000,
                     4317900,8503900,12789900,17146400,4346000,8682000,12786000,
                     17151200,22527000,9982500,11090000,16135000,
                     2618500,4610000,8040000,11086500)}
OFFSET = {"NAVTEX":1700,"DSC":1700,"WXFAX":1900}
STATIONS = []


def _site(mode,name,lat,lon,channels,ids="",mmsi=""):
    STATIONS.append(dict(mode=mode,name=name,coords=(lat,lon),channels=channels,ids=ids,mmsi=mmsi))


for name,lat,lon,ids in (
    ("La Maddalena · IT",41.217,9.40,"IR"),("Mondolfo · IT",43.75,13.15,"EU"),
    ("Sellia Marina · IT",38.867,16.717,"WV"),("Piombino · IT",42.917,10.533,"N"),
    ("Tarifa · ES",36.03,-5.55,"TG"),("Cabo de la Nao · ES",38.72,.18,"MX")):
    _site("NAVTEX",name,lat,lon,CHANNELS["NAVTEX"][:len(ids)],ids)
_site("DSC","Olympia Radio · GR",37.6,21.486,(2187500,)+HF,mmsi="002371000")
_site("DSC","CROSS Gris-Nez · FR",50.87,1.58,(2187500,),mmsi="002275100")
for name,lat,lon,channels in (
    ("Valencia · ES",39.46,-.32,(2187500,)),("A Coruña · ES",43.36,-8.4,(2187500,)),
    ("Las Palmas · ES",28.13,-15.43,(2187500,)),("Boston · US",42.36,-71.05,(4207500,)),
    ("Miami · US",25.76,-80.19,(4207500,)),("Kodiak · US",57.79,-152.4,(4207500,)),
    ("Wiluna · AU",-26.59,120.23,HF),("Charleville · AU",-26.40,146.24,HF)):
    _site("DSC",name,lat,lon,channels)
for name,lat,lon,a,b in (
    ("Pinneberg · DE",53.68,9.8,0,3),("Boston · US",42.36,-71.05,3,7),
    ("New Orleans · US",29.95,-90.07,7,11),("Point Reyes · US",38,-123,11,16),
    ("Honolulu · US",21.31,-157.86,16,19),("Northwood · GB",51.62,-.42,19,23)):
    _site("WXFAX",name,lat,lon,CHANNELS["WXFAX"][a:b])


# Published regional schedules (UTC). Each B1 slot lasts up to ten minutes,
# repeated four-hourly. Weather times are per station AND frequency, since
# transmitters in different areas can have the same B1 character.
# See docs/MARINE-RX.md for the primary tables.
NAV_WEATHER = {"I":"09:20 21:20","E":"08:40 20:40","W":"07:40 19:40","N":"06:10 18:10",
               "R":"06:50 18:50","U":"07:20 19:20","V":"07:30 19:30","T":"11:10 23:10",
               "G":"09:00 21:00","M":"10:00 22:00","X":"07:50 19:50"}
NITON = "Niton · UK"
_site("NAVTEX",NITON,50.5863,-1.2548,CHANNELS["NAVTEX"][:2],"IE")


def _nav_slots(hz):
    slots = {}
    for site in STATIONS:
        if site["mode"]!="NAVTEX" or hz not in site["channels"]:
            continue
        code = site["ids"][site["channels"].index(hz)]
        weather = NAV_WEATHER[code].split()
        if site["name"]==NITON:
            weather = ("01:20 05:20 13:20 17:20" if hz==490000 else "00:40 08:40 20:40").split()
        site.setdefault("weather",{})[str(hz)] = weather
        first = (ord(code)-ord("A"))*10
        for minute in range(first,24*60,240):
            hour,mm = divmod(minute,60)
            utc = f"{hour:02}:{mm:02}"
            if site["name"]==NITON and hz==490000 and utc not in weather:
                continue  # actual observations are sent on receipt
            kind = "warning"
            if utc in weather:
                kind = "both" if code in ("M","T","X") or hz==518000 and site["name"]==NITON else "weather"
            item = slots.setdefault(minute*60,dict(code=code,kind=kind,station="",utc=utc))
            if item["station"]:
                item["station"] = item["station"].split(" · ")[0]+" / "+site["name"].split(" · ")[0]
                if kind!=item["kind"]:
                    item["kind"]="both"
            else:
                item["station"]=site["name"]
    return sorted(slots.items())


NAV_SLOTS = {hz:_nav_slots(hz) for hz in CHANNELS["NAVTEX"]}


def nav_schedule(hz,now):
    """For the previewed channel, independent of the selected map pin and RX."""
    slots = NAV_SLOTS.get(hz)
    if not slots:
        return None
    second = int(now)%86400
    current = None
    for start,item in slots:
        if start>second:
            return dict(upcoming=item,seconds=start-second,window=current)
        if second-start<600:
            current = item
    start,item = slots[0]
    return dict(upcoming=item,seconds=86400-second+start,window=current)


def nav_signal(active,receiver,radio,audio):
    """Signal is decoder sync, not audio amplitude or a scheduled time."""
    if not active or active["mode"]!="NAVTEX":
        return "idle"
    if (radio.get("transmitting") is not False or radio.get("controllerStandby")
            or radio.get("mode")!="USB" or radio.get("hz")!=active["dial"]):
        return "paused"
    if not audio:
        return "waiting"
    if (isinstance(receiver,FSK) and receiver.mode=="NAVTEX"
            and receiver.nav_locked):
        return "locked"
    return "search"


def nav_origin(hz,code,text):
    if not code:
        return None
    if hz==490000 and code[0]=="I":
        # A B1 alone cannot tell Niton and La Maddalena apart.
        area = ("SANDETTIE","GUERNSEY","HURN","PORTLAND","DOVER","WIGHT","JERSEY")
        if ("NITON" in text or "ISSUED BY THE MET OFFICE" in text
                or (code[1:2]=="V" and sum(p in text for p in area)>=2)):
            return NITON,"probable"
        if "LA MADDALENA" in text or "MADDALENA RADIO" in text:
            return "La Maddalena · IT","probable"
        return "La Maddalena / Niton","ambiguous"
    for site in STATIONS:
        if site["ids"] and hz in site["channels"] and site["ids"][site["channels"].index(hz)]==code[0]:
            return site["name"],"regional"


def identify(frame):
    """The MMSI identifies a station, never the position of a calling vessel."""
    if frame.get("mode")=="DSC":
        for field in ("sender","target"):
            for site in STATIONS:
                if site["mmsi"] and site["mmsi"]==frame.get(field):
                    return dict(frame,site=site["name"],role=field)
    if frame.get("mode")=="NAVTEX" and frame.get("code"):
        origin = nav_origin(frame["hz"],frame["code"],frame.get("text",""))
        if origin:
            return dict(frame,site=origin[0],role=origin[1])
    return frame

PTT, MODE, DIAL = bytes.fromhex("1c00"),bytes.fromhex("2600"),b"\x05"
USB = b"\x01\x00\x01"


def rx_only(s, link):
    if (s.state.get("transmitting") is not False or s.trv is not None
            or s.state.get("controllerStandby") or s.state.get("radioToolsVfo")=="MEM"
            or any(s.state.get(k) for k in ("mskTxBusy","js8TxBusy","antennaComparing","antennaMeasuring"))
            or s.msk_tx.running or (s.state.get("swrScan") or {}).get("running")
            or s.civ_request(link,PTT)!=b"\x00"):
        raise ValueError("MARINE RX richiede VFO in ricezione, senza TRV o altre operazioni")


def read_vfo(s,link):
    rx_only(s,link)
    hz,mode = s.civ_frequency(link),s.civ_request(link,MODE)
    s.civ_mode(mode)
    return hz,mode


def set_vfo(s,link,hz,mode):
    rx_only(s,link)
    if s.civ_request(link,MODE)!=mode:
        s.civ_request(link,MODE,mode)
    rx_only(s,link)
    s.civ_request(link,DIAL,bytes.fromhex(f"{hz:010d}")[::-1])
    if read_vfo(s,link)!=(hz,mode):
        raise ValueError("La radio non ha confermato VFO, modo e filtro")
    name,width = s.civ_mode(mode)
    try:
        width = s.civ_filter_width(link,mode[0]) or width
    except ValueError:
        pass
    s.update(mode=name,filter=mode[2],filterHz=width,sstv=False)
    s.publish_frequency(hz)


class Marine:
    def __init__(self,station):
        self.radio = station
        self.lock = threading.RLock()
        self.original = None
        self.active = None
        self.receiver = None
        self.rows = collections.deque(maxlen=50)
        self.seen = {}
        self.serial = self.picture_id = 0
        self.status = "Pronto"
        self.preview = ""
        self.last_fax = None
        self.fax_cache = {}
        self.level = -99
        self.lost = self.samples = 0
        self.last = 0

    @staticmethod
    def _handoff():
        # Private tmpfs, no SD archive, no commands or tuning state.
        if hasattr(os,"getuid"):
            d = Path("/run/user")/str(os.getuid())
            if d.is_dir() and d.stat().st_uid==os.getuid() and not d.stat().st_mode & 0o077:
                return d/"ic7300-marine-session.json"

    def save_session(self):
        try:
            path = self._handoff()
            if path and self.rows:
                with self.lock:
                    data = dict(rows=list(self.rows),cwAi=bool(self.radio.state.get("cwAi")))
                path.write_text(json.dumps(data),encoding="utf-8")
        except OSError:
            pass

    def resume(self):
        """Recover received texts across a quick panel restart only."""
        try:
            path = self._handoff()
            if not path or not path.is_file():
                return
            if time.time()-path.stat().st_mtime>120 or path.stat().st_size>1200000:
                path.unlink()
                return
            data = json.loads(path.read_text(encoding="utf-8"))
            path.unlink()
            if not isinstance(data,dict) or not isinstance(data.get("rows"),list):
                return
            for row in data["rows"][:50]:
                if (isinstance(row,dict) and row.get("mode") in ("NAVTEX","DSC")
                        and all(isinstance(row.get(k),str) for k in ("text","utc","title"))
                        and row.get("hz") in CHANNELS[row["mode"]]):
                    self.rows.append(row)
            if data.get("cwAi") is True:
                self.radio.update(cwAi=True,cwAiStatus="paused")
        except (OSError,ValueError):
            pass

    def snapshot(self):
        with self.lock:
            r = self.receiver
            a = self.active
            audio = bool(a and time.monotonic()-self.last<1.6)
            now = int(time.time())
            nav = dict(signal=nav_signal(a,r,self.radio.state,audio),utc=now,
                       channels={str(hz):nav_schedule(hz,now) for hz in NAV_SLOTS})
            if nav["signal"]=="locked":
                match = re.match(r"ZCZC\s*([A-Z]{2}\d{2})",r.preview)
                if match:
                    nav["code"] = match[1]
                    origin = nav_origin(a["hz"],match[1],r.preview)
                    if origin:
                        nav["site"],nav["role"] = origin
            return dict(active=a,revision=self.serial,status=self.status,preview=self.preview,
                        level=self.level,audio=audio,navtex=nav,
                        seconds=round(self.samples/12000,1),lost=self.lost,
                        corrected=getattr(r,"corrected",0),errors=getattr(r,"errors",0),
                        messages=[identify(row) for row in self.rows],lines=getattr(self.last_fax,"lines",0),
                        picture=self.picture_id,faxManual=isinstance(r,Fax) and r.can_join,
                        originalHz=self.original[0] if self.original else None,
                        dial=self.radio.state.get("hz"),mode=self.radio.state.get("mode"),
                        filterHz=self.radio.state.get("filterHz"),
                        transmitting=self.radio.state.get("transmitting"))

    def picture(self,small):
        with self.lock:
            if not self.last_fax or not self.last_fax.lines:
                return b""
            if small not in self.fax_cache:
                self.fax_cache[small] = self.last_fax.png(small)
            return self.fax_cache[small]

    def _record(self,frame):
        key = (self.active["hz"],frame.get("code"),frame["text"])
        now = time.monotonic()
        if now-self.seen.get(key,-1e9)<(14400 if frame.get("code") else 30):
            return
        self.seen[key]=now
        if len(self.seen)>128:
            del self.seen[next(iter(self.seen))]
        self.rows.appendleft(dict(frame,mode=self.active["mode"],hz=self.active["hz"],
                                  utc=dt.datetime.now(dt.timezone.utc).strftime("%d/%m %H:%M:%S")))

    def _end_frame(self):
        r = self.receiver
        if isinstance(r,FSK) and r.cursor is not None:
            r.frames = []
            r.finish()
            for item in r.frames:
                self._record(item)

    def _publish(self):
        self.serial += 1
        self.radio.update(marineRx=self.active,marineRevision=self.serial)

    def start(self,mode,hz):
        if not isinstance(mode,str) or type(hz)!=int or hz not in CHANNELS.get(mode,()):
            raise ValueError("Canale marittimo non valido")
        s = self.radio
        dial = hz-OFFSET[mode]
        r = Fax(425 if hz in CHANNELS["WXFAX"][:3] else 400) if mode=="WXFAX" else FSK(mode)
        first = self.active is None
        if first and not s.transmitter.lock.acquire(False):
            raise ValueError("Trasmissione o aggiornamento in corso")
        try:
            with s.serial,s.civ_link() as link:
                before = read_vfo(s,link)
                if not first and before!=(self.active["dial"],USB):
                    raise ValueError("Sintonia modificata sulla radio. Arresta prima MARINE RX.")
                if first:
                    self.original = (*before,s.digital_mode,s.state.get("sstv",False))
                try:
                    set_vfo(s,link,dial,USB)
                except (ValueError,OSError) as exc:
                    try:
                        set_vfo(s,link,*before)
                    except (ValueError,OSError):
                        raise ValueError("Errore CI-V. Verificare il VFO sulla radio.") from exc
                    raise
                s.set_digital_mode(None)
        except Exception:
            if first:
                self.original = None
                s.transmitter.lock.release()
            raise
        self._end_frame()
        self.active = dict(hz=hz,dial=dial,mode=mode)
        self.receiver = r
        self.status = r.stage
        self.last = 0
        self.level = -99
        self.samples = self.lost = 0
        self.preview = ""
        self._publish()
        threading.Thread(target=self._listen,args=(self.serial,),name="marine-rx",daemon=True).start()

    def stop(self):
        if not self.active:
            return
        s = self.radio
        with s.serial,s.civ_link() as link:
            current = read_vfo(s,link)
            if current==(self.active["dial"],USB):
                hz,mode,digital,sstv = self.original
                set_vfo(s,link,hz,mode)
                s.set_digital_mode(digital)
                s.update(sstv=sstv)
                self.status = "VFO ripristinato"
            else:
                self.status = "Sintonia manuale mantenuta"
        self._end_frame()
        self.active = self.original = self.receiver = None
        self.preview = ""
        self._publish()
        s.transmitter.lock.release()

    def control(self,data):
        action = data.get("action")
        with self.lock:
            if action=="start":
                self.start(data.get("mode"),data.get("hz"))
            elif action=="stop":
                self.stop()
            elif action=="manual" and isinstance(self.receiver,Fax):
                self.receiver.manual()
                self.status = self.receiver.stage
            else:
                raise ValueError("Azione MARINE RX non valida")
            return self.snapshot()

    def _decode(self,buf):
        """Called under self.lock. Keep the last published page across stops and resyncs."""
        r = self.receiver
        old = getattr(r,"seq",0)
        for frame in r.feed(buf):
            self._record(frame)
        if isinstance(r,Fax) and r.seq!=old and r.lines:
            self.last_fax = r.page
            self.picture_id += 1
            self.fax_cache.clear()
        self.status,self.preview = r.stage,r.preview

    def _listen(self,revision):
        paused = False
        s = self.radio
        with s.audio_ready:
            seq = s.audio_sequence
        while revision==self.serial:
            with s.audio_ready:
                s.audio_ready.wait_for(lambda:s.audio_sequence>=seq+5,timeout=.35)
                available = [(i,b) for i,b in s.audio_chunks if i>seq]
            if not available:
                continue
            with self.lock:
                if revision!=self.serial:
                    return
                r = self.receiver
                if (s.state.get("transmitting") is not False or s.state.get("mode")!="USB"
                        or s.state.get("hz")!=self.active["dial"] or s.state.get("controllerStandby")):
                    self.status = "In pausa · controllare VFO e RX"
                    # Preserve the discontinuity so two transmissions can never
                    # be stitched together on resumption.
                    seq = available[-1][0]
                    paused = True
                    self.last = 0
                    continue
                gap = available[0][0]-seq-1
                seq = available[-1][0]
                if gap>0 or paused:
                    paused = False
                    self.lost += gap
                    self._end_frame()
                    if isinstance(r,Fax):
                        r.finish()
                        self.status = "Audio interrotto · riavvia WXFAX"
                        return
                    r = self.receiver = FSK(self.active["mode"])
                try:
                    buf = b"".join(v for _,v in available)
                    audio = np.frombuffer(buf,"<i2").astype(float)
                    self.samples += len(audio)
                    rms = math.sqrt(float(np.mean(audio**2)))
                    self.level = max(-99,round(20*math.log10(max(.001,rms)/32768)))
                    self.last = time.monotonic()
                    self._decode(buf)
                except Exception as error:
                    self.status = "Errore decoder · "+type(error).__name__
                    return
