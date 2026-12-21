"""Directed JS8Call messages and explicitly confirmed one-shot transmission."""
from array import array
import io
import json
import math
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import threading
import time
import wave

import ic7300_js8
from ic7300_ft8_tx import DATA_MOD, MODE, PTT, utc_stamp

RATE = 12000
TONE = 1000
POWER = 0
PACKER = Path.home() / ".local/lib/ic7300-js8/pack-tx"
FORMAT = {"Slow": (4,3840,30,.5), "Normal": (0,1920,15,.5),
          "Fast": (1,1200,10,.2), "Turbo": (2,600,6,.1)}


def tone_wav(tones, samples, lead=0):
    pcm = array("h", [0]) * round(lead * RATE)
    phase = 0.0
    ramp = 120
    length = samples * len(tones)
    for i, tone in enumerate(tones):
        step = math.tau * (TONE / RATE + tone / samples)
        for j in range(samples):
            n = i * samples + j
            edge = min(n, length - 1 - n, ramp)
            amp = 4500 if edge == ramp else 2250 * (1 - math.cos(math.pi * edge / ramp))
            pcm.append(round(amp * math.sin(phase)))
            phase = (phase + step) % math.tau
    out = io.BytesIO()
    with wave.open(out, "wb") as target:
        target.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        target.writeframes(pcm.tobytes())
    return out.getvalue()


def encode(call, grid, peer, text, speed):
    if not isinstance(call, str) or not ic7300_js8.PEER.fullmatch(call):
        raise ValueError("Imposta il tuo nominativo prima della prova JS8Call")
    index, _, _, _ = FORMAT[speed]
    try:
        proc = subprocess.run([PACKER, call, grid or "", peer, text, str(index)],
                              capture_output=True, text=True, timeout=8, check=True)
        encoded = json.loads(proc.stdout)
        if not 1 <= len(encoded) <= 8:
            raise ValueError("Numero di trame JS8Call non valido")
        for frame in encoded:
            tones = frame["tones"]
            if len(tones) != 79 or any(type(t) is not int or not 0 <= t <= 7 for t in tones):
                raise ValueError("Trama JS8Call non valida")
        return encoded
    except (OSError, KeyError, TypeError, subprocess.SubprocessError) as error:
        raise ValueError("Impossibile codificare il messaggio JS8Call") from error


