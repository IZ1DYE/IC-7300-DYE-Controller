"""Prepare and transmit a single FT8 frame."""
from functools import lru_cache
import io
from pathlib import Path
import datetime as dt
import math
import re
import subprocess
import tempfile
import threading
import time
import wave

RATE = 12000
SYMBOL = 1920
PTT = bytes.fromhex("1c00")
DATA_TBW = bytes.fromhex("1a050196")
# The highest FT8 tone is 43.75 Hz above the lowest. Reserve 5 Hz below
# the nominal tone and 50 Hz above it for modulation near the filter edges.
def tone_limits(passband):
    return passband[0] + 5, passband[1] - 50


def validate_tone(tone, passband):
    if passband is None:
        raise ValueError("Banda TX USB-D non confermata via CI-V.")
    low, high = tone_limits(passband)
    if type(tone) is not int or not low <= tone <= high:
        raise ValueError(f"Tono FT8 ammesso: {low}–{high} Hz.")
DATA_MOD = bytes.fromhex("1a050066")
MODE = bytes.fromhex("2600")
RETRY_LIMIT = 3
RETRY_WATCHDOG = RETRY_LIMIT * 60  # One skipped TX opportunity per attempt, including the last RX wait.
QSO_WATCHDOG = 300


def utc_stamp(timestamp):
    return dt.datetime.fromtimestamp(timestamp, dt.timezone.utc).isoformat(timespec="milliseconds")


def slot_utc(timestamp):
    return dt.datetime.fromtimestamp(timestamp, dt.timezone.utc).strftime("%H:%M:%S")


def confirmed_encoding(text):
    fields = text.split()
    candidates = [text]
    if len(fields) == 3 and fields[0] != "CQ" and re.fullmatch(
        r"(?:[A-R]{2}[0-9]{2}|R?[+-][0-9]{2}|RRR|RR73|73)", fields[2]
    ):
        for index in (0, 1):
            call = fields[index]
            if re.fullmatch(r"[A-Z0-9/]{3,11}", call) and re.search(r"[0-9]", call):
                variant = fields.copy()
                variant[index] = f"<{call}>"
                candidates.append(" ".join(variant))

    for candidate in candidates:
        result = subprocess.run(["ft8code", candidate], capture_output=True, text=True, check=True, timeout=4)
        escaped = re.escape(candidate)
        if re.search(rf"^[ \t]*1\.[ \t]+{escaped}[ \t]{{2,}}{escaped}[ \t]+[0-7]\.[ \t]",
                     result.stdout, re.MULTILINE):
            return result.stdout
    raise ValueError("WSJT-X non ha confermato il messaggio. Controlla nominativi e formato.")


