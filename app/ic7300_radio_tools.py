import math
import ic7300_swr_scan

MODES={0:"LSB",1:"USB",2:"AM",3:"CW",4:"RTTY",5:"FM",7:"CW-R",8:"RTTY-R"}
BANDS={"160m":(1.81,2.0),"80m":(3.5,3.8),"60m":(5.3515,5.3665),"40m":(7,7.2),"30m":(10.1,10.15),"20m":(14,14.35),"17m":(18.068,18.168),"15m":(21,21.45),"12m":(24.89,24.99),"10m":(28,29.7),"8m":(40,40.7),"6m":(50,52),"4m":(70,70.5)}
def bcd(hz):
    if not 30000<=hz<=74800000: raise ValueError("Frequenza fuori intervallo")
    return bytes.fromhex(f"{hz:010d}")[::-1]
def channel(n):
    if not 1<=n<=99: raise ValueError("Canale 01–99")
    return bytes.fromhex(f"{n:04d}")
def plot(band):
    lo,hi=BANDS[band]
    return {"band":band,"simulated":True,"points":[[round(lo+(hi-lo)*i/40,6),round(1.12+2.5*((i-19)/22)**2+0.12*math.sin(i*.65)**2,2)] for i in range(41)]}

def execute(station,data):
    action=data.get("action","read")
    if action=="swr": return plot(data.get("band","40m"))
    if action in ("swr-start","swr-status","swr-cancel"):return ic7300_swr_scan.request(station,data)
    n=int(data.get("channel",1))
    with station.serial:
        if station.transmitter.lock.locked() or station.msk_tx.running or station.state.get("js8TxBusy") or station.state.get("antennaMeasuring") or station.trv is not None:
            raise ValueError("Disponibile in RX fuori da TRV")
        with station.civ_link() as link:
            q=lambda cmd: station.civ_request(link,bytes.fromhex(cmd))
            w=lambda cmd,val=b"": station.civ_request(link,bytes.fromhex(cmd),val)
            if q("1c00")!=b"\x00": raise ValueError("Radio in TX")
            def vf(which):
                raw=q("25 "+which)
                return int(raw[::-1].hex())
            def mem():
                addr=channel(n)
                raw=q("1a00"+addr.hex())
                if raw==b"\xff": return {"channel":n,"empty":True}
                if len(raw)!=39: raise ValueError(f"Memoria: risposta inattesa {len(raw)} byte")
                return {"channel":n,"empty":False,"hz":int(raw[1:6][::-1].hex()),"mode":MODES.get(raw[6],str(raw[6])),"name":raw[-10:].decode("ascii","replace").strip(),"raw":raw.hex()}
            if action=="select":
                w("07",bytes([0 if data["vfo"]=="A" else 1]))
                station.update(radioToolsVfo=data["vfo"])
            elif action=="frequency":
                w("25 "+("00" if data.get("selected",True) else "01"),bcd(int(data["hz"])))
            elif action=="split":
                w("0f",bytes([int(bool(data["on"]))]))
            elif action=="memory": return mem()
            elif action=="recall":
                entry=mem()
                if entry["empty"]: raise ValueError("Memoria vuota")
                w("08"); w("08",channel(n))
                actual=station.civ_frequency(link)
                if actual!=entry["hz"]:
                    raise ValueError(f"Richiamo M{n:02d}: radio {actual} Hz, memoria {entry['hz']} Hz")
                station.update(radioToolsVfo="MEM",radioToolsMemory=n)
                print(f"Memoria M{n:02d} richiamata via CI-V: {actual} Hz",flush=True)
            elif action=="save":
                previous=mem()
                if not previous["empty"] and not data.get("confirmed"): raise ValueError("Confermare sovrascrittura")
                hz=vf("00")
                mode=q("26 00")
                if len(mode)!=3: raise ValueError("Modo VFO non disponibile")
                block=bcd(hz)+bytes([mode[0],mode[2],mode[1]<<4])+bytes.fromhex("000885000885")
                name=str(data.get("name","")).encode("ascii")[:10].ljust(10,b" ")
                w("1a00",channel(n)+b"\x00"+block+block+name)
                return mem()
            elif action not in ("read",): raise ValueError("Azione non valida")
            selected=station.civ_frequency(link); other=vf("01"); split=q("0f")==b"\x01"
            station.publish_frequency(selected)
            result={"selected":selected,"other":other,"vfo":station.state.get("radioToolsVfo","?"),"split":split}
            if action=="recall":result.update(entry)
            return result
