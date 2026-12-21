import threading
import time
import statistics
import json
from pathlib import Path
LAST=Path.home()/".config/ic7300-web/swr-last.json"

ANTENNA_HZ = (7045000,7057000,7063000,7085000,7096000,7105000,7117000,7127000,7137000,7147000,7157000,7177000,7187000,7197000)
LOAD_HZ = tuple(range(7005000,7200000,10000))
SIX_ANTENNA_HZ=(50525000,50600000,50780000,50860000,50940000,51050000,51150000,51650000,51730000,51770000)
SIX_LOAD_HZ=tuple(range(50050000,52000000,100000))
PTT = bytes.fromhex("1c00")
TUNER = bytes.fromhex("1c01")
MODE = bytes.fromhex("2600")
FREQ = bytes.fromhex("2500")

def snapshot(station):
    active=station.state.get("swrScan")
    if active:return active
    try:return json.loads(LAST.read_text())
    except (OSError,ValueError):return {"running":False,"simulated":False,"band":"40m","points":[],"status":"Pronto"}

def request(station,data):
    action=data["action"]
    if action=="swr-status":return snapshot(station)
    if action=="swr-cancel":
        event=getattr(station,"swr_cancel",None)
        if event:event.set()
        return snapshot(station)
    if data.get("confirmed") is not True or data.get("band") not in ("40m","6m") or data.get("load") not in ("antenna","dummy"):
        raise ValueError("Confermare scansione RF 40/6 m e tipo di carico")
    if not station.transmitter.lock.acquire(blocking=False):
        raise ValueError("Trasmissione digitale in corso")
    with station.lock:
        if station.state.get("transmitting") is not False or station.msk_tx.running or station.state.get("js8TxBusy") or station.state.get("antennaMeasuring") or station.state.get("antennaComparing") or station.trv is not None or station.state.get("radioToolsVfo")=="MEM":
            station.transmitter.lock.release()
            raise ValueError("Disponibile in RX, VFO, senza altre operazioni")
        station.swr_cancel=threading.Event()
        result={"running":True,"simulated":False,"band":data["band"],"points":[],"samples":[],"skipped":[],"status":"Preparazione scansione","rx":None,"powerSetting":0}
        station.state["swrScan"]=result
        station.state["antennaMeasuring"]=True
    threading.Thread(target=run,args=(station,data["load"],data["band"]),daemon=True).start()
    return result