def encode(text, tone):
    import numpy as np

    if not isinstance(text, str) or not re.fullmatch(r"[A-Z0-9 /+<>-]{1,37}", text):
        raise ValueError("Messaggio FT8 non valido.")
    validate_tone(tone, (100, 2900))
    match = re.search(r"^\s*([0-7]{7} [0-7]{29} [0-7]{7} [0-7]{29} [0-7]{7})\s*$",
                      confirmed_encoding(text), re.MULTILINE)
    if match is None:
        raise ValueError("Codifica FT8 incompleta.")
    symbols = [int(value) for value in match[1].replace(" ", "")]
    # Gaussian frequency pulses with BT=2 and continuous phase.
    scale = 2 * math.pi * math.sqrt(2 / math.log(2))
    pulse = np.array([.5 * (math.erf(scale * (index / SYMBOL - 1)) -
                            math.erf(scale * (index / SYMBOL - 2))) for index in range(3 * SYMBOL)])
    track = np.zeros((len(symbols) + 4) * SYMBOL)
    for index, value in enumerate([symbols[0], *symbols, symbols[-1]]):
        start = index * SYMBOL
        track[start:start + len(pulse)] += value * pulse
    frequency = tone + 6.25 * track[2 * SYMBOL:(2 + len(symbols)) * SYMBOL]
    samples = np.sin(np.cumsum(frequency) * (2 * math.pi / RATE))
    ramp = np.sin(np.linspace(0, math.pi / 2, SYMBOL // 8)) ** 2
    samples[:len(ramp)] *= ramp
    samples[-len(ramp):] *= ramp[::-1]
    output = io.BytesIO()
    with wave.open(output, "wb") as file:
        file.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        file.writeframes(np.rint(samples * 8192).astype("<i2").tobytes())
    return output.getvalue()


@lru_cache(maxsize=12)
def hash_seed_pcm(call):
    """Use WSJT-X's own hash table by first decoding a locally generated CQ."""
    if not call or re.fullmatch(r"[A-Z0-9]{1,2}[0-9][A-Z]{1,3}", call):
        return None
    if not re.fullmatch(r"[A-Z0-9/]{3,11}", call):
        return None
    try:
        audio = encode(f"CQ {call}", 1500)
    except (ValueError, OSError, subprocess.SubprocessError):
        return None
    with wave.open(io.BytesIO(audio), "rb") as wav:
        pcm = wav.readframes(wav.getnframes())
    return (bytes(RATE) + pcm).ljust(RATE*15*2, bytes(1))


def hash_seed_file(directory, call):
    pcm = hash_seed_pcm(call)
    if pcm is None:
        return None
    path = Path(directory) / "000101_000000.wav"
    with wave.open(str(path), "wb") as file:
        file.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        file.writeframes(pcm)
    return path


def retry_contact(text, closing=False):
    words = [word.strip("<>") for word in text.split()]
    if closing and len(words) == 3 and words[2] == "RR73":
        return words[1], words[0]
    if len(words) != 3 or words[2] == "RR73" or not re.fullmatch(r"[A-R]{2}[0-9]{2}|R?[+-][0-9]{2}", words[2]):
        return None
    recipient, own, _ = words
    return own, None if recipient == "CQ" else recipient


def next_qso_message(text, row):
    """Return the next message, an empty string on closure, or None to ignore."""
    sent = text.split()
    _, caller, received = row[3].split()
    tail = sent[-1]
    caller = caller.strip("<>")
    report = re.fullmatch(r"[+-][0-9]{2}", received)
    acknowledged = re.fullmatch(r"R[+-][0-9]{2}", received)
    locator = received != "RR73" and re.fullmatch(r"[A-R]{2}[0-9]{2}", received)
    if tail == "RR73":
        return "" if received == "73" else None
    heard = int(row[0])
    if not -50 <= heard <= 49:
        return None
    if sent[0] == "CQ" and (locator or report):
        return f"{caller} {sent[1]} {'R' if report else ''}{heard:+03d}"
    if sent[0] == "CQ":
        return None
    head = " ".join(sent[:2])
    if acknowledged:
        return f"{head} RR73"
    if tail.startswith("R") and received in ("RRR", "RR73"):
        return f"{head} 73"
    if tail.startswith("R") and received == "73":
        return ""
    if report:
        return f"{head} R{heard:+03d}"
    return None


class Transmitter:
    def __init__(self, station, enabled):
        self.station = station
        self.enabled = enabled
        self.control = threading.Lock()
        self.lock = threading.Lock()
        self.cancel = threading.Event()
        self.tone = None
        self.tone_locked = False

    def set_enabled(self, enabled):
        with self.control:
            self.enabled = enabled
            if not enabled:
                self.cancel.set()

    def start(self, wav, parity, hz, text, repeat=False, auto=False, tone=None):
        with self.control:
            self.schedule(wav, parity, hz, text, repeat, auto, tone)

    def set_tone(self, tone):
        validate_tone(tone, self.station.state.get("ft8TxPassband"))
        with self.control:
            if not self.enabled or not self.lock.locked() or self.cancel.is_set():
                raise ValueError("Nessuna sequenza TX attiva.")
            if self.tone_locked:
                raise ValueError("Tono bloccato durante la preparazione e il TX.")
            self.tone = tone
            self.station.update(ft8TxTone=tone)

    def schedule(self, wav, parity, hz, text, repeat, auto, tone):
        if not self.enabled:
            raise ValueError("TX RF disabilitato sul controller. La preparazione WAV è disponibile.")
        if parity not in ("even", "odd") or type(hz) is not int:
            raise ValueError("Seleziona uno slot e verifica il VFO.")
        if repeat and not retry_contact(text):
            raise ValueError("La ripetizione richiede CQ, locator o rapporto FT8.")
        if auto and not retry_contact(text, closing=True):
            raise ValueError("Sequenza automatica disponibile per CQ, locator, rapporto o RR73.")
        if not self.lock.acquire(blocking=False):
            raise ValueError("C’è già uno slot TX in corso.")
        slot = (int(time.time() + 4) // 15 + 1) * 15
        if (slot // 15) % 2 != (parity == "odd"):
            slot += 15
        self.cancel.clear()
        self.tone = tone
        self.tone_locked = False
        self.station.update(ft8Tx="In attesa dello slot UTC", ft8TxNextSlot=slot_utc(slot), ft8TxTone=tone)
        print(f"FT8 TX programmato · slot {utc_stamp(slot)} · VFO {hz} Hz", flush=True)
        threading.Thread(target=self.run, args=(wav, hz, slot, text, repeat, auto, tone), daemon=False).start()

    def retry_ready(self, hz, previous, slot, text, auto=False):
        station = self.station
        own, other = retry_contact(text, closing=auto)
        while not self.cancel.is_set():
            with station.lock:
                state = station.state.copy()
                received = list(station.ft8_recent_rx)
                completed = (previous+15, hz) in station.ft8_rx_completed
            if not station.ft8 or state.get("hz") != hz or state.get("rfHz") is not None:
                return "changed"
            for record in received:
                delta = record["slot"] - previous
                if record["hz"] != hz or not 15 <= delta <= slot-previous-15 or int(delta // 15) % 2 != 1:
                    continue
                words = [word.strip("<>") for word in record["text"].split()]
                if len(words) != 3 or words[0] != own or not re.fullmatch(r"[A-Z0-9/]{3,11}", words[1]):
                    continue
                if other is not None and words[1] != other:
                    continue
                if auto:
                    next_text = next_qso_message(text, (record["snr"], None, None, record["text"]))
                    if next_text is None:
                        continue
                    return ("next", next_text)
                return "reply"
            remaining = slot - time.time() - 3
            if remaining <= 0:
                return "ready" if completed else "pending"
            self.cancel.wait(min(.15, remaining))
        return "cancelled"

    def run(self, wav, hz, slot, text, repeat=False, auto=False, tone=None):
        station = self.station
        retry_limit = getattr(getattr(station,"ft8_auto",None),"settings",{}).get("retry",RETRY_LIMIT)
        deadline = slot + retry_limit*60
        qso_deadline = slot + QSO_WATCHDOG
        attempts = 0
        previous = None
        encoded_text, encoded_tone = text, tone
        deferred = False
        try:
            while not self.cancel.is_set():
                if previous is not None:
                    readiness = self.retry_ready(hz, previous, slot, text, auto)
                    if isinstance(readiness, tuple):
                        _, next_text = readiness
                        if not next_text:
                            station.update(ft8Tx="73 ricevuto · QSO concluso")
                            return
                        text = next_text
                        attempts = 0
                        if time.time() > slot - 3:
                            slot += 30
                        if slot >= qso_deadline:
                            station.update(ft8Tx="Watchdog FT8 · sequenza terminata")
                            return
                        deadline = slot + retry_limit*60
                        station.update(ft8Tx=f"Prossimo slot · {text}", ft8TxNextSlot=slot_utc(slot))
                        readiness = "ready"
                    if readiness == "pending":
                        if not deferred and slot + 30 <= deadline:
                            deferred = True
                            slot += 30
                            station.update(ft8Tx="Slot saltato · attesa decodifica RX", ft8TxNextSlot=slot_utc(slot))
                            continue
                        # The next same-parity opportunity is usable even if RX produced no result.
                        readiness = "ready"
                    if readiness == "ready" and attempts and (
                        not repeat or not retry_contact(text) or attempts >= retry_limit
                    ):
                        station.update(ft8Tx=f"FT8 · attesa risposta terminata ({attempts} invii)")
                        return
                    if readiness != "ready":
                        if readiness == "reply":
                            station.update(ft8Tx="Risposta ricevuta · ripetizione terminata")
                        elif readiness == "changed":
                            station.update(ft8Tx="Ripetizione terminata · sintonia o modo cambiato")
                        return
                if self.cancel.wait(max(0, slot - time.time() - 3)):
                    return
                with self.control:
                    self.tone_locked = True
                    active_tone = self.tone if self.tone is not None else tone
                if (text, active_tone) != (encoded_text, encoded_tone):
                    wav = encode(text, active_tone)
                    encoded_text, encoded_tone = text, active_tone
                if not station.ntp_status():
                    raise ValueError("Orologio del controller non sincronizzato.")
                if not station.serial.acquire(timeout=1):
                    raise ValueError("CI-V occupato.")
                try:
                    completed = self.transmit(wav, hz, slot, ft8_tone=active_tone)
                finally:
                    station.serial.release()
                    with self.control:
                        self.tone_locked = False
                if not completed or self.cancel.is_set():
                    return
                station.record_completed_tx(slot, hz, text, active_tone)
                if auto and text.split()[-1] == "73":
                    station.update(ft8Tx="73 inviato · QSO concluso")
                    return
                if not repeat and not auto:
                    return
                attempts += 1
                previous = slot
                deferred = False
                slot += 30
                if (not auto and attempts >= retry_limit) or slot > deadline:
                    station.update(ft8Tx=f"Watchdog FT8 · {attempts}/{retry_limit} invii completati")
                    return
                station.update(ft8Tx=f"Attesa risposta · {attempts}/{retry_limit} invii",
                               ft8TxNextSlot=slot_utc(slot))
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            station.update(ft8Tx=str(error))
            print(f"FT8 TX · {error}", flush=True)
        finally:
            with self.control:
                self.tone = None
                self.tone_locked = False
                station.update(ft8TxNextSlot=None, ft8TxTone=None)
                if self.cancel.is_set():
                    station.update(ft8Tx="Slot TX annullato")
                self.lock.release()


    def transmit(self, wav, hz, slot, *, msk_period=None, ft8_tone=None):
        station = self.station
        protocol = "MSK144" if msk_period else "FT8"
        with station.civ_link() as link:
            read = lambda command: station.civ_request(link, command)
            valid_mode = (station.digital_mode == "MSK144" and hz in (28_145_000, 50_280_000)
                          if msk_period else station.ft8 and 1_800_000 <= hz <= 29_700_000)
            if not valid_mode or station.trv is not None:
                raise ValueError("TX richiede USB-D e VFO confermato.")
            if not self.confirm_frequency(link, hz, slot - .65):
                return False
            if (read(MODE)[:2] != b"\x01\x01"
                    or read(DATA_MOD) != b"\x03" or read(PTT) != b"\x00"):
                raise ValueError("TX richiede USB-D, ingresso DATA USB, VFO confermato e radio in RX.")
            if not msk_period:
                validate_tone(ft8_tone, station.read_data_tx_passband(link))
            station.enforce_rf_power(link, station.rf_power_limit())
            if self.cancel.wait(max(0, slot - .35 - time.time())):
                return
            if not self.confirm_frequency(link, hz, slot + .30):
                return False
            if read(PTT) != b"\x00":
                raise ValueError("La radio non è in ricezione prima dello slot.")
            if station.read_rf_power(link) > station.rf_power_limit():
                raise ValueError(f"Potenza RF oltre il limite {protocol}.")
            if self.cancel.wait(max(0, slot + .20 - time.time())):
                return
            if time.time() > slot + .40:
                raise ValueError("Controlli CI-V oltre la finestra dello slot. PTT non attivato.")
            try:
                sent = time.time()
                station.civ_request(link, PTT, b"\x01")
                if read(PTT) != b"\x01":
                    raise ValueError("Attivazione PTT non confermata.")
                confirmed = time.time()
                print(f"{protocol} PTT ON · comando {utc_stamp(sent)} · TX confermato {utc_stamp(confirmed)} "
                      f"· +{confirmed - slot:.3f} s dallo slot", flush=True)
                if time.time() > slot + .75:
                    raise ValueError("PTT troppo lento per questo slot.")
                if msk_period:
                    station.update(mskTxStatus="ON AIR", transmitting=True, mskTxNextSlot=None)
                else:
                    station.update(ft8Tx="Slot FT8 in trasmissione", transmitting=True, ft8TxNextSlot=None)
                with tempfile.TemporaryFile() as audio:
                    audio.write(wav)
                    audio.seek(0)
                    with subprocess.Popen(["aplay", "-q", "-D", station.device], stdin=audio) as playback:
                        try:
                            while playback.poll() is None and not self.cancel.wait(.05):
                                if time.time() > slot + (msk_period - .3 if msk_period else 14):
                                    raise ValueError("Tempo TX superato.")
                            if playback.returncode not in (0, None):
                                raise ValueError("Riproduzione USB non riuscita.")
                        finally:
                            if playback.poll() is None:
                                playback.kill()
            finally:
                self.release_ptt(link, slot, protocol)
        if msk_period:
            station.update(mskTxStatus="Slot concluso · RX confermato")
        else:
            station.update(ft8Tx="Slot concluso · RX confermato")
        return not self.cancel.is_set()

    def confirm_frequency(self, link, hz, deadline):
        while not self.cancel.is_set():
            remaining = deadline - time.time()
            if remaining <= 0:
                raise ValueError("VFO non confermato via CI-V in tempo per lo slot. PTT non attivato.")
            try:
                actual = self.station.civ_frequency(link, timeout=min(.18, remaining))
            except ValueError as error:
                if str(error) != "Nessuna risposta CI-V al comando 03":
                    raise
                self.cancel.wait(.025)
                continue
            if actual != hz:
                raise ValueError("Frequenza VFO cambiata prima dello slot. PTT non attivato.")
            return True
        return False

    def release_ptt(self, link, slot, protocol="FT8"):
        request = self.station.civ_request
        for attempt in range(1, 4):
            sent = time.time()
            print(f"{protocol} PTT OFF · comando {attempt} · {utc_stamp(sent)}", flush=True)
            try:
                request(link, PTT, b"\x00")
            except (OSError, ValueError):
                # The radio may have switched even if the CI-V acknowledgement was lost.
                pass
            deadline = time.monotonic() + .30
            time.sleep(.04)
            while time.monotonic() < deadline:
                try:
                    status = request(link, PTT)
                except (OSError, ValueError):
                    break
                if status == b"\x00":
                    confirmed = time.time()
                    self.station.update(transmitting=False)
                    print(f"{protocol} RX confermato · {utc_stamp(confirmed)} · comando {attempt} "
                          f"· +{confirmed - sent:.3f} s dal comando · +{confirmed - slot:.3f} s dallo slot", flush=True)
                    return
                time.sleep(.02)
        raise ValueError("Ritorno in RX non confermato. Controlla la radio.")
