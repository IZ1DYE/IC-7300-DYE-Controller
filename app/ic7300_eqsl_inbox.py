"""Read-only eQSL inbox and on-demand card retrieval."""
import hashlib, html, io, re, time, urllib.parse, urllib.request
from html.parser import HTMLParser
from PIL import Image
from ic7300_minilog import read_records
from ic7300_eqsl import key, request, BASE

class Links(HTMLParser):
    def __init__(self):
        super().__init__();self.links=[];self.images=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=="a" and attrs.get("href"):self.links.append(attrs["href"])
        if tag=="img" and attrs.get("src"):self.images.append(attrs["src"])

def download(url,limit):
    url=urllib.parse.urljoin(BASE,url)
    parsed=urllib.parse.urlsplit(url)
    if parsed.scheme!="https" or parsed.hostname not in ("www.eqsl.cc","eqsl.cc"):
        raise ValueError("Indirizzo eQSL non valido")
    with urllib.request.urlopen(url,timeout=20) as response:
        final=urllib.parse.urlsplit(response.geturl())
        if final.scheme!="https" or final.hostname not in ("www.eqsl.cc","eqsl.cc"):raise ValueError("Destinazione eQSL non valida")
        data=response.read(limit+1)
        if len(data)>limit:raise ValueError("File eQSL troppo grande")
        return data

def auth(config):
    d={"Username":config["call"],"Password":config["password"]}
    if config.get("qth"):d["QTHNickname"]=config["qth"]
    return d

def post(path,fields):
    return request(path,urllib.parse.urlencode(fields).encode(),"application/x-www-form-urlencoded")

class Inbox:
    def __init__(self,service):
        self.service=service;self.last_card=0;self.message="Inbox da sincronizzare"
        self.path=service.path.with_name("eqsl-inbox.adi")
        self.cards=service.path.with_name("eqsl-cards")
        if self.path.exists():self.message=f"Inbox salvata: {len(self.rows())} QSL"
    def rows(self):
        try:return list(read_records(self.path.read_bytes()))
        except OSError:return []
    def sync(self):
        with self.service.lock:
            if not self.service.verified:raise ValueError("Verificare account eQSL")
            page=post("DownloadInBox.cfm",auth(self.service.config))
            if "Your ADIF log file has been built" not in page:
                if re.search(r"no (?:records|qsos|eQsls)|zero records",page,re.I):
                    data=b"<EOH>"
                else:raise ValueError("Inbox eQSL non confermata")
            else:
                parser=Links();parser.feed(page)
                url=next((x for x in parser.links if re.search(r"\.adi(?:\?|$)",x,re.I)),None)
                if not url:raise ValueError("File Inbox assente")
                data=download(url,16000000)
                if b"<EOH>" not in data.upper():raise ValueError("ADIF Inbox non valido")
            temp=self.path.with_suffix(".tmp");temp.write_bytes(data);temp.replace(self.path)
            self.message=f"Inbox sincronizzata: {len(self.rows())} QSL"
            return self.status()
    def status(self):
        return {"message":self.message,"rows":list(reversed(self.rows()))}
    def card_id(self,r):
        return hashlib.sha256(key(r).encode()).hexdigest()[:24]
    def card(self,identifier):
        r=next((r for r in self.rows() if self.card_id(r)==identifier),None)
        if not r:raise ValueError("Cartolina non trovata")
        path=self.cards/(identifier+".png")
        if path.exists():return path.read_bytes()
        with self.service.lock:
            if path.exists():return path.read_bytes()
            if not self.service.verified:raise ValueError("Verificare account eQSL")
            if time.monotonic()-self.last_card<12:raise ValueError("Attendere 12 secondi fra cartoline")
            self.last_card=time.monotonic()
            date=r["QSO_DATE"];utc=r["TIME_ON"]
            fields=auth(self.service.config)|{"CallsignFrom":r["CALL"],"QSOYear":date[:4],"QSOMonth":date[4:6],"QSODay":date[6:8],"QSOHour":utc[:2],"QSOMinute":utc[2:4],"QSOBand":r["BAND"],"QSOMode":r["MODE"]}
            page=post("GeteQSL.cfm",fields)
            if "Error:" in page:raise ValueError("Cartolina eQSL non disponibile")
            parser=Links();parser.feed(page)
            url=next((x for x in parser.images if re.search(r"\.jpe?g(?:\?|$)|\.png(?:\?|$)",x,re.I)),None)
            if not url:raise ValueError("Immagine eQSL assente")
            data=download(url,5000000)
            with Image.open(io.BytesIO(data)) as img:
                img.thumbnail((1600,1200));out=io.BytesIO();img.convert("RGB").save(out,"PNG")
            self.cards.mkdir(mode=0o700,exist_ok=True)
            data=out.getvalue();path.write_bytes(data);return data
    def records(self):
        return [dict(r,id=self.card_id(r)) for r in reversed(self.rows())]
    def state(self,r):
        incoming={key(x) for x in self.rows()}
        sent=key(r) in self.service.sent
        received=key(r) in incoming
        return "Confermata" if received and sent else "Ricevuta" if received else "Inviata" if sent else "Da inviare"
