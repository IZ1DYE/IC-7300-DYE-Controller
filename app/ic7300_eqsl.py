"""eQSL FT8 integration with explicit arming and isolated simulation."""
import json, os, re, threading, time, urllib.request, urllib.parse, uuid
from pathlib import Path
from ic7300_minilog import read_records

BASE = "https://www.eqsl.cc/qslcard/"
def key(r):
    return "|".join(r.get(k, "").upper()[:4] if k == "TIME_ON" else r.get(k, "").upper()
                    for k in ("CALL", "QSO_DATE", "TIME_ON", "BAND", "MODE"))

def payload(r, config):
    fields = dict(r)
    if config.get("qth"): fields["APP_EQSL_QTH_NICKNAME"] = config["qth"]
    if config.get("message"): fields["QSLMSG"] = config["message"]
    return ("<ADIF_VER:5>3.1.6<EOH>\n" + "".join(f"<{k}:{len(v)}>{v}" for k,v in fields.items() if v)
            + "<EOR>\n").encode("ascii")

def request(path, data, kind):
    req = urllib.request.Request(BASE+path, data=data, headers={"Content-Type":kind})
    with urllib.request.urlopen(req, timeout=15) as response:
        return response.read(500000).decode("utf-8","replace")

def upload(r,c):
    boundary=uuid.uuid4().hex
    parts=[]
    for name,value in (("EQSL_USER",c["call"]),("EQSL_PSWD",c["password"])):
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="Filename"; filename="qso.adi"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode()+payload(r,c)+f"\r\n--{boundary}--\r\n".encode())
    result=request("ImportADIF.cfm",b"".join(parts),"multipart/form-data; boundary="+boundary)
    return bool(re.search(r"1\s+out of\s+1\s+records?\s+added",re.sub("<[^>]+>"," ",result),re.I))

