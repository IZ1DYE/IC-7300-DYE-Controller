"""Optional receive-only DeepCW sidecar. No access to radio, PTT or audio devices."""
import base64
import collections
import json
import ic7300_deepcw_runtime as runtime
from pathlib import Path
import re
import subprocess
import sys
import threading
import time

WORKER = Path(__file__).resolve().parent / "ic7300_deepcw_worker.py"
BLOCK = 12000 * 2
# Same history tolerance as CWSkimmer.nearest_history. Two independent
# skimmer carriers must be at least 150 Hz apart.
FOLLOW_HZ = 60
# The ARM loader can take over four seconds immediately after boot.
# Keep pre-roll until it catches up, then bound latency during steady RX.
START_BLOCKS = 12
LIVE_BLOCKS = 4


def context(state):
    if (not state.get("cwAi") or state.get("mode") not in ("CW", "CWR")
            or state.get("transmitting") is not False or state.get("controllerStandby")):
        return None
    return (state["mode"], state.get("hz"), state.get("filterHz"), state.get("cwPitchHz"),
            state.get("cwSkimmer"), state.get("cwSkimmerRevision"), state.get("cwClearRevision"),
            state.get("cwAiRevision"), tuple(state.get("cwSkimmerTones", ())),
            None if state.get("cwSkimmer") else (state.get("cwAfc"), state.get("cwAfcRevision")))


def tones(s):
    if s.get("cwSkimmer"):
        return [(r["channel"], round(r["hz"])) for r in s.get("cwSkimmerRows", [])
                if r.get("hz") and r.get("channel") in (1, 2, 3, 4)][:4]
    pitch = s.get("cwPitchHz") or 600
    if s.get("cwAfc") and s.get("cwAfcVfoHz") == s.get("hz"):
        pitch = s.get("cwAfcDecodeHz") or pitch
    return [(0, round(pitch))]


def start_process(runtime_path):
    env = runtime.worker_env(runtime_path)
    return subprocess.Popen([sys.executable, "-B", "-u", str(WORKER)], env=env,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, close_fds=True)


def stop_process(proc):
    if proc is not None:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
        proc.stdin.close()
        proc.stdout.close()


def exchange(proc, pcm, frequencies, reset):
    packet = dict(pcm=base64.b64encode(pcm).decode("ascii"), tones=frequencies, reset=reset)
    # This includes the first (cold) model load. A stalled worker must never
    # stall USB capture, the web server or the conventional CW decoder.
    watchdog = threading.Timer(15 if reset else 5, proc.kill)
    watchdog.start()
    try:
        payload = memoryview(json.dumps(packet).encode("ascii") + b"\n")
        while payload:
            written = proc.stdin.write(payload)
            if not written:
                raise BrokenPipeError()
            payload = payload[written:]
        proc.stdin.flush()
        return json.loads(proc.stdout.readline(65536))
    finally:
        watchdog.cancel()


def parse_result(row, own, parse_calls):
    """Keep normal repeats/exchanges. A closed ID can also be backed by keying."""
    raw = row["text"]
    text, calls = parse_calls(raw, own)
    verified = set(row.get("verified", ())) - {str(own or "").upper()}
    if verified:
        for word in re.findall(r"[\w/·]+", text):
            if word in verified and word not in calls:
                calls.append(word)
    row["text"], row["calls"] = text, calls
    if row["preview"].startswith(raw):
        row["preview"] = text + row["preview"][len(raw):]


def last_confirmed_cq(row):
    """Keep one strong ID during a short run of unreadable CQ restarts.

    Only use complete committed tokens from this lane. No spelling correction,
    QRZ inference, cross-channel cache or reuse of the other party in a QSO.
    """
    known = set(row["calls"])
    if not known:
        return None
    words = re.findall(r"[A-Z0-9/·]+", row["text"][-200:].upper())
    # Work backwards to the most recent committed ID before the final CQ.
    index = next((i for i in reversed(range(len(words))) if words[i] in known), -1)
    if index < 0 or "CQ" not in words[index+1:] or len(" ".join(words[index+1:])) > 96:
        return None
    start = next((i for i in reversed(range(index)) if words[i] == "CQ"), None)
    if start is None:
        return None
    call = words[index]
    burst = words[start+1:index+1]
    if burst and burst[0] == "DE":
        burst = burst[1:]
    needed = 2 if call in row.get("verified", ()) else 3
    if len(burst) < needed or any(w != call for w in burst):
        return None
    # Do not keep a previous caller over a different, clearly delimited DE ID.
    # A single dropped prefix letter is inconclusive until the next repeat.
    for sep, word in zip(words[index+1:], words[index+2:]):
        if sep == "DE" and re.fullmatch(r"(?:[A-Z0-9]{1,3}/)?[A-Z0-9]{1,2}\d[A-Z]{1,4}(?:/[A-Z0-9]{1,4})?", word):
            if not any(call[i].isalpha() and call[:i]+call[i+1:] == word
                       for i in range(min(2, len(call)))):
                return None
    return " ".join(words[start:index+1])


