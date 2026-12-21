"""Standard 72 ms MSK144 messages and alternating transmit periods."""
import datetime as dt
import ic7300_adif
import io
import re
import subprocess
import threading
import time
import wave
from collections import deque

from ic7300_ft8_tx import RATE, slot_utc

TONES = re.compile(r"^[01]{72}$", re.MULTILINE)
REPORT = re.compile(r"[+-]\d{2}")
GRID = re.compile(r"[A-R]{2}\d{2}")
CALL = re.compile(r"(?=[A-Z0-9/]{3,11}$)(?=.*\d)[A-Z0-9/]+")
TX_PRESETS = {28_145_000, 50_280_000}
TX_POWER_MAX = 63
MAX_ATTEMPTS = 3
WATCHDOG = 600


def encode(text, period):
    import numpy as np

    if type(period) is not int or period not in (15, 30):
        raise ValueError("Periodo MSK144 da 15 o 30 secondi.")
    if not isinstance(text, str) or not re.fullmatch(r"[A-Z0-9 /+<>-]{1,37}", text):
        raise ValueError("Messaggio MSK144 non valido.")
    result = subprocess.run(["msk144code", text], capture_output=True, text=True,
                            check=True, timeout=4)
    output = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", result.stdout)
    match = re.search(r"^\s*1\.\s+(.*?)\s{2,}(.*?)\s{2,}\d+\.\s", output, re.MULTILINE)
    symbols = "".join(TONES.findall(output.partition("Channel symbols")[2]))
    if match is None or match[1] != text or match[2] != text or len(symbols) != 144:
        raise ValueError("WSJT-X non ha confermato il messaggio MSK144 standard.")
    steps = np.repeat(np.fromiter((1 + int(symbol) for symbol in symbols), dtype=np.int64), 6)
    count = (period - 1) * RATE // len(steps) * len(steps)
    phase = np.empty(count, dtype=np.int64)
    phase[0] = 0
    np.cumsum(np.resize(steps, count - 1), out=phase[1:])
    pcm = 8192 * np.cos((phase % 12) * (2 * np.pi / 12))
    ramp = np.sin(np.linspace(0, np.pi / 2, 60)) ** 2
    pcm[:60] *= ramp
    pcm[-60:] *= ramp[::-1]
    audio = io.BytesIO()
    with wave.open(audio, "wb") as file:
        file.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        file.writeframes(np.rint(pcm).astype("<i2").tobytes())
    return audio.getvalue()


def messages(own, locator, other="", report=0):
    if not isinstance(own, str) or not CALL.fullmatch(own):
        raise ValueError("Imposta il nominativo della stazione.")
    if not isinstance(locator, str) or not GRID.fullmatch(locator[:4]):
        raise ValueError("Imposta il locator della stazione.")
    if not isinstance(other, str) or (other and (not CALL.fullmatch(other) or other == own)):
        raise ValueError("Nominativo del corrispondente non valido.")
    if type(report) is not int or not -50 <= report <= 49:
        raise ValueError("Rapporto MSK144 da -50 a +49 dB.")
    cq = f"CQ {own} {locator[:4]}"
    return [cq] + ([f"{other} {own} {tail}" for tail in
                    (locator[:4], f"{report:+03d}", f"R{report:+03d}", "RRR", "73")] if other else [])


def advance(sent, received, snr):
    """Match both calls, and advance only on a valid response for this step."""
    dest, own, last = (word.strip("<>") for word in sent.split())
    words = [word.strip("<>") for word in received.split()]
    if len(words) != 3 or words[0] != own or not CALL.fullmatch(words[1]):
        return None
    _, other, tail = words
    if other == own or (dest != "CQ" and dest != other):
        return None
    head = f"{other} {own}"
    signal = f"{max(-50, min(49, snr)):+03d}"
    report = REPORT.fullmatch(tail)
    ack = REPORT.fullmatch(tail[1:]) if tail.startswith("R") else None
    if dest == "CQ":
        if report:
            return f"{head} R{signal}"
        if tail != "RR73" and GRID.fullmatch(tail):
            return f"{head} {signal}"
    elif last in ("RRR", "RR73"):
        if tail == "73":
            return ""
    elif last != "73":
        if ack:
            return f"{head} RRR"
        if last.startswith("R") and tail in ("RRR", "RR73"):
            return f"{head} 73"
        if report and ((last != "RR73" and GRID.fullmatch(last)) or REPORT.fullmatch(last)):
            return f"{head} R{signal}"
    return None


