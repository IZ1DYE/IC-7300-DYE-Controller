"""Shared FT8 session planner. The simulator never calls the RF transport."""
import datetime as dt
import hashlib
import json
import os
import re
import threading
import time
from urllib.parse import parse_qs, urlencode
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import ic7300_adif as adif
import ic7300_minilog as minilog
from ic7300_ft8_tx import encode, next_qso_message, slot_utc, validate_tone

CALL = adif.CALLSIGN
REPORT = re.compile(r"R?[+-]\d{2}")
GRID = re.compile(r"[A-R]{2}\d{2}")


class Plan:
    def __init__(self, own, grid, auto_cq, hunt, max_cq, retry, worked=()):
        self.own, self.grid = own, grid[:4]
        self.auto_cq, self.hunt = auto_cq, hunt
        self.max_cq, self.retry = max_cq, retry
        self.worked, self.tried = set(worked), set()
        self.queue = {}
        self.queued = set()
        self.retries = 0
        self.last_rx_tone = None
        self.message = ""
        self.peer = ""
        self.peer_grid = self.sent = self.received = ""
        self.rx_tone = None
        self.attempts = self.cq_attempts = self.count = 0
        self.last_tx = 0
        self.started = 0
        self.chat = []

    def observe(self, rows, slot):
        fresh = [row for row in rows if slot-120 <= row["slot"] < slot and (slot-row["slot"]) % 30 == 15]
        for call, row in list(self.queue.items()):
            if row["slot"] < slot-120:
                del self.queue[call]
        for row in fresh:
            words = row["text"].replace("<","").replace(">","").split()
            if len(words)==3 and words[0]==self.own and CALL.fullmatch(words[1]) and words[1] not in self.tried and words[1]!=self.peer and (GRID.fullmatch(words[2]) or REPORT.fullmatch(words[2])):
                self.queue[words[1]]=row
                self.queued.add(words[1])
        return fresh

    def choose(self, rows):
        if self.queue:
            call, row = min(self.queue.items(), key=lambda pair: pair[1]["slot"])
            self.queue.pop(call)
            words=row["text"].split()
            tail=words[-1]
            self.peer=call
            self.peer_grid=tail if GRID.fullmatch(tail) else ""
            self.received=tail.removeprefix("R") if REPORT.fullmatch(tail) else ""
            self.rx_tone=row["tone"]
            self.chat.append(dict(utc=slot_utc(row["slot"]),direction="RX",message=row["text"],tone=row["tone"]))
            self.message=f"{call} {self.own} {'R' if self.received else ''}{int(row['snr']):+03d}"
            return
        if self.hunt:
            eligible=[]
            for row in rows:
                words=row["text"].split()
                if len(words)>=3 and words[0]=="CQ" and CALL.fullmatch(words[-2]) and GRID.fullmatch(words[-1]) and words[-2] not in self.worked|self.tried|{self.own}:
                    eligible.append(row)
            if eligible:
                row=max(eligible,key=lambda x:int(x["snr"]))
                self.peer,self.peer_grid=row["text"].split()[-2:]
                self.rx_tone=row["tone"]
                self.chat.append(dict(utc=slot_utc(row["slot"]),direction="RX",message=row["text"],tone=row["tone"]))
                self.message=f"{self.peer} {self.own} {self.grid}"
                return
        if self.auto_cq and self.cq_attempts<self.max_cq:
            self.message=f"CQ {self.own} {self.grid}"
        else:
            self.message=""

    def finish(self):
        record=None
        if self.peer and self.sent and self.received:
            record=dict(call=self.peer,grid=self.peer_grid,sent=self.sent,received=self.received,
                        start=dt.datetime.fromtimestamp(self.started,dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"))
            self.count+=1
            self.worked.add(self.peer)
        self.tried.add(self.peer)
        self.peer=self.peer_grid=self.sent=self.received=self.message=""
        self.rx_tone=None
        self.attempts=self.cq_attempts=0
        self.started=0
        return record

    def next(self, rows, slot):
        fresh=self.observe(rows,slot)
        record=None
        if self.message.startswith("CQ "):
            self.message=""
        elif self.peer and self.message:
            for row in sorted(fresh,key=lambda r:r["slot"],reverse=True):
                words=row["text"].replace("<","").replace(">","").split()
                if row["slot"]<=self.last_tx or len(words)!=3 or words[:2]!=[self.own,self.peer]:
                    continue
                reply=next_qso_message(self.message,(row["snr"],None,None," ".join(words)))
                if reply is None:
                    continue
                tail=words[-1]
                if REPORT.fullmatch(tail):self.received=tail.removeprefix("R")
                elif GRID.fullmatch(tail) and tail!="RR73":self.peer_grid=tail
                self.rx_tone=row["tone"]
                self.chat.append(dict(utc=slot_utc(row["slot"]),direction="RX",message=row["text"],tone=row["tone"]))
                self.attempts=0
                if reply:
                    self.message=reply
                else:
                    record=self.finish()
                break
            if self.attempts>=self.retry:
                self.tried.add(self.peer)
                self.peer=self.peer_grid=self.sent=self.received=self.message=""
                self.started=0
                self.attempts=0
                self.rx_tone=None
        if not self.message:
            self.choose(fresh)
        return self.message,record

    def sent_message(self, slot, tone):
        self.last_tx=slot
        self.chat.append(dict(utc=slot_utc(slot),direction="TX",message=self.message,tone=tone))
        if self.attempts:
            self.retries+=1
        self.attempts+=1
        if self.message.startswith("CQ "):self.cq_attempts+=1
        else:
            if self.attempts==1 and not self.sent and not self.received:self.started=slot
            if not self.started:self.started=slot
            tail=self.message.split()[-1]
            if REPORT.fullmatch(tail):self.sent=tail.removeprefix("R")
            if tail=="73":return self.finish()
        return None

    def state(self):
        received = next((r["tone"] for r in reversed(self.chat) if r["direction"]=="RX"), None)
        if received is not None:self.last_rx_tone=received
        return dict(message=self.message,peer=self.peer,rxTone=self.rx_tone,lastRxTone=self.last_rx_tone,attempts=self.attempts,
                    queued=sorted(self.queued),retries=self.retries,
                    cqAttempts=self.cq_attempts,queue=list(self.queue),count=self.count,chat=self.chat[-40:])


def qrz_request(key, record):
    return urlencode(dict(KEY=key,ACTION="INSERT",ADIF=record)).encode()


class Controller:
    def __init__(self, station):
        self.station=station
        self.transport=station.transmitter
        self.rows=[]
        self.settings=dict(autoCQ=True,hunt=False,maxCQ=10,retry=3,tone=1500,parity="even")
        self.key_path=station.adif_file.with_name("qrz-logbook.key")
        self.receipts=station.adif_file.with_name("qrz-uploaded.json")
        self.upload_lock=threading.Lock()
        self.plan=None
        self.simulation=False

    def observe(self, slot, hz, snr, tone, message):
        self.rows.append(dict(slot=slot,hz=hz,snr=int(snr),tone=int(tone),text=message))
        self.rows=self.rows[-512:]

    def publish(self, status, plan, slot=None):
        data=plan.state()
        data.update(status=status,nextSlot=slot_utc(slot) if slot else None,simulation=self.simulation,settings=self.settings.copy())
        self.station.update(ft8Automation=data)
        if not self.simulation:
            self.station.update(ft8Tx=status,ft8TxNextSlot=data["nextSlot"],ft8TxTone=self.settings["tone"] if slot else None)

    def options(self, data):
        options={**self.settings,**{k:data[k] for k in self.settings if k in data}}
        if any(type(options[k]) is not bool for k in ("autoCQ","hunt")):
            raise ValueError("Opzioni FT8 non valide")
        if type(options["retry"]) is not int or not 1<=options["retry"]<=20 or type(options["maxCQ"]) is not int or not 1<=options["maxCQ"]<=50:
            raise ValueError("Limiti FT8 non validi")
        if options["parity"] not in ("even","odd"):
            raise ValueError("Turno FT8 non valido")
        validate_tone(options["tone"],self.station.state.get("ft8TxPassband") or (300,2700))
        return options

    def start(self,data,simulation=False):
        station=self.station
        options=self.options(data)
        own=station.state.get("callsign","")
        grid=station.locator
        if not CALL.fullmatch(own) or not GRID.fullmatch(grid[:4]):
            raise ValueError("Configura nominativo e locator")
        hz=station.state.get("hz") if station.ft8 or not simulation else 14074000
        if not simulation and (self.upload_lock.locked() or not self.transport.enabled or not station.ft8 or station.state.get("mode")!="PKTUSB" or station.state.get("rfHz") is not None or not 1800000<=hz<=29700000 or station.state.get("transmitting")):
            raise ValueError("Abilita FT8 RF in RX su una frequenza HF valida")
        if simulation and self.transport.enabled:
            raise ValueError("Disabilita RF prima della simulazione")
        with self.transport.control:
            if not self.transport.lock.acquire(blocking=False):
                raise ValueError("Sequenza già in corso")
            self.transport.cancel.clear()
            self.settings=options
            self.simulation=simulation
            worked=minilog.worked_today(station.ft8_log_contents(),dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d"),hz,adif.BANDS)
            self.plan=Plan(own,grid,options["autoCQ"],options["hunt"],options["maxCQ"],options["retry"],() if simulation else worked)
            slot=(int(time.time()+4)//15+1)*15
            if (slot//15)%2!=(options["parity"]=="odd"):slot+=15
            self.publish("Simulazione" if simulation else "In attesa dello slot",self.plan,slot)
            if simulation:
                threading.Thread(target=self.simulate_locked,args=(self.plan,slot,hz),daemon=True).start()
                return
            threading.Thread(target=self.run,args=(self.plan,hz,slot),daemon=True).start()

    def save(self,record,hz,simulation):
        record["hz"]=hz
        station=self.station
        row=adif.qso_record(record,station.state["callsign"],station.locator)
        path=station.adif_file.with_name("ic7300-ft8-automation-simulation.adi") if simulation else station.adif_file
        with station.lock:
            existing=path.read_bytes() if path.exists() else adif.HEADER
            if row not in existing:
                path.parent.mkdir(parents=True,exist_ok=True)
                tmp=path.with_suffix(".auto.tmp")
                tmp.write_bytes(existing+row)
                tmp.replace(path)

    def simulate_locked(self,plan,slot,hz):
        try:
            self.simulate(plan,slot,hz)
        except (OSError,ValueError) as error:
            self.publish(str(error),plan)
        finally:
            self.transport.lock.release()

    def simulate(self,plan,slot,hz):
        own=plan.own
        def row(at,text,snr,tone):
            return dict(slot=at,text=text,snr=snr,tone=tone,hz=hz)
        rows=[row(slot-15,"CQ G4ABC IO91",12,1100),row(slot-15,"CQ K1ABC FN42",3,1800)]
        if not plan.hunt:
            rows=[]
        for _ in range(24):
            if self.transport.cancel.is_set():break
            text,record=plan.next(rows,slot)
            if record:self.save(record,hz,True)
            if not text:break
            encode(text,self.settings["tone"])
            record=plan.sent_message(slot,self.settings["tone"])
            if record:self.save(record,hz,True)
            rows=[]
            if text.startswith("CQ ") and not plan.count:
                rows.append(row(slot+15,f"{own} G4ABC IO91",12,1100))
            elif plan.peer:
                tail=text.split()[-1]
                if tail=="RR73":reply="73" if plan.attempts>1 else None
                elif GRID.fullmatch(tail): reply="-08"
                elif tail.startswith("R") and REPORT.fullmatch(tail):reply="RR73"
                elif REPORT.fullmatch(tail):reply="R-08"
                else:reply=None
                if reply: rows.append(row(slot+15,f"{own} {plan.peer} {reply}",12,1100))
                if plan.peer=="G4ABC":rows.append(row(slot+15,f"{own} K1ABC FN42",3,1800))
            slot+=30
        self.publish("Simulazione annullata" if self.transport.cancel.is_set() else "Simulazione conclusa · log di prova",plan)
        self.station.update(ft8AutoQrz=self.qrz("qrz-test"))

    def run(self,plan,hz,slot):
        station=self.station
        deadline=time.monotonic()+1800
        try:
            while not self.transport.cancel.is_set() and time.monotonic()<deadline:
                if self.transport.cancel.wait(max(0,slot-time.time()-3)):break
                with station.lock:
                    rows=[r.copy() for r in self.rows if r["hz"]==hz]
                    valid=station.ft8 and station.state["hz"]==hz and station.state["mode"]=="PKTUSB"
                if not valid or not self.transport.enabled or not station.ntp_status():
                    raise ValueError("Modo, frequenza, TX RF o UTC cambiato")
                if plan.last_tx and slot-plan.last_tx == 30:
                    with station.lock:
                        decoded = (plan.last_tx+15,hz) in station.ft8_rx_completed
                    if not decoded:
                        slot += 30
                        self.publish("Attesa decodifica RX",plan,slot)
                        continue
                text,record=plan.next(rows,slot)
                if record:self.save(record,hz,False)
                if not text:break
                tone=self.transport.tone or self.settings["tone"]
                self.transport.tone=tone
                validate_tone(tone,station.state.get("ft8TxPassband"))
                wav=encode(text,tone)
                self.publish("TX WAIT",plan,slot)
                if not station.serial.acquire(timeout=1):raise ValueError("CI-V occupato")
                try:
                    self.transport.tone_locked=True
                    ok=self.transport.transmit(wav,hz,slot,ft8_tone=tone)
                finally:
                    self.transport.tone_locked=False
                    station.serial.release()
                if not ok or self.transport.cancel.is_set():break
                station.record_completed_tx(slot,hz,text,tone)
                record=plan.sent_message(slot,tone)
                if record:self.save(record,hz,False)
                slot+=30
                self.publish("Attesa risposta",plan,slot)
            self.publish("Sequenza conclusa" if not self.transport.cancel.is_set() else "Annullata",plan)
        except (OSError,ValueError) as error:
            self.publish(str(error),plan)
        finally:
            self.transport.tone=None
            station.update(ft8TxNextSlot=None,ft8TxTone=None)
            self.transport.lock.release()

    def qrz_status(self):
        configured=self.key_path.is_file()
        return dict(configured=configured,busy=self.upload_lock.locked(),
                    verified=bool(getattr(self,"qrz_verified",False)),
                    checked=bool(getattr(self,"qrz_checked",False)),
                    message=getattr(self,"qrz_message","Chiave salvata · da verificare" if configured else "Chiave non configurata"),
                    count=sum(1 for _ in minilog.read_records(self.station.ft8_log_contents())))

    def verify_qrz(self):
        try:
            key=self.key_path.read_text().strip()
            body=urlencode(dict(KEY=key,ACTION="STATUS")).encode()
            request=Request("https://logbook.qrz.com/api",body,{"User-Agent":self.station.state.get("callsign","")+" IC7300-DYE/1.0","Content-Type":"application/x-www-form-urlencoded"})
            with urlopen(request,timeout=12) as response:
                result=parse_qs(response.read(65536).decode())
            self.qrz_verified=result.get("RESULT")==["OK"]
            self.qrz_message="QRZ connesso · chiave accettata" if self.qrz_verified else "QRZ: chiave o abbonamento rifiutato"
        except HTTPError as error:
            self.qrz_verified=False
            fields=parse_qs(error.read(65536).decode(errors="replace"))
            reason=" ".join(fields.get("REASON",[])+fields.get("EXTENDED",[])).lower()
            if "subscription" in reason or "subscriber" in reason:
                self.qrz_message="QRZ raggiungibile · abbonamento API richiesto"
            elif error.code in (401,403):
                self.qrz_message="QRZ raggiungibile · chiave o accesso rifiutato"
            else:self.qrz_message=f"QRZ · errore HTTP {error.code}"
        except (ValueError,OSError):
            self.qrz_verified=False
            self.qrz_message="QRZ non raggiungibile · verifica connessione"
        finally:
            self.qrz_checked=True
            self.upload_lock.release()

    def qrz(self,action,key=""):
        if action=="qrz-key":
            if self.upload_lock.locked():raise ValueError("Operazione QRZ in corso")
            if not isinstance(key,str) or not re.fullmatch(r"[A-Za-z0-9-]{8,80}",key):
                raise ValueError("Chiave QRZ non valida")
            self.key_path.parent.mkdir(parents=True,exist_ok=True)
            tmp=self.key_path.with_suffix(".tmp")
            fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
            with os.fdopen(fd,"w") as file:file.write(key)
            os.replace(tmp,self.key_path)
            self.qrz_verified=False
            self.qrz_checked=False
            self.qrz_message="Chiave salvata · da verificare"
            return self.qrz_message
        if action=="qrz-test":
            body=qrz_request("TEST-KEY-0000","<MODE:3>FT8 <CALL:5>G4ABC <EOR>")
            assert parse_qs(body.decode())["ACTION"]==["INSERT"]
            return "Richiesta QRZ simulata · nessun invio"
        if action=="qrz-verify":
            if not self.key_path.exists():raise ValueError("Configura la chiave API QRZ")
            if not self.upload_lock.acquire(blocking=False):raise ValueError("Operazione QRZ in corso")
            self.qrz_message="Verifica collegamento QRZ…"
            self.qrz_checked=False
            self.qrz_verified=False
            threading.Thread(target=self.verify_qrz,daemon=True).start()
            return self.qrz_message
        if self.transport.lock.locked():raise ValueError("Attendi la fine della sequenza TX")
        if not self.key_path.exists():raise ValueError("Configura la chiave API QRZ")
        if not self.upload_lock.acquire(blocking=False):raise ValueError("Upload già in corso")
        self.qrz_message="Upload QRZ avviato"
        threading.Thread(target=self.upload,daemon=True).start()
        return self.qrz_message

    def upload(self):
        try:
            key=self.key_path.read_text().strip()
            done=set(json.loads(self.receipts.read_text())) if self.receipts.exists() else set()
            records=re.findall(rb"(?is)(<QSO_DATE:.*?<EOR>)",self.station.ft8_log_contents())
            sent=0
            for record in records:
                digest=hashlib.sha256(record).hexdigest()
                if digest in done:continue
                request=Request("https://logbook.qrz.com/api",qrz_request(key,record.decode("ascii")),{"User-Agent":self.station.state.get("callsign","")+" IC7300-DYE/1.0","Content-Type":"application/x-www-form-urlencoded"})
                with urlopen(request,timeout=12) as response:
                    result=parse_qs(response.read(65536).decode())
                if result.get("RESULT")!=["OK"]:raise ValueError("QRZ ha rifiutato il record")
                done.add(digest);sent+=1
                tmp=self.receipts.with_suffix(".tmp")
                tmp.write_text(json.dumps(sorted(done)));tmp.replace(self.receipts)
            self.qrz_message=f"QRZ: {sent} QSO caricati"
            self.station.update(ft8AutoQrz=self.qrz_message)
        except (ValueError,OSError):
            self.qrz_message="Upload QRZ interrotto: verifica chiave e servizio"
            self.station.update(ft8AutoQrz=self.qrz_message)
        finally:
            self.upload_lock.release()