class Controller:
    def __init__(self, station):
        self.station = station
        self.transport = station.transmitter
        self.rf_available = os.environ.get("IC7300_JS8_RF_TEST") == "1"
        self.plan = None
        self.running = False

    def snapshot(self):
        station = self.station
        with station.lock:
            state = station.state
            if (station.digital_mode != "JS8" or state["mode"] != "PKTUSB"
                    or station.trv is not None or state["transmitting"]
                    or not 1_800_000 <= (state["hz"] or 0) <= 29_700_000):
                raise ValueError("Seleziona JS8Call in USB-D e attendi RX")
            return state["hz"], station.ft8_generation, state.get("callsign"), state.get("locator"), state["js8Speed"]

    def prepare(self, peer, text):
        snap = self.snapshot()
        hz, _, call, grid, rx_speed = snap
        row = ic7300_js8.simulation(peer, text, call, hz)
        if peer != "@APRSIS":
            with self.station.lock:
                if not any(r["direction"] == "RX" and r["call"] == peer for r in self.station.state["js8Chat"]):
                    raise ValueError("Seleziona un nominativo ricevuto")
        speed = "Normal" if rx_speed == "MULTI" else rx_speed
        body = row["message"].split(" ", 1)[1]
        frames = encode(call, grid, peer, body, speed)
        audio = [tone_wav(frame["tones"], FORMAT[speed][1]) for frame in frames]
        with self.transport.control:
            if self.transport.lock.locked():
                raise ValueError("C'è già una sequenza in corso")
            token = secrets.token_urlsafe(18)
            self.plan = token, time.monotonic() + 90, snap, row, speed, audio
        return dict(token=token, hz=hz, speed=speed, frames=len(frames), tone=TONE,
                    message=row["message"])

    def start(self, token, simulate, load):
        if type(simulate) is not bool or (not simulate and (load is not True or not self.rf_available)):
            raise ValueError("TX RF non abilitato per la prova su carico")
        with self.transport.control:
            plan = self.plan
            if plan is None or token != plan[0] or time.monotonic() > plan[1]:
                raise ValueError("Conferma scaduta: prepara di nuovo il messaggio")
            _, _, snap, row, speed, audio = plan
            if snap != self.snapshot():
                raise ValueError("Le impostazioni radio sono cambiate")
            if not self.transport.lock.acquire(blocking=False):
                raise ValueError("C'è già una sequenza in corso")
            self.plan = None
            self.running = True
            self.transport.cancel.clear()
            period = FORMAT[speed][2]
            slot = (int(time.time() + 3) // period + 1) * period
            status = f"{'SIM' if simulate else 'TX'} WAIT · {utc_stamp(slot)} UTC"
            self.station.update(js8TxStatus=status, js8TxBusy=True)
            threading.Thread(target=self.run, args=(snap,row,speed,audio,slot,simulate)).start()
        return status

    def cancel(self):
        with self.transport.control:
            self.plan = None
            if self.running:
                self.transport.cancel.set()

    def run(self, snap, row, speed, audio, slot, simulate):
        station = self.station
        period, lead = FORMAT[speed][2:]
        cancel = self.transport.cancel
        status = "Sequenza conclusa · RX"
        try:
            for index, wav in enumerate(audio, 1):
                if cancel.wait(max(0, slot - time.time() - 2)):
                    break
                if self.snapshot() != snap:
                    raise ValueError("Impostazioni radio cambiate")
                if simulate:
                    if cancel.wait(max(0, slot - time.time())):
                        break
                    station.update(js8TxStatus=f"SIM TX · trama {index}/{len(audio)} · RX")
                    print(f"JS8 SIM · {utc_stamp(slot)} UTC · trama {index}/{len(audio)}", flush=True)
                    if cancel.wait(max(0, slot + lead + 79 * FORMAT[speed][1] / RATE - time.time())):
                        break
                else:
                    if not station.ntp_status():
                        raise ValueError("UTC non sincronizzato")
                    if not station.serial.acquire(timeout=1):
                        raise ValueError("CI-V occupato")
                    try:
                        self.transmit(wav, snap[0], slot, speed)
                    finally:
                        station.serial.release()
                slot += period
            if cancel.is_set():
                status = "Sequenza annullata"
            else:
                status = "Simulazione conclusa · RX" if simulate else "TX concluso · RX confermato"
                with station.lock:
                    station.append_js8_chat_locked(dict(row, direction="SIM" if simulate else "TX",
                                                        utc=utc_stamp(slot-period), speed=speed))
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            status = str(error)
        finally:
            station.update(js8TxStatus=status, js8TxBusy=False)
            with self.transport.control:
                self.running = False
                self.transport.lock.release()
            print(f"JS8 {'SIM' if simulate else 'TX'} · {status}", flush=True)

    def transmit(self, wav, hz, slot, speed):
        station = self.station
        _, samples, period, lead = FORMAT[speed]
        cancel = self.transport.cancel
        with station.civ_link() as link:
            def read(command):
                return station.civ_request(link, command)
            if station.civ_frequency(link) != hz or read(MODE)[:2] != b"\x01\x01":
                raise ValueError("Frequenza o USB-D non confermati")
            if read(DATA_MOD) != b"\x03" or read(PTT) != b"\x00":
                raise ValueError("TX JS8Call richiede DATA MOD USB e PTT in RX")
            low, high = station.read_data_tx_passband(link)
            if not low + 5 <= TONE <= high - 8 * RATE / samples:
                raise ValueError("Tono fuori dalla banda passante USB-D")
            original = station.read_rf_power(link)
            try:
                if original != POWER:
                    station.write_rf_power(link, POWER)
                if cancel.wait(max(0, slot - time.time() - .22)):
                    return
                if station.civ_frequency(link) != hz or station.read_rf_power(link) != POWER or read(PTT) != b"\x00":
                    raise ValueError("VFO, potenza minima o RX non confermati")
                if time.time() > slot + .20:
                    raise ValueError("Slot scaduto prima di attivare PTT")
                if cancel.is_set():
                    return
                try:
                    station.civ_request(link, PTT, b"\x01")
                    if read(PTT) != b"\x01":
                        raise ValueError("Attivazione PTT non confermata")
                    station.update(transmitting=True, js8TxStatus="ON AIR · potenza minima")
                    print(f"JS8 PTT ON · {utc_stamp(time.time())} UTC", flush=True)
                    if cancel.wait(max(0, slot + lead - time.time())):
                        return
                    if time.time() > slot + lead + .45:
                        raise ValueError("Audio oltre la finestra dello slot")
                    self.play(wav, slot + period - .25, cancel)
                finally:
                    self.transport.release_ptt(link,slot,"JS8")
            finally:
                if original != POWER and read(PTT) == b"\x00":
                    station.write_rf_power(link, original)

    def play(self, wav, deadline, cancel):
        with tempfile.TemporaryFile() as audio:
            audio.write(wav)
            audio.seek(0)
            with subprocess.Popen(["aplay","-q","-D",self.station.device],stdin=audio) as playback:
                try:
                    while playback.poll() is None and not cancel.wait(.05):
                        if time.time() > deadline:
                            raise ValueError("Watchdog audio JS8Call")
                    if playback.returncode not in (0, None):
                        raise ValueError("Riproduzione USB non riuscita")
                finally:
                    if playback.poll() is None:
                        playback.kill()