class NeuralCW:
    def __init__(self, station, parse_calls):
        self.station = station
        self.parse_calls = parse_calls
        self.wake = threading.Event()
        self.pending = collections.deque(maxlen=START_BLOCKS)
        self.partial = bytearray()
        self.key = None
        self.number = 0
        self.received = 0.
        self.result = None

    # All state mutations are protected by station.lock. Never do IPC under it.
    def reset(self):
        self.key = self.result = None
        self.pending = collections.deque(maxlen=START_BLOCKS)
        self.partial.clear()
        self.number += 1
        self.wake.set()

    def enable(self, enabled):
        with self.station.lock:
            s = self.station.state
            if enabled and (s.get("mode") not in ("CW", "CWR") or s.get("transmitting") is not False):
                raise ValueError("AI CW disponibile in ricezione CW")
            self.reset()
            s.update(cwAi=enabled, cwAiRevision=s.get("cwAiRevision", 0) + 1,
                     cwAiStatus="starting" if enabled else "off", cwAiMs=None,
                     cwAiDropped=0, cwAiBlocks=0)

    def feed(self, chunk):
        s = self.station.state
        key = context(s)
        if self.key != key:
            self.reset()
            self.key = key
            s.update(cwAiStatus="listening" if key else "paused", cwAiMs=None)
        if not key:
            return
        self.received = time.monotonic()
        self.partial.extend(chunk)
        if len(self.partial) >= BLOCK:
            self.number += 1
            if len(self.pending) >= self.pending.maxlen:
                s["cwAiDropped"] += 1
            self.pending.append((key, self.number, bytes(self.partial[:BLOCK]), tones(s),
                                 s.get("callsign", "")))
            del self.partial[:BLOCK]
            self.wake.set()

    def run(self):
        proc = previous = None
        while True:
            self.wake.wait(.5)
            self.wake.clear()
            with self.station.lock:
                s = self.station.state
                active = context(s)
                if self.key and (self.key != active or time.monotonic() - self.received > 3):
                    self.reset()
                    if s.get("cwAi"):
                        s["cwAiStatus"] = "paused" if not active else "listening"
                # Shrink only after draining pre-roll, never discard it on load.
                if (proc is not None and self.result and len(self.pending) <= 1
                        and self.pending.maxlen == START_BLOCKS):
                    self.pending = collections.deque(self.pending, maxlen=LIVE_BLOCKS)
                job = self.pending.popleft() if self.pending else None
                if self.pending:
                    self.wake.set()
                idle = self.key is None
            if not job:
                if idle and proc is not None:
                    stop_process(proc)
                    proc = previous = None
                continue
            key, number, pcm, frequencies, own = job
            try:
                if proc is None:
                    with self.station.lock:
                        if key != context(self.station.state) or key != self.key:
                            continue
                        self.station.state["cwAiStatus"] = "preparing"
                    # The RX thread and the standard decoder keep running even
                    # when the first ON request needs an online installation.
                    runtime_path = runtime.prepare()
                    with self.station.lock:
                        if key != context(self.station.state) or key != self.key:
                            continue
                        self.station.state["cwAiStatus"] = "starting"
                    proc = start_process(runtime_path)
                out = exchange(proc, pcm, frequencies, previous != (key, number - 1))
                previous = key, number
                for row in out["rows"]:
                    parse_result(row, own, self.parse_calls)
                with self.station.lock:
                    s = self.station.state
                    if key == context(s) == self.key and number >= self.number - self.pending.maxlen:
                        self.result = (key, out["rows"])
                        s.update(cwAiMs=out["ms"], cwAiBlocks=s["cwAiBlocks"] + 1,
                                 cwAiStatus="running" if any(r["frames"] for r in out["rows"])
                                 else "listening")
            except Exception as exc:
                stop_process(proc)
                proc = previous = None
                print("DeepCW unavailable:", type(exc).__name__, file=sys.stderr, flush=True)
                with self.station.lock:
                    s = self.station.state
                    if key == context(s):
                        self.reset()
                        s.update(cwAi=False, cwAiStatus="error", cwAiMs=None)

    def decorate(self, data, contacts, country, ag):
        """Overlay only a response copy. Retain the native call cards until a
        complete exchange, repeat or Morse match on that same neural lane."""
        result = self.result
        if not result or result[0] != context(data):
            return
        current = dict(tones(data))
        rows = {r["channel"]: r for r in result[1] if r["frames"] and
                abs(current.get(r["channel"], -9999) - r["hz"]) <= FOLLOW_HZ}

        def apply(dest, row, single):
            if not row:
                return
            dest["cwAiActive"] = True
            dest["cwAiHz"] = row["hz"]
            dest["cwAiCalls"] = row["calls"]
            dest["cwAiKeyed"] = [c for c in row.get("verified", ()) if c in row["calls"]]
            if not row["preview"].strip():
                return
            text_key = "cwText" if single else "transcript"
            dest["cwClassicText"] = dest.get(text_key, "")
            dest[text_key] = row["preview"]
            dest["cwAiText"] = row["text"]
            if not single:
                dest["text"] = row["preview"][-80:]
            own = data.get("callsign", "")
            cards = contacts(row["text"], row["calls"], own, country, ag)
            if not cards:
                # A trailing noisy CQ must not replace a confirmed neural ID
                # with a conflicting card from the conventional decoder.
                prior = last_confirmed_cq(row)
                if prior:
                    cards = contacts(prior, row["calls"], own, country, ag)
            if cards:
                dest["cwContacts" if single else "contacts"] = cards
                # The small TFT reads these fields directly instead of cards.
                dest["cwRecognizedCalls" if single else "calls"] = [p["call"] for p in cards["stations"]]
                if not single:
                    dest["call"] = cards["stations"][-1]["call"]
        if data.get("cwSkimmer"):
            data["cwSkimmerRows"] = [dict(r) for r in data.get("cwSkimmerRows", [])]
            for dest in data["cwSkimmerRows"]:
                apply(dest, rows.get(dest["channel"]), False)
        else:
            apply(data, rows.get(0), True)