def run(station,load,band="40m"):
    result=dict(snapshot(station)); points=[]; samples=[]; skipped=[]
    def publish(**fields):
        result.update(fields,points=list(points),samples=list(samples),skipped=list(skipped))
        station.update(swrScan=result.copy())
    finish="Completata"; rx=False; original=None; restore_errors=[]
    try:
        with station.serial,station.civ_link() as link:
            q=lambda cmd:station.civ_request(link,cmd,timeout=.35)
            w=lambda cmd,val:station.civ_request(link,cmd,val,timeout=.35)
            def release():
                for _ in range(3):
                    try:
                        w(PTT,b"\x00")
                        if q(PTT)==b"\x00":
                            station.update(transmitting=False)
                            return
                    except (OSError,ValueError):pass
                raise ValueError("PTT RX non confermato")
            if q(PTT)!=b"\x00" or q(bytes.fromhex("0f"))!=b"\x00":
                raise ValueError("Richiesti RX e Split disattivato")
            hz=station.civ_frequency(link)
            mode=q(MODE)
            power=station.read_rf_power(link)
            tuner=q(TUNER)
            if len(mode)!=3 or tuner not in (b"\x00",b"\x01"):
                raise ValueError("Stato iniziale incompleto")
            original=(hz,mode,power,tuner)
            try:
                if tuner!=b"\x00":w(TUNER,b"\x00")
                if q(TUNER)!=b"\x00":raise ValueError("Tuner non disinserito")
                station.update(antennaOn=False)
                carrier=bytes.fromhex("040001")
                w(MODE,carrier)
                if q(MODE)!=carrier:raise ValueError("RTTY non confermato")
                station.write_rf_power(link,0)
                targets=(SIX_ANTENNA_HZ if load=="antenna" else SIX_LOAD_HZ) if band=="6m" else (ANTENNA_HZ if load=="antenna" else LOAD_HZ)
                for target in targets:
                    if station.swr_cancel.is_set():finish="Annullata";break
                    if q(PTT)!=b"\x00":raise ValueError("PTT non in RX")
                    w(FREQ,bytes.fromhex(f"{target:010d}")[::-1])
                    if station.civ_frequency(link)!=target:raise ValueError("Frequenza non confermata")
                    if q(TUNER)!=b"\x00":raise ValueError("Tuner reinserito")
                    publish(status=f"Ascolto {target/1e6:.3f} MHz",currentHz=target)
                    time.sleep(.25)
                    if load=="antenna":
                        levels=[]
                        for _ in range(3):
                            raw=q(bytes.fromhex("1502"))
                            if len(raw)!=2 or not raw.hex().isdecimal():raise ValueError("S-meter non disponibile")
                            levels.append(int(raw.hex()));time.sleep(.12)
                        if max(levels)>35:
                            skipped.append({"hz":target,"reason":"Segnale presente","sMeter":max(levels)})
                            publish();continue
                    if station.swr_cancel.is_set():finish="Annullata";break
                    readings=[]; high=False
                    try:
                        if station.read_rf_power(link)!=0:raise ValueError("Potenza minima non confermata")
                        w(PTT,b"\x01")
                        if q(PTT)==b"\x01":station.update(transmitting=True)
                        deadline=time.monotonic()+1.0
                        while time.monotonic()<deadline and not station.swr_cancel.is_set():
                            if q(PTT)!=b"\x01":break
                            po=q(bytes.fromhex("1511")); raw=q(bytes.fromhex("1512"))
                            if len(po)==2 and po.hex().isdecimal() and 0<int(po.hex())<=255 and station.tuner_swr(raw) is not None:
                                level=int(raw.hex())
                                readings.append((level,int(po.hex())))
                                if level>120:high=True;break
                                if len(readings)>=3:break
                            time.sleep(.04)
                    finally:
                        release()
                    if not readings:
                        if station.swr_cancel.is_set():finish="Annullata";break
                        raise ValueError("Nessuna lettura SWR valida al minimo RF")
                    level=round(statistics.median(r[0] for r in readings))
                    if high:level=max(r[0] for r in readings)
                    raw=bytes.fromhex(f"{level:04d}")
                    value=station.tuner_swr(raw)
                    estimate=3.0 if value.startswith(">") else float(value.split(":")[0].replace(",","."))
                    points.append([target/1e6,estimate])
                    samples.append({"hz":target,"swr":value,"raw":level,"po":round(statistics.median(r[1] for r in readings)),"overRange":high})
                    publish(status=f"{target/1e6:.3f} MHz · {value}")
                    if high:finish="Arresto: SWR superiore a 3:1";break
                    time.sleep(.15)
            finally:
                release();rx=True
                if original:
                    for command,value,label in ((FREQ,bytes.fromhex(f"{hz:010d}")[::-1],"frequenza"),(MODE,mode,"modo")):
                        try:w(command,value)
                        except (OSError,ValueError) as e:restore_errors.append(f"{label}: {e}")
                    try:
                        station.write_rf_power(link,power)
                        if station.civ_frequency(link)!=hz or q(MODE)!=mode:restore_errors.append("frequenza/modo non confermati")
                        if q(PTT)!=b"\x00":rx=False
                        if q(TUNER)!=b"\x00":w(TUNER,b"\x00")
                        station.update(antennaOn=q(TUNER)==b"\x01")
                    except (OSError,ValueError) as e:restore_errors.append(str(e))
    except (OSError,ValueError) as e:
        finish=str(e)
    finally:
        if restore_errors:finish+=" · Ripristino: "+", ".join(restore_errors)
        low=bool(samples) and max(p["po"] for p in samples)<=2
        quality="Indicativa · potenza minima, Po molto basso" if low else "Indicativa · minimo RF (manuale Icom circa 30 W)"
        publish(running=False,status=finish,rx=rx,currentHz=None,quality=quality,lowPowerUncertain=low)
        try:
            LAST.parent.mkdir(parents=True,exist_ok=True)
            tmp=LAST.with_suffix(".tmp");tmp.write_text(json.dumps(result));tmp.replace(LAST)
            archive=LAST.with_name(f"swr-{band}.json");archive.write_text(json.dumps(result))
        except OSError as error:print(f"Salvataggio SWR: {error}",flush=True)
        station.update(antennaMeasuring=False,transmitting=False if rx else station.state.get("transmitting"))
        station.transmitter.lock.release()
        print("SWR scan",result,flush=True)