class Service:
    def __init__(self, path, log):
        self.path=Path(path);self.log=log;self.lock=threading.RLock()
        self.config={};self.sent=set();self.seen=set();self.ag=set();self.verified=False
        self.auto=False;self.status_text="Configurazione eQSL";self.simulation=False
        try:
            d=json.loads(self.path.read_text());self.config=d["config"];self.sent=set(d["sent"])
        except (OSError,ValueError,KeyError): pass
        self.seen={key(r) for r in read_records(self.log())}
    def save(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        tmp=self.path.with_suffix(".tmp")
        fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
        with os.fdopen(fd,"w") as f:json.dump({"config":self.config,"sent":sorted(self.sent)},f)
        os.replace(tmp,self.path)
    def status(self):
        return dict(call=self.config.get("call",""),qth=self.config.get("qth",""),configured=bool(self.config.get("password")),verified=self.verified,auto=self.auto,message=self.status_text,sent=len(self.sent),ag=len(self.ag),simulation=self.simulation)
    def action(self,d):
        with self.lock:
            a=d.get("action")
            if a=="save":
                c={k:str(d.get(k,"")).strip() for k in ("call","password","qth","message")}
                if not 1 <= len(c["call"]) <= 80 or not c["password"]:raise ValueError("Username e password richiesti")
                if any(not v.isascii() or "\r" in v or "\n" in v for v in c.values()):raise ValueError("Usare caratteri ASCII")
                self.config=c;self.verified=False;self.auto=False;self.save();self.status_text="Account salvato"
            elif a=="verify":
                if not self.config.get("password"):raise ValueError("Configurare account")
                fields={"Username":self.config["call"],"Password":self.config["password"]}
                if self.config.get("qth"):fields["QTHNickname"]=self.config["qth"]
                data=urllib.parse.urlencode(fields).encode()
                self.verified=False
                self.status_text="eQSL non raggiungibile"
                for attempt in range(2):
                    try:
                        result=request("DisplayLastUploadDate.cfm",data,"application/x-www-form-urlencoded")
                        plain=re.sub(r"<[^>]+>"," ",result).strip()
                        if re.search(r"Error:|No match|invalid password|incorrect password",plain,re.I):
                            self.status_text="eQSL: credenziali o QTH nickname rifiutati"
                        elif re.fullmatch(r"Last upload date/time unknown",plain,re.I):
                            self.verified=True
                            self.status_text="Account verificato · nessun invio precedente rilevato"
                        elif re.search(r"\d{1,2}[-/]\w{3,9}[-/]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4}",plain):
                            self.verified=True
                            self.status_text="Account verificato"
                        else:
                            self.status_text="Risposta eQSL non riconosciuta"
                        break
                    except (OSError,TimeoutError,urllib.error.URLError):
                        self.status_text="Timeout o errore rete eQSL (2 tentativi)"
                if not self.verified:self.auto=False
            elif a=="auto":
                if d.get("enabled") is True and not self.verified:raise ValueError("Verificare account prima di attivare")
                self.seen={key(r) for r in read_records(self.log())};self.auto=d.get("enabled") is True
                self.status_text="Auto eQSL attivo" if self.auto else "Auto eQSL disattivato"
            elif a=="simulate":
                self.simulation=simulate();self.status_text="Simulazione account, FT8, duplicati e AG: OK"
            else:raise ValueError("Azione eQSL non valida")
            return self.status()
    def process(self, sender=upload):
        with self.lock:
            if not self.auto:return
            for r in read_records(self.log()):
                k=key(r)
                if r.get("MODE")!="FT8" or k in self.seen or k in self.sent:continue
                try:
                    if sender(r,self.config):
                        self.sent.add(k);self.save();self.status_text="eQSL inviata "+r["CALL"]
                    else:self.status_text="eQSL non confermata "+r["CALL"]
                except Exception:self.status_text="Errore comunicazione eQSL"
                self.seen.add(k)
    def refresh_ag(self):
        try:
            with urllib.request.urlopen(BASE+"DownloadedFiles/AGMemberList.txt",timeout=20) as r:
                body=r.read(8000000).decode("ascii","ignore")
            calls={v.strip().upper() for v in body.splitlines() if re.fullmatch(r"[A-Z0-9/]{3,13}",v.strip().upper())}
            if len(calls)>1000:self.ag=calls
        except Exception:pass
    def run(self):
        if self.config.get("password"):
            try:self.action({"action":"verify"})
            except Exception:pass
        last=0
        while True:
            if time.monotonic()-last>21600 or last==0:self.refresh_ag();last=time.monotonic()
            self.process();time.sleep(5)
    def known_calls(self,text,own=""):
        tokens = re.findall(r"(?<![A-Z0-9/])[A-Z0-9]+(?:/[A-Z0-9]+)*(?![A-Z0-9/])",str(text).upper())
        return sorted({v for v in tokens if v!=str(own).upper() and v in self.ag
                       and any(c.isdigit() for c in v) and any(c.isalpha() for c in v)})
    def text_calls(self,text,own=""):
        text=str(text).upper()
        words=re.findall(r"(?<![A-Z0-9/])[A-Z0-9]+(?:/[A-Z0-9]+)*(?![A-Z0-9/])",text)
        candidates=self.known_calls(text,own)
        return [call for call in candidates
                if (words.count(call)>=2 or any(a in ("CQ","DE") and b==call for a,b in zip(words,words[1:])))
                and not any(w.startswith(call) and w!=call and len(w)<=13 and words.count(w)>=2 for w in words)]
    def matches(self,messages):
        return sorted({v.strip("<>").upper() for row in messages for v in str(row[3]).split() if v.strip("<>").upper() in self.ag})

def simulate():
    import tempfile
    with tempfile.TemporaryDirectory() as folder:
        records=[];s=Service(Path(folder)/"test.json",lambda:b"".join(records))
        s.config={"call":"TEST1","password":"fake"};s.verified=True
        s.action({"action":"auto","enabled":True})
        row={"CALL":"TEST2","QSO_DATE":"20261218","TIME_ON":"120000","BAND":"20m","MODE":"FT8"}
        records.append(payload(row,{}));sent=[]
        def sender(r,c):sent.append(payload(r,c));return True
        s.process(sender);s.process(sender)
        assert len(sent)==1 and b"<CALL:5>TEST2" in sent[0]
        s.ag={"TEST2"};assert s.matches([[0,0,500,"CQ TEST2 JN45"]])==["TEST2"]
        return True
