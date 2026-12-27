"""Single CW receive-only AFC. No rig, network, or audio device access."""
import statistics

import numpy as np


class SingleAFC:
    """One software marker shared by classic CW and DeepCW, driven by 12 kHz PCM."""

    samples = 6000  # half-second, 2 Hz bins, as in CWSkimmer
    low, high = 150, 2800

    def __init__(self):
        self.window = np.hanning(self.samples)
        self.pending = bytearray()
        self.key = None
        self.origin = None
        self.recent = ()
        self.windows = 0

    @staticmethod
    def receiving(s):
        return (s.get("mode") in ("CW", "CWR") and s.get("hz")
                and s.get("transmitting") is False and not s.get("controllerStandby")
                and not (s.get("swrScan") or {}).get("running"))

    @staticmethod
    def context(s):
        return s.get("hz"), s.get("mode"), s.get("cwPitchHz"), s.get("filterHz")

    def discard(self):
        self.pending.clear()
        self.recent = ()
        self.windows = 0

    def reset(self, s):
        self.discard()
        self.key = self.context(s)
        self.origin = None
        s.update(cwAfcTone=None, cwAfcDecodeHz=None, cwAfcVfoHz=None,
                 cwAfcAnchorHz=None, cwAfcManual=False, cwAfcLocked=False,
                 cwAfcStatus="AFC SW · attesa nota" if s.get("cwAfc") else "AFC OFF")

    def select(self, s, tone, vfo):
        """A click is an explicit audio selection, even during a key-up gap."""
        if (not self.receiving(s) or s.get("cwSkimmer") or not s.get("cwAfc")
                or s.get("rfHz") is not None or type(vfo) is not int or vfo != s["hz"]):
            raise ValueError("Selezione disponibile in CW singolo RX con AFC attivo")
        if type(tone) is not int or not self.low <= tone <= self.high:
            raise ValueError("Selezionare un tono fra 150 e 2800 Hz")
        self.reset(s)
        self.origin = vfo
        s.update(cwAfcAnchorHz=tone, cwAfcManual=True, cwAfcDecodeHz=tone,
                 cwAfcVfoHz=vfo, cwAfcRevision=s.get("cwAfcRevision", 0) + 1,
                 cwAfcStatus=f"AFC SW · selezione {tone} Hz")

    def sync(self, s):
        """Follow the same RF station across small manual dial steps, never tune it."""
        key = self.context(s)
        if key == self.key:
            return
        old = self.key
        anchor = s.get("cwAfcAnchorHz")
        if (old and old[1:] == key[1:] and old[0] and key[0] and self.origin and s.get("cwAfcDecodeHz")
                and anchor and s.get("cwAfc") and s.get("cwSide") in ("USB", "LSB")
                and abs(key[0] - old[0]) <= 300 and abs(key[0] - self.origin) <= 300):
            shift = (old[0] - key[0]) * (1 if s["cwSide"] == "USB" else -1)
            tone = s["cwAfcDecodeHz"] + shift
            if (self.low <= tone <= self.high and self.low <= anchor + shift <= self.high):
                self.discard()
                self.key = key
                s.update(cwAfcDecodeHz=tone, cwAfcVfoHz=key[0], cwAfcTone=None,
                         cwAfcAnchorHz=anchor + shift, cwAfcStatus=f"AFC SW · segue {tone} Hz")
                return
        self.reset(s)

    def peak(self, power, centre, radius, ratio):
        first = (max(self.low, centre - radius) + 1) // 2
        last = min(self.high, centre + radius) // 2
        k = first + int(np.argmax(power[first:last+1]))
        # Reject a clipped slope, weak noise peaks and keying sidebands.
        if power[k] <= max(power[k-1], power[k+1], (self.samples/4)**2,
                           float(power[75:1401].max()) * 1e-5):
            return None
        near = np.r_[power[k-60:k-17], power[k+18:k+61]]
        if power[k] < ratio * max(1., float(np.median(near))):
            return None
        return k * 2

    def track(self, s, power):
        anchor = s.get("cwAfcAnchorHz")
        pitch = s.get("cwPitchHz") or 600
        tracked = s.get("cwAfcDecodeHz")
        self.windows += 1
        if anchor:
            # Once acquired, silence never opens a wider search. Keep the
            # original anchor as well as a local gate to prevent gradual walk.
            # A click near the edge of a keyed tone may first yield its
            # sideband. Always allow re-acquisition AT the user's click
            # after that fades, without reopening the rest of the filter.
            locked = s.get("cwAfcLocked")
            tone = self.peak(power, tracked, 8 if locked else 10, 20)
            if tone is not None and abs(tone - anchor) > 10:
                tone = None
            if tone is None and locked and abs(tracked - anchor) >= 5:
                retry = self.peak(power, anchor, 4, 32)
                if retry is not None and abs(retry - tracked) <= 10:
                    tone = retry
        else:
            # Prefer the dial tone. Only unselected acquisition may search
            # progressively farther across the RX filter.
            tone = self.peak(power, pitch, 60, 32)
            if tone is None:
                tone = self.peak(power, pitch, 120, 100)
            if tone is None and self.windows >= 4:
                radius = min(450, max(160, (s.get("filterHz") or 500) // 2))
                tone = self.peak(power, pitch, radius, 100)
        s["cwAfcTone"] = tone
        if tone is None:
            self.recent = ()
            s["cwAfcStatus"] = (f"AFC SW · mantiene {tracked} Hz" if tracked
                                else "AFC SW · attesa nota")
            return
        if self.recent and abs(tone - self.recent[-1]) > 4:
            self.recent = ()
        self.recent = self.recent[-2:] + (tone,)
        wide = abs(tone - tracked) > 4 if tracked else abs(tone - pitch) > 60
        count = 3 if wide else 2
        if len(self.recent) < count:
            s["cwAfcStatus"] = (f"AFC SW · mantiene {tracked} Hz" if tracked
                                else f"AFC SW · rileva {tone} Hz")
            return
        target = round(statistics.median(self.recent))
        if not anchor:
            self.origin = s["hz"]
            s["cwAfcAnchorHz"] = target
        if tracked and abs(target - tracked) < 2:
            target = tracked
        s.update(cwAfcLocked=True, cwAfcDecodeHz=target, cwAfcVfoHz=s["hz"],
                 cwAfcStatus=f"AFC SW · {target} Hz")

    def feed(self, s, pcm):
        if not s.get("cwAfc"):
            return
        if not self.receiving(s) or s.get("cwSkimmer"):
            if self.pending or self.recent or self.windows:
                self.discard()
            if not s.get("cwSkimmer"):
                s["cwAfcStatus"] = "AFC in pausa"
            return
        self.sync(s)
        self.pending.extend(pcm)
        while len(self.pending) >= 2*self.samples:
            block = self.pending[:2*self.samples]
            del self.pending[:2*self.samples]
            spectrum = np.fft.rfft(np.frombuffer(block, "<i2") * self.window)
            self.track(s, np.square(np.abs(spectrum)))