def next_slot(now, period, parity):
    slot = (int(now + 4) // period + 1) * period
    return slot if (slot // period) % 2 == (parity == "odd") else slot + period


class Controller:
    def __init__(self, station):
        self.station = station
        self.transport = station.transmitter
        self.armed = False
        self.running = False
        self.events = deque(maxlen=256)
        self.conversation = []

    def arm(self, enabled):
        with self.transport.control:
            self.armed = enabled
            if not enabled and self.running:
                self.transport.cancel.set()

    def cancel(self):
        with self.transport.control:
            if self.running:
                self.transport.cancel.set()

    def receive(self, stamp, snr, message, token):
        # Caller holds the station lock. Keep RX timestamps independent of the UI slot.
        now = dt.datetime.now(dt.timezone.utc)
        delta = (stamp - now).total_seconds()
        if delta > 43200:
            stamp -= dt.timedelta(days=1)
        elif delta < -43200:
            stamp += dt.timedelta(days=1)
        self.events.append((stamp.timestamp(), int(snr), message, token))

    def eligible(self, hz, token):
        with self.station.lock:
            return (self.station.digital_mode == "MSK144" and
                    self.station.ft8_generation == token and
                    self.station.state["hz"] == hz and
                    self.station.state["mode"] == "PKTUSB" and self.station.trv is None)

    def start(self, hz, period, parity, text, retry, auto, simulation, call_first=True, max_attempts=3, watchdog=600, log_auto=True, fixture=False):
        if type(max_attempts) is not int or not 1 <= max_attempts <= 20 or type(watchdog) is not int or not 60 <= watchdog <= 1800:
            raise ValueError("Retry o watchdog MSK144 non valido.")
        if type(call_first) is not bool or type(log_auto) is not bool:
            raise ValueError("Opzioni MSK144 non valide.")
        if type(hz) is not int or parity not in ("even", "odd"):
            raise ValueError("Seleziona il turno UTC e verifica il VFO.")
        if fixture and (not simulation or not text.startswith("CQ ")):
            raise ValueError("La prova QSO richiede un CQ e la simulazione.")
        wav = encode(text, period)
        with self.transport.control:
            if not simulation and (not self.armed or hz not in TX_PRESETS):
                raise ValueError("Abilita TX RF e usa 28,145 o 50,280 MHz.")
            with self.station.lock:
                token = self.station.ft8_generation
                receiving = not self.station.state["transmitting"]
            if not receiving or not self.eligible(hz, token):
                raise ValueError("Seleziona MSK144 in USB-D e attendi RX.")
            if not self.transport.lock.acquire(blocking=False):
                raise ValueError("C’è già una sequenza TX in corso.")
            self.running = True
            self.conversation = []
            self.station.update(mskTxConversation=[], mskTxMaxAttempts=max_attempts)
            self.transport.cancel.clear()
            slot = next_slot(time.time(), period, parity)
            self.publish("In attesa dello slot UTC", text, slot, 0, simulation)
            threading.Thread(target=self.run, args=(hz, period, text, wav, retry, auto,
                                                   simulation, token, slot, call_first, max_attempts, watchdog, log_auto, fixture)).start()

    def publish(self, status, text, slot, attempts, simulation):
        self.station.update(mskTxStatus=status, mskTxMessage=text,
                            mskTxNextSlot=slot_utc(slot) if slot else None,
                            mskTxAttempts=attempts, mskTxSimulation=simulation)

    def response(self, text, start, end, token, call_first=True):
        with self.station.lock:
            events = list(self.events)
        for stamp, snr, message, generation in events:
            if generation == token and start <= stamp < end:
                if text.startswith("CQ ") and not call_first:
                    continue
                result = advance(text, message, snr)
                if result is not None:
                    return result, message, stamp, snr
        return None

    def run(self, hz, period, text, wav, retry, auto, simulation, token, slot, call_first=True, max_attempts=3, watchdog=600, log_auto=True, fixture=False):
        cancel = self.transport.cancel
        deadline = slot + watchdog
        started = slot
        sent_report = received_report = grid = ""
        completed = False
        attempts = 0
        status = "Sequenza terminata"
        try:
            while slot < deadline and not cancel.is_set():
                if cancel.wait(max(0, slot - time.time() - 3)):
                    break
                if not self.eligible(hz, token):
                    raise ValueError("Frequenza o modo cambiato.")
                if simulation:
                    if cancel.wait(max(0, slot - time.time())):
                        break
                    self.publish("Slot simulato · radio in RX", text, None, attempts + 1, True)
                    print(f"MSK144 SIM · {slot_utc(slot)} UTC · {text}", flush=True)
                    if cancel.wait(max(0, slot + period - time.time())):
                        break
                else:
                    if not self.armed or not self.station.ntp_status():
                        raise ValueError("TX disabilitato o UTC non sincronizzato.")
                    if not self.station.serial.acquire(timeout=1):
                        raise ValueError("CI-V occupato.")
                    try:
                        self.station.update(mskTxStatus="Preparazione TX")
                        if not self.transport.transmit(wav, hz, slot, msk_period=period):
                            raise ValueError("Slot non completato.")
                    finally:
                        self.station.serial.release()
                self.conversation.append(dict(utc=slot_utc(slot), direction="TX", message=text))
                self.station.update(mskTxConversation=self.conversation.copy())
                tail = text.split()[-1]
                if REPORT.fullmatch(tail.removeprefix("R")):
                    sent_report = tail.removeprefix("R")
                attempts += 1
                if text.endswith(" 73") or not (auto or retry):
                    status = "73 inviato · sequenza conclusa" if text.endswith(" 73") else "Slot concluso"
                    completed = text.endswith(" 73")
                    break
                rx_start, next_tx = slot + period, slot + 2 * period
                self.publish("Attesa risposta", text, next_tx, attempts, simulation)
                answer = None
                while not cancel.is_set():
                    if not self.eligible(hz, token):
                        raise ValueError("Frequenza o modo cambiato.")
                    if fixture:
                        own = text.split()[1]
                        tail = text.split()[-1]
                        if text.startswith("CQ ") and call_first:
                            received = f"{own} G4ABC IO91"
                        elif REPORT.fullmatch(tail):
                            received = f"{own} G4ABC R+03"
                        elif tail in ("RRR", "RR73"):
                            received = f"{own} G4ABC 73"
                        else:
                            received = None
                        result = advance(text, received, 2) if received else None
                        answer = (result, received, rx_start + 1, 2) if result is not None and time.time() >= rx_start + 1 else None
                    else:
                        answer = self.response(text, rx_start, next_tx, token, call_first)
                    remaining = next_tx - time.time() - 3
                    if answer is not None or remaining <= 0:
                        break
                    cancel.wait(min(.15, remaining))
                if cancel.is_set():
                    break
                if answer is not None:
                    answer, received, stamp, snr = answer
                    self.conversation.append(dict(utc=slot_utc(stamp), direction="RX", message=received))
                    self.station.update(mskTxConversation=self.conversation.copy())
                    tail = received.split()[-1]
                    if REPORT.fullmatch(tail.removeprefix("R")):
                        received_report = tail.removeprefix("R")
                    elif GRID.fullmatch(tail) and tail != "RR73":
                        grid = tail
                    if not answer or not auto:
                        completed = not answer
                        status = "Risposta ricevuta · sequenza conclusa"
                        break
                    text, attempts = answer, 0
                    wav = encode(text, period)
                elif not retry or attempts >= max_attempts:
                    status = f"Nessuna risposta · {attempts}/{max_attempts} invii"
                    break
                slot = next_tx
                self.publish("In attesa dello slot UTC", text, slot, attempts, simulation)
            else:
                status = "Watchdog MSK144 · sequenza terminata"
            if completed and log_auto and sent_report and received_report and not cancel.is_set():
                call = text.split()[0].strip("<>")
                data = dict(call=call, start=dt.datetime.fromtimestamp(started, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"),
                            hz=hz, grid=grid, sent=sent_report, received=received_report)
                record = ic7300_adif.qso_record(data, self.station.state["callsign"], self.station.locator, mode="MSK144")
                path = self.station.adif_file.with_name("ic7300-msk144-simulation.adi") if simulation else self.station.adif_file
                with self.station.lock:
                    existing = path.read_bytes() if path.exists() else ic7300_adif.HEADER
                    if record not in existing:
                        path.parent.mkdir(parents=True, exist_ok=True)
                        temporary = path.with_suffix(".msk.tmp")
                        temporary.write_bytes(existing + record)
                        temporary.replace(path)
                status += " · Log simulazione salvato" if simulation else " · Log ADIF salvato"
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            status = str(error)
        finally:
            with self.transport.control:
                if cancel.is_set():
                    status = "Sequenza annullata"
                self.publish(status, text, None, attempts, simulation)
                self.running = False
                self.transport.lock.release()
